import subprocess

subprocess.run(
    "cd ~/ && ls && echo && ls | grep 'workspace'",
    shell=True,
    check=True
)