from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

DEFAULT_AUDIT_SERVICE_URL = "http://localhost:8090"
AUDIT_TIMEOUT_SECONDS = 1.5


def load_local_env() -> None:
    """
    Load KEY=VALUE pairs from a local .env file into os.environ if not already set.
    Allows plain Python runs (`python -m server.flower_server`, `uvicorn`, `launch_all.py`)
    to pick up AUDIT_SERVICE_URL and AUDIT_API_KEY without an external runner.
    """
    search_roots = [Path.cwd(), Path(__file__).resolve().parent.parent]
    for root in search_roots:
        env_path = root / ".env"
        if not env_path.is_file():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and not os.environ.get(key):
                    os.environ[key] = value
            return
        except Exception as exc:
            print(f"[AUDIT] Could not read .env file: {exc}")
            return


def _get_audit_url() -> str:
    load_local_env()
    return (os.getenv("AUDIT_SERVICE_URL") or DEFAULT_AUDIT_SERVICE_URL).rstrip("/")


def _get_api_key() -> str:
    load_local_env()
    return os.getenv("AUDIT_API_KEY", "").strip()


def send_round_audit(
    run_id: str,
    round_number: int,
    participating_client_ids: List[str],
    client_count: int,
    metrics: Dict[str, float],
    timestamp_utc: Optional[str] = None,
    timeout: float = AUDIT_TIMEOUT_SECONDS,
) -> bool:
    """
    Send one aggregated training round summary to the ASP.NET Core audit service.
    Uses a short timeout and catches all exceptions so training never stalls or fails.
    """
    audit_url = _get_audit_url()
    api_key = _get_api_key()
    if not api_key:
        print("[AUDIT] AUDIT_API_KEY is not set; skipping audit service post.")
        return False

    payload = {
        "runId": run_id,
        "roundNumber": int(round_number),
        "participatingClientIds": [str(cid) for cid in participating_client_ids],
        "clientCount": int(client_count),
        "metrics": {str(k): float(v) for k, v in metrics.items()},
        "timestampUtc": timestamp_utc or datetime.now(timezone.utc).isoformat(),
    }

    try:
        response = httpx.post(
            f"{audit_url}/api/rounds",
            json=payload,
            headers={"X-Api-Key": api_key},
            timeout=timeout,
        )
        if response.status_code in (200, 201):
            print(f"[AUDIT] Recorded round {round_number} for run {run_id} (status={response.status_code}).")
            return True
        print(f"[AUDIT] Audit service returned status {response.status_code} for round {round_number}.")
        return False
    except Exception as exc:
        print(f"[AUDIT] Failed to send round {round_number} audit: {exc}")
        return False


def fetch_audit_rounds(
    run_id: Optional[str] = None,
    limit: int = 100,
    timeout: float = AUDIT_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """
    Read persisted round audit records from the ASP.NET Core audit service.
    Returns a structured fallback dict if the audit service is offline or failing.
    """
    audit_url = _get_audit_url()
    params: Dict[str, Any] = {"limit": limit}
    if run_id:
        params["runId"] = run_id

    try:
        response = httpx.get(
            f"{audit_url}/api/rounds",
            params=params,
            timeout=timeout,
        )
        response.raise_for_status()
        return {
            "available": True,
            "rounds": response.json(),
            "error": None,
        }
    except Exception as exc:
        return {
            "available": False,
            "rounds": [],
            "error": str(exc),
        }
