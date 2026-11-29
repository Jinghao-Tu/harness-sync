#!/usr/bin/env python3
"""Merge repository-managed provider settings into a local T3 Code config."""

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from _toml_sync import REPO_ROOT, print_status, write_atomic


DEFAULT_MODEL = "gemini-4-neon"


def default_target():
    return Path.home() / ".t3" / "userdata" / "settings.json"


def repo_binary_path(*parts):
    path = REPO_ROOT.joinpath(*parts).resolve()
    try:
        home = Path.home().resolve()
    except RuntimeError:
        return str(path)
    if path.is_relative_to(home):
        return "~/" + path.relative_to(home).as_posix()
    return str(path)


def plan_t3_sync(target_path, *, allow_missing=False, model=DEFAULT_MODEL):
    """Return the merged settings and pending changes without writing files."""
    try:
        settings = json.loads(target_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if not allow_missing:
            raise
        settings = {}
    if not isinstance(settings, dict):
        raise ValueError("T3 Code settings must be a JSON object")

    changes = []

    def set_value(parent, key, value, prefix=""):
        current = parent.get(key)
        if type(current) is not type(value) or current != value:
            action = "Updated" if key in parent else "Added"
            changes.append(f"{action} {prefix}{key}")
            parent[key] = value

    def ensure_object(parent, key, prefix=""):
        if not isinstance(parent.get(key), dict):
            set_value(parent, key, {}, prefix)
        return parent[key]

    instances = ensure_object(settings, "providerInstances")
    for driver, binary_path in (
        ("codex", repo_binary_path("bin", "bili-codex")),
        ("antigravity", repo_binary_path("bin", "t3", "agy")),
    ):
        instance = ensure_object(instances, driver, "providerInstances.")
        prefix = f"providerInstances.{driver}."
        set_value(instance, "driver", driver, prefix)
        if driver == "antigravity" and "displayName" not in instance:
            set_value(instance, "displayName", "Antigravity", prefix)
        set_value(instance, "enabled", True, prefix)
        config = ensure_object(instance, "config", prefix)
        if driver == "codex":
            set_value(config, "setupMode", "existing", prefix + "config.")
        set_value(config, "binaryPath", binary_path, prefix + "config.")

    set_value(settings, "defaultModelSelection", {"instanceId": "antigravity", "model": model})
    return settings, changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", type=Path, help="Target settings path")
    parser.add_argument("--dry-run", action="store_true", help="Show pending changes")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Default Antigravity model")
    args = parser.parse_args()
    try:
        target = args.target.expanduser() if args.target else default_target()
        settings, changes = plan_t3_sync(target, allow_missing=True, model=args.model)
        if not changes:
            print_status(f"Already in sync: {target}")
            return
        if not args.dry_run:
            content = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
            write_atomic(target, content.encode("utf-8"))
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    for change in changes:
        print_status(change)
    status = "Would sync" if args.dry_run else "Synced"
    print_status(f"{status}: {target}")


if __name__ == "__main__":
    main()
