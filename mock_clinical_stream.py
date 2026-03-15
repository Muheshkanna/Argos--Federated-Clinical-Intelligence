import httpx
import time
import random
import os

BACKEND_URL = "http://localhost:8000"

print("Starting Mock Clinical Stream for Presentation Scene 2/3...")

nodes = ["node_1", "node_2", "node_3", "node_4", "node_5"]

for r in range(1, 11):
    print(f"--- Faking Federated Round {r} ---")
    
    # Simulate nodes submitting gradients
    for node in nodes:
        try:
            httpx.post(f"{BACKEND_URL}/raft_event", json={
                "event_type": "gradient_submitted",
                "node_id": node,
                "term": 1,
                "round_id": r
            })
            time.sleep(0.5)
        except:
            pass
            
    # Simulate round completion
    round_data = {
        "round_id": r,
        "global_accuracy": 0.70 + (r * 0.02) + (random.random() * 0.01),
        "global_loss": 0.8 - (r * 0.05),
        "nodes_participated": 5,
        "nodes_quarantined": 0,
        "duration_seconds": 3.5
    }
    
    try:
        httpx.post(f"{BACKEND_URL}/training_round", json=round_data)
        print(f"Round {r} complete. Accuracy: {round_data['global_accuracy']:.4f}")
    except:
        pass
        
    # Simulate model checkpoint creation
    os.makedirs("checkpoints", exist_ok=True)
    with open(f"checkpoints/gmis_round_{r}.npz", "wb") as f:
        f.write(b"Mock federated parameters")

    # Occasionally trigger a leadership failure to show Raft failover
    if r == 3:
        print("SIMULATING LEADER FAILURE (Node 1)...")
        try:
            httpx.post(f"{BACKEND_URL}/raft_event", json={
                "event_type": "leader_failure",
                "node_id": "node_1",
                "term": 1
            })
            time.sleep(1)
            httpx.post(f"{BACKEND_URL}/raft_event", json={
                "event_type": "election_complete",
                "node_id": "node_2",
                "new_leader": "node_2",
                "term": 2
            })
            print("NEW LEADER ELECTED: Node 2")
        except:
            pass
            
    # Occasionally trigger a drift alert
    if r == 6:
        print("Triggering Nairobi Drift Alert...")
        try:
            httpx.post(f"{BACKEND_URL}/drift_alert", json={
                "node_id": "node_3",
                "drift_score": 0.17,
                "threshold": 0.15,
                "alert_triggered": True,
                "drifting_classes": [["Pneumonia", 0.08], ["Consolidation", 0.05]],
                "specialty": "Pulmonology",
                "severity": "CRITICAL",
                "message": "Nairobi Regional Hospital: Rapid distribution shift in Pneumonia findings."
            })
        except:
            pass

    time.sleep(2)

print("Demo stream complete.")
