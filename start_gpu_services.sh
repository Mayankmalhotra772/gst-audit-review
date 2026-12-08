#!/usr/bin/env bash
# start_gpu_services.sh
# 
# Starts the GPU Reranker (port 8000) and vLLM (port 8001) services on slurm-comp01,
# and forwards them to local ports 8080 and 8001 respectively.
# Auto-cleans up remote processes and SSH tunnels on exit (Ctrl-C).

set -euo pipefail

# ---------------------------------------------------------------- Configuration
# Cluster login details live in .env.gpu next to this script (gitignored).
# Copy .env.gpu.example to .env.gpu and fill it in.
ENV_FILE="$(cd "$(dirname "$0")" && pwd)/.env.gpu"
# shellcheck disable=SC1090
[[ -f "$ENV_FILE" ]] && source "$ENV_FILE"
: "${KEY_PATH:?set KEY_PATH (path to your SSH private key) in .env.gpu}"
: "${JUMP_HOST:?set JUMP_HOST (user@jump-host) in .env.gpu}"
: "${DEST_HOST:?set DEST_HOST (user@gpu-node) in .env.gpu}"

LOCAL_RERANKER_PORT=8080
REMOTE_RERANKER_PORT=8000

LOCAL_VLLM_PORT=8001
REMOTE_VLLM_PORT=8001

LOCAL_OCR_PORT=8002
REMOTE_OCR_PORT=8002

: "${REMOTE_DIR:?set REMOTE_DIR (project folder on the GPU node) in .env.gpu}"
VENV_PATH="${VENV_PATH:-$REMOTE_DIR/vllm_env}"
CONDA_PROFILE="/export/software/miniconda/etc/profile.d/conda.sh"

BLUE='\033[1;34m'
GREEN='\033[1;32m'
YELLOW='\033[1;33m'
RED='\033[1;31m'
NC='\033[0m'

# ----------------------------------------------------------- Local Requirements
if [[ ! -f "$KEY_PATH" ]]; then
  echo -e "${RED}Error: Private key not found at $KEY_PATH${NC}" >&2
  exit 1
fi

# Start local Qdrant container if not already running
if command -v docker &>/dev/null && docker info &>/dev/null; then
  if ! docker ps --format '{{.Names}}' | grep -q "^qdrant$" &>/dev/null; then
    echo -e "${BLUE}==>${NC} Starting local Qdrant container..."
    if docker ps -a --format '{{.Names}}' | grep -q "^qdrant$" &>/dev/null; then
      docker start qdrant &>/dev/null || true
    else
      docker run -d --name qdrant -p 6333:6333 -v "$PWD/qdrant_storage:/qdrant/storage" qdrant/qdrant &>/dev/null || true
    fi
    # Wait for Qdrant to be ready
    echo -e "${BLUE}==>${NC} Waiting for Qdrant port 6333 to be active..."
    for i in {1..10}; do
      if nc -z localhost 6333 &>/dev/null; then
        echo -e "${GREEN}==>${NC} Qdrant is ready."
        break
      fi
      sleep 1
    done
  else
    echo -e "${GREEN}==>${NC} Local Qdrant container is already running."
  fi
else
  echo -e "${YELLOW}Warning: Docker daemon is not running. Please launch Docker Desktop so Qdrant can run on port 6333.${NC}"
fi

# Clean up any local processes running on the tunnel ports (e.g., stale SSH sessions)
echo -e "${BLUE}==>${NC} Cleaning up any local processes on ports $LOCAL_RERANKER_PORT, $LOCAL_VLLM_PORT, and $LOCAL_OCR_PORT..."
kill $(lsof -t -i :$LOCAL_RERANKER_PORT) 2>/dev/null || true
kill $(lsof -t -i :$LOCAL_VLLM_PORT) 2>/dev/null || true
kill $(lsof -t -i :$LOCAL_OCR_PORT) 2>/dev/null || true

echo -e "${BLUE}==>${NC} Setting up SSH tunnels:"
echo -e "    Local ${GREEN}localhost:${LOCAL_RERANKER_PORT}${NC} ➔ Remote ${GREEN}slurm-comp01:${REMOTE_RERANKER_PORT}${NC} (Reranker)"
echo -e "    Local ${GREEN}localhost:${LOCAL_VLLM_PORT}${NC} ➔ Remote ${GREEN}slurm-comp01:${REMOTE_VLLM_PORT}${NC} (vLLM)"
echo -e "    Local ${GREEN}localhost:${LOCAL_OCR_PORT}${NC} ➔ Remote ${GREEN}slurm-comp01:${REMOTE_OCR_PORT}${NC} (OCR)"

# Assemble SSH proxy command options
SSH_OPTS=(
  -i "$KEY_PATH"
  -o "ProxyCommand=ssh -i \"$KEY_PATH\" -W %h:%p \"$JUMP_HOST\""
  -o "ExitOnForwardFailure=yes"
)



