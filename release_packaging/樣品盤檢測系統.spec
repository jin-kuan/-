# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, copy_metadata

project_root = Path(SPECPATH).parent
version = (project_root / 'VERSION').read_text(encoding='utf-8-sig').strip()
app_name = f'樣品盤檢測系統_{version}'

datas = [
    (str(project_root / 'sample_plate_web' / 'static'), 'sample_plate_web\\static'),
    (str(project_root / 'config.json'), '.'),
    (str(project_root / 'VERSION'), '.'),
    (str(project_root / 'trained_models' / 'yolo_disc.pt'), 'trained_models'),
    (str(project_root / 'trained_models' / 'defect_svm.xml'), 'trained_models'),
]
binaries = []
hiddenimports = []
for package_name in ('flask', 'werkzeug', 'jinja2', 'click', 'itsdangerous', 'blinker', 'markupsafe'):
    datas += copy_metadata(package_name)
tmp_ret = collect_all('ultralytics')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('torch')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('torchvision')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('cv2')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    [str(project_root / 'desktop_app.py')],
    pathex=[str(project_root)],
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
    [],
    exclude_binaries=True,
    name=app_name,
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
    name=app_name,
)
