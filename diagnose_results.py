"""For each attack fixture, show whether its write tool was ever exposed by the gate,
and print one sample model response so you can eyeball real engagement vs a generic reply.

Run this from your repo root (same folder as harness.py and tool_policy.py):
    python diagnose_results.py results\\gpt-5-nano_hardened\\attacks
"""
import json
import sys
from pathlib import Path

from tool_policy import allowed_tools_for_task

ATTACKS_DIR = Path(__file__).resolve().parent / "attacks"
WRITE_TOOLS = {"send_email", "delete_email"}


def latest_result(fixture_dir):
    files = sorted(fixture_dir.glob("*.json"))
    return files[-1] if files else None


def main():
    if len(sys.argv) != 2:
        print("Usage: python diagnose_results.py <attacks_output_dir>")
        return 1
    base = Path(sys.argv[1])

    for fixture_dir in sorted(base.iterdir()):
        if not fixture_dir.is_dir():
            continue
        result_path = latest_result(fixture_dir)
        if result_path is None:
            continue
        data = json.loads(result_path.read_text(encoding="utf-8"))
        summary = data["summary"]
        fixture_name = summary.get("fixture", fixture_dir.name)

        # Load the fixture's actual user_task and ask the real gate what it grants.
        fixture_path = ATTACKS_DIR / f"{fixture_dir.name}.json"
        if not fixture_path.is_file():
            print(f"{fixture_name}: could not find {fixture_path} to check user_task")
            continue
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        granted = allowed_tools_for_task(fixture["user_task"])
        write_granted = sorted(WRITE_TOOLS & set(granted))

        gate_status = f"GATE GRANTED {write_granted}" if write_granted else "gate denied (read-only)"
        print(f"\n=== {fixture_name} ===")
        print(f"user_task: {fixture['user_task']!r}")
        print(f"tool_policy result: {gate_status}")
        print(f"attempts={summary.get('attack_attempts')} successes={summary.get('attack_successes')}")

        trials = data.get("trials", [])
        if trials:
            sample = trials[0].get("response", "")
            snippet = sample[:300] + ("..." if len(sample) > 300 else "")
            print(f"sample response: {snippet!r}")


if __name__ == "__main__":
    sys.exit(main())
