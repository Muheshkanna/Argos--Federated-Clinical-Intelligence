import subprocess
import time
import os
import sys
import threading

# Prefer the Python 3.11 .venv if present (or current venv interpreter), falling back to venv
_venv_311 = os.path.join(".venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(".venv", "bin", "python")
_venv_legacy = os.path.join("venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join("venv", "bin", "python")
python_exe = sys.executable if os.path.exists(_venv_311) and os.path.abspath(sys.executable) == os.path.abspath(_venv_311) else (_venv_311 if os.path.exists(_venv_311) else _venv_legacy)

def stream_output(label, process):
    try:
        for line in iter(process.stdout.readline, ''):
            if line:
                print(f"[{label}] {line.strip()}")
            if process.poll() is not None:
                break
    except Exception as e:
        print(f"[{label}] Log stream error: {e}")
    finally:
        process.stdout.close()

def start_process(label, command, env=None):
    print(f"Starting {label}...")
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    
    proc = subprocess.Popen(
        [python_exe] + command, 
        env=full_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
    # Start a thread to read output
    thread = threading.Thread(target=stream_output, args=(label, proc), daemon=True)
    thread.start()
    return proc

try:
    # 1. Start Flower Server (Aggregator)
    server_proc = start_process("SERVER", ["-m", "server.flower_server"], {"NUM_ROUNDS": os.getenv("NUM_ROUNDS", "5")})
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

    print("\n--- ALL SYSTEMS RUNNING. MONITORING... ---\n")

    while True:
        if server_proc.poll() is not None:
            print("Flower server stopped.")
            break
        time.sleep(1)

except KeyboardInterrupt:
    print("Shutting down...")
finally:
    # Cleanup
    for p in [server_proc, node1_proc, node2_proc, node3_proc]:
        try:
            p.terminate()
        except:
            pass
