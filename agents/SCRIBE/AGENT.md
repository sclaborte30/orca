# SCRIBE Agent

| Field | Value |
|---|---|
| **Agent ID** | SCRIBE |
| **Registry ID** | 040 |
| **Full name** | SCRIBE |
| **Version** | 0.1.0 |
| **Description** | Documentation |
| **Status** | PLANNED |
| **Agent type** | production |
| **Permission level** | specialist |
| **Model policy** | pending installation |
| **Dependencies** | none |

## Capabilities
- agent_communication
- communications
- context_retrieval
- deck_generation
- design
- documentation
- media
- state_read
- structured_output
- task_execution
- visualization

## Supported tasks
- execute_task
- report_progress
- validate_output
- send_comms
- write_docs
- create_design
- produce_media
- generate_deck
- create_viz

## Required tools
none

## Allowed tools
all native

## Acceptance criteria


## Resource limits
- Max concurrent workers: 3
- Max delegation depth: 2
- Max automatic retries: 2

## Installation
This agent package ships with ORCA. To activate:
1. ORCA validates the agent against `registry/registry.schema.json`
2. ORCA transitions status PLANNED → REGISTERED → ACTIVE
3. Native profile/skill is loaded via `skill_view` or `delegate_task`
