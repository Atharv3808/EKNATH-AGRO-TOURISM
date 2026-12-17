import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_bundle_dir() -> Path:
    """Return PyInstaller extraction root when frozen, otherwise backend/."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_data_dir() -> Path | None:
    """
    Return persistent application data directory when configured or running frozen.
    On macOS/Linux dev mode without EKNATH_DATA_DIR, returns None to preserve repo paths.
    """
    env_dir = os.environ.get("EKNATH_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    if is_frozen() and os.name == "nt":
        program_data = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
        return program_data / "EknathAgroTourism"
    return None


def get_frontend_dist_dir() -> Path | None:
    """Locate the built Vite frontend dist directory."""
    env_dist = os.environ.get("EKNATH_FRONTEND_DIST", "").strip()
    if env_dist and Path(env_dist).exists():
        return Path(env_dist)
    bundle_dist = get_bundle_dir() / "frontend_dist"
    if bundle_dist.exists():
        return bundle_dist
    repo_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if repo_dist.exists():
        return repo_dist
    return None
