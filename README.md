# Argos--Federated-Clinical-Intelligence

Federated Learning with **Byzantine Fault Tolerance**, **Differential Privacy**, **Multi-Modal Differential Diagnosis**, **Raft Consensus**, **Clinical Drift Detection**, and an **ASP.NET Core Audit Service** for Chest X-Ray intelligence across distributed hospitals.

---

## Key Features

### 1. Multi-Modal Clinical AI (`model/`)
- **Chest X-Ray Vision (`model/cnn.py`):** ResNet-18 backbone (`torchvision`) extracting 512-dim visual embeddings for 14 chest pathologies (`Atelectasis`, `Cardiomegaly`, `Effusion`, `Infiltration`, `Mass`, `Nodule`, `Pneumonia`, `Pneumothorax`, `Consolidation`, `Edema`, `Emphysema`, `Fibrosis`, `Pleural_Thickening`, `Hernia`).
- **Clinical Notes NLP (`model/nlp.py`):** Frozen `emilyalsentzer/Bio_ClinicalBERT` (`transformers`) extracting 768-dim `[CLS]` text embeddings.
- **ICU Vitals Time-Series (`model/vitals_lstm.py`):** 2-layer LSTM modeling 24-timestep sequences across 6 physiological signals (`heart_rate`, `bp_systolic`, `bp_diastolic`, `temperature`, `spo2`, `respiratory_rate`) into 128-dim embeddings.
- **Multi-Modal Fusion (`model/fusion.py`):** Concatenates CNN (512) + NLP (768) + LSTM (128) = 1,408-dim feature vector through an MLP classification head.
- **Explainability & Uncertainty (`model/explainability.py`, `model/confidence.py`):** GradCAM spatial heatmaps (`pytorch-grad-cam`), SHAP `DeepExplainer` attribution for vitals, and Monte Carlo Dropout confidence estimation (`ConfidenceEstimator`).

### 2. Privacy-Preserving Federated Learning & Byzantine Resilience (`client/`, `server/`)
- **Federated Orchestration (`server/flower_server.py`, `client/run_node.py`):** Uses **Flower (`flwr`)** gRPC server/clients so raw patient records never leave hospital nodes.
- **Differential Privacy (`client/client.py`):** Integrates **Opacus** (`PrivacyEngine.make_private_with_epsilon`, `ModuleValidator.fix`) with per-sample gradient clipping and epsilon privacy budgeting (`target_epsilon=1.2`, `target_delta=1e-5`).
- **Byzantine Fault Tolerance (`server/strategy.py`):** `GMISStrategy` flattens incoming weight updates, computes cross-client mean/std, quarantines outliers with `z-score >= 3.0`, and performs sample-weighted FedAvg only on clean nodes before saving `.npz` checkpoints to `checkpoints/`.

### 3. Decentralized Raft Consensus & Stake Weights (`raft_leader/`)
- **Leader Election & Log Replication (`raft_leader/leader_node.py`, `raft_leader/node.py`):** Built on **PySyncObj** (`SyncObj`, `@replicated`, `ReplDict`) for heartbeat monitoring, leader election, replicated gradient logging, and mid-round recovery from cached gradients (`recover_round`).
- **Contribution Health Score (`raft_leader/stake_weights.py`):** Computes a 0–1 voting stake weight combining **Gradient Quality** (40%, cosine similarity), **Drift Stability** (35%, KL divergence), and **Uptime Consistency** (25%).

### 4. Clinical Drift Detection & FHIR Anonymization (`drift_detector/`, `fhir_adapter/`)
- **KL-Divergence Drift Alerts (`drift_detector/detector.py`):** Compares local hospital label distributions against the global baseline (`DRIFT_THRESHOLD = 0.15`), identifies top drifting classes, maps to clinical specialties (`pulmonology`, `cardiology`, `emergency`, `oncology`), and pushes alerts to FastAPI.
- **FHIR PHI Stripping (`fhir_adapter/mapper.py`):** Fetches HAPI FHIR `Patient` and `Observation` resources, hashes identifiers with SHA-256, removes PHI fields (`name`, `birthDate`, `address`, `telecom`, etc.), and computes a data-completeness quality score.

### 5. Real-Time Telemetry & Physician Dashboard (`server/app.py`, `dashboard/`)
- **FastAPI + WebSocket Server (`server/app.py`):** Streams live updates (`/ws`) for `FULL_STATE`, `DRIFT_ALERT`, `TRAINING_ROUND_COMPLETE`, `RAFT_EVENT`, `PHYSICIAN_DECISION`, `SESSION_STATUS`, and `DIAGNOSTIC_CASE`, plus simulation endpoints (`/simulate/training`, `/simulate/fail_leader`) and `/audit/rounds`.
- **Interactive React UI (`dashboard/src/`):**
  - **Overview:** Global hospital network map (**Leaflet** with keyless dark Esri canvas tiles), dual-axis accuracy/gradient convergence graph (**Recharts**), and Raft leader status.
  - **Leader Election:** Real-time election progress, voting bars, gradient vector heatmap, cosine similarity, and simulated node failure trigger.
  - **Drift Monitor:** Per-node KL divergence tracking, live node event feed, and accuracy sparklines.
  - **Diagnostic View:** Chest X-ray preview, vital/lab grids, differential diagnosis, SHAP feature weights, and physician accept/modify/reject audit logging.
  - **Audit History (`AuditHistory.jsx`):** Queries persisted training round records through FastAPI `GET /audit/rounds` with Run ID filtering and graceful offline status handling.

