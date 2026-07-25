.PHONY: install dev test lint format eval compose-up compose-down

install:
	python -m pip install -e ".[dev]"

dev:
	uvicorn production_ops_agent.api:app --reload --host 0.0.0.0 --port 8080

test:
	pytest

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .

eval:
	ops-agent-eval --cases evals/cases.jsonl

compose-up:
	docker compose up --build

compose-down:
	docker compose down

