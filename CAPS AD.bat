@echo off
:: ============================================================
:: CAPS AD — Launcher com proteção de instância única
:: Coloque este arquivo na mesma pasta que o .exe
:: ============================================================

set "EXE=%~dp0CAPS AD - Fichas Inteligentes.exe"

:: Verifica se o sistema já está rodando na porta 5000
netstat -ano | findstr "LISTENING" | findstr ":5000" >nul 2>&1
if not errorlevel 1 (
    :: Já está rodando — abre o navegador direto sem iniciar outro processo
    echo Sistema ja esta rodando. Abrindo o navegador...
    start "" "http://127.0.0.1:5000"
    exit /b 0
)

:: Não está rodando — inicia normalmente
if not exist "%EXE%" (
    echo [ERRO] Executavel nao encontrado:
    echo %EXE%
    pause
    exit /b 1
)

start "" "%EXE%"
