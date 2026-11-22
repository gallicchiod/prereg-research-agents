"""Entry point for ``python -m prereg_validation``."""
from __future__ import annotations

import sys

from prereg_validation.cli import main

if __name__ == "__main__":
    sys.exit(main())
