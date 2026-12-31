#!/usr/bin/env python3
"""Configuration helpers shared by the Trellis command-line scripts.

The project keeps Trellis configuration in ``.trellis/config.yaml``.  This
module deliberately depends only on the small parser in ``trellis_config`` so
the workflow commands remain usable without third-party Python packages.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .trellis_config import read_trellis_config


def _config(repo_root: Path | None = None) -> dict:
    return read_trellis_config(repo_root)


def _is_true_config_value(value: Any) -> bool:
    """Interpret the boolean spellings accepted in ``config.yaml``."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return False


def get_packages(repo_root: Path | None = None) -> dict:
    """Return configured monorepo packages, or an empty mapping."""
    packages = _config(repo_root).get("packages", {})
    return packages if isinstance(packages, dict) else {}


def get_default_package(repo_root: Path | None = None) -> str | None:
    value = _config(repo_root).get("default_package")
    return value if isinstance(value, str) and value else None


def get_spec_scope(repo_root: Path | None = None) -> str | list[str] | None:
    value = _config(repo_root).get("spec_scope")
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str)]
    return None


def get_spec_base(package: str | None = None, repo_root: Path | None = None) -> str:
    """Return the spec directory relative to ``.trellis``."""
    packages = get_packages(repo_root)
    if package and package in packages:
        entry = packages[package]
        if isinstance(entry, dict):
            base = entry.get("spec") or entry.get("spec_base")
            if isinstance(base, str) and base:
                return base
    return "spec"


def is_monorepo(repo_root: Path | None = None) -> bool:
    return bool(get_packages(repo_root))


def validate_package(package: str, repo_root: Path | None = None) -> bool:
    return package in get_packages(repo_root)


def resolve_package(package: str | None = None, repo_root: Path | None = None) -> str | None:
    if package and validate_package(package, repo_root):
        return package
    return get_default_package(repo_root)


def get_git_packages(repo_root: Path | None = None) -> dict[str, str]:
    """Return configured packages that are independent Git repositories."""
    result: dict[str, str] = {}
    for name, entry in get_packages(repo_root).items():
        if not isinstance(entry, dict) or not _is_true_config_value(entry.get("git")):
            continue
        path = entry.get("path", name)
        if isinstance(path, str):
            result[name] = path
    return result


def get_session_auto_commit(repo_root: Path | None = None) -> bool:
    value = _config(repo_root).get("session_auto_commit", True)
    return _is_true_config_value(value) if value is not None else True


def get_session_commit_message(repo_root: Path | None = None) -> str:
    value = _config(repo_root).get("session_commit_message")
    return value if isinstance(value, str) and value else "chore: record journal"


def get_max_journal_lines(repo_root: Path | None = None) -> int:
    value = _config(repo_root).get("max_journal_lines", 2000)
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return 2000
    return parsed if parsed > 0 else 2000


def get_hooks(event: str, repo_root: Path | None = None) -> list[str]:
    hooks = _config(repo_root).get("hooks", {})
    if not isinstance(hooks, dict):
        return []
    commands = hooks.get(event, [])
    if isinstance(commands, str):
        return [commands]
    return [command for command in commands if isinstance(command, str)] if isinstance(commands, list) else []
