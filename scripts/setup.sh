#!/usr/bin/env bash
# ORCA Bootstrap — clone and set up the complete ORCA ecosystem.
# Usage: bash scripts/setup.sh
set -euo pipefail

ORCA_DIR="${ORCA_DIR:-$HOME/.hermes/orca}"
HERMES_DIR="${HERMES_DIR:-$HOME/.hermes}"

echo "== ORCA Bootstrap =="
echo "Target: $ORCA_DIR"

# 1. Verify prerequisites
if ! command -v python3 >/dev/null; then
  echo "ERROR: python3 required" >&2; exit 1
fi
if [ ! -d "$HERMES_DIR" ]; then
  echo "WARNING: $HERMES_DIR not found — ORCA is designed for the Hermes AI ecosystem."
  echo "         Continuing, but native delegation (delegate_task) requires Hermes."
fi

# 2. Create directory tree
mkdir -p "$ORCA_DIR"/{config,agents,registry,skills/orca,engine,workflows,memory/shared,memory/projects,runtime/{tasks,checkpoints,locks,logs},artifacts,benchmarks,tests,backups,scripts,docs}

# 3. If this script is run from a fresh clone, everything ships in the repo
if [ -f "$(dirname "$0")/../registry/agents.json" ]; then
  echo "Registry found — 44 agent packages ship with the repository."
fi

# 4. Build all agent packages (idempotent)
python3 "$ORCA_DIR/scripts/build_agents.py" || true

# 5. Install/verify packages
python3 "$ORCA_DIR/scripts/install_all.py"

# 6. Self-test
python3 "$ORCA_DIR/tests/test_orca.py" || { echo "Self-test failed"; exit 1; }

echo ""
echo "== ORCA installed =="
echo "Try: python3 $ORCA_DIR/engine/orchestrator.py --status"
