from __future__ import annotations

from pathlib import Path
import sys
import argparse

from _install_common import install_from_checkout


def main() -> int:
    """Refresh the global install from the current SyberMem checkout."""
    root = Path(__file__).resolve().parent.parent
    print("=== SyberMem Python Update ===")
    parser = argparse.ArgumentParser()
    parser.add_argument("--opencode-major", choices=("1", "2"))
    parser.add_argument("--host", choices=("all", "claude", "codex", "opencode", "pi", "gemini", "antigravity", "deepseek"), default="all")
    args = parser.parse_args()
    install_from_checkout(root, args.opencode_major, host=args.host)
    print("=== Update Complete ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
