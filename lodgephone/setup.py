#!/usr/bin/env python3
"""The old way in (python3 lodgephone/setup.py up), from a checkout. The command is `lodgephone`: see lodgephone/cli.py."""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
from lodgephone.cli import main  # noqa: E402

main()
