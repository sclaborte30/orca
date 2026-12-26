"""Router — OmniRoute catalog integration with strict free-tier model policy.

Reads OMNIROUTE_API_KEY from ~/.hermes/.env, fetches the model catalog from
http://127.0.0.1:20128/v1/models, and classifies models into a capability
matrix. Enforces strict free-tier operation: only models tagged ':free'
or with an explicit free policy are allowed for inference.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
import urllib.error
from pathlib import Path
from typing import Any, Dict, List, Optional

HERMES_HOME = os.environ.get("HERMES_HOME") or str(Path.home() / ".hermes")
OMNIROUTE_BASE = "http://127.0.0.1:20128/v1"
ENV_PATH = Path(HERMES_HOME) / ".env"

# Capability classification rules: match model id patterns
CAPABILITY_RULES = {
    "general_reasoning": [r"reasoning", r"thinking", r"smart", r"r1"],
    "advanced_reasoning": [r"ultra", r"max", r"pro", r"opus"],
    "coding": [r"coder", r"coding", r"code", r"devstral", r"codestral"],
    "research": [r"research", r"sonar", r"deep.?research"],
    "data_analysis": [r"qwen.*math", r"deepseek.*math", r"analysis"],
    "tool_calling": [r"toolcall", r"function.?call", r"agent"],
    "structured_output": [r"json", r"structured"],
    "long_context": [r"long", r"1m", r"2m", r"million"],
    "vision": [r"vl", r"vision", r"image", r"omni"],
    "lightweight_extraction": [r"flash", r"lite", r"mini", r"nano", r"small"],
}

FREE_TAG = re.compile(r"(:free$|(^|/)free[-/]|hermes-auto-free|auto/best-free)", re.I)
PAID_SUSPECT = re.compile(r"(:pro$|/pro/|-pro$)", re.I)


def load_api_key() -> Optional[str]:
    """Read OMNIROUTE_API_KEY from ~/.hermes/.env without printing it."""
    if not ENV_PATH.exists():
        return None
    for line in ENV_PATH.read_text().splitlines():
        if line.startswith("OMNIROUTE_API_KEY="):
            return line.split("=", 1)[1].strip()
    return None


def fetch_catalog(timeout: int = 10) -> List[Dict[str, Any]]:
    """Fetch the live OmniRoute model catalog (list of model dicts)."""
    key = load_api_key()
    if not key:
        raise RuntimeError("OMNIROUTE_API_KEY not found in ~/.hermes/.env")
    req = urllib.request.Request(
        OMNIROUTE_BASE + "/models",
        headers={"Authorization": "Bearer " + key},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.load(resp)
    return data.get("data", [])


def classify_capabilities(model_id: str, meta: Dict[str, Any]) -> List[str]:
    """Classify a model id into capability buckets."""
    caps = []
    for cap, patterns in CAPABILITY_RULES.items():
        for p in patterns:
            if re.search(p, model_id, re.I):
                caps.append(cap)
                break
    # Use catalog metadata where available
    c = (meta.get("capabilities") or {})
    if c.get("tool_calling") and "tool_calling" not in caps:
        caps.append("tool_calling")
    if c.get("reasoning") and "general_reasoning" not in caps:
        caps.append("general_reasoning")
    if "image" in (meta.get("input_modalities") or []):
        if "vision" not in caps:
            caps.append("vision")
    return caps


def is_free_tier(model_id: str) -> bool:
    """Strict free-tier check: only explicitly free-tagged models pass."""
    return bool(FREE_TAG.search(model_id))


def build_capability_matrix(models: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """Build a verified capability matrix from the live catalog.

    Returns {capability: [model_ids]} for free-tier models only.
    """
    matrix: Dict[str, List[str]] = {cap: [] for cap in CAPABILITY_RULES}
    for m in models:
        mid = m["id"]
        if not is_free_tier(mid):
            continue
        for cap in classify_capabilities(mid, m):
            matrix[cap].append(mid)
    return matrix


def build_free_policy(models: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build the strict free-tier routing policy.

    A model appearing in the catalog does not prove upstream usage is free;
    only ':free'-tagged models (or gateway auto-free aliases) are admitted.
    """
    free_models = [m["id"] for m in models if is_free_tier(m["id"])]
    return {
        "strict_free_tier": True,
        "allowed_models": free_models,
        "denied_count": len(models) - len(free_models),
        "total_catalog": len(models),
        "paid_fallback": False,
        "note": "Models not tagged ':free' are excluded from inference under strict free-tier policy.",
    }


def select_model(task_type: str, models: Optional[List[Dict[str, Any]]] = None,
                 strict_free: bool = True) -> Optional[str]:
    """Select the minimum sufficient free-tier model for a task type."""
    if models is None:
        models = fetch_catalog()
    matrix = build_capability_matrix(models)
    cap_key = task_type if task_type in matrix else None
    if cap_key and matrix[cap_key]:
        return matrix[cap_key][0]
    # Fallback: generic free model
    generic = [m["id"] for m in models if is_free_tier(m["id"])]
    return generic[0] if generic else None


def check_live_inference(model_id: str, prompt: str = "ping") -> Dict[str, Any]:
    """Verify live inference on a model (not just connectivity)."""
    key = load_api_key()
    if not key:
        return {"ok": False, "error": "missing OMNIROUTE_API_KEY"}
    body = json.dumps({
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 8,
    }).encode()
    req = urllib.request.Request(
        OMNIROUTE_BASE + "/chat/completions",
        data=body,
        headers={"Authorization": "Bearer " + key,
                 "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
        content = data["choices"][0]["message"].get("content", "")
        return {"ok": True, "model": model_id, "sample": content[:80]}
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": f"HTTP {e.code}", "model": model_id}
    except Exception as e:
        return {"ok": False, "error": str(e), "model": model_id}


if __name__ == "__main__":
    models = fetch_catalog()
    print(f"catalog: {len(models)} models")
    policy = build_free_policy(models)
    print(f"free-tier allowed: {len(policy['allowed_models'])} / {policy['total_catalog']}")
    matrix = build_capability_matrix(models)
    for cap, ids in matrix.items():
        print(f"  {cap}: {len(ids)}")
    # Live inference check on the default free model
    default = "kilocode/openrouter/free"
    if default in policy["allowed_models"]:
        print("live check:", check_live_inference(default))