### 6. Persistent Training Round Audit Service (`audit-service/`)
- **ASP.NET Core Web API (.NET 10, EF Core + SQLite):** Runs on port `8090` with `POST /api/rounds`, `GET /api/rounds`, and `GET /api/health`.
- **Idempotency & Data Governance:** Enforces a unique composite index on `(RunId, RoundNumber)` so retried `POST` requests never create duplicates. Requires `X-Api-Key` (`AUDIT_API_KEY`, constant-time verification), validates counts/metrics, and rejects unknown fields or payloads referencing patient data or model weights.
- **Fault Isolation (`server/audit_client.py`):** Sends round summaries once after aggregation in `GMISStrategy.aggregate_fit()` with a `1.5s` timeout; errors are caught and logged so training continues uninterrupted even if the audit service is offline.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Deep Learning & Explainability** | PyTorch, TorchVision (ResNet-18), Hugging Face Transformers (`Bio_ClinicalBERT`), Opacus (Differential Privacy), SHAP, `grad-cam` (`pytorch-grad-cam`), NumPy, Pandas, SciPy, Pillow, OpenCV |
| **Federated Learning & Consensus** | Flower (`flwr==1.7.0`, gRPC), PySyncObj (`pysyncobj==0.3.12`, Raft consensus) |
| **Backend & Clinical APIs** | Python 3.11, FastAPI (`0.109.0`), Uvicorn (`0.27.0`), Pydantic, WebSockets, HTTPX (`0.26.0`), Requests |
| **Audit Microservice** | C#, ASP.NET Core Web API (.NET 10 Minimal APIs), Entity Framework Core, SQLite |
| **Frontend Dashboard** | React 18, Vite 5, Recharts, Leaflet, Lucide React |
| **Testing & Infrastructure** | xUnit, `Microsoft.AspNetCore.Mvc.Testing`, Pytest, Docker & Docker Compose, Nginx |

---

## Project Structure

```text
Argos-main/
├── audit-service/
│   ├── AuditService.slnx
│   ├── Dockerfile
│   ├── AuditService/              # .NET 10 Web API, EF Core DbContext, Models
│   └── AuditService.Tests/        # xUnit integration tests
├── client/                        # Flower HospitalClient, dataset loader, node runner
├── dashboard/                     # React + Vite frontend (WorldMap, TrainingGraph, AuditHistory, etc.)
├── drift_detector/                # KL-divergence drift monitor and alert dispatcher
├── fhir_adapter/                  # HAPI FHIR client and SHA-256 PHI anonymizer
├── model/                         # ResNet18 CNN, Bio_ClinicalBERT NLP, Vitals LSTM, Fusion, GradCAM/SHAP
├── raft_leader/                   # PySyncObj Raft node, gradient cache recovery, stake weights
├── scripts/                       # Synthetic X-ray CSV/image generator
├── server/                        # FastAPI app, Flower server, GMISStrategy, audit_client
├── tests/                         # Python integration tests
├── docker-compose.yml             # Multi-service orchestration + audit_data volume
├── Dockerfile.backend             # Python 3.11 backend/node container image
├── launch_all.py                  # Local multi-process launcher (Flower server + 3 nodes)
├── requirements.txt               # Python dependencies
└── .env.example                   # Environment variable template
```

---

## Setup & Running Locally

### 1. Environment Variables (`.env`)
Copy `.env.example` to `.env` (`.env` is gitignored and must never be committed):
```bash
cp .env.example .env
```
Edit `.env` to set `AUDIT_API_KEY` and `AUDIT_SERVICE_URL` (default `http://localhost:8090`). Both `dotnet run` (`audit-service/AuditService/Program.cs`) and plain Python (`server/audit_client.py`) automatically load `.env` without overwriting existing OS environment variables.

### 2. Python 3.11 Environment
Create and activate a Python 3.11 virtual environment (compatible with `flwr==1.7.0` and `numpy==1.26.4`):
```bash
uv venv .venv --python 3.11 --seed
# Windows PowerShell:
.venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Run Services in Separate Terminals

**Terminal 1 — ASP.NET Core Audit Service (`.NET 10`, port `8090`):**
```bash
dotnet run --project audit-service/AuditService
```
*(If port `8090` is already in use on your machine, override `ASPNETCORE_URLS`—e.g. `http://127.0.0.1:8091`—and set `AUDIT_SERVICE_URL` to match.)*

**Terminal 2 — FastAPI Backend (port `8000`):**
```bash
uvicorn server.app:app --host 0.0.0.0 --port 8000
```

**Terminal 3 — React Dashboard (port `3000`):**
```bash
cd dashboard
npm install
npm run dev
```
Open `http://localhost:3000`. Use **Start Training Swarm** or run `python mock_clinical_stream.py` for a quick UI simulation, or use Terminal 4 below for a Flower training run.

**Terminal 4 — Flower Server + Hospital Nodes:**
```bash
# Optional opt-in smoke test if hospital_2/hospital_3 images are absent in data/images/
# (Metrics produced in smoke-test mode are NOT valid model results.)
set ARGOS_SMOKE_TEST=true
set ARGOS_SMOKE_MAX_SAMPLES=8

python launch_all.py
```
Or start the Flower aggregator (`8080`) and each hospital node separately:
```bash
python -m server.flower_server
python -m client.run_node
```

### 4. Docker Compose
Ensure `.env` defines `AUDIT_API_KEY`, then build and start the stack (`fastapi_backend`, `flower_server`, `node_1`–`node_3`, `dashboard`, and `audit_service` with persistent `audit_data` volume):
```bash
docker compose up --build
```

---

## Testing & Builds

```bash
# .NET 10 xUnit integration tests
dotnet test audit-service

# Python integration tests
pytest -v

# React dashboard production build
cd dashboard && npm run build
```
