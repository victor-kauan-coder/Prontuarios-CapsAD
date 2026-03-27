# ============================================================
# CAPS_AD.spec — Arquivo de configuração do PyInstaller
# ============================================================

block_cipher = None

datas = [
    ('index.html',  '.'),
    ('login.html',  '.'),
    ('static',      'static'),
]

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=[
        'flask',
        'werkzeug',
        'werkzeug.security',
        'jinja2',
        'click',
        'itsdangerous',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        'tkinter','matplotlib','numpy','pandas',
        'scipy','PIL','cv2','PyQt5','wx',
    ],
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
    name='CAPS AD - Fichas Inteligentes',
    debug=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    icon='icone.ico',
)
