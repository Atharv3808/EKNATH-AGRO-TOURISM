# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

REPO_ROOT = Path(SPECPATH).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"

datas = []
if FRONTEND_DIST.exists():
    datas.append((str(FRONTEND_DIST), "frontend_dist"))

# Include all Django app migrations & templates if any
for app_dir in (BACKEND_DIR / "apps").iterdir():
    if app_dir.is_dir():
        mig = app_dir / "migrations"
        if mig.exists():
            datas.append((str(mig), f"apps/{app_dir.name}/migrations"))
        tpl = app_dir / "templates"
        if tpl.exists():
            datas.append((str(tpl), f"apps/{app_dir.name}/templates"))

fonts_dir = BACKEND_DIR / "apps" / "billing" / "fonts"
if fonts_dir.exists():
    datas.append((str(fonts_dir), "apps/billing/fonts"))

hiddenimports = [
    "waitress",
    "psycopg",
    "psycopg_binary",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
    "reportlab",
    "openpyxl",
    "PIL",
]
for pkg in ("apps", "config"):
    hiddenimports += collect_submodules(pkg)

binaries = []
for pkg in ("psycopg_binary", "reportlab"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

a = Analysis(
    [str(BACKEND_DIR / "server.py")],
    pathex=[str(BACKEND_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "pytest_django"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="eknath_backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="eknath_backend",
)
