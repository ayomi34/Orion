"""
Orion — a pure-Python terminal AI assistant.
Entry point.

Usage:
    python main.py              Start an interactive chat session
    python main.py --startup    Enable/disable launching Orion at login (Windows)
"""

import sys
import os

# Add project root to sys.path so relative imports work from a packaged build too
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    args = sys.argv[1:]

    if "--enable-startup" in args:
        from utils.startup import enable_startup
        enable_startup()
        print("Orion will now launch automatically at login (Windows).")
        return
    if "--disable-startup" in args:
        from utils.startup import disable_startup
        disable_startup()
        print("Startup launch disabled.")
        return
    if "--help" in args or "-h" in args:
        print(__doc__)
        return

    from cli.app import run
    run()


if __name__ == "__main__":
    main()
