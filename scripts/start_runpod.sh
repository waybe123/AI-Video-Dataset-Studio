#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$(realpath "$0")")/.."

if [ ! -f .venv/bin/activate ]; then
    echo "Please run scripts/install_runpod.sh first."
    exit 1
fi

source .venv/bin/activate
source configs/linux_gpu_env.sh

if [ -z "${DATASET_STUDIO_PASSWORD:-}" ]; then
    read -r -s -p "Set application password (minimum 16 characters): " DATASET_STUDIO_PASSWORD
    echo
fi

if [ "${#DATASET_STUDIO_PASSWORD}" -lt 16 ]; then
    echo "Password must contain at least 16 characters."
    exit 1
fi

export DATASET_STUDIO_PASSWORD

echo "Starting AI Video Dataset Studio..."
echo "Username: studio"
echo "Port: 7860"

exec python -m uvicorn backend.main:app \
    --host 0.0.0.0 \
    --port 7860 \
    --workers 1
