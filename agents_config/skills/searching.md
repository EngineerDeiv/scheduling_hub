---
name: searching
description: Use when finding sources or verifying technical claims, availability, versions, release status, or support.
---

# Searching

## Verify claims

- Apply the verification date and uncertainty rules in [AGENTS.override.md](../AGENTS.override.md).
- Use official release indexes for versions, lifecycle policies for support, versioned documentation for commands and APIs, and provider catalogs for availability. Cite original research papers and include the relevant evaluation conditions.
- For cloud AI, verify the model, API, feature, and region as relevant.
- Label sources `[OFFICIAL]` or `[THIRD-PARTY]`. Use third-party sources only when official sources are unavailable. Give the title, full URL consulted, publication or update date (or “date not stated”), and version or scope. Identify the governing source when sources conflict.

## Compare versions and support

- For version decisions, compare the installed version, newest published release including prereleases, latest stable release, and applicable supported LTS line. Combine matches. Give exact versions, compatibility implications, and a lab or production recommendation. During incidents, focus on the affected versions.
- Report maturity, support policy, and deprecation separately using the maintainer’s terms for the exact product, feature, or model. Include published support or retirement deadlines, patch requirements, and eligibility.
- Distinguish document, release, support, and verification dates. Explain which guide applies to the user's version, including LTS or preview differences. If their version matters and is unknown, give a read-only check or state the target version.
- Use “LTS not designated” when the maintainer confirms there is no LTS scheme. Use “LTS status unverified” when evidence is insufficient.
