#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$(realpath "$0")")/.."

echo "[1/7] Installing system dependencies..."
apt-get update
apt-get install -y ffmpeg git curl ca-certificates python3-venv

echo "[2/7] Checking Node.js..."
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]; then
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
    apt-get install -y nodejs
fi

echo "[3/7] Creating Python environment..."
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip

echo "[4/7] Installing PyTorch and dependencies..."
python -m pip install torch==2.8.0 torchvision==0.23.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu129
python -m pip install -r requirements.txt

echo "[5/7] Downloading AI models..."
HF_HUB_DISABLE_XET=1 HF_HUB_ENABLE_HF_TRANSFER=0 HF_XET_HIGH_PERFORMANCE=0 python scripts/download_models.py

echo "[6/7] Building frontend..."
cd frontend
npm ci
npm run build
cd ..

echo "[7/7] Preparing application directories..."
mkdir -p models outputs uploads jobs
mkdir -p datasets/{automotive,aviation,marine,architecture,nature}

echo "Installation completed successfully."
