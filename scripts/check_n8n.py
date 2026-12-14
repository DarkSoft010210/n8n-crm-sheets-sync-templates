"""Run the synthetic workflow in a fresh container with no network or user data."""

import json
import subprocess
from pathlib import Path

IMAGE = "docker.n8n.io/n8nio/n8n:3.5.6"
FILE = Path(__file__).resolve().parents[1] / "workflows" / "catalogue-intake-demo.json"
WORKFLOW_ID = "catalogDemo4rH82"


def run() -> None:
    workflow = json.loads(FILE.read_text(encoding="utf-8"))
    allowed = {"n8n-nodes-base.manualTrigger", "n8n-nodes-base.code", "n8n-nodes-base.merge"}
    if (
        workflow["id"] != WORKFLOW_ID
        or workflow["active"]
        or any(node["type"] not in allowed for node in workflow["nodes"])
    ):
        raise SystemExit("Expected the manual, offline demo workflow.")
    command = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "--cpus",
        "2",
        "--memory",
        "1800m",
        "--mount",
        f"type=bind,source={FILE},target=/files/demo.json,readonly",
        "-e",
        "N8N_DIAGNOSTICS_ENABLED=false",
        "-e",
        "N8N_VERSION_NOTIFICATIONS_ENABLED=false",
        "-e",
        "N8N_TEMPLATES_ENABLED=false",
        "-e",
        "N8N_LOG_LEVEL=info",
        "--entrypoint",
        "/bin/sh",
        IMAGE,
        "-c",
        "n8n import:workflow --input=/files/demo.json && n8n execute --id=catalogDemo4rH82 --rawOutput",
    ]
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    if completed.returncode:
        raise SystemExit("Container failed. Check Docker access, image availability and the workflow ID.")
    # n8n may emit setup messages before its final JSON result on the first run.
    decoder = json.JSONDecoder()
    result = None
    for pos, char in enumerate(completed.stdout):
        if char != "{":
            continue
        try:
            candidate, _ = decoder.raw_decode(completed.stdout, pos)
        except ValueError:
            continue
        if isinstance(candidate, dict) and candidate.get("finished") is True and "data" in candidate:
            result = candidate["data"]["resultData"]
            break
    if not result or result.get("lastNodeExecuted") != "Check expected result":
        raise SystemExit("No successful n8n result for the final check node.")
    last = result["runData"]["Check expected result"][-1]
    report = last["data"]["main"][0][0]["json"]
    counts = {key: len(report[key]) for key in ("deals", "rows", "held")}
    if counts != {"deals": 2, "rows": 2, "held": 3} or report["amount_rub"] != 73400:
        raise SystemExit("The sample totals have changed.")
    if sorted(row["status"] for row in report["held"]) != ["conflict", "duplicate", "invalid"]:
        raise SystemExit("Unexpected review queue.")
    print(json.dumps({**counts, "rub": report["amount_rub"]}))


if __name__ == "__main__":
    run()
