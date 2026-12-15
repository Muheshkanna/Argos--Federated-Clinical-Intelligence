import asyncio
import json
import uvicorn
import time
import os
from typing import Dict, List, Any, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from server.audit_client import fetch_audit_rounds, load_local_env

load_local_env()
import numpy as np
import random

# NumPy 2.0 Compatibility Patch
if not hasattr(np, "float_"):
    np.float_ = np.float64
if not hasattr(np, "int_"):
    np.int_ = np.int64
if not hasattr(np, "bool_"):
    np.bool_ = np.bool
import base64
import io
from PIL import Image

app = FastAPI(title="AURALIS GMIS API", version="3.0")

# Mount data/images to serve synthetic X-rays
app.mount("/data/images", StaticFiles(directory="data/images"), name="images")

# Allow React frontend (localhost:3000) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # For PoC simplicity
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"status": "online", "api": "AURALIS GMIS", "version": "3.0"}

# ─────────────────────────────────────────────────────────────────────────────
# WebSocket Connection Manager
# ─────────────────────────────────────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"[WS] Client connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        print(f"[WS] Client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, event_type: str, data: dict):
        """Sends a JSON message to ALL connected dashboard clients."""
        message = json.dumps({"type": event_type, "data": data, "ts": time.time()})
        dead_connections = []

        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception:
                dead_connections.append(connection)

        for dead in dead_connections:
            if dead in self.active_connections:
                self.active_connections.remove(dead)

manager = ConnectionManager()

# ─────────────────────────────────────────────────────────────────────────────
# In-memory state store
# ─────────────────────────────────────────────────────────────────────────────

node_states: Dict[str, dict] = {
    "node_1": {"status": "healthy", "location": [13.08,  80.27],  "name": "Chennai General Hospital",      "is_leader": True, "contribution_score": 0.85, "drift_score": 0.04},
    "node_2": {"status": "healthy", "location": [40.71, -74.00],  "name": "NYC Medical Center",             "is_leader": False, "contribution_score": 0.91, "drift_score": 0.06},
    "node_3": {"status": "healthy", "location": [-1.29,  36.82],  "name": "Nairobi Regional Hospital",     "is_leader": False, "contribution_score": 0.73, "drift_score": 0.08},
    "node_4": {"status": "healthy", "location": [51.50,  -0.12],  "name": "London Royal Infirmary",        "is_leader": False, "contribution_score": 0.88, "drift_score": 0.05},
    "node_5": {"status": "healthy", "location": [35.68, 139.69],  "name": "Tokyo University Hospital",     "is_leader": False, "contribution_score": 0.79, "drift_score": 0.07},
}

training_history: List[dict] = []
drift_alerts: List[dict] = []

raft_state = {
    "current_leader":    "node_1",
    "current_term":      1,
    "current_round":     0,
    "gradients_collected": 0,
    "total_nodes":       5,
    "election_in_progress": False,
}

# ─────────────────────────────────────────────────────────────────────────────
# Pydantic Models
# ─────────────────────────────────────────────────────────────────────────────

class DriftAlertPayload(BaseModel):
    node_id: str
    drift_score: float
    threshold: float
    alert_triggered: bool
    drifting_classes: list
    specialty: str
    severity: str
    message: str

class TrainingRoundPayload(BaseModel):
    round_id: int
    global_accuracy: float
    global_loss: float
    nodes_participated: int
    nodes_quarantined: int
    duration_seconds: float

class RaftEventPayload(BaseModel):
    event_type: str
    node_id: str
    term: int
    new_leader: Optional[str] = None
    round_id: Optional[int] = None
    gradients_recovered: int = 0
    election_duration_ms: float = 0

class GradientPayload(BaseModel):
    node_id: str
    round_id: int

class PhysicianDecisionPayload(BaseModel):
    case_id: str
    decision: str
    physician_id: str
    notes: str = ""

