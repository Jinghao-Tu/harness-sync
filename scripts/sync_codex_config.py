#!/usr/bin/env python3
"""Merge repository Codex settings into a local config."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True

from _toml_sync import REPO_ROOT, sync_cli


SOURCE = REPO_ROOT / "configs" / "codex" / "config.toml"


def default_target():
    return Path.home() / ".codex" / "config.toml"


def main():
    sync_cli(__doc__, SOURCE, default_target)


if __name__ == "__main__":
    main()
