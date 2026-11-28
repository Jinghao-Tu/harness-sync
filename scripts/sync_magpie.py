#!/usr/bin/env python3
"""Apply repository instructions and behavior settings to Magpie Library."""

import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from _toml_sync import REPO_ROOT, TOMLKitError, print_status, read_config


MANIFEST = REPO_ROOT / "configs" / "magpie" / "manifest.toml"
BASELINE_COMMANDS = (
    ("skill_auto_update", "skill", "auto-update"),
    ("mcp_router", "mcp", "router"),
)


def resolve_rule_source(source, manifest_dir, label):
    if not isinstance(source, str) or not source.strip():
        raise ValueError(f"{label}: expected a non-empty source path")
    for base in (REPO_ROOT, manifest_dir):
        path = (base / source).resolve()
        if path.is_relative_to(REPO_ROOT) and path.is_file():
            return path
    raise ValueError(f"{label}: expected an existing source file inside the repository: {source}")


def plan_commands(manifest, manifest_dir, *, sync):
    commands = []
    rules = manifest.get("rules", [])
    if not isinstance(rules, list):
        raise ValueError("Manifest rules: expected an array")
    for index, rule in enumerate(rules, start=1):
        label = f"Manifest rule {index}"
        if not isinstance(rule, dict):
            raise ValueError(f"{label}: expected a table")
        source = resolve_rule_source(rule.get("source"), manifest_dir, label)
        commands.append(["magpie", "library", "instructions", "set", str(source)])
        if "targets" in rule:
            targets = rule["targets"]
            if not isinstance(targets, list) or any(
                not isinstance(target, str) or not target.strip() or "," in target
                for target in targets
            ):
                raise ValueError(f"{label}: expected a list of agent names for targets")
            commands.append([
                "magpie", "library", "instructions", "agents", ",".join(targets) or "none",
            ])

    baseline = manifest.get("magpie", {})
    if not isinstance(baseline, dict):
        raise ValueError("Manifest magpie settings: expected a table")
    for key, group, action in BASELINE_COMMANDS:
        value = baseline.get(key)
        if isinstance(value, bool):
            commands.append(["magpie", "library", group, action, "on" if value else "off"])
    if sync:
        commands.append(["magpie", "library", "sync"])
    return commands


def remind_about_skills(manifest):
    skills = manifest.get("skills", [])
    if not isinstance(skills, list):
        return
    names = [
        skill["id"] for skill in skills
        if isinstance(skill, dict) and isinstance(skill.get("id"), str) and skill["id"]
    ]
    if names:
        names_display = ", ".join(names).encode("ascii", errors="backslashreplace").decode("ascii")
        print_status(f"Link local skills and import GitHub skills in the Magpie UI: {names_display}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="Override the manifest path")
    parser.add_argument("--dry-run", action="store_true", help="Print commands without running them")
    parser.add_argument("--no-sync", action="store_true", help="Skip the final Magpie Library sync")
    args = parser.parse_args()

    try:
        manifest_path = args.manifest.expanduser().resolve()
        manifest = read_config(manifest_path).unwrap()
        commands = plan_commands(manifest, manifest_path.parent, sync=not args.no_sync)
        executable = shutil.which("magpie") if commands and not args.dry_run else None
        if commands and not args.dry_run and not executable:
            raise ValueError("magpie unavailable on PATH")

        format_command = subprocess.list2cmdline if os.name == "nt" else shlex.join
        for command in commands:
            display = format_command(command)
            if args.dry_run:
                print_status(f"[DRY-RUN] {display}")
            else:
                subprocess.run([executable, *command[1:]], check=True)
                print_status(f"[OK] {display}")
    except (OSError, RuntimeError, ValueError, TOMLKitError, subprocess.CalledProcessError) as error:
        print_status(f"[FAIL] {error}")
        return 1

    remind_about_skills(manifest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
