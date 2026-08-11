@echo off
set DEV_FLAG=0

if "%1"=="--dev" set DEV_FLAG=1
if "%1"=="-d" set DEV_FLAG=1

if "%DEV_FLAG%"=="1" (
    echo ==========================================================
    echo    CIVITAS CLIENT - AVVIO IN MODALITA' DEV (--dev)
    echo    Target Server: civitas_backend locale (http://localhost:8030/api/v1)
    echo ==========================================================
    echo    -> Backend Client:       http://localhost:8069
    echo    -> Frontend Svelte:      http://localhost:5169
    echo    -> Target Server DEV:    http://localhost:8030/api/v1 (porta 8030)
    echo ==========================================================
    set CIVITAS_MODE=dev
) else (
    echo ==========================================================
    echo    CIVITAS CLIENT - AVVIO IN MODALITA' STANDARD/REMOTE
    echo ==========================================================
    echo    -> Backend Client:       http://localhost:8069
    echo    -> Frontend Svelte:      http://localhost:5169
    echo    -> Target Server REMOTE: https://api.civitas.org/api/v1
    echo ==========================================================
)

where conda >nul 2>nul
if %errorlevel% equ 0 (
    call conda activate compai 2>nul
)

set PORT=8069
set FRONTEND_PORT=5169

echo.
echo [1/2] Avvio Backend Python locale su porta %PORT%...
start "Civitas Client Backend" cmd /k "cd backend && python main.py --port %PORT%"

timeout /t 2 /nobreak >nul

echo [2/2] Avvio Frontend Svelte su porta %FRONTEND_PORT%...
cd frontend
call npm run dev -- --port %FRONTEND_PORT% --host 0.0.0.0
