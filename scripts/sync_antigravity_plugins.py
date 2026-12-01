#!/usr/bin/env python3
"""Sync repository-managed plugins to local Antigravity plugin roots."""

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from _toml_sync import REPO_ROOT, print_status, write_atomic


PLUGINS_SOURCE = REPO_ROOT / "configs" / "antigravity" / "plugins"


def managed_plugins(source_root=PLUGINS_SOURCE):
    return sorted(
        (path for path in source_root.iterdir()
         if path.is_dir() and (path / "plugin.json").is_file()),
        key=lambda path: path.name,
    )


def default_targets(include_t3=True, home=None):
    home = Path.home() if home is None else Path(home)
    targets = [home / ".gemini" / "config" / "plugins"]
    if include_t3:
        profiles = home / ".t3" / "userdata" / "providers" / "antigravity"
        try:
            children = sorted(profiles.iterdir(), key=lambda path: path.name)
        except FileNotFoundError:
            return targets
        for child in children:
            if not child.is_symlink() and child.is_dir() and (
                (child / "config").is_dir() or (child / "antigravity-acp").is_dir()
            ):
                targets.append(child / "config" / "plugins")
    return targets


def _plan_sync(target_root, source_root):
    if target_root.exists() and not target_root.is_dir():
        raise ValueError(f"Expected a directory for plugins root: {target_root}")

    changes, writes = [], []
    for plugin in managed_plugins(source_root):
        files = sorted(
            (path for path in plugin.rglob("*") if path.is_file()),
            key=lambda path: path.relative_to(plugin).as_posix(),
        )
        for source_path in files:
            relative = source_path.relative_to(plugin)
            target_path = target_root / plugin.name / relative
            exists = target_path.exists()
            if exists and not target_path.is_file():
                raise ValueError(f"Expected a file: {target_path}")
            content = source_path.read_bytes()
            if not exists or target_path.read_bytes() != content:
                action = "Updated" if exists else "Added"
                changes.append(f"{action} {plugin.name}/{relative.as_posix()}")
                writes.append((target_path, content))
    return changes, writes


def plan_antigravity_plugins_sync(target_root, source_root=PLUGINS_SOURCE):
    """Return pending changes without modifying the target."""
    changes, _ = _plan_sync(target_root, source_root)
    return changes


def apply_antigravity_plugins_sync(target_root, source_root=PLUGINS_SOURCE):
    """Apply and return pending changes for managed plugins."""
    changes, writes = _plan_sync(target_root, source_root)
    for path, content in writes:
        write_atomic(path, content)
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", type=Path, help="Target plugins root")
    parser.add_argument("--dry-run", action="store_true", help="Show pending changes")
    parser.add_argument("--no-t3", action="store_true", help="Skip isolated T3 profiles")
    args = parser.parse_args()
    sync = plan_antigravity_plugins_sync if args.dry_run else apply_antigravity_plugins_sync
    try:
        targets = [args.target.expanduser()] if args.target else default_targets(not args.no_t3)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")

    failed = False
    for target in targets:
        try:
            changes = sync(target)
        except (OSError, RuntimeError, ValueError) as error:
            print_status(f"[FAIL] {target}: {error}")
            failed = True
            continue
        for change in changes:
            print_status(change)
        status = ("Would sync" if args.dry_run else "Synced") if changes else "Already in sync"
        print_status(f"{status}: {target}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
