#!/usr/bin/env python3
"""Sync repository-managed plugins to local Antigravity plugin roots."""

import argparse
import stat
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


def default_targets(include_t3=True):
    home = Path.home()
    targets = [home / ".gemini" / "config" / "plugins"]
    if include_t3:
        profiles = home / ".t3" / "userdata" / "providers" / "antigravity"
        try:
            children = sorted(profiles.iterdir(), key=lambda path: path.name)
        except FileNotFoundError:
            return targets
        for child in children:
            if child.is_dir() and (
                (child / "config").is_dir() or (child / "antigravity-acp").is_dir()
            ):
                targets.append(child / "config" / "plugins")
    return targets


def path_kind(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if getattr(info, "st_reparse_tag", 0) != getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1):
        if stat.S_ISDIR(info.st_mode):
            return "directory"
        if stat.S_ISREG(info.st_mode):
            return "file"
    return "unsupported"


def plugin_tree(root, *, target=False):
    """Collect relative paths without descending into symlinks or junctions."""
    entries = {}

    def visit(directory):
        for path in directory.iterdir():
            kind = path_kind(path)
            if kind in ("directory", "file"):
                entries[path.relative_to(root)] = kind
                if kind == "directory":
                    visit(path)
            elif target:
                raise ValueError(f"Unsupported file type in managed plugin: {path}")

    kind = path_kind(root)
    if kind == "directory":
        visit(root)
    elif kind is not None:
        raise ValueError(f"Expected a directory for managed plugin: {root}")
    return entries


def _plan_sync(target_root, source_root):
    if path_kind(target_root) not in (None, "directory"):
        raise ValueError(f"Expected a directory for plugins root: {target_root}")

    changes, writes, removals, prune = [], [], [], []
    for plugin in managed_plugins(source_root):
        target = target_root / plugin.name
        source_entries = plugin_tree(plugin)
        target_entries = plugin_tree(target, target=True)
        for relative in sorted(source_entries, key=Path.as_posix):
            target_path = target / relative
            expected = source_entries[relative]
            existing = target_entries.get(relative)
            # Check aliases on filesystems whose name matching differs from Path.
            actual = existing or path_kind(target_path)
            if actual is not None and actual != expected:
                raise ValueError(f"Expected a {expected}: {target_path}")
            if expected == "file":
                content = (plugin / relative).read_bytes()
                if existing is None or target_path.read_bytes() != content:
                    action = "Added" if existing is None else "Updated"
                    changes.append(f"{action} {plugin.name}/{relative.as_posix()}")
                    writes.append((target_path, content))

        stale = target_entries.keys() - source_entries.keys()
        stale_file_parents = set()
        for relative in sorted(stale, key=Path.as_posix):
            if target_entries[relative] == "file":
                changes.append(f"Removed {plugin.name}/{relative.as_posix()}")
                removals.append(target / relative)
                stale_file_parents.update(relative.parents)

        for relative in sorted(stale, key=lambda path: (-len(path.parts), path.as_posix())):
            if target_entries[relative] == "directory":
                prune.append(target / relative)
                if relative not in stale_file_parents:
                    changes.append(f"Removed {plugin.name}/{relative.as_posix()}/")
    return changes, writes, removals, prune


def plan_antigravity_plugins_sync(target_root, source_root=PLUGINS_SOURCE):
    """Return pending changes without modifying the target."""
    changes, _, _, _ = _plan_sync(target_root, source_root)
    return changes


def apply_antigravity_plugins_sync(target_root, source_root=PLUGINS_SOURCE):
    """Apply and return pending changes for managed plugins."""
    changes, writes, removals, prune = _plan_sync(target_root, source_root)
    for path in removals:
        path.unlink()
    for directory in prune:
        directory.rmdir()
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
        for target in targets:
            changes = sync(target)
            for change in changes:
                print_status(change)
            status = ("Would sync" if args.dry_run else "Synced") if changes else "Already in sync"
            print_status(f"{status}: {target}")
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
