# TEST Agent

| Field | Value |
|---|---|
| **Agent ID** | TEST |
| **Registry ID** | 028 |
| **Full name** | TEST |
| **Version** | 0.1.0 |
| **Description** | Testing frameworks |
| **Status** | PLANNED |
| **Agent type** | technology |
| **Permission level** | specialist |
| **Model policy** | pending installation |
| **Dependencies** | none |

## Capabilities
- agent_communication
- automation
- context_retrieval
- data_engineering
- operations
- security
- software_development
- state_read
- structured_output
- task_execution
- testing
- web_development

## Supported tasks
- execute_task
- report_progress
- validate_output
- develop_software
- engineer_data
- build_automation
- run_tests
- run_operations
- develop_web
- apply_security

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
