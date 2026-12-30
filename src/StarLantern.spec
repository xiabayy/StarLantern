# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_dynamic_libs

datas = [('../licenses/windows_capture_LICENSE.txt','.'),('星灯人设.md','.'),('tiles.json','.'),('atlas.json','.'),('fox*.png','.'),('lamp*.png','.'),('night.png','.'), ('demo.json', '.'), ('snow.json', '.')]
binaries = []
datas += [('layers.json','.'),('regions.npz','.')]
datas += [(f,'.') for f in ('meadow.png','panel_ids.json','portraits.pack','catalog.pack','guide_data.json','abyss.json','reference.json','builds.txt','parties.txt')]
datas += [(f,'.') for f in ('../licenses/sounddevice-LICENSE.txt','../licenses/fbank-LICENSE.txt','../licenses/miao-plugin-LICENSE.txt','../licenses/genshin-db-LICENSE.txt')]
datas += collect_data_files('rapidocr_onnxruntime')
binaries += collect_dynamic_libs('onnxruntime')


a = Analysis(
    ['pet.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'pandas', 'scipy', 'IPython'],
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
    name='StarPet',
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
    icon=['star.ico'],
)

