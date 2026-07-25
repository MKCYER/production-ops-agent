# Security

## Current safety boundary

This repository is a learning project. Every included operations adapter is a deterministic
Mock. It does not execute shell commands, access Kubernetes, or connect to production systems.

## Required controls before real integration

- Add authentication at the API gateway and enforce per-user authorization.
- Use separate, least-privilege identities for each tool.
- Keep the model outside the trust boundary: validate every tool and argument in code.
- Store approvals, policy decisions, and side effects in an append-only audit log.
- Persist idempotency keys; never rely on process memory for real change operations.
- Add explicit timeouts, concurrency limits, circuit breakers, and bounded retries.
- Redact secrets, tokens, customer data, and host details before trace export.
- Require two-person approval for destructive or wide-scope actions.
- Run tools in isolated workers; do not expose a general shell execution tool.
- Pin dependencies and container images, scan artifacts, and rotate credentials.

## Reporting

Do not open a public issue containing credentials or infrastructure details. Use the
repository owner's private security contact after the project is published.

