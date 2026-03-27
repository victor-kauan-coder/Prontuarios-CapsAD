@echo off
chcp 65001 >nul
title CAPS AD - Compilador

echo.
echo ================================================
echo    CAPS AD - Gerador de Executavel
echo ================================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado.
    echo Instale em: https://python.org
    pause
    exit /b 1
)

echo [1/4] Instalando dependencias...
pip install pyinstaller flask --quiet
echo    OK

echo [2/4] Limpando compilacao anterior...
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
echo    OK

echo [3/4] Compilando executavel (aguarde)...
pyinstaller CAPS_AD.spec --noconfirm

if errorlevel 1 (
    echo.
    echo [ERRO] Falha na compilacao. Veja as mensagens acima.
    pause
    exit /b 1
)
echo    OK

echo [4/4] Criando atalho na Area de Trabalho...

set "EXE=%~dp0dist\CAPS AD - Fichas Inteligentes.exe"
set "LINK=%USERPROFILE%\Desktop\CAPS AD.lnk"
set "ICO=%~dp0icone.ico"

powershell -NoProfile -Command "$s=(New-Object -COM WScript.Shell).CreateShortcut('%LINK%');$s.TargetPath='%EXE%';$s.IconLocation='%ICO%';$s.Description='CAPS AD';$s.Save()"

if exist "%LINK%" (
    echo    Atalho criado na Area de Trabalho!
) else (
    echo    [AVISO] Atalho nao criado. Crie manualmente a partir da pasta dist\
)

echo.
echo ================================================
echo    Executavel gerado com sucesso em dist\
echo ================================================
echo.
pause