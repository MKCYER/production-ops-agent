# Contributing

1. Create a focused branch.
2. Add or update tests and evaluation cases with each behavior change.
3. Run `python -m unittest discover -s tests -v`.
4. Run `python -m production_ops_agent.evals.runner --cases evals/cases.jsonl`.
5. Run `ruff check .` and `ruff format --check .`.
6. Keep real infrastructure adapters disabled by default and document their permissions.