# Connect and start the remote lifecycle manager
ssh -t "${SSH_OPTS[@]}" \
  -L "${LOCAL_RERANKER_PORT}:127.0.0.1:${REMOTE_RERANKER_PORT}" \
  -L "${LOCAL_VLLM_PORT}:127.0.0.1:${REMOTE_VLLM_PORT}" \
  -L "${LOCAL_OCR_PORT}:127.0.0.1:${REMOTE_OCR_PORT}" \
  "$DEST_HOST" "REMOTE_RERANKER_PORT=$REMOTE_RERANKER_PORT REMOTE_VLLM_PORT=$REMOTE_VLLM_PORT REMOTE_OCR_PORT=$REMOTE_OCR_PORT CONDA_PROFILE=$CONDA_PROFILE VENV_PATH=$VENV_PATH REMOTE_DIR=$REMOTE_DIR bash -l -c '
    BLUE=\"\033[1;34m\"
    GREEN=\"\033[1;32m\"
    YELLOW=\"\033[1;33m\"
    NC=\"\033[0m\"

    echo -e \"\${BLUE}==>[Remote]\${NC} Initializing environment on slurm-comp01...\"
    source \"\$CONDA_PROFILE\"
    conda activate \"\$VENV_PATH\"
    if [ -z \"\${CUDA_VISIBLE_DEVICES:-}\" ]; then
      export CUDA_VISIBLE_DEVICES=4
    fi
    echo -e \"\${BLUE}==>[Remote]\${NC} Using GPU: \${GREEN}\\\$CUDA_VISIBLE_DEVICES\${NC}\"
    
    mkdir -p ~/tmp
    export TMPDIR=~/tmp

    if [ -x \"/usr/local/cuda/bin/nvcc\" ]; then
      export CUDA_HOME=\"/usr/local/cuda\"
    else
      unset CUDA_HOME
    fi
    export LIBRARY_PATH=\"\$VENV_PATH/lib:\$VENV_PATH/lib64:\$VENV_PATH/lib/python3.10/site-packages/nvidia/cuda_runtime/lib:\${LIBRARY_PATH:-}\"
    export LD_LIBRARY_PATH=\"\$VENV_PATH/lib:\$VENV_PATH/lib64:\$VENV_PATH/lib/python3.10/site-packages/nvidia/cuda_runtime/lib:\$VENV_PATH/lib/python3.10/site-packages/torch/lib:\${LD_LIBRARY_PATH:-}\"
    export FLASHINFER_ENABLE_SAMPLING=0
    export VLLM_USE_FLASHINFER_SAMPLER=0
    export VLLM_USE_FLASHINFER=0
    
    cd \"\$REMOTE_DIR\"

    echo -e \"\${BLUE}==>[Remote]\${NC} Cleaning up old processes on ports \$REMOTE_RERANKER_PORT, \$REMOTE_VLLM_PORT, and \$REMOTE_OCR_PORT...\"
    kill \$(lsof -t -i :\$REMOTE_RERANKER_PORT) 2>/dev/null || true
    kill \$(lsof -t -i :\$REMOTE_VLLM_PORT) 2>/dev/null || true
    kill \$(lsof -t -i :\$REMOTE_OCR_PORT) 2>/dev/null || true

    mkdir -p logs
    touch logs/reranker.log logs/vllm.log logs/ocr.log

    echo -e \"\${BLUE}==>[Remote]\${NC} Starting Reranker on port \$REMOTE_RERANKER_PORT...\"
    python -m uvicorn gpu_server:app --host 0.0.0.0 --port \$REMOTE_RERANKER_PORT > logs/reranker.log 2>&1 &
    RERANKER_PID=\$!

    echo -e \"\${BLUE}==>[Remote]\${NC} Starting vLLM on port \$REMOTE_VLLM_PORT (GPU utilization 80%, max len 16384)...\"
    vllm serve Qwen/Qwen2.5-14B-Instruct-AWQ --port \$REMOTE_VLLM_PORT --gpu-memory-utilization 0.80 --max-model-len 16384 --enforce-eager > logs/vllm.log 2>&1 &
    VLLM_PID=\$!

    echo -e \"\${BLUE}==>[Remote]\${NC} Starting Nemotron OCR on port \$REMOTE_OCR_PORT...\"
    (source \"\$CONDA_PROFILE\" && conda activate ocr_env && export PYTHONNOUSERSITE=1 && export PYTHONPATH=\$REMOTE_DIR/nemotron_project/nemotron-ocr-v2/nemotron-ocr/src:\${PYTHONPATH:-} && python ~/mayank_malhotra/ocr_server.py \$REMOTE_OCR_PORT > logs/ocr.log 2>&1) &
    OCR_PID=\$!

    trap \"echo -e \\\"\\\\n\${YELLOW}==>[Remote] Cleaning up remote background processes...\${NC}\\\"; kill \\\$RERANKER_PID \\\$VLLM_PID \\\$OCR_PID 2>/dev/null || true; exit\" INT TERM EXIT HUP

    echo -e \"\${GREEN}==>[Remote] Services launched successfully!\${NC}\"
    echo -e \"    - Reranker PID: \${GREEN}\\\$RERANKER_PID\${NC}\"
    echo -e \"    - vLLM PID:     \${GREEN}\\\$VLLM_PID\${NC}\"
    echo -e \"    - OCR PID:      \${GREEN}\\\$OCR_PID\${NC}\"
    echo -e \"\${YELLOW}==>[Remote] Tailing logs. Press Ctrl+C locally to stop and tear down.\${NC}\"

    echo \"--------------------------------------------------------------------\"

    tail -n 20 -f logs/reranker.log logs/vllm.log logs/ocr.log
'"

