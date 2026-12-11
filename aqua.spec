# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Aqua Rivals 3D.

Bundles the Panda3D engine, its ``direct`` helpers and the whole ``assets``
folder, so the built game runs on a machine with neither Python nor Panda3D
installed.  ``contents_directory="."`` keeps ``assets/`` next to the .exe,
which is exactly where ``settings._bundle_assets()`` looks for it.
"""

from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []
for pkg in ("panda3d", "direct"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

# Textures, sounds, fonts, generated artwork and UI sprites.
datas += [("assets", "assets")]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["numpy", "PIL", "tkinter", "matplotlib", "scipy"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="AquaRivals3D",
    icon="assets/brand/aqua.ico",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    contents_directory=".",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AquaRivals3D",
)
