# -*- mode: python ; coding: utf-8 -*-

import os, sys

# version displayed in the Windows properties of the exe
version = None
if sys.platform == 'win32':
    from PyInstaller.utils.win32.versioninfo import (
        VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable,
        StringStruct, VarFileInfo, VarStruct)
    sys.path.insert(0, os.path.join(SPECPATH, 'src'))
    from settings import APP_NAME, APP_VER, APP_AUTHOR

    # Windows needs 4 numbers: 1.0 -> (1, 0, 0, 0)
    numbers = tuple(([int(n) for n in APP_VER.split('.')] + [0]*4)[:4])
    version = VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[
            StringFileInfo([StringTable('040904B0', [ # english, unicode
                StringStruct('CompanyName', APP_AUTHOR),
                StringStruct('FileDescription', APP_NAME),
                StringStruct('FileVersion', APP_VER),
                StringStruct('OriginalFilename', APP_NAME + '.exe'),
                StringStruct('ProductName', APP_NAME),
                StringStruct('ProductVersion', APP_VER)])]),
            VarFileInfo([VarStruct('Translation', [0x0409, 1200])])])

a = Analysis(
    ['src/main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='HikeCraft',
    version=version,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
