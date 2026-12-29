# -*- mode: python ; coding: utf-8 -*-

import os
from os.path import join
import sys

from beeref import constants


block_cipher = None
appname = constants.APPNAME

if sys.platform.startswith('win'):
    icon = 'logo.ico'
else:
    icon = 'logo.icns'  # For macOS; param gets ignored on Linux


a = Analysis(
    [join('beeref', '__main__.py')],
    pathex=[os.getcwd()],
    binaries=[],
    datas=[
        (join('beeref', 'documentation'), join('beeref', 'documentation')),
        (join('beeref', 'assets', '*.png'), join('beeref', 'assets')),
        (join('beeref', 'assets', '*.svg'), join('beeref', 'assets')),
        (join('beeref', 'assets', '*.ico'), join('beeref', 'assets')),
    ],
    hiddenimports=[
        'PyQt6.QtMultimedia',
        'beeref.video',
        'beeref.fileio.pur',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[join('tools', 'pyi_rth_qt_media.py')],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name=appname,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=join('beeref', 'assets', icon),
)

if sys.platform == 'darwin':
    app = BUNDLE(
        exe,
        name=f'{constants.APPNAME}.app',
        icon=join('beeref', 'assets', icon),
        bundle_identifier='org.devref.app',
        version=f'{constants.VERSION}',
        info_plist={
            'CFBundleDocumentTypes': [
                {
                    'CFBundleTypeExtensions': ['devref', 'bee', 'pur'],
                    'CFBundleTypeRole': 'Editor',
                }
            ]
        },
    )
