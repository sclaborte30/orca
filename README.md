# ORCA — Orchestration, Resource Coordination and Administration

ORCA (Agent 001) is the master orchestration agent for the local Hermes AI ecosystem.
It decomposes objectives into tasks, delegates via native Hermes `delegate_task`,
routes models through OmniRoute (strict free-tier), persists task state, and
validates deliverables.

## Layout

```
~/.hermes/orca/
├── README.md            This file
├── VERSION              1.0.0
├── config/
│   ├── orca.yaml              Core policy (free-tier, concurrency, delegation depth)
│   ├── resource-policy.yaml   Resource budgets and retry policy
│   └── security-policy.yaml    Action risk classes and approval rules
├── agents/
│   └── ORCA/             ORCA identity, system prompt, capabilities, permissions
├── registry/
│   ├── agents.json      Machine-readable agent registry (ORCA active, future agents PLANNED)
│   ├── capabilities.json Capability matrix
│   └── registry.schema.json  JSON Schema for agent records
├── skills/
│   └── orca/             ORCA operating skill (also installed into Hermes skills dir)
├── engine/
│   ├── orchestrator.py   Entry point: plan → schedule → execute → validate
│   ├── registry.py        Registry loader + schema validation
│   ├── planner.py         DAG builder, cycle rejection, topological scheduling
│   ├── scheduler.py       Sequential/parallel dispatch (max 3 workers)
│   ├── router.py          OmniRoute catalog fetch + free-tier model policy
│   ├── state.py           Persistent task state (SQLite) + checkpoints
│   ├── validator.py       Structured-output contract validation
│   └── security.py        Risk classification, secret redaction, path validation
├── workflows/            Saved task graphs
├── memory/
│   ├── shared/           Cross-project durable notes
│   └── projects/         Per-project namespaces (research, gis, qms, dev, admin, media)
├── runtime/
│   ├── tasks/            Live task records
│   ├── checkpoints/      Resume snapshots
│   ├── locks/            Concurrency locks
│   └── logs/             Execution logs
├── artifacts/            Deliverables
├── benchmarks/          Benchmark results
├── tests/                Automated + live acceptance tests (T01–T25)
├── backups/             Timestamped backups
└── scripts/              install.sh / rollback.sh
```

See `docs/OPERATIONS.md` for the user manual and `docs/INSTALL_REPORT.md` for the
installation report.

## Environment Compatibility Report

**Date:** 2026-12-26  
**Host:** macOS 27.3.1 (Darwin)  
**User home:** /Users/engrsyd

### OS & Architecture
- Platform: macOS 27.3.1 (Darwin)
- Memory: ~10 GB total; per-process RSS ~9.8 MB reported by `resource.getrusage`
- Disk: Large enough for state.db (~65 MB), backups, logs

### Hermes Version
- **Hermes Agent v0.0.0 (2026.9.24)**
- Config: /Users/engrsyd/.hermes/config.yaml
- Profile: ~/.hermes/profiles/orca/
- Skills dir: /Users/engrsyd/.hermes/skills/

### Active Agents (registry status)
- ORCA (001) — ACTIVE — Master Orchestrator
- All other 43 agents (FORGE, ROUTE, GATE, KITE, VAULT, SAGE, LIRA, THESIS, STAT, MARS, GEO, ENV, EVID, QMS, EMS, SAFE, IMS, AUDIT, CAR, RISK, GOV, DOC, OPT, DEV, DATA, AUTO, TEST, OPS, WEB, SEC, ADMIN, PLAN, FIN, PROC, PERF, HR, LEX, COMMS, SCRIBE, DESIGN, MEDIA, DECK, VIZ) — PLANNED (not active)

### Resource Policy (config/resource-policy.yaml)
```yaml
strict_free_tier: true
max_concurrent_workers: 3
max_delegation_depth: 2
max_automatic_retries: 2
default_reasoning: "min"
paid_fallback: false
```

### OmniRoute Integration
- Endpoint: http://127.0.0.1:20128/v1/models
- Catalog: 4,178 models; free-tier allowed: 112
- Strict free-tier enforced; paid fallback disabled

### Known Fixes Applied
1. `engine/state.py` HERE path corrected to ORCA-scoped workspace (was pointing at main Hermes state.db)
2. `engine/orchestrator.py` HERE path corrected; `--status` style flags now supported
3. `engine/orchestrator.py` main() strips leading `--` from argv[1] so `--status` works
