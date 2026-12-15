import argparse
import shlex
import subprocess
import sys
from scheduling_hub.config import load_registry
from scheduling_hub.runners import run

def main() -> int:
    
    return run.check_status()

if __name__ == "__main__":
    raise SystemExit(main())