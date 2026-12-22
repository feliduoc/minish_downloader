# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: exe único (se extrae a temp al abrir). Las herramientas
# ffmpeg/deno se descargan a carpeta "herramientas" al lado del exe si faltan.

a = Analysis(
    ['descargador_web.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'yt_dlp',
        'yt_dlp.extractor.youtube',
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
    a.binaries,   # incluir pythonXXX.dll dentro del exe (no depender de _internal)
    a.datas,
    [],
    name='minish_downloader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,      # UPX a veces rompe exe de Python 3.15
    console=True,   # necesario para ver las preguntas de instalación
    icon='minish downloader.ico',
)
