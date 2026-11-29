"""Plan and apply repository-managed TOML updates."""

import argparse
import math
import os
import stat
import sys
from collections.abc import MutableMapping
from pathlib import Path
from tempfile import NamedTemporaryFile

import tomlkit
from tomlkit.exceptions import TOMLKitError
from tomlkit.items import AoT, InlineTable, Table


REPO_ROOT = Path(__file__).resolve().parents[1]


def app_config_dir(app):
    """Return the native configuration directory for RTK or Magpie."""
    home = Path.home()
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    return base / app


def read_config(path):
    return tomlkit.parse(path.read_bytes().decode("utf-8"))


def same_value(target, source):
    """Compare unwrapped values without conflating TOML types inside arrays."""
    if type(target) is not type(source):
        return False
    if isinstance(source, list):
        return len(target) == len(source) and all(
            same_value(left, right) for left, right in zip(target, source)
        )
    if isinstance(source, dict):
        return target.keys() == source.keys() and all(
            same_value(target[key], value) for key, value in source.items()
        )
    if isinstance(source, float) and math.isnan(source):
        return math.isnan(target)
    return target == source


def merge_config(target, source, prefix=""):
    """Merge tables recursively and replace other conflicting values wholesale."""
    changes = []
    target_values = target.unwrap()
    source_values = source.unwrap()
    for key, value in source.items():
        name = f"{prefix}.{key}" if prefix else key
        exists = key in target
        if exists and isinstance(value, MutableMapping) and isinstance(target[key], MutableMapping):
            changes.extend(merge_config(target[key], value, name))
        elif not exists or not same_value(target_values[key], source_values[key]):
            # Let tomlkit render block tables and arrays of tables inline when needed.
            if isinstance(target, InlineTable) and isinstance(value, (Table, AoT)):
                value = source_values[key]
            target[key] = value
            action = "Updated" if exists else "Added"
            changes.append(f"{action} {name}")
    return changes


def plan_sync(source, target_path, *, allow_missing=False):
    """Return the merged document and its change list without writing files."""
    try:
        target = read_config(target_path)
    except FileNotFoundError:
        if not allow_missing:
            raise
        target = tomlkit.document()
    return target, merge_config(target, source)


def write_config(path, config):
    write_atomic(path, tomlkit.dumps(config).encode("utf-8"))


def write_atomic(path, content):
    """Replace the target atomically, retaining its mode and following symlinks."""
    path = path.resolve()
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except FileNotFoundError:
        mode = None
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(content)
        if mode is not None:
            temporary.chmod(mode)
        temporary.replace(path)
    finally:
        if temporary is not None:
            if temporary.exists() and os.name == "nt" and mode is not None:
                temporary.chmod(stat.S_IWRITE)
            temporary.unlink(missing_ok=True)


def print_status(message):
    encoding = sys.stdout.encoding or "ascii"
    print(message.encode(encoding, errors="backslashreplace").decode(encoding))


def sync_cli(description, source_path, default_target):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("target", nargs="?", type=Path, help="Target config path")
    parser.add_argument("--dry-run", action="store_true", help="Show pending changes")
    args = parser.parse_args()
    try:
        target_path = args.target.expanduser() if args.target else default_target()
        target, changes = plan_sync(read_config(source_path), target_path, allow_missing=True)
        if not changes:
            print_status(f"Already in sync: {target_path}")
            return
        if not args.dry_run:
            write_config(target_path, target)
    except (OSError, RuntimeError, UnicodeError, TOMLKitError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    for change in changes:
        print_status(change)
    status = "Would sync" if args.dry_run else "Synced"
    print_status(f"{status}: {target_path}")
