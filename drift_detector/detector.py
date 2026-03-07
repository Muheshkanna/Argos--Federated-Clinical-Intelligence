import numpy as np
from scipy.stats import entropy
from typing import Dict, List, Tuple
import httpx   # async HTTP for FastAPI alert posting

DRIFT_THRESHOLD = 0.15   # Tunable per hospital risk tolerance

SPECIALTY_MAP = {
    'Pneumonia':          'pulmonology',
    'Consolidation':      'pulmonology',
    'Effusion':           'cardiology',
    'Cardiomegaly':       'cardiology',
    'Atelectasis':        'pulmonology',
    'Edema':              'cardiology',
    'Emphysema':          'pulmonology',
    'Fibrosis':           'pulmonology',
    'Pneumothorax':       'emergency',
    'Mass':               'oncology',
    'Nodule':             'oncology',
}

def compute_drift_score(local_probs: np.ndarray, global_probs: np.ndarray) -> float:
    """
    KL Divergence: D_KL(local || global)
    
    Measures how much the hospital's local distribution diverges
    from the global model's reference distribution.
    
    Returns: float (0 = identical, higher = more drift)
    """
    # Clip to avoid log(0) — numerical stability
    local_probs = np.clip(local_probs, 1e-10, 1.0)
    global_probs = np.clip(global_probs, 1e-10, 1.0)

    # Normalize to proper probability distributions
    local_probs = local_probs / local_probs.sum()
    global_probs = global_probs / global_probs.sum()

    return float(entropy(local_probs, global_probs))

def identify_drifting_classes(
    local_probs: np.ndarray,
    global_probs: np.ndarray,
    label_names: list
) -> List[Tuple[str, float]]:
    """
    Returns which specific pathology classes are drifting most.
    Used to generate specific clinical alerts (e.g., 'pulmonary consolidation').
    """
    diffs = np.abs(local_probs - global_probs)
    top_indices = np.argsort(diffs)[::-1][:3]   # Top 3 drifting classes
    return [(label_names[i], float(diffs[i])) for i in top_indices]

async def check_and_alert(
    node_id: str,
    local_dist: np.ndarray,
    global_dist: np.ndarray,
    label_names: list,
    alert_endpoint: str = "http://server:8000/drift_alert"
) -> Dict:
    """
    Main drift check function. Called after every federated round per node.
    Returns the drift result and fires an alert if threshold exceeded.
    """
    score = compute_drift_score(local_dist, global_dist)
    drifting_classes = identify_drifting_classes(local_dist, global_dist, label_names)

    result = {
        'node_id':          node_id,
        'drift_score':      score,
        'threshold':        DRIFT_THRESHOLD,
        'alert_triggered':  score > DRIFT_THRESHOLD,
        'drifting_classes': drifting_classes,
    }

    if score > DRIFT_THRESHOLD:
        # Determine specialty from top drifting class
        top_class = drifting_classes[0][0]
        specialty = SPECIALTY_MAP.get(top_class, 'general')
        severity = 'CRITICAL' if score > 0.3 else 'HIGH'

        alert_payload = {
            **result,
            'specialty': specialty,
            'severity':  severity,
            'message':   (
                f"DRIFT ALERT — {node_id} — "
                f"{top_class} pattern diverging from global baseline. "
                f"Score: {score:.3f}. Recommend immediate specialist review."
            )
        }

        # Fire the alert to FastAPI — dashboard receives it via WebSocket
        try:
            async with httpx.AsyncClient() as client:
                await client.post(alert_endpoint, json=alert_payload)
        except Exception as e:
            print(f"[DRIFT ERROR] Failed to post alert: {e}")

        print(f"[DRIFT ALERT] {node_id} | Score: {score:.3f} | {specialty} | {severity}")

    return result