# ─────────────────────────────────────────────────────────────────────────────
# WebSocket & REST Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        await websocket.send_text(json.dumps({
            "type": "FULL_STATE",
            "data": {
                "node_states":      node_states,
                "raft_state":       raft_state,
                "training_history": training_history[-20:],
                "drift_alerts":     drift_alerts[-10:],
            },
            "ts": time.time()
        }))
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.post("/drift_alert")
async def receive_drift_alert(payload: DriftAlertPayload):
    alert = payload.dict()
    alert["timestamp"] = time.time()
    drift_alerts.append(alert)

    if payload.node_id in node_states:
        node_states[payload.node_id]["drift_score"] = payload.drift_score
        node_states[payload.node_id]["status"] = (
            "critical" if payload.severity == "CRITICAL" else "drifting"
        )

    await manager.broadcast("DRIFT_ALERT", alert)
    return {"status": "ok", "alert_id": len(drift_alerts)}

@app.post("/training_round")
async def receive_training_round(payload: TrainingRoundPayload):
    round_data = payload.dict()
    round_data["timestamp"] = time.time()
    training_history.append(round_data)

    raft_state["current_round"] = payload.round_id
    raft_state["gradients_collected"] = 0

    await manager.broadcast("TRAINING_ROUND_COMPLETE", round_data)
    return {"status": "ok"}

@app.post("/raft_event")
async def receive_raft_event(payload: RaftEventPayload):
    event = payload.dict()
    event["timestamp"] = time.time()

    if payload.event_type == "leader_failure":
        if payload.node_id in node_states:
            node_states[payload.node_id]["status"] = "failed"
            node_states[payload.node_id]["is_leader"] = False
        raft_state["election_in_progress"] = True

    elif payload.event_type == "election_complete":
        raft_state["current_leader"] = payload.new_leader
        raft_state["current_term"] = payload.term
        raft_state["election_in_progress"] = False
        for nid in node_states:
            node_states[nid]["is_leader"] = (nid == payload.new_leader)

    elif payload.event_type == "round_resume":
        raft_state["gradients_collected"] = payload.gradients_recovered

    elif payload.event_type == "gradient_submitted":
        raft_state["gradients_collected"] = min(
            raft_state["gradients_collected"] + 1,
            raft_state["total_nodes"]
        )

    await manager.broadcast("RAFT_EVENT", event)
    return {"status": "ok"}

@app.post("/physician_decision")
async def physician_decision(payload: PhysicianDecisionPayload):
    log_entry = {
        **payload.dict(),
        "timestamp":    time.time(),
        "logged_by":    "GMIS_AUDIT_v3",
    }
    print(f"[AUDIT] {log_entry}")
    await manager.broadcast("PHYSICIAN_DECISION", log_entry)
    return {"status": "logged", "entry": log_entry}

