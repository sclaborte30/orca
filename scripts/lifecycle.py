#!/usr/bin/env python3
"""ORCA Agent Lifecycle Manager — activate, inspect, disable agents like an OS.

States: PLANNED -> REGISTERED -> TESTING -> ACTIVE -> DEGRADED -> DISABLED -> RETIRED

Usage:
  python3 scripts/lifecycle.py list
  python3 scripts/lifecycle.py activate FORGE
  python3 scripts/lifecycle.py disable FORGE
  python3 scripts/lifecycle.py status FORGE
  python3 scripts/lifecycle.py verify-all
"""
import json, os, sys, datetime

ORCA_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ORCA_DIR, "registry", "agents.json")
AGENTS_DIR = os.path.join(ORCA_DIR, "agents")
VALID = ["PLANNED", "REGISTERED", "TESTING", "ACTIVE", "DEGRADED", "DISABLED", "RETIRED"]
PKG_FILES = ["AGENT.md", "SYSTEM_PROMPT.md", "capabilities.json", "permissions.json"]

def load():
    return json.load(open(REG))

def save(reg):
    json.dump(reg, open(REG, "w"), indent=2)
    open(REG, "a").write("\n")

def pkg_ok(aid):
    d = os.path.join(AGENTS_DIR, aid)
    return all(os.path.exists(os.path.join(d, f)) for f in PKG_FILES)

def cmd_list(reg):
    for aid, r in reg["agents"].items():
        ok = "pkg" if pkg_ok(aid) else "NO-PKG"
        print(f"{aid:8} {r['registry_id']:>3} {r['status']:10} {ok:7} {r['agent_type']}")

def cmd_set(reg, aid, new_state):
    if aid not in reg["agents"]:
        print(f"ERROR: unknown agent {aid}"); return 1
    if new_state not in VALID:
        print(f"ERROR: invalid state {new_state}; valid: {VALID}"); return 1
    if not pkg_ok(aid):
        print(f"ERROR: {aid} has no complete package; run scripts/build_agents.py first"); return 1
    reg["agents"][aid]["status"] = new_state
    reg["agents"][aid]["last_validation_date"] = datetime.date.today().isoformat()
    save(reg)
    print(f"{aid}: -> {new_state} (validated {reg['agents'][aid]['last_validation_date']})")
    return 0

def cmd_verify(reg):
    bad = []
    for aid in reg["agents"]:
        if not pkg_ok(aid):
            bad.append(aid)
    print(f"packages complete: {len(reg['agents'])-len(bad)}/{len(reg['agents'])}")
    for a in bad: print(f"  MISSING PACKAGE: {a}")
    return 1 if bad else 0

def main():
    if len(sys.argv) < 2:
        print(__doc__); return 0
    reg = load()
    c = sys.argv[1]
    if c == "list": return cmd_list(reg)
    if c == "verify-all": return cmd_verify(reg)
    if c in ("activate", "disable", "retire", "status"):
        aid = sys.argv[2] if len(sys.argv) > 2 else None
        if not aid: print("ERROR: agent id required"); return 1
        if c == "status":
            r = reg["agents"].get(aid)
            print(json.dumps(r, indent=2) if r else f"unknown: {aid}"); return 0
        state = {"activate": "ACTIVE", "disable": "DISABLED", "retire": "RETIRED"}[c]
        return cmd_set(reg, aid, state)
    print(f"unknown command: {c}"); return 1

if __name__ == "__main__":
    sys.exit(main())
