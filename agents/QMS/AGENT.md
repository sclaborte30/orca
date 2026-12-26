# QMS Agent

| Field | Value |
|---|---|
| **Agent ID** | QMS |
| **Registry ID** | 015 |
| **Full name** | QMS |
| **Version** | 0.1.0 |
| **Description** | Quality management system |
| **Status** | PLANNED |
| **Agent type** | management |
| **Permission level** | specialist |
| **Model policy** | pending installation |
| **Dependencies** | none |

## Capabilities
- agent_communication
- audit
- capacity_analysis
- context_retrieval
- documentation_generation
- enterprise_management
- governance
- incident_management
- optimization
- quality_management
- risk_assessment
- safety_controls
- state_read
- structured_output
- task_execution

## Supported tasks
- execute_task
- report_progress
- validate_output
- run_qms
- manage_ems
- enforce_safety
- manage_incident
- audit_system
- analyze_capacity
- assess_risk
- govern_policy
- generate_docs
- optimize_process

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
