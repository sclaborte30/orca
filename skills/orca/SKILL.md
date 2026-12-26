# ORCA Skill

## Purpose
Master orchestration agent for the Hermes multi-agent ecosystem.

## Usage
- Invoke via `@ORCA` or natural language.
- See `/Users/engrsyd/.hermes/orca/README.md` for full system prompt and architecture.

## Capabilities
- Task decomposition (DAG)
- Agent registry management
- Resource allocation policy (strict free tier, max 3 workers, max depth 2)
- Model routing via OmniRoute
- Persistent task state and quality validation
- Security policy enforcement (READ_ONLY default, redaction, HIGH_RISK approval)

## Rules
- Never invoke PLANNED agents as installed specialists.
- No paid model usage; paid fallback disabled.
- All outputs validated; do not fabricate results.