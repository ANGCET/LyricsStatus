from pathlib import Path
from PyInstaller.utils.win32 import versioninfo as vi
import runpy

version = runpy.run_path(str(Path(SPECPATH) / "release.py"))["VERSION"]
numbers = tuple(map(int, version.split("."))) + (0,)
fields = {"ProductName": "Lyrics Status", "FileDescription": "Lyrics Status",
          "FileVersion": version, "ProductVersion": version,
          "OriginalFilename": "LyricsStatus.exe"}
metadata = vi.VSVersionInfo(
    ffi=vi.FixedFileInfo(filevers=numbers, prodvers=numbers, fileType=1, OS=0x40004),
    kids=[vi.StringFileInfo([vi.StringTable("040904B0",
          [vi.StringStruct(k, v) for k, v in fields.items()])]),
          vi.VarFileInfo([vi.VarStruct("Translation", [1033, 1200])])])
# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = ['pystray._win32']
tmp_ret = collect_all('winrt')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['lyrics_app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name='LyricsStatus',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    version=metadata,
    icon='LyricsStatus.ico',
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)


