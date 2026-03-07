import asyncio
import json
import uvicorn
import time
import os
from typing import Dict, List, Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import numpy as np
import base64
import io
from PIL import Image

app = FastAPI(title="AURALIS GMIS API", version="3.0")

# Allow React frontend (localhost:3000) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # For PoC simplicity
    allow_methods=["*"],
    allow_headers=["*"],
)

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
    new_leader: str = None
    round_id: int = None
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

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
