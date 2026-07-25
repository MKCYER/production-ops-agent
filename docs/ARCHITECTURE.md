# Architecture

## Design goals

1. The model proposes actions but never bypasses deterministic policy.
2. Read-only diagnosis can run automatically; changes require explicit approval.
3. A run has a stable `thread_id` and can resume after an approval or process restart.
4. The model endpoint stays replaceable: direct vLLM today, optional LiteLLM later.
5. Every model and workflow call can be traced, evaluated, and correlated by run ID.

## Workflow

```mermaid
stateDiagram-v2
    [*] --> Planning
    Planning --> Executing: read-only
    Planning --> WaitingApproval: change
    WaitingApproval --> Executing: approved
    WaitingApproval --> Rejected: denied
    Executing --> Verifying
    Executing --> Failed: tool error
    Verifying --> Completed: checks pass
    Verifying --> Failed: checks fail
```

`AgentRuntime` owns the LangGraph graph. `OpsWorkflowCore` contains pure planning,
execution, and verification logic, so safety behavior can be tested without starting
FastAPI or a model server.

## Trust boundaries

| Boundary | Untrusted input | Deterministic control |
|---|---|---|
| User → API | Objective and requester | Length validation; production should add auth |
| LLM → plan | Tool names and arguments | Allowlist, required arguments, risk from registry |
| Plan → tool | Proposed side effects | Approval, dry-run, destructive-action flag |
| Tool → infrastructure | Adapter parameters | Least-privilege identity, timeout, idempotency |
| Trace export | Prompts and outputs | Redaction and retention policy before production |

The planner cannot assign its own risk level. Risk is looked up from the trusted tool
registry after the model returns a plan.

## Persistence

- `memory`: zero-dependency local learning mode; process restarts lose runs.
- `postgres`: LangGraph `PostgresSaver`; the API can resume an interrupted run with the
  same UUID `thread_id`.

`CHECKPOINT_SETUP=true` initializes checkpoint tables. In stricter environments, run
schema setup as a migration job and set it to `false` for the application identity.

## Idempotency

Change actions receive a deterministic key derived from run ID, action index, tool name,
and normalized arguments. The Mock backend caches results by this key. A real adapter
must persist this ledger in a database or pass the key to an infrastructure API that
guarantees idempotency.

## Failure handling

- vLLM planning uses bounded retries and validates the returned JSON.
- Tool execution stops on the first failed action.
- LangGraph checkpoints node state and approval interrupts.
- No retry is applied blindly to side-effecting tools.
- A production adapter should classify retryable and terminal errors explicitly.

## Next production increments

1. Add OIDC/JWT authentication and map users to RBAC policies.
2. Replace Mock adapters one at a time with read-only staging integrations.
3. Persist idempotency and audit records separately from the LangGraph checkpoint.
4. Add per-tool timeouts, circuit breakers, and bulkheads.
5. Redact secrets and personal data before exporting traces.
6. Add signed approvals and two-person review for destructive tools.
7. Pin container images by digest and enforce image/signature scanning in CI.

