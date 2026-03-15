import requests
import hashlib
import json
from datetime import datetime

HAPI_FHIR_BASE = "http://hapi.fhir.org/baseR4"

# PHI fields that must be stripped before any processing
PHI_FIELDS = [
    'name', 'birthDate', 'address', 'telecom',
    'identifier', 'photo', 'contact', 'communication'
]

def fetch_patient(patient_id: str) -> dict:
    """Fetch a Patient resource from HAPI FHIR test server."""
    resp = requests.get(f"{HAPI_FHIR_BASE}/Patient/{patient_id}")
    resp.raise_for_status()
    return resp.json()

def strip_phi(patient_resource: dict) -> dict:
    """
    Remove all PHI fields and replace with irreversible hash tokens.
    The original patient_id is hashed — no reverse mapping possible.
    """
    stripped = patient_resource.copy()

    # Hash the patient ID — one-way transformation
    raw_id = stripped.get('id', 'unknown')
    hashed_id = hashlib.sha256(f"gmis_salt_{raw_id}".encode()).hexdigest()[:16]
    stripped['id'] = hashed_id

    # Remove PHI fields entirely
    for field in PHI_FIELDS:
        stripped.pop(field, None)

    # Keep only: id (hashed), gender, resourceType
    # Gender kept because it's clinically relevant, not identifying alone
    allowed = {'resourceType', 'id', 'gender'}
    return {k: v for k, v in stripped.items() if k in allowed}

def fetch_observations(patient_id: str) -> list:
    """
    Fetch lab results and vitals (FHIR Observation resources) for a patient.
    Returns list of dicts with code, value, unit.
    """
    resp = requests.get(
        f"{HAPI_FHIR_BASE}/Observation",
        params={'patient': patient_id, '_count': 50}
    )
    resp.raise_for_status()
    bundle = resp.json()

    observations = []
    for entry in bundle.get('entry', []):
        obs = entry.get('resource', {})
        code = obs.get('code', {}).get('coding', [{}])[0].get('display', 'unknown')
        value_qty = obs.get('valueQuantity', {})
        observations.append({
            'code': code,
            'value': value_qty.get('value'),
            'unit': value_qty.get('unit'),
        })
    return observations

def quality_score(patient_resource: dict, observations: list) -> float:
    """
    Score data completeness 0.0-1.0.
    Used to weight a node's gradient contribution in FedAvg.
    """
    score = 0.0
    if patient_resource.get('gender'):  score += 0.3
    if len(observations) >= 5:          score += 0.4
    if len(observations) >= 20:         score += 0.3
    return min(score, 1.0)
