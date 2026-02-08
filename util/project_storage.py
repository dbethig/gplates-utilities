"""Save and load project files (JSON).

Project files store relative paths when possible so projects are portable
across machines.
"""

from __future__ import annotations

import json
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.session import Session

PROJECT_VERSION = 1


def _to_portable_path(file_path: str, project_dir: str) -> str:
    """Return a relative path if *file_path* is under *project_dir*, else absolute."""
    real = os.path.realpath(file_path)
    base = os.path.realpath(project_dir)
    if real.startswith(base + os.sep) or real == base:
        return os.path.relpath(real, base)
    return file_path


def _resolve_path(stored: str, project_dir: str) -> str:
    """Resolve a possibly-relative path back to absolute."""
    if os.path.isabs(stored):
        return stored
    return os.path.join(project_dir, stored)


def save_project(session: Session, filepath: str) -> str | None:
    """Persist the current session to *filepath*.

    Returns None on success, or an error message string on failure.
    """
    project_dir = os.path.dirname(filepath)

    fc_paths = [_to_portable_path(c.path, project_dir) for c in session.collections]

    rot_path = ""
    if session.rotation_model_path:
        rot_path = _to_portable_path(session.rotation_model_path, project_dir)

    data = {
        "version": PROJECT_VERSION,
        "feature_collections": fc_paths,
        "rotation_model": rot_path,
    }

    try:
        with open(filepath, "w") as f:
            json.dump(data, f, indent=4)
    except OSError as exc:
        return str(exc)

    session.set_project(filepath)
    return None


def load_project(session: Session, filepath: str) -> str | None:
    """Load a project from *filepath* into *session*.

    Returns None on success, or an error message string on failure.
    """
    project_dir = os.path.dirname(filepath)

    try:
        with open(filepath, "r") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        return str(exc)

    version = data.get("version")
    if version != PROJECT_VERSION:
        return f"Unsupported project version: {version}"

    fc_paths = [_resolve_path(p, project_dir) for p in data.get("feature_collections", [])]
    rot_path = data.get("rotation_model", "")

    session.reset()
    session.load_collections(fc_paths)

    if rot_path:
        session.load_rotation_model(_resolve_path(rot_path, project_dir))

    session.set_project(filepath)
    return None
