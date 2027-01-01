"""Allow `python3 -m kacs_installer`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
