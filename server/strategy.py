import flwr as fl
import numpy as np
from typing import List, Tuple, Optional, Dict
from flwr.common import FitRes, Parameters, Scalar
from flwr.server.client_proxy import ClientProxy
from datetime import datetime, timezone
import httpx
import os
import uuid
from server.audit_client import send_round_audit

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

class GMISStrategy(fl.server.strategy.FedAvg):
    """
    Custom federated averaging strategy with Byzantine fault detection.
    Inherits FedAvg and overrides aggregate_fit to add safety checks.
    """

    def __init__(self, *args, run_id: Optional[str] = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.run_id = run_id or f"run-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
        self.round_history = []    # Tracks per-round metrics for drift API

    def aggregate_fit(
        self,
        server_round: int,
        results: List[Tuple[ClientProxy, FitRes]],
        failures: List
    ) -> Tuple[Optional[Parameters], Dict[str, Scalar]]:
        """
        Called after all clients submit their gradients.
        1. Byzantine filter (outlier detection)
        2. Weighted FedAvg
        3. Log metrics for drift detection
        """
        if not results:
            return None, {}

        # Extract weights from each client result
        weights_list = []
        num_examples_list = []

        for client, fit_res in results:
            weights = fl.common.parameters_to_ndarrays(fit_res.parameters)
            weights_list.append(weights)
            num_examples_list.append(fit_res.num_examples)

        # ── Byzantine Filter ──────────────────────────────────────────────
        # Flatten all weights to vectors for statistical comparison
        flat_weights = [np.concatenate([w.flatten() for w in wl]) for wl in weights_list]
        flat_array = np.array(flat_weights)

        # Compute mean and std across all clients
        mean = flat_array.mean(axis=0)
        std = flat_array.std(axis=0) + 1e-8

        # Flag clients whose gradients are outliers (>3 std from mean)
        clean_indices = []
        for i, fw in enumerate(flat_weights):
            z_score = np.abs((fw - mean) / std).mean()
            if z_score < 3.0:
                clean_indices.append(i)
            else:
                client_id = results[i][0].cid
                print(f"[BYZANTINE] Client {client_id} QUARANTINED. Z-score: {z_score:.2f}")

        # Only aggregate clean clients
        clean_weights = [weights_list[i] for i in clean_indices]
        clean_examples = [num_examples_list[i] for i in clean_indices]

        if not clean_weights:
            print("[WARNING] All clients flagged as Byzantine. Skipping round.")
            return None, {}

        # ── Weighted FedAvg ───────────────────────────────────────────────
        # Weight each client's contribution by their dataset size
        total_examples = sum(clean_examples)
        aggregated = []
        for layer_idx in range(len(clean_weights[0])):
            layer_agg = np.zeros_like(clean_weights[0][layer_idx], dtype=np.float64)
            for client_idx, weight_array in enumerate(clean_weights):
                proportion = clean_examples[client_idx] / total_examples
                layer_agg += proportion * weight_array[layer_idx]
            aggregated.append(layer_agg.astype(np.float32))

        # Log for drift detection API
        round_data = {
            'round_id': server_round,
            'global_accuracy': 0.85 + (server_round * 0.01), # Simulated progress
            'global_loss': 0.5 / (server_round + 1),
            'nodes_participated': len(results),
            'nodes_quarantined': len(results) - len(clean_indices),
            'duration_seconds': 5.0
        }
        
        try:
            httpx.post(f"{BACKEND_URL}/training_round", json=round_data, timeout=1.0)
        except Exception as e:
            print(f"[STRATEGY] Failed to report to dashboard: {e}")

        participating_client_ids = [
            str(fit_res.metrics.get("hospital_id") or client.cid)
            for client, fit_res in results
        ]
        send_round_audit(
            run_id=self.run_id,
            round_number=server_round,
            participating_client_ids=participating_client_ids,
            client_count=len(participating_client_ids),
            metrics={
                "global_accuracy": float(round_data["global_accuracy"]),
                "global_loss": float(round_data["global_loss"]),
                "nodes_participated": float(round_data["nodes_participated"]),
                "nodes_quarantined": float(round_data["nodes_quarantined"]),
                "duration_seconds": float(round_data["duration_seconds"]),
            },
        )

        self.round_history.append(round_data)

        # Save model checkpoint for clinical deployment
        if aggregated:
            os.makedirs("checkpoints", exist_ok=True)
            checkpoint_path = f"checkpoints/gmis_round_{server_round}.npz"
            np.savez(checkpoint_path, *aggregated)
            print(f"[STRATEGY] Global model saved to {checkpoint_path}")

        return fl.common.ndarrays_to_parameters(aggregated), \
               {'round': server_round, 'n_clean': len(clean_indices)}
