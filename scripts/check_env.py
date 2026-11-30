#!/usr/bin/env python3
"""Check repository integrity, CLI availability, and local harness setup."""

import argparse
import shutil
import stat
import sys
from pathlib import Path, PureWindowsPath
from urllib.parse import urlsplit

sys.dont_write_bytecode = True

from _toml_sync import (
    REPO_ROOT,
    TOMLKitError,
    app_config_dir,
    plan_sync,
    print_status,
    read_config,
)
from sync_codex_config import SOURCE as CODEX_SOURCE, default_target as codex_target
from sync_rtk_config import SOURCE as RTK_SOURCE, default_target as rtk_target
from sync_t3_config import default_target as t3_target, plan_t3_sync


MANIFEST = REPO_ROOT / "configs" / "magpie" / "manifest.toml"
CONFIGS = (CODEX_SOURCE, RTK_SOURCE, MANIFEST)
REQUIRED_FILES = (
    "rules/AGENTS.md", "docs/architecture.md", "docs/deployment.md", "scripts/sync_magpie.py",
    "bin/bili-codex.cmd", "bin/bili-codex", "bin/bili-agy.cmd", "bin/bili-agy",
    "bin/t3/agy.cmd", "bin/t3/agy", "scripts/sync_t3_config.py",
)
COMMANDS = ("git", "uv", "node", "npx", "agy", "codex", "magpie", "rtk", "bili", "t3")
AGENT_ASSETS = (
    ".codex/AGENTS.md",
    ".gemini/config/GEMINI.md",
    ".gemini/config/skills/codex-worker/SKILL.md",
    ".codex/skills/git-commit/SKILL.md",
    ".codex/hooks.json",
    ".codex/RTK.md",
    ".gemini/config/plugins/rtk/plugin.json",
    ".gemini/config/plugins/rtk/hooks.json",
    ".gemini/config/plugins/agy-fast/plugin.json",
    ".gemini/config/plugins/agy-fast/mcp_config.json",
    ".gemini/config/plugins/agy-fast/hooks.json",
    ".gemini/config/plugins/agy-fast/rules/AGENTS.md",
    ".gemini/config/plugins/agy-fast/dist/mcp-server.mjs",
    ".gemini/config/plugins/agy-fast/dist/session-start.mjs",
)
CONFIG_ERRORS = (OSError, UnicodeError, TOMLKitError)


def report(status, message):
    print_status(f"[{status}] {message}")
    return status == "OK"


def check_paths(*paths, label, is_expected, failure):
    problems = []
    for path in paths:
        try:
            if is_expected(path.stat().st_mode):
                return report("OK", f"{label}: {path}")
            problems.append(f"Unexpected file type: {path}")
        except FileNotFoundError:
            problems.append(f"Missing: {path}")
        except OSError as error:
            problems.append(f"Cannot access {path}: {error.strerror}")
    return report(failure, f"{label}: {', '.join(problems)}")


def check_manifest_sources(manifest):
    ready = True
    for section in ("rules", "skills"):
        entries = manifest.get(section, [])
        if not isinstance(entries, list):
            ready &= report("FAIL", f"Magpie manifest {section}: expected an array")
            continue
        for index, entry in enumerate(entries, start=1):
            label = f"Magpie manifest {section} entry {index}"
            if not isinstance(entry, dict):
                ready &= report("FAIL", f"{label}: expected a table")
                continue
            if entry.get("kind") == "github" or "url" in entry:
                url = entry.get("url")
                if is_http_url(url):
                    report("OK", f"{label} URL: {url}")
                else:
                    ready &= report("FAIL", f"{label} URL: expected an HTTP(S) URL")
                continue
            label += " source"
            source = entry.get("source")
            if not isinstance(source, str) or not source.strip():
                ready &= report("FAIL", f"{label}: expected a non-empty relative path")
                continue
            if Path(source).anchor or PureWindowsPath(source).anchor:
                ready &= report("FAIL", f"{label}: expected a relative path: {source}")
                continue
            try:
                path = (REPO_ROOT / source).resolve()
                if not path.is_relative_to(REPO_ROOT):
                    ready &= report("FAIL", f"{label}: path outside repository: {source}")
                else:
                    path.stat()
                    report("OK", f"{label}: {source}")
            except FileNotFoundError:
                ready &= report("FAIL", f"{label}: missing {source}")
            except (OSError, RuntimeError, ValueError) as error:
                ready &= report("FAIL", f"{label}: {source}: {error}")
    return ready


