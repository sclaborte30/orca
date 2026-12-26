# LIRA Agent

| Field | Value |
|---|---|
| **Agent ID** | LIRA |
| **Registry ID** | 008 |
| **Full name** | LIRA |
| **Version** | 0.1.0 |
| **Description** | Research and literature retrieval |
| **Status** | PLANNED |
| **Agent type** | research |
| **Permission level** | specialist |
| **Model policy** | pending installation |
| **Dependencies** | none |

## Capabilities
- agent_communication
- compliance_tracking
- context_retrieval
- evidence_gathering
- geospatial
- research_retrieval
- scientific_modeling
- state_read
- statistical_analysis
- structured_output
- synthesis
- task_execution

## Supported tasks
- execute_task
- report_progress
- validate_output
- retrieve_research
- synthesize_papers
- run_statistics
- build_scientific_model
- run_gis_analysis
- track_compliance
- gather_evidence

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
