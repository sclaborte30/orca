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
