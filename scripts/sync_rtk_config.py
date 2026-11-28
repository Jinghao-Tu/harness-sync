#!/usr/bin/env python3
"""Merge repository RTK settings into a local config."""

import sys

sys.dont_write_bytecode = True

from _toml_sync import REPO_ROOT, app_config_dir, sync_cli


SOURCE = REPO_ROOT / "configs" / "rtk" / "config.toml"


def default_target():
    return app_config_dir("rtk") / "config.toml"


def main():
    sync_cli(__doc__, SOURCE, default_target)


if __name__ == "__main__":
    main()
