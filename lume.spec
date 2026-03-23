# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

# Собираем все подмодули и файлы данных для rasterio
hidden_rasterio = collect_submodules('rasterio')
data_rasterio = collect_data_files('rasterio')

a = Analysis(
    ['lume.py'],
    pathex=[],
    binaries=[],
    datas=data_rasterio + [('locales/*', 'locales')],
    hiddenimports=hidden_rasterio + ['rasterio.sample'],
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
    name='lume',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='lume',
)