def is_http_url(url):
    if not isinstance(url, str) or any(char.isspace() or ord(char) < 32 for char in url):
        return False
    try:
        parsed = urlsplit(url)
        return parsed.scheme in ("https", "http") and bool(parsed.hostname)
    except ValueError:
        return False


def check_repository():
    print("Repository integrity")
    ready = True
    for relative_path in REQUIRED_FILES:
        ready &= check_paths(
            REPO_ROOT / relative_path, label=relative_path, is_expected=stat.S_ISREG,
            failure="FAIL",
        )
    configs = {}
    for path in CONFIGS:
        relative_path = path.relative_to(REPO_ROOT).as_posix()
        try:
            configs[path] = read_config(path)
        except CONFIG_ERRORS as error:
            ready &= report("FAIL", f"Cannot read TOML {relative_path}: {error}")
        else:
            report("OK", f"TOML parsed: {relative_path}")
    if MANIFEST in configs:
        ready &= check_manifest_sources(configs[MANIFEST])
    return ready, configs


def check_commands():
    print("\nCLI availability")
    ready = True
    for command in COMMANDS:
        path = shutil.which(command)
        if path:
            report("OK", f"{command}: {path}")
        else:
            ready &= report("WARN", f"{command}: unavailable on PATH")
    return ready


def check_host_config(name, path, source):
    try:
        if source is None:
            read_config(path)
        else:
            _, changes = plan_sync(source, path)
    except FileNotFoundError:
        return report("WARN", f"{name} config missing: {path}")
    except CONFIG_ERRORS as error:
        return report("WARN", f"Cannot read {name} config {path}: {error}")
    if source is None:
        return report("WARN", f"{name} config comparison unavailable: {path}")
    return report_config_sync(name, path, changes)


def check_t3_config(path):
    try:
        _, changes = plan_t3_sync(path)
    except FileNotFoundError:
        return report("WARN", f"T3 Code config missing: {path}")
    except (OSError, RuntimeError, ValueError) as error:
        return report("WARN", f"Cannot read T3 Code config {path}: {error}")
    return report_config_sync("T3 Code", path, changes)


def report_config_sync(name, path, changes):
    if not changes:
        return report("OK", f"{name} config in sync: {path}")
    report("WARN", f"{name} config has pending changes: {path}")
    for change in changes:
        print_status(f"       {change}")
    return False


def check_host(configs):
    print("\nHost config & asset status")
    try:
        home = Path.home()
    except RuntimeError as error:
        return report("WARN", f"Cannot determine home directory: {error}")

    ready = check_host_config("Codex", codex_target(), configs.get(CODEX_SOURCE))
    ready &= check_host_config("RTK", rtk_target(), configs.get(RTK_SOURCE))
    ready &= check_t3_config(t3_target())
    magpie_paths = [home / ".config" / "magpie", app_config_dir("magpie")]
    magpie_paths = list(dict.fromkeys(magpie_paths))
    ready &= check_paths(
        *magpie_paths, label="Magpie config directory", is_expected=stat.S_ISDIR,
        failure="WARN",
    )
    for relative_path in AGENT_ASSETS:
        ready &= check_paths(
            home / relative_path, label=relative_path, is_expected=stat.S_ISREG,
            failure="WARN",
        )
    return ready


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="Require all checks to pass")
    args = parser.parse_args()

    repo_ready, configs = check_repository()
    cli_ready = check_commands()
    host_ready = check_host(configs)
    return int(not (repo_ready and (not args.strict or (cli_ready and host_ready))))


if __name__ == "__main__":
    sys.exit(main())
