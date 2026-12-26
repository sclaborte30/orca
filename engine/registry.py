"""Registry loader with schema validation (stdlib-only)."""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent  # ~/.hermes/orca
REGISTRY = HERE / "registry" / "agents.json"

LIFECYCLE = ["PLANNED", "REGISTERED", "TESTING", "ACTIVE", "DEGRADED", "DISABLED", "RETIRED"]

# Field requirements: (required?, type)
FIELDS = {
    "id": (True, str),
    "registry_id": (True, str),
    "name": (True, str),
    "version": (True, str),
    "description": (True, str),
    "status": (True, str),
    "agent_type": (True, str),
    "capabilities": (True, list),
    "supported_tasks": (True, list),
    "model_policy": (True, str),
    "resource_limits": (True, dict),
    "permission_level": (True, str),
    "dependencies": (True, list),
    "input_schema": (True, dict),
    "output_schema": (True, dict),
    "acceptance_criteria": (True, list),
    "last_validation_date": (False, str),  # optional
}


def validate_agent(record: dict) -> list:
    """Return list of validation errors (empty = valid)."""
    errors = []
    for key, (req, typ) in FIELDS.items():
        if req and key not in record:
            errors.append(f"missing field: {key}")
        elif key in record and record.get(key) is not None and not isinstance(record.get(key), typ):
            errors.append(f"field {key}: expected {typ.__name__}")
    if record.get("status") not in LIFECYCLE:
        errors.append(f"status '{record.get('status')}' not in {LIFECYCLE}")
    if record.get("version") and not re.match(r"^\d+\.\d+\.\d+$", str(record["version"])):
        errors.append("version must be semver X.Y.Z")
    return errors


def load_registry(path: Path = REGISTRY) -> dict:
    data = json.loads(Path(path).read_text())
    agents = data.get("agents", {})
    all_errors = {}
    for aid, rec in agents.items():
        errs = validate_agent(rec)
        if errs:
            all_errors[aid] = errs
    if all_errors:
        raise ValueError(f"registry validation failed: {all_errors}")
    return data


if __name__ == "__main__":
    reg = load_registry()
    print(f"OK: {len(reg['agents'])} agent(s) valid")
    for aid, rec in reg["agents"].items():
        print(f"  {aid} ({rec['registry_id']}) status={rec['status']}")
