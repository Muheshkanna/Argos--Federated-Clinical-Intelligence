import numpy as np
from scipy.stats import entropy

def compute_contribution_score(
    node_gradient:   np.ndarray,
    peer_gradients:  list,          # List of other nodes' gradients this round
    local_dist:      np.ndarray,    # Node's label distribution
    global_dist:     np.ndarray,    # Global model's label distribution
    uptime_history:  list,          # List of bools: True = was online for that round
) -> float:
    """
    Contribution Health Score — determines a node's voting weight in leader elections.
    
    Three components:
      40% — Gradient Quality: how close to peer gradients (outliers score lower)
      35% — Drift Stability:  low drift = reliable population = higher score
      25% — Uptime:           nodes that frequently drop out score lower
    
    Returns: float 0.0-1.0
    """

    # ── Component 1: Gradient Quality (40%) ──────────────────────────────────
    if peer_gradients:
        peer_mean = np.mean(peer_gradients, axis=0)
        # Cosine similarity: 1.0 = identical direction, -1.0 = opposite
        cos_sim = np.dot(node_gradient, peer_mean) / (
            np.linalg.norm(node_gradient) * np.linalg.norm(peer_mean) + 1e-8
        )
        # Scale to 0-1 (cosine similarity is -1 to 1)
        gradient_quality = (cos_sim + 1) / 2
    else:
        gradient_quality = 0.5   # No peers to compare against

    # ── Component 2: Drift Stability (35%) ───────────────────────────────────
    local_dist  = np.clip(local_dist,  1e-10, 1.0)
    global_dist = np.clip(global_dist, 1e-10, 1.0)
    local_dist  = local_dist / local_dist.sum()
    global_dist = global_dist / global_dist.sum()

    kl_div = float(entropy(local_dist, global_dist))
    # Low drift = high stability score. Clamp at max KL of 1.0
    drift_stability = max(0.0, 1.0 - min(kl_div, 1.0))

    # ── Component 3: Uptime Consistency (25%) ────────────────────────────────
    if uptime_history:
        # Rolling window of last 10 rounds
        recent = uptime_history[-10:]
        uptime_score = sum(recent) / len(recent)
    else:
        uptime_score = 1.0   # New node gets benefit of the doubt

    # ── Weighted Combination ─────────────────────────────────────────────────
    score = (
        0.40 * gradient_quality +
        0.35 * drift_stability  +
        0.25 * uptime_score
    )

    return float(np.clip(score, 0.0, 1.0))
