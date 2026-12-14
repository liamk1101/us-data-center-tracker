"""Command-line entry point: `python -m tracker <command>`.

Commands are stubs until their phase lands:
  propose  - submit sourced changes through the verification gate (Phase 4)
  review   - human-only merges, deletions and confirmations (Phase 4)
"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tracker")
    sub = parser.add_subparsers(dest="command", required=True)

    propose = sub.add_parser("propose", help="Submit proposed changes through the verification gate.")
    propose.add_argument("changes", help="Path to a changes JSON file.")

    sub.add_parser("review", help="Human review: merges, deletions, confirmations.")

    args = parser.parse_args(argv)
    print(f"'{args.command}' is not implemented yet.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
