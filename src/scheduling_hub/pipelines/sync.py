#!/usr/bin/env python3
"""
git_wiki_sync.py

Flow 1 - sync   : fetch + pull every wiki branch (wiki_prd, wiki_test, wiki_ama, wiki_home)
Flow 2 - commit : show changes, ASK for the commit message, commit everything
Flow 3 - push   : push the current branch to origin

Usage:
  python git_wiki_sync.py                 # runs the 3 flows in order (sync -> commit -> push)
  python git_wiki_sync.py sync            # only flow 1
  python git_wiki_sync.py commit          # only flow 2
  python git_wiki_sync.py push            # only flow 3
  python git_wiki_sync.py -r ~/My_Wiki    # specific repo path
  python git_wiki_sync.py --promote       # after push, run the GitHub Actions workflow (needs gh)

If the commit prompt does not show in Git Bash, run:  python -u git_wiki_sync.py
"""

import argparse
import subprocess
import sys
from datetime import date

BRANCHES = ["wiki_prd", "wiki_test", "wiki_ama", "wiki_home"]
PROTECTED = {"wiki_prd", "wiki_test"}      # these are updated by the workflow, not by hand
WORKFLOW_FILE = "ci.yaml"


# ---------- helpers ----------

def git(args, repo, check=True, show=False):
    """Run a git command. Stop the script if it fails (when check=True)."""
    r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    if check and r.returncode != 0:
        print(f"[ERROR] git {' '.join(args)}")
        print((r.stderr or r.stdout).strip())
        sys.exit(r.returncode)
    if show:
        out = (r.stdout + r.stderr).strip()
        if out:
            print(out)
    return r


def current_branch(repo):
    b = git(["rev-parse", "--abbrev-ref", "HEAD"], repo).stdout.strip()
    if b == "HEAD":
        print("[ERROR] Detached HEAD. Checkout a branch first.")
        sys.exit(1)
    return b


def ref_exists(repo, ref):
    return git(["rev-parse", "--verify", "--quiet", ref], repo, check=False).returncode == 0


def count(repo, rng):
    return int(git(["rev-list", "--count", rng], repo).stdout.strip() or 0)


# ---------- flow 1: sync ----------

def flow_sync(repo):
    print("== Flow 1: sync branches ==")
    git(["fetch", "origin", "--prune"], repo)
    cur = current_branch(repo)

    for b in BRANCHES:
        remote = f"origin/{b}"
        if not ref_exists(repo, remote):
            print(f"  {b:<10} not found on origin, skipping")
            continue

        # create local branch if it does not exist yet
        if not ref_exists(repo, f"refs/heads/{b}"):
            git(["branch", "--track", b, remote], repo)
            print(f"  {b:<10} created from {remote}")
            continue

        behind = count(repo, f"{b}..{remote}")
        ahead = count(repo, f"{remote}..{b}")

        if behind == 0:
            print(f"  {b:<10} up to date (ahead {ahead})")
            continue

        if b == cur:
            # current branch: rebase local commits on top, keep uncommitted work safe
            git(["pull", "--rebase", "--autostash", "origin", b], repo)
            print(f"  {b:<10} pulled {behind} commit(s)  [current branch]")
        elif ahead == 0:
            # other branch, fast-forward without checkout
            git(["fetch", "origin", f"{b}:{b}"], repo)
            print(f"  {b:<10} fast-forwarded {behind} commit(s)")
        else:
            print(f"  {b:<10} DIVERGED (behind {behind}, ahead {ahead}) -> fix manually:")
            print(f"             git checkout {b} && git pull --rebase origin {b}")
    print()


# ---------- flow 2: commit ----------

def flow_commit(repo):
    print("== Flow 2: commit ==")
    status = git(["status", "--short"], repo).stdout.strip()
    if not status:
        print("No changes to commit.\n")
        return False

    print(status)
    default = f"Adding notes {date.today().isoformat()}"
    try:
        msg = input(f"\nCommit message [Enter = '{default}']: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        sys.exit(1)
    msg = msg or default

    git(["add", "-A"], repo)
    git(["commit", "-m", msg], repo, show=True)
    print(f"[OK] committed: '{msg}'\n")
    return True


# ---------- flow 3: push ----------

def flow_push(repo, promote):
    print("== Flow 3: push ==")
    b = current_branch(repo)

    if b in PROTECTED:
        ans = input(f"You are on '{b}' (managed by the workflow). Push anyway? [y/N]: ").strip().lower()
        if ans != "y":
            print("Push skipped.\n")
            return

    if ref_exists(repo, f"origin/{b}") and count(repo, f"origin/{b}..{b}") == 0:
        print(f"Nothing to push on {b}.\n")
    else:
        git(["push", "origin", b], repo, show=True)
        print(f"[OK] pushed to origin/{b}\n")

    if promote:
        r = subprocess.run(["gh", "workflow", "run", WORKFLOW_FILE, "--ref", "wiki_prd"],
                           cwd=repo, capture_output=True, text=True)
        if r.returncode == 0:
            print(f"[OK] workflow {WORKFLOW_FILE} started. Check the Actions tab.")
        else:
            print(f"[WARN] could not start workflow: {r.stderr.strip()}")


# ---------- main ----------

def main():
    p = argparse.ArgumentParser(description="Sync, commit and push wiki branches")
    p.add_argument("flow", nargs="?", default="all", choices=["all", "sync", "commit", "push"])
    p.add_argument("-r", "--repo", default=".", help="Path to the git repo")
    p.add_argument("--promote", action="store_true", help="Run the promote workflow after push")
    a = p.parse_args()

    repo = git(["rev-parse", "--show-toplevel"], a.repo).stdout.strip()
    print(f"Repo: {repo} | Branch: {current_branch(repo)}\n")

    if a.flow in ("all", "sync"):
        flow_sync(repo)
    if a.flow in ("all", "commit"):
        flow_commit(repo)
    if a.flow in ("all", "push"):
        flow_push(repo, a.promote)


if __name__ == "__main__":
    main()
