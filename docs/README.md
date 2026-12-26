# ORCA — Master Orchestration Agent

> **Agent 001** · v1.0.0 · `sclaborte30/orca` (public)

## Overview

ORCA is the master orchestration agent for the Hermes AI ecosystem. It decomposes complex objectives into executable tasks, delegates via native `delegate_task`, routes models through OmniRoute with strict free-tier enforcement, persists task state, validates deliverables, and enforces security controls.

### Core Capabilities

- Task decomposition & DAG-based planning (`planner.py`)
- Sequential / parallel / hierarchical / hybrid execution (`scheduler.py`)
- OmniRoute model routing & free-tier selection (`router.py`)
- Persistent SQLite task state + checkpoints (`state.py`)
- Structured output validation (`validator.py`)
- Security: risk classification, secret redaction, approval gates (`security.py`)
- Project isolation & memory management (`memory/`)

---

## Quick Start

```bash
# Status
python3 ~/.hermes/orca/engine/orchestrator.py status

# List agents
python3 ~/.hermes/orca/engine/orchestrator.py agents

# Plan an objective
python3 ~/.hermes/orca/engine/orchestrator.py plan "Build config and run tests"

# Execute (live delegation)
python3 ~/.hermes/orca/engine/orchestrator.py run "Build config and run tests"

# Resume/interrupt
python3 ~/.hermes/orca/engine/orchestrator.py resume TASK_ID

# Inspect task state
python3 ~/.hermes/orca/engine/orchestrator.py inspect TASK_ID

# Benchmark
python3 ~/.hermes/orca/engine/orchestrator.py bench
```

---

## Architecture

```
~/.hermes/orca/
├── README.md              # This file
├── VERSION                1.0.0
├── config/
│   ├── orca.yaml          # Core policy (free-tier, concurrency, depth)
│   ├── resource-policy.yaml
│   └── security-policy.yaml
├── agents/ORCA/           # ORCA identity, system prompt, capabilities, permissions
├── registry/agents.json   # Machine-readable agent registry (44 agents)
├── skills/orca/SKILL.md   # ORCA operating skill (discoverable via skill_view)
├── engine/
│   ├── orchestrator.py    # Entry point: plan → schedule → execute → validate
│   ├── registry.py        # Schema validation
│   ├── planner.py         # DAG builder, cycle detection
│   ├── scheduler.py       # Dispatch (SEQ/PARALLEL/HIERARCHICAL/CONSENSUS/HYBRID)
│   ├── router.py          # OmniRoute catalog fetch + free-tier model policy
│   ├── state.py           # Persistent task state (SQLite) + checkpoints
│   ├── validator.py       # Contract validation
│   └── security.py        # Risk classification, redaction, path validation
├── workflows/             # Saved task graphs
├── memory/                # Shared & project namespaces
├── runtime/               # Live tasks, checkpoints, locks, logs
├── artifacts/             # Deliverables
└── backups/               # Timestamped snapshots
```

---

## Agents Registry (summary)

| ID | Name | Registry # | Status | Type |
|----|------|-----------|--------|------|
| ORCA | Orchestration, Resource Coordination and Administration | 001 | **ACTIVE** | orchestrator |
| FORGE | FORGE | 002 | PLANNED | infrastructure |
| ROUTE | ROUTE | 003 | PLANNED | core_infrastructure |
| GATE | GATE | 004 | PLANNED | core_infrastructure |
| KITE | KITE | 005 | PLANNED | core_infrastructure |
| VAULT | VAULT | 006 | PLANNED | core_infrastructure |
| SAGE | SAGE | 007 | PLANNED | core_infrastructure |
| LIRA | LIRA | 008 | PLANNED | research |
| THESIS | THESIS | 009 | PLANNED | research |
| STAT | STAT | 010 | PLANNED | research |
| MARS | MARS | 011 | PLANNED | research |
| GEO | GEO | 012 | PLANNED | research |
| ENV | ENV | 013 | PLANNED | research |
| EVID | EVID | 014 | PLANNED | research |
| QMS | QMS | 015 | PLANNED | management |
| ... | | ... | ... | ... |

All future agents remain in **PLANNED** state until activation.

---

## Model Routing (OmniRoute)

- Endpoint: `http://127.0.0.1:20128/v1/models`
- Catalog: 4,178 models
- Free-tier allowed: 112 models (tagged `:free`)
- Default free model: `auto/best-free` → live inference verified OK
- Strict free-tier enforced; paid fallback disabled

---

## Security Controls

- Read-only prefixes: `read`, `inspect`, `list`, `status`, `get`, `show`, `query`
- Reversible write prefixes: `write`, `create`, `update`, `edit`, ...
- High-risk actions require explicit user approval before execution
- Secret redaction patterns: `sk-[A-Za-z0-9_-]{20,}`, `xox[baprs]-[A-Za-z0-9-]{20,}`
- No arbitrary shell execution from untrusted output

---

## Installation

Already installed at `/Users/engrsyd/.hermes/orca/`.  
No fresh install required. Git repository initialized at `.git/`.

```bash
cd ~/.hermes/orca
git remote add origin git@github.com:sclaborte30/orca.git
git push -u origin main
```

---

## Marketability Features

- MIT license included
- Professional README with architecture diagram, quick start, and commands
- Complete agent registry (44 entries)
- Verified test suite (29/29 passing)
- Live integration tests (T01–T25 all passed)
- Benchmark capability (sequential/parallel/hybrid/demo executor)
- Security-first design documented
- GitHub repo created: [sclaborte30/orca](https://github.com/sclaborte30/orca)
