#!/usr/bin/env bash

# Trap SIGINT and SIGTERM to kill all background processes clean
trap 'kill 0' EXIT INT TERM

DEV_FLAG=0

for arg in "$@"; do
    if [ "$arg" == "--dev" ] || [ "$arg" == "-d" ]; then
        DEV_FLAG=1
    fi
done

# Load environment variables if .env exists
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

TARGET_DEV_URL="${CIVITAS_DEV_SERVER:-http://localhost:8030/api/v1}"
TARGET_REMOTE_URL="${CIVITAS_REMOTE_SERVER:-https://api.civitas.org/api/v1}"

if [ "$DEV_FLAG" -eq 1 ]; then
    echo "=========================================================="
    echo "   CIVITAS CLIENT - AVVIO IN MODALITA' DEV (--dev)"
    echo "   Target Server: civitas_backend locale (${TARGET_DEV_URL})"
    echo "=========================================================="
    export CIVITAS_MODE="dev"
else
    echo "=========================================================="
    echo "   CIVITAS CLIENT - AVVIO IN MODALITA' STANDARD/REMOTE"
    echo "   Target Server: (${TARGET_REMOTE_URL})"
    echo "=========================================================="
fi

# Ports configuration
BACKEND_PORT=${PORT:-8069}
FRONTEND_PORT=${FRONTEND_PORT:-5169}

echo "   -> Backend Client:       http://localhost:${BACKEND_PORT}"
echo "   -> Frontend Svelte:      http://localhost:${FRONTEND_PORT}"
if [ "$DEV_FLAG" -eq 1 ]; then
    echo "   -> Target Server DEV:    ${TARGET_DEV_URL} (porta 8030)"
else
    echo "   -> Target Server REMOTE: ${TARGET_REMOTE_URL}"
fi
echo "=========================================================="

# Activate Conda environment if available
if [ -f "$HOME/miniconda3/etc/profile.d/conda.sh" ]; then
    source "$HOME/miniconda3/etc/profile.d/conda.sh"
    conda activate compai 2>/dev/null || true
elif command -v conda &> /dev/null; then
    eval "$(conda shell.bash hook)" 2>/dev/null || true
    conda activate compai 2>/dev/null || true
fi

PYTHON_BIN="python"
if [ -f "$HOME/miniconda3/envs/compai/bin/python" ]; then
    PYTHON_BIN="$HOME/miniconda3/envs/compai/bin/python"
fi

# 1. Start Python Local Backend in background
echo "[1/2] Avvio Backend Python locale su porta ${BACKEND_PORT}..."
cd backend
"$PYTHON_BIN" main.py --port "$BACKEND_PORT" &
BACKEND_PID=$!
cd ..

# Wait 1.5 sec for backend to bind port
sleep 1.5

# 2. Start Svelte Frontend in foreground
echo "[2/2] Avvio Frontend SvelteKit su porta ${FRONTEND_PORT}..."
cd frontend
npm run dev -- --port "$FRONTEND_PORT" --host 0.0.0.0
