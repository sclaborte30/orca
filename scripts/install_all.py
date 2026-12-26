#!/usr/bin/env python3
"""ORCA Installer — installs ORCA and all 44 registered agents as whole packages.

Usage: python3 scripts/install_all.py [--status]

This makes ORCA behave like an OS: one command installs the whole system.
"""

import json, os, sys, subprocess

ORCA_DIR = "/Users/engrsyd/.hermes/orca"
REGISTRY = f"{ORCA_DIR}/registry/agents.json"

def load_registry():
    with open(REGISTRY) as f:
        return json.load(f)

def install_agent_package(aid, rec):
    """Install a single agent package from registry into agents/<aid>/."""
    pkg_dir = os.path.join(ORCA_DIR, "agents", aid)
    # Copy the pre-built package files if present
    # (packages are built by scripts/build_agents.py)
    # Check required files exist
    required_files = ["AGENT.md", "SYSTEM_PROMPT.md", "capabilities.json", "permissions.json"]
    missing = [f for f in required_files if not os.path.exists(os.path.join(pkg_dir, f))]
    if missing:
        # Build them if builder script exists
        builder = os.path.join(ORCA_DIR, "scripts", "build_agents.py")
        if os.path.exists(builder) and not missing or "missing_any" not in missing:
            r = subprocess.run([sys.executable, builder], capture_output=True, text=True)
            if r.returncode != 0:
                print(f"  Builder failed for {aid}: {r.stdout} {r.stderr}")
        missing = [f for f in required_files if not os.path.exists(os.path.join(pkg_dir, f))]
    if missing:
        return False, f"missing files: {missing}"
    return True, f"{aid} package complete (v{rec.get('version')})"

def main():
    reg = load_registry()
    agents = reg["agents"]
    print(f"ORCA installer v1.0.0 — discovering {len(agents)} agent records")
    ok_count = fail_count = 0
    for aid, rec in agents.items():
        ok, msg = install_agent_package(aid, rec)
        print(f"  {aid}: {'OK' if ok else 'FAIL'} — {msg}")
        if ok:
            ok_count += 1
        else:
            fail_count += 1
    print(f"\n{ok_count} packages installed, {fail_count} failed")
    return 0 if fail_count == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
