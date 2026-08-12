from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    """Return the writable project root in source and frozen EXE modes."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        # Portable EXE is placed directly in the repository root.
        # Data, Assets, Temp and GeneratedReports remain beside the EXE.
        return exe_dir
    return Path(__file__).resolve().parents[1]


def resource_root() -> Path:
    """Return the read-only bundled resource root when packaged with PyInstaller."""
    bundle = getattr(sys, "_MEIPASS", None)
    return Path(bundle) if bundle else project_root()


def asset_path(name: str) -> Path:
    """Resolve an asset from the repository first, then from the EXE bundle."""
    external = project_root() / "Assets" / name
    if external.exists():
        return external
    return resource_root() / "Assets" / name
