import numpy as np
import sys

# NumPy 2.0 Compatibility Patch
if not hasattr(np, "float_"):
    np.float_ = np.float64
if not hasattr(np, "int_"):
    np.int_ = np.int64
if not hasattr(np, "bool_"):
    np.bool_ = np.bool

import os
import threading
import time
from raft_leader.leader_node import start_raft_node
from client.client import HospitalClient
import flwr as fl

# Entry point for a hospital node
def main():
    node_id = os.getenv("NODE_ID", "node_1")
    hospital_id = os.getenv("HOSPITAL_ID", "hospital_1")
    raft_port = int(os.getenv("SELF_ADDR", "localhost:4321").split(":")[1])
    peer_addrs = os.getenv("PEER_ADDRS", "").split(",")
    peer_ports = [p.split(":")[1] for p in peer_addrs if ":" in p]
    
    # Locally generated synthetic data for PoC
    csv_path = "data/xray.csv"
    image_dir = "data/images"

    print(f"[{node_id}] Initializing Raft Node on port {raft_port}...")
    raft_node = start_raft_node(raft_port, peer_ports, node_id)
    
    # Background thread for Raft election loop
    threading.Thread(target=raft_node.run_leader_loop, daemon=True).start()
    
    time.sleep(5) # Let Raft stabilize
    
    print(f"[{node_id}] Connecting to Flower Server at {os.getenv('FLOWER_SERVER', 'localhost:8080')}...")
    client = HospitalClient(hospital_id, csv_path, image_dir)
    fl.client.start_numpy_client(server_address=os.getenv("FLOWER_SERVER", "localhost:8080"), client=client)

if __name__ == "__main__":
    main()
