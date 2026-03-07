import os
import threading
import time
from raft_leader.node import start_raft_node
from client.client import start_client

def run():
    hospital_id = os.getenv("HOSPITAL_ID", "hospital_1")
    raft_port = int(os.getenv("RAFT_PORT", 5001))
    peers_str = os.getenv("RAFT_PEERS", "")
    server_addr = os.getenv("SERVER_ADDR", "server:8080")
    
    peers = [addr.split(":")[1] for addr in peers_str.split(",") if ":" in addr]
    
    print(f"[{hospital_id}] Initializing Argos Node...")
    
    # Start Layer 5: Raft Leader Election (Background Thread)
    raft_node = start_raft_node(raft_port, peers, hospital_id)
    raft_thread = threading.Thread(target=raft_node.run_election_loop, daemon=True)
    raft_thread.start()
    
    # Wait for Raft to stabilize
    time.sleep(5)
    
    # Start Layer 3: Federated Training Client
    print(f"[{hospital_id}] Connecting to Federated Aggregator at {server_addr}...")
    start_client(hospital_id, "/data/xray.csv", "/data/images", server_address=server_addr)

if __name__ == "__main__":
    run()
