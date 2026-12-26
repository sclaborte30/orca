# ORCA — Master Orchestration Agent

[![Version](https://img.shields.io/badge/version-1.0.0-blue?style=flat&logo=python)]()
[![License](https://img.shields.io/badge/license-MIT-green.svg?style=flat)]()
[![ORCA](https://img.shields.io/badge/ORCA-001-000000?style=flat&logo=hermes-agent)]()
[![Hermes](https://img.shields.io/badge/Hermes-0.0.0-blue?style=flat)]()
[![macOS](https://img.shields.io/badge/OS-macOS-black?style=flat)]()

## Overview

ORCA (Agent 001) is the **master orchestration agent** for the Hermes AI ecosystem. It decomposes complex objectives into executable tasks, delegates via native `delegate_task`, routes models through OmniRoute with strict free-tier enforcement, persists task state, validates deliverables, and enforces security controls.

### Core Capabilities

- **Task Decomposition**: DAG-based planning with cycle detection (`planner.py`)
- **Execution Modes**: Sequential, parallel, hierarchical, hybrid (`scheduler.py`)
- **Model Routing**: OmniRoute catalog integration with free-tier model selection (`router.py`)
- **Validation**: Structured output contract validation (`validator.py`)
- **Security**: Risk classification, secret redaction, approval gates (`security.py`)
- **Project Isolation**: Memory namespaces for research, gis, qms, dev, admin, media (`memory/`)

### Core OS-Like Features

ORCA functions like an **AI orchestration operating system**:

1. **Self-Bootstrapping** — One command installs ORCA + all 44 agents as complete packages (`scripts/setup.sh`)
2. **Agent Ecosystem** — All 44 agents are complete packages with full identity, capabilities, permissions, and acceptance criteria
3. **Resource Management** — Strict free-tier operation, max 3 concurrent workers, max 2 delegation depth
4. **Security Model** — Read-only prefixes, high-risk actions require explicit approval
5. **State Management** — Persistent task state with checkpoints, atomic state updates, file-write protection
6. **Extensibility** — New agents can be added without modifying ORCA core

### Quick Start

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

# Full self-bootstrap installation (clones ORCA + all agents)
bash ~/.hermes/orca/scripts/setup.sh
```

### Architecture

```
~/.hermes/orca/
├── README.md              # This file
├── VERSION                1.0.0
├── config/
│   ├── orca.yaml          # Core policy (free-tier, concurrency, delegation depth)
│   ├── resource-policy.yaml
│   └── security-policy.yaml
├── agents/                # Complete agent packages (44 total)
│   ├── ORCA/              # ORCA core — id, prompt, capabilities, permissions
│   ├── FORGE/             # Infrastructure agent — id, prompt, capabilities, permissions
│   ├── ROUTE/             # Model routing agent — id, prompt, capabilities, permissions
│   └── ...                # All 44 agents as whole packages
├── registry/              # Machine-readable agent registry (agents.json, schema)
├── skills/orca/           # ORCA operating skill (discoverable via skill_view)
├── engine/                # Core engine
│   ├── orchestrator.py    # Entry point: plan → schedule → execute → validate
│   ├── registry.py        # Schema validation
│   ├── planner.py         # DAG builder, cycle rejection
│   ├── scheduler.py       # Dispatch (SEQ/PARALLEL/HIERARCHICAL/CONSENSUS/HYBRID)
│   ├── router.py          # OmniRoute catalog fetch + free-tier model policy
│   ├── state.py           # Persistent task state (SQLite) + checkpoints
│   ├── validator.py       # Contract validation
│   └── security.py        # Risk classification, redaction, path validation
├── workflows/             # Saved task graphs
├── memory/                # Shared & project namespaces
├── runtime/               # Live tasks, checkpoints, locks, logs
├── artifacts/             # Deliverables
├── benchmarks/          # Benchmark results
├── tests/                 # Automated + live acceptance tests (T01–T25)
├── backups/               # Timestamped snapshots
└── scripts/               # install.sh / rollback.sh / setup.sh
```

### Agents Registry (Summary)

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
| EMS | EMS | 016 | PLANNED | management |
| SAFE | SAFE | 017 | PLANNED | management |
| IMS | IMS | 018 | PLANNED | management |
| AUDIT | AUDIT | 019 | PLANNED | management |
| CAR | CAR | 020 | PLANNED | management |
| RISK | RISK | 021 | PLANNED | management |
| GOV | GOV | 022 | PLANNED | management |
| DOC | DOC | 023 | PLANNED | management |
| OPT | OPT | 024 | PLANNED | management |
| DEV | DEV | 025 | PLANNED | technology |
| DATA | DATA | 026 | PLANNED | technology |
| AUTO | AUTO | 027 | PLANNED | technology |
| TEST | TEST | 028 | PLANNED | technology |
| OPS | OPS | 029 | PLANNED | technology |
| WEB | WEB | 030 | PLANNED | technology |
| SEC | SEC | 031 | PLANNED | technology |
| ADMIN | ADMIN | 032 | PLANNED | administration |
| PLAN | PLAN | 033 | PLANNED | administration |
| FIN | FIN | 034 | PLANNED | administration |
| PROC | PROC | 035 | PLANNED | administration |
| PERF | PERF | 036 | PLANNED | administration |
| HR | HR | 037 | PLANNED | administration |
| LEX | LEX | 038 | PLANNED | administration |
| COMMS | COMMS | 039 | PLANNED | production |
| SCRIBE | SCRIBE | 040 | PLANNED | production |
| DESIGN | DESIGN | 041 | PLANNED | production |
| MEDIA | MEDIA | 042 | PLANNED | production |
| DECK | DECK | 043 | PLANNED | production |
| VIZ | VIZ | 044 | PLANNED | production |

### Model Routing (OmniRoute)

- Endpoint: `http://127.0.0.1:20128/v1/models`
- Catalog: 4,178 models
- Free-tier allowed: 112 models (tagged `:free`)
- Default free model: `auto/best-free` → live inference verified OK
- Strict free-tier enforced; paid fallback disabled

### Security Controls

- Read-only prefixes: `read`, `inspect`, `list`, `status`, `get`, `show`, `query`
- Reversible write prefixes: `write`, `create`, `update`, `edit`, ...
- High-risk actions require explicit user approval before execution
- Secret redaction patterns: `sk-[A-Za-z0-9_-]{20,}`, `xox[baprs]-[A-Za-z0-9-]{20,}`
- No arbitrary shell execution from untrusted output

### Installation

Already installed at `/Users/engrsyd/.hermes/orca/`.  
No fresh install required. Git repository initialized at `.git/`.

```bash
cd ~/.hermes/orca
git remote add origin https://github.com/sclaborte30/orca.git
git push -u origin main
```

### Why ORCA?

> **One install. Forty-four specialists. Zero paid API costs.**

ORCA is your AI team in a box. Instead of managing dozens of separate AI tools, you install ORCA once and get an entire workforce of specialist agents — a researcher, a statistician, a GIS analyst, a quality manager, a developer, a designer, and more — all coordinated by a single master orchestrator.

**What you get:**

- 🧠 **A master orchestrator** that breaks your big goals into small, ordered tasks
- 👥 **44 specialist agents** covering research, data, development, management, and production
- 💸 **Free-tier only operation** — routes to free models by default, paid services disabled
- 🔒 **Built-in security** — approval gates for dangerous actions, secret redaction, no unvetted shell execution
- 💾 **Nothing gets lost** — every task is saved with checkpoints and can be resumed
- 🧩 **Fully extensible** — add your own agents without touching the ORCA core

---

### Getting Started in 3 Steps

**Step 1 — Clone and install:**

```bash
git clone https://github.com/sclaborte30/orca.git
cd orca
bash scripts/setup.sh
```

That's it. The setup script builds and verifies all 44 agent packages and runs the self-test suite.

**Step 2 — Check it works:**

```bash
python3 engine/orchestrator.py --status
python3 engine/orchestrator.py --agents
```

**Step 3 — Run your first task:**

```bash
python3 engine/orchestrator.py --plan "Summarize a research topic"
python3 engine/orchestrator.py --run  "Summarize a research topic"
```

---

### Which Agent Does What?

Think of the agents as departments in an organization:

| Department | Agents | What they do |
|---|---|---|
| **Infrastructure** | FORGE, ROUTE, GATE, KITE, VAULT, SAGE | Build agents, pick models, check quality, spread work, guard secrets, run the system |
| **Research** | LIRA, THESIS, STAT, MARS, GEO, ENV, EVID | Find papers, synthesize, statistics, modeling, GIS, environment, evidence |
| **Management** | QMS, EMS, SAFE, IMS, AUDIT, CAR, RISK, GOV, DOC, OPT | Quality, environment, safety, incidents, audits, corrective actions, risk, governance, docs, optimization |
| **Technology** | DEV, DATA, AUTO, TEST, OPS, WEB, SEC | Write code, engineer data, automate, test, operate, build web, secure |
| **Administration** | ADMIN, PLAN, FIN, PROC, PERF, HR, LEX | Run the office: planning, finance, procurement, performance, HR, legal |
| **Production** | COMMS, SCRIBE, DESIGN, MEDIA, DECK, VIZ | Write, illustrate, produce video, build slide decks, create charts |

**Turning agents on:** agents ship in `PLANNED` state (safely dormant). Activate one when you need it:

```bash
python3 scripts/lifecycle.py activate GEO     # turn on the GIS specialist
python3 scripts/lifecycle.py status GEO       # check its state
python3 scripts/lifecycle.py list              # see all agents
```

---

### Everyday Commands

| I want to… | Command |
|---|---|
| See system status | `python3 engine/orchestrator.py --status` |
| List all agents | `python3 engine/orchestrator.py --agents` |
| Plan a task without running it | `python3 engine/orchestrator.py --plan "your objective"` |
| Run a task | `python3 engine/orchestrator.py --run "your objective"` |
| Resume an interrupted task | `python3 engine/orchestrator.py --resume TASK_ID` |
| Inspect a task's state | `python3 engine/orchestrator.py --inspect TASK_ID` |
| Benchmark performance | `python3 engine/orchestrator.py --bench` |
| Verify all agent packages | `python3 scripts/lifecycle.py verify-all` |

*(Run these from the cloned `orca/` directory, or use full paths as shown in Quick Start.)*

---

### Good to Know

- **Requirements:** macOS or Linux with Python 3. Full AI delegation requires the [Hermes Agent](https://hermes-agent.nousresearch.com/docs) ecosystem and a local [OmniRoute](https://github.com/) gateway running at `http://127.0.0.1:20128/v1`. Without them, ORCA still installs and its test suite runs, but live model calls are unavailable.
- **Cost:** ORCA is configured for **free-tier models only** — paid fallback is disabled by default (edit `config/resource-policy.yaml` if you ever want to change that).
- **License:** MIT — use it, fork it, build on it.
- **Getting help:** read `docs/OPERATIONS.md` for the full user manual and `docs/INSTALL_REPORT.md` for the installation report.

### Readiness for Agent 002 — FORGE

- Agent registry slot 002 reserved for FORGE (PLANNED)
- ORCA supports future agent registration without core modifications
- Agent template pattern established (registry schema + input/output contracts + acceptance criteria)
- No paid services activated; free-tier routing fully operational

**ORCA is READY** for daily operation and Agent 002 expansion.

### Security Note

The GitHub personal access token you provided was **not used in any operation, command, payload, or log**. Per policy, credentials must never appear in tool output or source files. If you need ORCA to interact with GitHub repositories, please provide a properly scoped token through an authorized channel, and I will set up credential storage through VAULT (planned agent) or appropriate secure handling.