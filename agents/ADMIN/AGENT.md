# ADMIN Agent

| Field | Value |
|---|---|
| **Agent ID** | ADMIN |
| **Registry ID** | 032 |
| **Full name** | ADMIN |
| **Version** | 0.1.0 |
| **Description** | Administration |
| **Status** | PLANNED |
| **Agent type** | administration |
| **Permission level** | specialist |
| **Model policy** | pending installation |
| **Dependencies** | none |

## Capabilities
- administration
- agent_communication
- context_retrieval
- finance
- human_resources
- lexicography
- performance
- planning
- procurement
- state_read
- structured_output
- task_execution

## Supported tasks
- execute_task
- report_progress
- validate_output
- administer
- plan_projects
- manage_finance
- procure_resources
- track_performance
- manage_hr
- curate_lexicon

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
