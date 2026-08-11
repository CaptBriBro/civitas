@echo off
echo ==========================================================
echo       CIVITAS CLIENT - GUIDA ED INSTALLAZIONE WINDOWS
echo ==========================================================
echo.

REM 1. Check Node.js and npm
echo [1/5] Verifica Node.js ed npm...
where node >nul 2>nul
if %errorlevel% neq 0 (
    echo ERROR: Node.js non e' installato!
    echo Scarica ed installa Node.js da https://nodejs.org
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('node -v') do echo    ✓ Node.js trovato: %%i

REM 2. Check Conda
echo.
echo [2/5] Verifica Conda / Miniconda...
where conda >nul 2>nul
if %errorlevel% neq 0 (
    echo WARNING: Conda non trovato nel PATH.
    echo Assicurati che Anaconda/Miniconda sia installato.
) else (
    echo    ✓ Conda trovato.
    call conda env list | findstr "compai" >nul
    if %errorlevel% neq 0 (
        echo    -> Creazione ambiente Conda 'compai' con Python 3.13...
        call conda create -n compai python=3.13 -y
    )
    echo    -> Attivazione ambiente Conda 'compai'...
    call conda activate compai
)

REM 3. Install Backend Dependencies
echo.
echo [3/5] Installazione dipendenze Backend Python...
cd backend
pip install fastapi uvicorn sqlmodel sqlalchemy pydantic pydantic-settings httpx psutil python-dotenv
cd ..

REM 4. Install Frontend Dependencies
echo.
echo [4/5] Installazione dipendenze Frontend Svelte...
cd frontend
call npm install
cd ..

REM 5. Create .env
echo.
echo [5/5] Configurazione file .env...
if not exist .env (
    copy .env.example .env >nul 2>nul || (
        echo PORT=8069 > .env
        echo FRONTEND_PORT=5169 >> .env
        echo CIVITAS_MODE=dev >> .env
        echo CIVITAS_DEV_SERVER=http://localhost:8069/api/v1 >> .env
        echo CIVITAS_REMOTE_SERVER=https://api.civitas.org/api/v1 >> .env
        echo OLLAMA_URL=http://localhost:11434 >> .env
    )
    echo    ✓ File .env creato.
)

echo.
echo ==========================================================
echo    SETUP COMPLETATO!
echo    Per avviare in modalita' DEV:
echo       start.bat --dev
echo    Per avviare in modalita' Remota:
echo       start.bat
echo ==========================================================
pause
