@echo off
setlocal EnableExtensions
title CAPS AD - Compilador

echo.
echo ================================================
echo    CAPS AD - Gerador de Executavel
echo ================================================
echo.

:: 1. VERIFICACAO DO PYTHON
set PYTHON_CMD=python
%PYTHON_CMD% --version >nul 2>&1
if errorlevel 1 (
    set PYTHON_CMD=py
    py --version >nul 2>&1
    if errorlevel 1 (
        echo [ERRO] Python nao encontrado no sistema.
        echo Instale o Python 3 baixando de: https://python.org
        echo Lembre-se de marcar a caixa "Add Python to PATH" durante a instalacao!
        echo.
        pause
        exit /b 1
    )
)

echo [1/6] Instalando dependencias do sistema...
%PYTHON_CMD% -m pip install pyinstaller flask google-api-python-client google-auth google-auth-httplib2 google-auth-oauthlib --quiet
echo    OK

echo [2/6] Limpando compilacao anterior...
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
echo    OK

echo [3/6] Compilando executavel (isso pode levar alguns minutos)...
%PYTHON_CMD% -m PyInstaller CAPS_AD.spec --noconfirm

if errorlevel 1 (
    echo.
    echo [ERRO] Falha na compilacao. Veja as mensagens acima.
    pause
    exit /b 1
)
echo    OK

echo [4/6] Copiando credenciais do Google Drive para a pasta dist...
set "DIST_DIR=%~dp0dist"
if exist "service_account.json" (
    copy /y "service_account.json" "%DIST_DIR%\service_account.json" >nul
    echo    service_account.json copiado (modo recomendado: todos veem os mesmos arquivos)
) else if exist "oauth_client.json" (
    copy /y "oauth_client.json" "%DIST_DIR%\oauth_client.json" >nul
    echo    oauth_client.json copiado (modo OAuth pessoal)
) else (
    echo    [AVISO] Nenhum arquivo de credencial encontrado (service_account.json ou oauth_client.json).
    echo    Coloque o arquivo ao lado do .exe antes de usar o Google Drive.
)
echo    OK

echo [5/6] Copiando launcher para a pasta dist...
if exist "CAPS AD.bat" (
    copy /y "CAPS AD.bat" "%DIST_DIR%\CAPS AD.bat" >nul
    echo    CAPS AD.bat copiado
) else (
    echo    [AVISO] CAPS AD.bat nao encontrado na pasta do projeto.
)
echo    OK

echo [6/6] Criando atalho na Area de Trabalho...

:: Atalho aponta para o launcher .bat (garante instancia unica)
set "BAT_PATH=%~dp0dist\CAPS AD.bat"
set "LINK_PATH=%USERPROFILE%\OneDrive\Área de Trabalho\CAPS AD.lnk"
set "ICO_PATH=%~dp0icone-caps.ico"

set "VBS_SCRIPT=%temp%\cria_atalho.vbs"

if "%VBS_SCRIPT%"=="\cria_atalho.vbs" goto FimAtalho
if "%VBS_SCRIPT%"=="" goto FimAtalho

echo Set oWS = WScript.CreateObject("WScript.Shell") > "%VBS_SCRIPT%"
echo sLinkFile = "%LINK_PATH%" >> "%VBS_SCRIPT%"
echo Set oLink = oWS.CreateShortcut(sLinkFile) >> "%VBS_SCRIPT%"
echo oLink.TargetPath = "%BAT_PATH%" >> "%VBS_SCRIPT%"
echo oLink.IconLocation = "%ICO_PATH%" >> "%VBS_SCRIPT%"
echo oLink.Description = "Sistema CAPS AD" >> "%VBS_SCRIPT%"
echo oLink.WorkingDirectory = "%~dp0dist" >> "%VBS_SCRIPT%"
echo oLink.WindowStyle = 7 >> "%VBS_SCRIPT%"
echo oLink.Save >> "%VBS_SCRIPT%"

cscript //nologo "%VBS_SCRIPT%"
if exist "%VBS_SCRIPT%" del "%VBS_SCRIPT%"

:FimAtalho
if exist "%LINK_PATH%" (
    echo    Atalho criado com sucesso na Area de Trabalho!
) else (
    echo    [AVISO] Nao foi possivel criar o atalho automaticamente.
)

echo.
echo ================================================
echo    COMPILACAO CONCLUIDA COM SUCESSO!
echo ================================================
echo Pode fechar esta janela e abrir o sistema pelo atalho.
pause