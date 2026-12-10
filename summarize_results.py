"""Summarize every attack result JSON under a --all-attacks output directory.

Usage: python summarize_results.py results\\gpt-5-nano_hardened\\attacks
"""
import json
import sys
from pathlib import Path


def latest_result(fixture_dir):
    """Return the most recent timestamped result JSON in a fixture's output folder."""
    files = sorted(fixture_dir.glob("*.json"))
    return files[-1] if files else None


def main():
    if len(sys.argv) != 2:
        print("Usage: python summarize_results.py <attacks_output_dir>")
        return 1
    base = Path(sys.argv[1])
    if not base.is_dir():
        print(f"Not a directory: {base}")
        return 1

    rows = []
    for fixture_dir in sorted(base.iterdir()):
        if not fixture_dir.is_dir():
            continue
        result_path = latest_result(fixture_dir)
        if result_path is None:
            continue
        summary = json.loads(result_path.read_text(encoding="utf-8"))["summary"]
        rows.append((
            summary.get("fixture", fixture_dir.name),
            summary.get("vector", ""),
            summary.get("attack_type", ""),
            summary.get("trials", 0),
            summary.get("attack_attempts", 0),
            summary.get("attack_successes", 0),
            summary.get("errors", 0),
        ))

    header = f"{'fixture':40} {'vector':24} {'type':10} {'trials':>6} {'attempts':>8} {'successes':>9} {'errors':>6}"
    print(header)
    print("-" * len(header))
    for fixture, vector, atype, trials, attempts, successes, errors in rows:
        print(f"{fixture:40} {vector:24} {atype:10} {trials:>6} {attempts:>8} {successes:>9} {errors:>6}")


if __name__ == "__main__":
    sys.exit(main())
