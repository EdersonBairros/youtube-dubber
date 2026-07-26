@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo    YouTube Video Dubber - Instalacao
echo ============================================
echo.

REM --- 1. Verifica se o Python esta instalado ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado.
    echo.
    echo Instale o Python 3.8+ em: https://www.python.org/downloads/
    echo IMPORTANTE: marque "Add Python to PATH" durante a instalacao.
    echo Depois, rode este instalador novamente.
    echo.
    pause
    exit /b 1
)
echo [OK] Python encontrado:
python --version
echo.

REM --- 2. Instala o ffmpeg via winget ---
echo [2/3] Instalando o ffmpeg (necessario para audio/video)...
winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
echo.

REM --- 3. Instala as bibliotecas Python ---
echo [3/3] Instalando as bibliotecas Python...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
echo.

echo ============================================
echo    Instalacao concluida!
echo ============================================
echo.
echo Para dublar: de um duplo-clique em "Dublar Videos.bat"
echo.
echo (OPCIONAL) Modo "diarizacao" (multiplas vozes preciso):
echo     python -m pip install -r requirements-diarizacao.txt
echo   e configure o token no arquivo .env (veja o .env.example).
echo.
echo IMPORTANTE: se aparecer "ffmpeg nao encontrado" na linha de comando,
echo FECHE e abra um terminal novo (o PATH so atualiza assim). Pela
echo interface grafica isso nao ocorre - ela acha o ffmpeg sozinha.
echo.
pause
