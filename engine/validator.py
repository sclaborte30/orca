"""Validator — structured output contract validation.

Validates worker results against the common ORCA result contract:

{
  "task_id": "", "agent_id": "", "status": "", "summary": "",
  "artifacts": [], "evidence": [], "assumptions": [], "limitations": [],
  "errors": [], "validation": {"status": "", "checks": []},
  "resource_usage": {"model": null, "tokens": null, "duration_seconds": null},
  "recommended_next_action": ""
}

Invalid or incomplete responses are NOT treated as successful.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

REQUIRED_FIELDS = ["task_id", "agent_id", "status", "summary"]
LIST_FIELDS = ["artifacts", "evidence", "assumptions", "limitations", "errors"]
VALID_STATUSES = ["COMPLETED", "FAILED", "BLOCKED", "PENDING", "INTERRUPTED", "CANCELLED"]


def validate_result_contract(result: Dict[str, Any]) -> List[str]:
    """Return list of contract violations (empty = valid)."""
    errors = []
    if not isinstance(result, dict):
        return ["result is not a dict"]
    for f in REQUIRED_FIELDS:
        if f not in result or not result[f]:
            errors.append(f"missing required field: {f}")
    for f in LIST_FIELDS:
        v = result.get(f)
        if v is None:
            continue  # treated as empty
        if not isinstance(v, list):
            errors.append(f"field {f} must be a list")
    status = result.get("status")
    if status and status not in VALID_STATUSES:
        errors.append(f"status '{status}' not in {VALID_STATUSES}")
    val = result.get("validation")
    if val is not None:
        if not isinstance(val, dict) or "status" not in val:
            errors.append("validation must be an object with a 'status' key")
    ru = result.get("resource_usage")
    if ru is not None and not isinstance(ru, dict):
        errors.append("resource_usage must be an object or null")
    return errors


def is_success(result: Dict[str, Any]) -> bool:
    """A result is successful only if the contract validates, status is
    COMPLETED, and no errors are reported."""
    contract_errors = validate_result_contract(result)
    return (
        not contract_errors
        and result.get("status") == "COMPLETED"
        and not result.get("errors")
    )


def verify_artifacts(artifacts: List[str]) -> List[str]:
    """Check that each artifact path exists on disk."""
    missing = []
    for a in artifacts or []:
        p = Path(a)
        if not p.exists():
            missing.append(str(a))
    return missing


def validate_deliverable(result: Dict[str, Any],
                         acceptance_criteria: Optional[List[str]] = None) -> Dict[str, Any]:
    """Full deliverable validation: contract + artifacts + criteria."""
    checks: List[Dict[str, Any]] = []
    contract_errors = validate_result_contract(result)
    checks.append({"check": "contract", "passed": not contract_errors,
                   "details": contract_errors})
    missing = verify_artifacts(result.get("artifacts", []))
    checks.append({"check": "artifacts_exist", "passed": not missing,
                   "details": missing})
    if acceptance_criteria:
        # Criteria must be explicitly acknowledged; real semantic checks
        # are performed by the reviewing agent.
        checks.append({"check": "acceptance_criteria_listed", "passed": True,
                       "details": acceptance_criteria})
    ok = all(c["passed"] for c in checks)
    return {"status": "passed" if ok else "failed", "checks": checks}
