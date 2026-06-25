# GST Audit Review - Slurm GPU Cluster Deployment Runbook

This guide outlines the step-by-step process to pull the latest code and start all 7 components of the RAG-grounded GST Audit Review application from scratch inside a `tmux` session on `slurm-comp01`.

---

## 📌 Port Mapping Overview
* **vLLM (Generator)**: `9001`
* **Reranker (MiniLM/BGE)**: `9080`
* **Nemotron OCR Server**: `9002`
* **Qdrant Vector DB**: `7333`
* **FastAPI Backend**: `9000`
* **Next.js Frontend**: `4000`
* **Cloudflare Tunnel**: `4000` (exposes frontend publicly)

---

## 🔐 Credentials
* **Username**: `admin`
* **Password**: `DEMO`

---

## 🛠️ Step-by-Step Startup Sequence

### Step 1: Connect, Pull Latest Code & Clean Up Ports
1. Open your terminal on your Mac and SSH into the login node, then request a GPU allocation or SSH directly to `slurm-comp01`:
   ```bash
   ssh slurm-comp01
   ```
2. Pull the latest code on the server to make sure all port configurations and the login page are present:
   ```bash
   cd ~/mayank_malhotra/gst-audit-review
   git fetch origin
   git reset --hard origin/dev
   ```
3. Start or attach to the tmux session:
   ```bash
   tmux attach -t gst_deploy || tmux new -s gst_deploy
   ```
4. Kill any stale processes running on the ports to ensure a clean start:
   ```bash
   kill $(lsof -t -i :9000 -i :9001 -i :9002 -i :9080 -i :7333 -i :4000) 2>/dev/null || true
   ```

---

### Step 2: Launch All Services (One Window per Service)

Navigate to each window by pressing **`Ctrl + B`** then **`[number]`**. If a window does not exist, create it with **`Ctrl + B`** then **`c`**.

#### 🖥️ Window 0: vLLM Server (Port `9001`)
* **Shortcut**: `Ctrl + B` then `0`
* **Commands**:
  ```bash
  source /export/software/miniconda/etc/profile.d/conda.sh
  conda activate /export/home/<cluster-user>/mayank_malhotra/vllm_env
  vllm serve Qwen/Qwen2.5-14B-Instruct-AWQ --port 9001 --gpu-memory-utilization 0.80 --max-model-len 16384
  ```

#### 🖥️ Window 1: Reranker (Port `9080`)
* **Shortcut**: `Ctrl + B` then `1`
* **Commands**:
  ```bash
  cd ~/mayank_malhotra
  source /export/software/miniconda/etc/profile.d/conda.sh
  conda activate /export/home/<cluster-user>/mayank_malhotra/vllm_env
  python -m uvicorn gpu_server:app --host 0.0.0.0 --port 9080
  ```

#### 🖥️ Window 2: Nemotron OCR Server (Port `9002`)
* **Shortcut**: `Ctrl + B` then `2`
* **Commands**:
  ```bash
  source /export/software/miniconda/etc/profile.d/conda.sh
  conda activate ocr_env
  python ~/mayank_malhotra/ocr_server.py
  ```
  *(Note: Since you edited `ocr_server.py` to use `9002`, it will start on `9002` automatically).*

#### 🖥️ Window 3: Qdrant Database (Port `7333`)
* **Shortcut**: `Ctrl + B` then `3`
* **Commands**:
  ```bash
  cd ~/mayank_malhotra
  QDRANT__SERVICE__HTTP_PORT=7333 QDRANT__STORAGE__STORAGE_PATH=~/mayank_malhotra/gst-audit-review/qdrant_storage ./qdrant
  ```

#### 🖥️ Window 4: FastAPI Backend (Port `9000`)
* **Shortcut**: `Ctrl + B` then `4`
* **Commands**:
  ```bash
  cd ~/mayank_malhotra/gst-audit-review/backend
  source .venv/bin/activate
  uvicorn app.main:app --host 0.0.0.0 --port 9000
  ```

#### 🖥️ Window 5: Next.js Frontend (Port `4000`)
* **Shortcut**: `Ctrl + B` then `5`
* **Commands**:
  ```bash
  cd ~/mayank_malhotra/gst-audit-review/frontend
  # 1. Rebuild the app with the correct backend URL and admin login credentials
  NEXT_PUBLIC_API_BASE=http://localhost:9000 NEXT_PUBLIC_DEMO_USERNAME=admin NEXT_PUBLIC_DEMO_PASSWORD=DEMO npm run build
  
  # 2. Start the production frontend on port 4000
  PORT=4000 npm run start
  ```

#### 🖥️ Window 6: Cloudflare Tunnel (Port `4000`)
* **Shortcut**: `Ctrl + B` then `6`
* **Commands**:
  ```bash
  ~/cloudflared tunnel --url http://localhost:4000
  ```

---

## 🔗 Verification
1. Copy the public **trycloudflare.com** link outputted in **Window 6**.
2. Open it in your local browser.
3. Log in with **Username**: `admin` and **Password**: `DEMO`.
4. Verify that the **LLM status badge** (top right) is green and that you can upload and query files without getting `Backend unreachable`.
