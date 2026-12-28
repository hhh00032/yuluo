"""PyInstaller entry script.

PyInstaller runs the entry file as a top-level ``__main__`` module, where a
relative ``from .app import main`` cannot resolve and hides the whole import
tree from the static analyzer. This thin absolute-import launcher avoids both
problems.
"""

from yuluo.app import main

if __name__ == "__main__":
    raise SystemExit(main())
