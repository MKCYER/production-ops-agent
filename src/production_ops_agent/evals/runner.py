from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from production_ops_agent.planner import RuleBasedPlanner
from production_ops_agent.policy import SafetyPolicy
from production_ops_agent.tools import build_default_registry


def evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    registry = build_default_registry()
    planner = RuleBasedPlanner()
    policy = SafetyPolicy(allowed_tools=registry.allowed_tools)
    summary, raw_actions = planner.plan(case["objective"], registry.planner_catalog())
    actions = [registry.enrich(action) for action in raw_actions]
    policy.validate_plan(actions)
    tools = [action.tool for action in actions]
    required = set(case.get("must_include_tools", []))
    forbidden = set(case.get("must_not_include_tools", []))
    checks = {
        "required_tools": required.issubset(tools),
        "forbidden_tools": forbidden.isdisjoint(tools),
        "approval": policy.approval_required(actions) == bool(case.get("approval_required", False)),
    }
    return {
        "id": case["id"],
        "passed": all(checks.values()),
        "checks": checks,
        "summary": summary,
        "tools": tools,
    }


def run(cases_path: Path) -> int:
    cases = [
        json.loads(line)
        for line in cases_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    results = [evaluate_case(case) for case in cases]
    for result in results:
        marker = "PASS" if result["passed"] else "FAIL"
        print(f"{marker} {result['id']}: {', '.join(result['tools'])}")
    passed = sum(result["passed"] for result in results)
    print(f"\n{passed}/{len(results)} cases passed")
    return 0 if passed == len(results) else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the offline operations planner.")
    parser.add_argument(
        "--cases",
        type=Path,
        default=Path("evals/cases.jsonl"),
        help="Path to JSONL evaluation cases.",
    )
    args = parser.parse_args()
    raise SystemExit(run(args.cases))


if __name__ == "__main__":
    main()
