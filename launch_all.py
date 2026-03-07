import subprocess
import time
import os
import sys

# Ensure we use the venv python
python_exe = os.path.join("venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join("venv", "bin", "python")

def start_process(label, command, env=None):
    print(f"Starting {label}...")
    # Merge current environment with custom ones
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    
    return subprocess.Popen(
        [python_exe] + command, 
        env=full_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

try:
    # 1. Start Flower Server (Aggregator)
    server_proc = start_process("FLOWER SERVER", ["-m", "server.flower_server"], {"NUM_ROUNDS": "5"})
    time.sleep(10) # Wait for server to bind

    # 2. Start Hospital Node 1
    node1_env = {
        "NODE_ID": "node_1",
        "HOSPITAL_ID": "hospital_1",
        "SELF_ADDR": "localhost:4321",
        "PEER_ADDRS": "localhost:4322,localhost:4323",
        "FLOWER_SERVER": "localhost:8080"
    }
    node1_proc = start_process("NODE 1", ["-m", "client.run_node"], node1_env)

    # 3. Start Hospital Node 2
    node2_env = {
        "NODE_ID": "node_2",
        "HOSPITAL_ID": "hospital_2",
        "SELF_ADDR": "localhost:4322",
        "PEER_ADDRS": "localhost:4321,localhost:4323",
        "FLOWER_SERVER": "localhost:8080"
    }
    node2_proc = start_process("NODE 2", ["-m", "client.run_node"], node2_env)

    # 4. Start Hospital Node 3
    node3_env = {
        "NODE_ID": "node_3",
        "HOSPITAL_ID": "hospital_3",
        "SELF_ADDR": "localhost:4323",
        "PEER_ADDRS": "localhost:4321,localhost:4322",
        "FLOWER_SERVER": "localhost:8080"
    }
    node3_proc = start_process("NODE 3", ["-m", "client.run_node"], node3_env)

    print("\n--- ALL SYSTEMS RUNNING. PIPING OUTPUT ---\n")

    # Monitor output
    while True:
        # Check if processes are alive
        if server_proc.poll() is not None:
            print("Flower server stopped.")
            break
            
        # Optional: Print small chunks of logs to standard out
        line = server_proc.stdout.readline()
        if line:
            print(f"[SERVER] {line.strip()}")
            
        line1 = node1_proc.stdout.readline()
        if line1:
            print(f"[NODE 1] {line1.strip()}")

        line2 = node2_proc.stdout.readline()
        if line2:
            print(f"[NODE 2] {line2.strip()}")

        line3 = node3_proc.stdout.readline()
        if line3:
            print(f"[NODE 3] {line3.strip()}")

except KeyboardInterrupt:
    print("Shutting down...")
    server_proc.terminate()
    node1_proc.terminate()
    node2_proc.terminate()
    node3_proc.terminate()
except Exception as e:
    print(f"Error: {e}")