# ─────────────────────────────────────────────────────────────────────────────
# Simulation Endpoints (for Demo)
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/simulate/training")
async def simulate_training():
    """Triggers a high-fidelity multi-stage training round with data/gradient updates."""
    async def run_swarm():
        import glob
        image_files = [os.path.basename(f) for f in glob.glob("data/images/*.png")]

        # Deep clinical per-hospital data packs (15+ attributes each)
        hospital_profiles = [
            {
                "hospital": "London Royal Infirmary", "region": "Europe", "focus": "Pulmonology",
                "patient_id": "UK-78234", "age": 62, "gender": "M", "blood_type": "B+",
                "chief_complaint": "Progressive dyspnea for 3 weeks",
                "history": "COPD (Gold Stage II), ex-smoker 30 pack-years, hypertension",
                "allergies": "Penicillin",
                "vitals": {"HR": 92, "BP": "148/92", "RR": 22, "Temp": 38.1, "SpO2": 93, "GCS": 15},
                "labs": {"WBC": 11.4, "CRP": 68, "Hb": 12.1, "Platelets": 210, "Creatinine": 1.1, "Na": 138},
                "symptoms": ["Persistent Productive Cough", "Bilateral Chest Pain", "Mild Haemoptysis"],
                "imaging": "Bilateral basal consolidation, blunting of right costophrenic angle",
                "medications": ["Salbutamol 2.5mg PRN", "Prednisolone 30mg OD", "Furosemide 40mg OD"],
                "finding": "Bilateral Pleural Effusion + AECOPD", "severity": "Moderate",
            },
            {
                "hospital": "NYC Medical Center", "region": "North America", "focus": "Critical Care",
                "patient_id": "US-91442", "age": 45, "gender": "F", "blood_type": "O-",
                "chief_complaint": "Acute onset fever and respiratory failure",
                "history": "Type 2 DM (HbA1c 9.2%), morbid obesity BMI 41",
                "allergies": "None known",
                "vitals": {"HR": 118, "BP": "102/64", "RR": 28, "Temp": 39.6, "SpO2": 84, "GCS": 14},
                "labs": {"WBC": 18.7, "CRP": 214, "Hb": 10.8, "Platelets": 88, "Creatinine": 2.4, "Na": 131},
                "symptoms": ["Severe Shortness of Breath", "High Spiking Fever", "Confusion"],
                "imaging": "Bilateral diffuse ground-glass opacities — ARDS pattern",
                "medications": ["Norepinephrine 0.1mcg/kg/min", "Piperacillin-Tazobactam 4.5g TDS", "Enoxaparin 40mg OD"],
                "finding": "Sepsis-induced ARDS — Critical", "severity": "Critical",
            },
            {
                "hospital": "Tokyo University Hospital", "region": "East Asia", "focus": "Radiology",
                "patient_id": "JP-33178", "age": 71, "gender": "M", "blood_type": "A+",
                "chief_complaint": "Six-month history of progressive breathlessness and dry cough",
                "history": "Rheumatoid arthritis on methotrexate, non-smoker",
                "allergies": "Sulfa drugs",
                "vitals": {"HR": 78, "BP": "132/80", "RR": 18, "Temp": 37.2, "SpO2": 94, "GCS": 15},
                "labs": {"WBC": 7.2, "CRP": 22, "Hb": 11.5, "Platelets": 194, "Creatinine": 0.9, "Na": 141},
                "symptoms": ["Insidious Dry Cough", "Exertional Dyspnea", "Digital Clubbing"],
                "imaging": "Honeycombing with basal-predominant reticulation, bilateral traction bronchiectasis",
                "medications": ["Nintedanib 150mg BD", "Pirfenidone 801mg TDS", "Prednisolone 5mg OD"],
                "finding": "Usual Interstitial Pneumonia — Progressive", "severity": "Moderate",
            },
            {
                "hospital": "Nairobi Regional Hospital", "region": "East Africa", "focus": "Infectious Disease",
                "patient_id": "KE-12089", "age": 34, "gender": "F", "blood_type": "AB+",
                "chief_complaint": "Three-week history of fever, night sweats, and weight loss",
                "history": "HIV positive (CD4: 180 cells/μL), defaulted on ART 4 months ago",
                "allergies": "Rifampicin (hepatotoxicity)",
                "vitals": {"HR": 118, "BP": "96/58", "RR": 26, "Temp": 40.2, "SpO2": 88, "GCS": 14},
                "labs": {"WBC": 2.4, "CRP": 188, "Hb": 7.9, "Platelets": 62, "Creatinine": 1.8, "Na": 127},
                "symptoms": ["Profuse Night Sweats", "8kg Weight Loss", "Haemoptysis", "Cervical Adenopathy"],
                "imaging": "Upper lobe consolidation with cavitation, bilateral perilar adenopathy",
                "medications": ["Isoniazid 300mg OD", "Ethambutol 800mg OD", "Pyrazinamide 1.5g OD", "Cotrimoxazole 960mg OD"],
                "finding": "Pulmonary TB + HIV Co-infection — Severe", "severity": "Severe",
            },
            {
                "hospital": "Chennai General Hospital", "region": "South Asia", "focus": "Cardiology",
                "patient_id": "IN-55601", "age": 58, "gender": "M", "blood_type": "O+",
                "chief_complaint": "Acute chest pain radiating to left arm, diaphoresis",
                "history": "Known CAD, prior MI 2018 (LAD stent), hypertension, hyperlipidaemia",
                "allergies": "Aspirin (substituted Clopidogrel)",
                "vitals": {"HR": 104, "BP": "88/60", "RR": 24, "Temp": 37.5, "SpO2": 91, "GCS": 15},
                "labs": {"WBC": 13.1, "CRP": 91, "Hb": 14.2, "Platelets": 265, "Creatinine": 1.6, "Na": 135},
                "symptoms": ["Crushing Chest Pain", "Diaphoresis", "Orthopnea", "Bilateral Ankle Edema"],
                "imaging": "Cardiomegaly (CTR 0.62), bilateral pulmonary venous congestion",
                "medications": ["Clopidogrel 75mg OD", "Ramipril 5mg OD", "Atorvastatin 80mg ON", "Bisoprolol 2.5mg OD"],
                "finding": "Anterior STEMI + Acute Decompensated Heart Failure", "severity": "Critical",
            },
        ]

        gradient_feature_names = [
            "SpO2 Deficit", "Fever Index", "HR Elevation",
            "Inflammatory Markers", "Organ Dysfunction", "Imaging Severity",
            "Haematology Score", "Respiratory Rate", "BP Deviation", "Symptom Burden"
        ]

        def compute_gradient_features(profile):
            v = profile["vitals"]; l = profile["labs"]
            return [
                {"name": gradient_feature_names[0], "value": round(max(0, (98 - v["SpO2"]) / 15) * 0.08 + abs(random.gauss(0, 0.004)), 4)},
                {"name": gradient_feature_names[1], "value": round(max(0, (v["Temp"] - 37.0) / 4) * 0.07 + abs(random.gauss(0, 0.003)), 4)},
                {"name": gradient_feature_names[2], "value": round(max(0, (v["HR"] - 70) / 60) * 0.06 + abs(random.gauss(0, 0.003)), 4)},
                {"name": gradient_feature_names[3], "value": round(min(1, l["CRP"] / 220) * 0.09 + abs(random.gauss(0, 0.004)), 4)},
                {"name": gradient_feature_names[4], "value": round(min(1, l["Creatinine"] / 3.0) * 0.05 + abs(random.gauss(0, 0.003)), 4)},
                {"name": gradient_feature_names[5], "value": round(random.uniform(0.03, 0.10), 4)},
                {"name": gradient_feature_names[6], "value": round(max(0, (12 - l["Hb"]) / 8) * 0.06 + abs(random.gauss(0, 0.003)), 4)},
                {"name": gradient_feature_names[7], "value": round(max(0, (v["RR"] - 16) / 20) * 0.05 + abs(random.gauss(0, 0.003)), 4)},
                {"name": gradient_feature_names[8], "value": round(random.uniform(0.02, 0.07), 4)},
                {"name": gradient_feature_names[9], "value": round(min(1.0, len(profile["symptoms"]) / 5) * 0.04, 4)},
            ]

        # Stage 1: Data Collection — broadcast each hospital's patient data progressively
        await manager.broadcast("SESSION_STATUS", {
            "status": "DATA_COLLECTION",
            "message": "Initiating federated data collection across all network nodes...",
            "batch_data": None
        })
        await asyncio.sleep(2.0)

        for profile in hospital_profiles:
            gradient_features = compute_gradient_features(profile)
            # Compute abstract node vector (10-dim embedding — no PII transmitted)
            node_vector = [round(gf["value"] + random.gauss(0, 0.003), 5) for gf in gradient_features]
            grad_norm_node = round(sum(v**2 for v in node_vector)**0.5, 4)
            # Only safe, non-identifiable data is broadcast (federated privacy principle)
            await manager.broadcast("SESSION_STATUS", {
                "status": "DATA_COLLECTION",
                "message": f"Node '{profile['hospital']}' submitting anonymised gradient vector...",
                "batch_data": {
                    "hospital": profile["hospital"],
                    "region": profile["region"],
                    "focus": profile["focus"],
                    "node_vector": node_vector,
                    "grad_norm": grad_norm_node,
                    "severity_signal": profile["severity"],  # only severity level, no raw data
                    "num_samples": random.randint(28, 64),   # anonymised sample count
                },
                "gradient_features": gradient_features
            })
            await asyncio.sleep(3.0)  # Each hospital visible for 3 seconds

        # Stage 2: Local Training (with named gradient features)
        base_gradient = [round(random.gauss(0, 0.05), 4) for _ in range(10)]
        grad_norm = round(sum(g**2 for g in base_gradient)**0.5, 4)
        await manager.broadcast("SESSION_STATUS", {
            "status": "LOCAL_TRAINING",
            "message": "All nodes performing parallel gradient descent on local encrypted data...",
            "gradient_delta": base_gradient,
            "gradient_norm": grad_norm,
            "gradient_features": [{"name": gradient_feature_names[i], "value": round(abs(base_gradient[i]), 4)} for i in range(10)]
        })
        await asyncio.sleep(4.0)

        updated_gradient = [round(g * 0.85 + random.gauss(0, 0.01), 4) for g in base_gradient]
        await manager.broadcast("SESSION_STATUS", {
            "status": "LOCAL_TRAINING",
            "message": "Gradient descent iteration 2/3 — weights converging...",
            "gradient_delta": updated_gradient,
            "gradient_norm": round(sum(g**2 for g in updated_gradient)**0.5, 4),
            "gradient_features": [{"name": gradient_feature_names[i], "value": round(abs(updated_gradient[i]), 4)} for i in range(10)]
        })
        await asyncio.sleep(4.0)

        # Stage 3: Raft Sync
        await manager.broadcast("SESSION_STATUS", {"status": "RAFT_SYNC", "message": "Leader node aggregating gradients using FedAvg algorithm..."})
        await asyncio.sleep(3.0)
        await manager.broadcast("SESSION_STATUS", {"status": "RAFT_SYNC", "message": "Applying global weight update — broadcasting new model state to all nodes..."})
        await asyncio.sleep(3.0)

        # Complete
        new_round = raft_state["current_round"] + 1
        accuracy = 0.85 + (random.random() * 0.1)
        loss = 0.5 - (random.random() * 0.2)
        payload = {
            "round_id": new_round,
            "global_accuracy": round(accuracy, 4),
            "global_loss": round(loss, 4),
            "gradient_magnitude": round(grad_norm, 4),
            "nodes_participated": 5,
            "timestamp": time.time()
        }
        training_history.append(payload)
        raft_state["current_round"] = new_round
        await manager.broadcast("TRAINING_ROUND_COMPLETE", payload)

        # Update Diagnostic View with final leader's case
        selected_img = random.choice(image_files) if image_files else "xray_demo.png"
        leader_id = raft_state["current_leader"]
        lp = random.choice(hospital_profiles)
        lv = lp["vitals"]; ll = lp["labs"]
        diagnostic_payload = {
            "node_id": leader_id,
            "hospital": node_states[leader_id]["name"] if leader_id else "Global Hub",
            "image_url": selected_img,
            "confidence": round(0.75 + random.random() * 0.2, 2),
            "baseline": 0.80,
            "diagnosis": lp["finding"],
            "severity": lp["severity"],
            "patient": {"id": lp["patient_id"], "patient_age": lp["age"], "gender": lp["gender"], "blood_type": lp["blood_type"], "region": lp["region"]},
            "vitals": lv,
            "labs": ll,
            "imaging": lp["imaging"],
            "history": lp["history"],
            "medications": lp["medications"],
            "symptoms": lp["symptoms"],
            "shap_features": [
                {"feature": "Opacity Pattern", "value": round(0.15 + random.random() * 0.25, 2)},
                {"feature": lp["symptoms"][0], "value": round(0.10 + random.random() * 0.20, 2)},
                {"feature": f"SpO2 ({lv['SpO2']}%)", "value": round(random.random() * 0.20, 2)},
            ],
            "differential": [
                {"label": lp["finding"], "prob": round(0.55 + random.random() * 0.20, 2)},
                {"label": "Secondary Infection", "prob": round(0.10 + random.random() * 0.12, 2)},
                {"label": "Atypical Pattern", "prob": round(random.random() * 0.12, 2)},
            ]
        }
        await manager.broadcast("DIAGNOSTIC_CASE", diagnostic_payload)
        await manager.broadcast("SESSION_STATUS", {"status": "IDLE", "message": f"Round {new_round} complete. Global model updated across 5 nodes."})

    asyncio.create_task(run_swarm())
    return {"status": "swarm_initiated"}

