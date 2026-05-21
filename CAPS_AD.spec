# ============================================================
# CAPS_AD.spec — Arquivo de configuração do PyInstaller
# ============================================================

block_cipher = None

# AQUI: O oauth_client.json foi adicionado para ser embutido na raiz do .exe
datas = [
    ('index.html',  '.'),
    ('login.html',  '.'),
    ('static',      'static'),
    ('oauth_client.json', '.')
]

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    # AQUI: Adicionadas as bibliotecas do Google para evitar erros "ModuleNotFoundError" no .exe final
    hiddenimports=[
        'flask',
        'werkzeug',
        'werkzeug.security',
        'jinja2',
        'click',
        'itsdangerous',
        'googleapiclient.discovery',
        'google.oauth2.credentials',
        'google_auth_oauthlib.flow',
        'google.auth.transport.requests'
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
    icon='icone-caps.ico',
)