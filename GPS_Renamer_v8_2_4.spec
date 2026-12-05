# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ["GPS_Renamer_v8_2_4.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        "PIL",
        "PIL.Image",
        "PIL.ImageDraw",
        "PIL.ImageTk",
        "openpyxl",
        "openpyxl.styles",
        "openpyxl.utils",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="GPS_Renamer_v8.2.4",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="GPS_Renamer_F2.ico",
)
