#!/usr/bin/env bash

# Exit immediately if a command exits with a non-zero status
set -e

echo "=========================================================="
echo "      CIVITAS CLIENT - GUIDA ED INSTALLAZIONE AUTOMATICA"
echo "=========================================================="
echo ""

# 1. Check Node.js and npm
echo "[1/5] Verifica Node.js ed npm..."
if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js non e' installato su questo sistema!"
    echo "Per favore installa Node.js (v18+) da https://nodejs.org oppure usando:"
    echo "  - macOS: brew install node"
    echo "  - Ubuntu/Debian: sudo apt install nodejs npm"
    exit 1
fi

NODE_VER=$(node -v)
echo "   ✓ Node.js trovato: $NODE_VER"

if ! command -v npm &> /dev/null; then
    echo "ERROR: npm non e' installato su questo sistema!"
    exit 1
fi
echo "   ✓ npm trovato: $(npm -v)"

# 2. Check Conda / Miniconda
echo ""
echo "[2/5] Verifica Conda / Miniconda..."
if ! command -v conda &> /dev/null; then
    echo "WARNING: Command 'conda' non trovato nel PATH corrente."
    echo "Se hai installato Miniconda/Anaconda, assicurati che sia inizializzato."
    echo "Puoi scaricare Miniconda da https://docs.conda.io/en/latest/miniconda.html"
else
    echo "   ✓ Conda trovato: $(conda --version)"
    
    # Check if 'compai' environment exists, otherwise create it with Python 3.13
    if conda env list | grep -q "compai"; then
        echo "   ✓ Ambiente Conda 'compai' gia' esistente."
    else
        echo "   -> Creazione ambiente Conda 'compai' con Python 3.13..."
        conda create -n compai python=3.13 -y
    fi
    
    echo "   -> Attivazione ambiente Conda 'compai'..."
    eval "$(conda shell.bash hook)"
    conda activate compai || true
fi

# 3. Install Backend Python Dependencies
echo ""
echo "[3/5] Installazione dipendenze Backend Python..."
cd backend
pip install -r <(python -c "
import tomllib
with open('pyproject.toml', 'rb') as f:
    data = tomllib.load(f)
    print('\n'.join(data['project']['dependencies']))
") || pip install fastapi uvicorn sqlmodel sqlalchemy pydantic pydantic-settings httpx psutil python-dotenv
cd ..

# 4. Install Frontend NPM Packages
echo ""
echo "[4/5] Installazione dipendenze Frontend Svelte..."
cd frontend
npm install
cd ..

# 5. Environment configuration .env
echo ""
echo "[5/5] Configurazione file .env..."
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
        echo "   ✓ Creato file .env da .env.example"
    else
        cat <<EOT > .env
PORT=8069
FRONTEND_PORT=5169
CIVITAS_MODE=dev
CIVITAS_DEV_SERVER=http://localhost:8069/api/v1
CIVITAS_REMOTE_SERVER=https://api.civitas.org/api/v1
OLLAMA_URL=http://localhost:11434
EOT
        echo "   ✓ Creato file .env predefinito"
    fi
else
    echo "   ✓ File .env gia' presente."
fi

echo ""
echo "=========================================================="
echo "   SETUP COMPLETATO CON SUCCESSO!"
echo "   Per avviare in modalita' Dev (con civitas_backend locale):"
echo "      ./start.sh --dev"
echo "   Per avviare in modalita' standard/remota:"
echo "      ./start.sh"
echo "=========================================================="
