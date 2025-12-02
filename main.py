#!/usr/bin/env python3
"""Entry point for Campus Library Book Borrowing Logbook System"""
import os
import sys

# Ensure script directory is on sys.path and set cwd so local imports work reliably
script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)
os.chdir(script_dir)

from gui import App


def main():
    app = App()
    app.mainloop()


if __name__ == '__main__':
    main()
