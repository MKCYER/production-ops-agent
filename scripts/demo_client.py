from __future__ import annotations

import argparse
import json
import urllib.request


def request_json(method: str, url: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8080")
    parser.add_argument(
        "--objective",
        default="将 service: payment-api 发布到 v1.4.2",
    )
    args = parser.parse_args()

    run = request_json(
        "POST",
        f"{args.base_url}/v1/runs",
        {"objective": args.objective, "requester": "demo-client", "dry_run": True},
    )
    print(json.dumps(run, ensure_ascii=False, indent=2))
    if run["status"] == "waiting_approval":
        run = request_json(
            "POST",
            f"{args.base_url}/v1/runs/{run['run_id']}/approval",
            {
                "approved": True,
                "approver": "demo-approver",
                "reason": "Dry-run demonstration",
            },
        )
        print(json.dumps(run, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
