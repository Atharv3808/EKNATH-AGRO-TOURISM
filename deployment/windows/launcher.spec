# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

HERE = Path(SPECPATH).resolve()

a = Analysis(
    [str(HERE / "launcher.py")],
    pathex=[str(HERE)],
    binaries=[],
    datas=[],
    hiddenimports=[],
    excludes=["pytest", "django"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Eknath Agro Tourism",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)
