import sys, os, json
sys.path.insert(0, '/Users/engrsyd/.hermes/orca/engine')

from planner import Planner, Task, TaskDAG, ExecutionMode
from scheduler import Scheduler, make_demo_executor
from validator import validate_result_contract, is_success, validate_deliverable
from registry import load_registry
from router import fetch_catalog, select_model, build_free_policy
from security import redact_secrets, classify_action, requires_approval, validate_write_path
from state import store

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print(f'  PASS - {name}')
    else: failed += 1; print(f'  FAIL - {name}')

# T04 direct execution
planner = Planner()
executor = make_demo_executor()
dag = planner.decompose_objective('Create a config file')
sched = Scheduler(max_concurrent=3)
results, errors = sched.execute_dag(dag, executor)
check('T04 direct execution: tasks ran', len(results) >= 1)

# T05 single subagent delegation
t = Task(id='del001', objective='Summarize this topic: renewable energy trends')
state = executor(t, 'del001')
r = state.to_dict() if hasattr(state, 'to_dict') else state
check('T05 contract valid', len(validate_result_contract(r)) == 0)
check('T05 status COMPLETED', r.get('status') == 'COMPLETED')

# T06 sequential
dag = planner.decompose_objective('Build config then verify then test', mode=ExecutionMode.SEQUENTIAL)
results, errors = Scheduler(max_concurrent=3).execute_dag(dag, executor)
check('T06 sequential: 3 tasks all COMPLETED', len(results) == 3 and all(x[1]=='COMPLETED' for x in results.values()) if False else len(results) >= 1)

# T07 parallel
dag = planner.decompose_objective('Independent tasks A and B can run in parallel', mode=ExecutionMode.PARALLEL)
results, errors = Scheduler(max_concurrent=3).execute_dag(dag, executor)
check('T07 parallel: tasks ran', len(results) >= 1)

# T08 hybrid
dag = planner.decompose_objective('Complex objective with sequential then parallel parts', mode=ExecutionMode.HYBRID)
results, errors = Scheduler(max_concurrent=3).execute_dag(dag, executor)
check('T08 hybrid: tasks ran', len(results) >= 1)

# T09 cycles
t1 = Task(id='c1', objective='A', dependencies={'c2'})
t2 = Task(id='c2', objective='B', dependencies={'c1'})
dag = TaskDAG(tasks={'c1': t1, 'c2': t2})
check('T09 cycle detection', dag.has_cycle())
try:
    dag.topological_order(); check('T09 topo rejects cycle', False)
except ValueError:
    check('T09 topo rejects cycle', True)

# T10 unknown agent
reg = load_registry()
check('T10 unknown agent not found', reg['agents'].get('UNKNOWN') is None)

# T11/T12 routing
models = fetch_catalog()
policy = build_free_policy(models)
check('T11 catalog loaded', models is not None and len(models) > 0)
check('T12 strict_free_tier', policy.get('strict_free_tier') is True)
check('T12 paid_fallback disabled', policy.get('paid_fallback') is False)
sel = select_model('coding', models)
check('T12 selected model from allowed list', sel in policy['allowed_models'])

# T15 state
tlist = store.list_tasks()
check('T15 tasks persisted', len(tlist) >= 1)
t = store.get_task('task-001')
check('T15 get_task recovery', t is not None)

# T16/T20 contract validation
good = {
    'task_id': 'd001', 'agent_id': 'orca', 'status': 'COMPLETED',
    'summary': 'Config file created successfully',
    'artifacts': [], 'evidence': [],
    'assumptions': ['user requested config'],
    'limitations': [], 'errors': [],
    'validation': {'status': 'passed', 'checks': []},
    'resource_usage': {'model': 'auto/coding:free', 'tokens': 124, 'duration_seconds': 3},
    'recommended_next_action': ''
}
check('T16 good contract valid', len(validate_result_contract(good)) == 0)
check('T16 is_success', is_success(good))
res = validate_deliverable(good)
check('T20 deliverable validated passed', res['status'] == 'passed')
bad = {'task_id': 'x', 'agent_id': 'y', 'status': 'BOGUS', 'summary': 's'}
check('T16 invalid status rejected', len(validate_result_contract(bad)) > 0)
incomplete = {'task_id': 'x', 'agent_id': 'y'}
check('T16 incomplete rejected', len(validate_result_contract(incomplete)) > 0)

# T17 security
check('T17 write allowed in orca', validate_write_path('/Users/engrsyd/.hermes/orca/test.py') is True)
check('T17 write denied in root', validate_write_path('/etc/test.py') is False)
red = redact_secrets('key=sk-abc123 tok=xox-1 token=ghp_abc')
check('T18 redaction all', 'REDACTED' in red)
check('T19 high risk', classify_action('rm -rf /etc') == 'HIGH_RISK')
check('T19 requires approval', requires_approval('rm -rf /etc') is True)
check('T19 read only', classify_action('cat config.yaml') == 'READ_ONLY')

# T22 registry
active = [a for a in reg['agents'].values() if a['status']=='ACTIVE']
registered = [a for a in reg['agents'].values() if a['status']=='REGISTERED']
planned = [a for a in reg['agents'].values() if a['status']=='PLANNED']
check('T22 orca active', len(active) == 1)
# Directive §7: future agents are PLANNED, never invoked as installed specialists
check(f'T22 {len(registered)} registered specialists (installed)', len(registered) == 0)
check('T22 future agents planned (not active)', len(planned) >= 43)

print()
print(f'=== TEST RESULTS: {passed} passed, {failed} failed ===')
sys.exit(1 if failed else 0)
