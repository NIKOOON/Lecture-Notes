# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('orange_theme.json', '.')]
binaries = []
hiddenimports = ['torch', 'faster_whisper', 'soundcard', 'google.generativeai', 'customtkinter', 'PIL']

tmp_ret = collect_all('faster_whisper')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('nvidia')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('PIL')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

a = Analysis(
    ['speech_to_text2.py'],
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

# === НАЛАШТУВАННЯ ЗАСТАВКИ ТА ТЕКСТУ ===
splash = Splash(
    'splash.png',
    binaries=a.binaries,
    datas=a.datas,
    text_pos=(5, 295),
    text_size=10,
    text_color='white',
    text_default='Ініціалізація...',
)

exe = EXE(
    pyz,
    a.scripts,
    splash,                # <--- Вшиваємо картинку в .exe
    [],
    exclude_binaries=True,
    name='LectureNotes',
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

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    splash.binaries,       # <--- Додаємо шрифти для динамічного тексту
    strip=False,
    upx=True,
    upx_exclude=[],
    name='LectureNotes',
)