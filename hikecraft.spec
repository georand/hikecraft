# -*- mode: python ; coding: utf-8 -*-

import os, sys

from PyInstaller.config import CONF
CONF['noconfirm'] = True # replace the previous build without asking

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
    [],
    exclude_binaries=True,
    name='HikeCraft',
    contents_directory='lib', # folder of the libraries, next to the exe
    version=version,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# build a folder instead of a single file, which would have to be unpacked at
# each launch (about 10 s)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='HikeCraft',
)

# complete the folder and create the zip file to publish
import shutil
appDir = os.path.join(DISTPATH, 'HikeCraft')
for name in ('res', 'example'):
    shutil.copytree(os.path.join(SPECPATH, name), os.path.join(appDir, name))
shutil.copy(os.path.join(SPECPATH, 'LICENSE'), appDir)
shutil.make_archive(appDir, 'zip', DISTPATH, 'HikeCraft')
