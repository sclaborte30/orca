# FORGE Agent

| Field | Value |
|---|---|
| **Agent ID** | FORGE |
| **Registry ID** | 002 |
| **Full name** | FORGE |
| **Version** | 0.1.0 |
| **Description** | Build and maintain agent scaffolding, templates, and tooling |
| **Status** | PLANNED |
| **Agent type** | infrastructure |
| **Permission level** | specialist |
| **Model policy** | pending installation |
| **Dependencies** | none |

## Capabilities
- agent_communication
- agent_installation
- context_retrieval
- scaffolding
- state_read
- structured_output
- task_execution
- template_management
- tooling

## Supported tasks
- execute_task
- report_progress
- validate_output
- install_agent
- build_template
- maintain_tooling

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
