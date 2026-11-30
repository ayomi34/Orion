"""
Orion
Entry point.
"""

import sys
import os

# Add project root to sys.path so relative imports work from PyInstaller too
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# High-DPI support
os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")


def main():
    from core.app import OrionApp
    app = OrionApp()
    app.run()


if __name__ == "__main__":
    main()
