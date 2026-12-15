from pysyncobj import SyncObj, replicated
from pysyncobj.batteries import ReplDict, ReplList
import numpy as np
import asyncio
import time
import httpx
import os

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

class GMISLeaderNode(SyncObj):
    """
    Raft-replicated node. Every hospital node runs this.
    
    pysyncobj handles:
      - Leader election via Raft protocol
      - Heartbeat broadcasting (every 500ms)
      - Timeout detection (1500ms = start election)
      - Vote collection and majority logic
      - Log replication across all nodes
    
    We add on top:
      - Gradient storage and aggregation
      - Mid-round recovery cache
      - Stake-weighted voting
      - Contribution Health Score computation
    """

    def __init__(self, self_addr: str, partner_addrs: list, node_id: str):
        super().__init__(self_addr, partner_addrs)
        self.node_id = node_id
        self._round_gradients    = ReplDict()
        self._contribution_scores = ReplDict()
        self._round_status       = ReplDict()
        self._cached_gradients = {}
        self._current_round    = 0
        self._last_leader_state = False

    # ── @replicated: these methods run on ALL nodes via Raft log replication ──

    @replicated
    def submit_gradient(self, node_id: str, gradient_bytes: bytes, round_id: int):
        """
        A node submits its gradient for the current round.
        @replicated ensures this is logged to ALL nodes atomically.
        So even if the leader dies, other nodes have the record.
        """
        key = f"{round_id}:{node_id}"
        self._round_gradients[key] = gradient_bytes

        # Also cache it locally for mid-round recovery
        self._cached_gradients[node_id] = (gradient_bytes, round_id)

    @replicated
    def update_contribution_score(self, node_id: str, score: float):
        """Updates a node's Contribution Health Score (stake weight)."""
        self._contribution_scores[node_id] = score

    @replicated
    def mark_round_complete(self, round_id: int):
        self._round_status[round_id] = 'complete'

    # ── Leader-only operations ────────────────────────────────────────────────

    def isNodeLeader(self) -> bool:
        """Compatibility wrapper for pysyncobj's _isLeader()."""
        return bool(self._isLeader())

    def getTerm(self) -> int:
        """Compatibility wrapper for pysyncobj's _getTerm()."""
        return int(self._getTerm())

    def aggregate_round(self, round_id: int, expected_nodes: list) -> np.ndarray:
        """
        CALLED ONLY BY THE CURRENT RAFT LEADER.
        Aggregates gradients from all nodes using stake-weighted FedAvg.
        """
        if not self.isNodeLeader():
            raise RuntimeError("Only the Raft leader can aggregate rounds.")

        # Collect available gradients
        gradients = []
        weights = []

        for node_id in expected_nodes:
            key = f"{round_id}:{node_id}"
            if key in self._round_gradients:
                grad_bytes = self._round_gradients[key]
                grad = np.frombuffer(grad_bytes, dtype=np.float32)
                gradients.append(grad)

                # Get stake weight (defaults to 1.0 for new nodes)
                stake = self._contribution_scores.get(node_id, 1.0)
                weights.append(stake)

        if len(gradients) < len(expected_nodes) // 2 + 1:
            return None   # Not enough gradients for a majority

        # Stake-weighted FedAvg
        weights = np.array(weights)
        weights = weights / weights.sum()   # Normalize to sum=1
        aggregated = np.average(gradients, axis=0, weights=weights)
        return aggregated

    def recover_round(self, round_id: int):
        """
        MID-ROUND RECOVERY — the key innovation.
        
        Called by the NEW leader immediately after winning election,
        if the previous leader failed during an active round.
        
        Collects cached gradients from all surviving nodes to complete
        the interrupted round without restarting it.
        """
        print(f"[RECOVERY] Initiating mid-round recovery for round {round_id}")
        recovered = 0

        for node_id, (grad_bytes, cached_round) in self._cached_gradients.items():
            if cached_round == round_id:
                # Re-submit the cached gradient to the replicated log
                self.submit_gradient(node_id, grad_bytes, round_id)
                recovered += 1
                print(f"[RECOVERY] Recovered gradient from {node_id}")

        print(f"[RECOVERY] Round {round_id}: {recovered} gradients recovered from cache")
        return recovered

    def run_leader_loop(self):
        """Monitors and reports leadership state."""
        self._last_leader_state = False
        while True:
            current_leader = self.isNodeLeader()
            if current_leader != self._last_leader_state:
                print(f"[{self.node_id}] Leadership changed: {current_leader}")
                try:
                    event_type = "election_complete" if current_leader else "leader_failure"
                    httpx.post(f"{BACKEND_URL}/raft_event", json={
                        "event_type": event_type,
                        "node_id": self.node_id,
                        "term": self.getTerm(),
                        "new_leader": self.node_id if current_leader else None
                    }, timeout=1.0)
                except Exception:
                    pass
                
                self._last_leader_state = current_leader
            time.sleep(2.0)

def start_raft_node(self_port: int, peer_ports: list, node_id: str):
    """Factory for nodes."""
    self_addr = f"localhost:{self_port}"
    partner_addrs = [f"localhost:{p}" for p in peer_ports]
    return GMISLeaderNode(self_addr, partner_addrs, node_id)
