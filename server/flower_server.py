import numpy as np
import sys

# NumPy 2.0 Compatibility Patch
if not hasattr(np, "float_"):
    np.float_ = np.float64
if not hasattr(np, "int_"):
    np.int_ = np.int64
if not hasattr(np, "bool_"):
    np.bool_ = np.bool

from datetime import datetime, timezone
import flwr as fl
import os
import uuid
from server.strategy import GMISStrategy

def main():
    # Flower server starts on port 8080 by default
    num_rounds = int(os.getenv("NUM_ROUNDS", 50))
    backend_url = os.getenv("BACKEND_URL", "http://fastapi_backend:8000")
    run_id = os.getenv("ARGOS_RUN_ID") or f"run-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
    
    # Custom strategy with Byzantine resilience and quality weighting
    strategy = GMISStrategy(
        min_fit_clients=2,
        min_available_clients=3,
        run_id=run_id,
        # In a real setup, connect this to the FastAPI backend for drift logging
    )

    print(f"[FLOWER] Starting Federated Aggregator on port 8080 (run_id={run_id})...")
    fl.server.start_server(
        server_address="0.0.0.0:8080",
        config=fl.server.ServerConfig(num_rounds=num_rounds),
        strategy=strategy,
    )

if __name__ == "__main__":
    main()
