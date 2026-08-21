# PyInstaller spec: tek dosyalik, konsolsuz BarkodEtiket.exe
block_cipher = None

a = Analysis(
    ["app.py"],
    pathex=["."],
    binaries=[],
    datas=[],
    hiddenimports=["win32print", "win32gui", "win32con"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        "win32ui",        # MFC calisma zamani gerektirir, kullanilmiyor
        "pythonwin",
        "tkinter.test",
        "unittest",
        "pydoc",
        "email",
        "http",
        "xml",
        "sqlite3",
        "numpy",
    ],
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="BarkodEtiket",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    icon=None,
)
