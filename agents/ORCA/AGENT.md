# Orchestration, Resource Coordination and Administration Agent

| Field | Value |
|---|---|
| **Agent ID** | orca |
| **Registry ID** | 001 |
| **Full name** | Orchestration, Resource Coordination and Administration |
| **Version** | 1.0.0 |
| **Description** | Master orchestration agent for Hermes multi-agent ecosystem. |
| **Status** | ACTIVE |
| **Agent type** | orchestrator |
| **Permission level** | orchestrator |
| **Model policy** | strict_free_tier: enabled; paid_fallback disabled |
| **Dependencies** | none |

## Capabilities
- agent_communication
- context_retrieval
- state_read
- structured_output
- task_execution

## Supported tasks
- execute_task
- report_progress
- validate_output

## Required tools
none

## Allowed tools
all native

## Acceptance criteria
- task decomposed
- outputs validated

## Resource limits
- Max concurrent workers: 3
- Max delegation depth: 2
- Max automatic retries: 2

## Installation
This agent package ships with ORCA. To activate:
1. ORCA validates the agent against `registry/registry.schema.json`
2. ORCA transitions status PLANNED → REGISTERED → ACTIVE
3. Native profile/skill is loaded via `skill_view` or `delegate_task`
