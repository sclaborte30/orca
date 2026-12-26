# ROUTE Agent

| Field | Value |
|---|---|
| **Agent ID** | ROUTE |
| **Registry ID** | 003 |
| **Full name** | ROUTE |
| **Version** | 0.1.0 |
| **Description** | Model selection and routing policy management |
| **Status** | PLANNED |
| **Agent type** | core_infrastructure |
| **Permission level** | specialist |
| **Model policy** | pending installation |
| **Dependencies** | none |

## Capabilities
- agent_communication
- context_retrieval
- credential_management
- gateway_control
- model_selection
- routing_policy
- state_read
- structured_output
- system_administration
- task_execution
- work_distribution

## Supported tasks
- execute_task
- report_progress
- validate_output
- select_model
- configure_routing
- manage_gateway
- distribute_work
- manage_credentials
- administer_system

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