@app.post("/simulate/fail_leader")
async def simulate_fail_leader():
    """Triggers a leader failure and initiates a fake election."""
    old_leader = raft_state["current_leader"]
    if not old_leader:
        return {"status": "error", "message": "No leader to fail"}
    
    # 1. Mark leader as failed
    node_states[old_leader]["status"] = "failed"
    node_states[old_leader]["is_leader"] = False
    raft_state["election_in_progress"] = True
    
    await manager.broadcast("RAFT_EVENT", {
        "event_type": "leader_failure",
        "node_id": old_leader,
        "term": raft_state["current_term"],
        "timestamp": time.time()
    })
    
    # 2. Simulate election voting (Multi-stage)
    candidates = [nid for nid in node_states if nid != old_leader]
    votes = {nid: 0 for nid in candidates}
    total_voters = len(candidates)
    
    # Broadcast "Election Start"
    await manager.broadcast("RAFT_EVENT", {
        "event_type": "election_start",
        "candidates": candidates,
        "term": raft_state["current_term"] + 1,
        "timestamp": time.time()
    })

    # Simulate votes pouring in (multiple voting rounds, 1.5s per vote so it's visible)
    num_voters = total_voters * 2  # Each node votes for every candidate round
    voter_names = [node_states[nid]["name"].split()[0] for nid in candidates]
    for i in range(num_voters):
        await asyncio.sleep(1.8)  # Visible pause between each vote
        voted_for = random.choice(candidates)
        votes[voted_for] += 1
        voter_label = voter_names[i % len(voter_names)]
        await manager.broadcast("RAFT_EVENT", {
            "event_type": "vote_cast",
            "voter": voter_label,
            "candidate": voted_for,
            "current_scores": dict(votes),
            "timestamp": time.time()
        })

    # 3. Pick winner based on max votes
    new_leader = max(votes, key=votes.get)
    new_term = raft_state["current_term"] + 1
    
    raft_state["current_leader"] = new_leader
    raft_state["current_term"] = new_term
    raft_state["election_in_progress"] = False
    
    for nid in node_states:
        node_states[nid]["is_leader"] = (nid == new_leader)
        if nid == old_leader:
            node_states[nid]["status"] = "recovering"
            
    await manager.broadcast("RAFT_EVENT", {
        "event_type": "election_complete",
        "new_leader": new_leader,
        "term": new_term,
        "election_duration_ms": 1450,
        "timestamp": time.time()
    })

    # 4. Trigger Dynamic SHAP update for the new leader node
    findings = ["Pneumonia", "Effusion", "Infiltration", "Nodule", "Pneumothorax"]
    random.shuffle(findings)
    
    diagnostic_payload = {
        "node_id": new_leader,
        "hospital": node_states[new_leader]["name"],
        "confidence": round(0.7 + (random.random() * 0.25), 2),
        "baseline": 0.80,
        "diagnosis": f"{findings[0]} (Swarm Consensus)",
        "shap_features": [
            {"feature": "Abnormal Opacity", "value": round(0.2 + random.random() * 0.3, 2)},
            {"feature": "Cardiomegaly Trace", "value": round(random.random() * 0.2, 2)},
            {"feature": "Clinical Note: Fever", "value": round(0.1 + random.random() * 0.2, 2)},
            {"feature": "Vitals: RR > 20", "value": round(0.15 + random.random() * 0.15, 2)},
            {"feature": "Local Edge Bias", "value": round(random.random() * 0.1, 2)},
        ]
    }
    await manager.broadcast("DIAGNOSTIC_CASE", diagnostic_payload)
    
    return {"status": "swapped", "new_leader": new_leader, "term": new_term}

@app.get("/diagnostic_inference")
def run_diagnostic():
    """Simulates real-time inference using the latest federated checkpoint."""
    # Find latest checkpoint
    import glob
    checkpoints = glob.glob("checkpoints/gmis_round_*.npz")
    latest = max(checkpoints, key=os.path.getctime) if checkpoints else "Init"
    
    return {
        "status": "success",
        "model_version": latest,
        "prediction": "Pneumothorax",
        "confidence": 0.892,
        "gradcam_available": True,
        "shap_values": {
            "Heart Rate": 0.15,
            "Temp": 0.22,
            "Respiration": 0.35,
            "BERT Hint": 0.28
        }
    }

@app.get("/nodes")
def get_nodes():
    return node_states

@app.get("/audit/rounds")
def get_audit_rounds(runId: Optional[str] = None, limit: int = 100):
    """Proxies persisted round audit history from the ASP.NET Core audit service."""
    return fetch_audit_rounds(run_id=runId, limit=limit)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
