"""Require successful individual jobs, not just the aggregate matrix results."""

import json
import os
from pathlib import Path
import sys


PLATFORMS = ("ubuntu-latest", "windows-latest", "macos-latest")
EXPECTED = {
    "build distributions",
    "package integrity",
    *(f"test ({platform}, py{version})" for platform in PLATFORMS for version in ("3.10", "3.12")),
    *(f"distribution and install ({platform})" for platform in PLATFORMS),
}


def check_jobs(response: dict, run_id: int, attempt: int) -> list[str]:
    jobs = response["jobs"]
    if response["total_count"] != len(jobs):
        return ["Incomplete job list for this workflow attempt"]

    errors = []
    seen = set()
    for job in jobs:
        name = job["name"]
        if job["run_id"] != run_id or job["run_attempt"] != attempt:
            errors.append(f"{name}: wrong run or attempt")
        if name in seen:
            errors.append(f"{name}: duplicate job")
        seen.add(name)
        if name == "CI gate":
            continue
        if name not in EXPECTED:
            errors.append(f"{name}: unexpected job")
        elif job["status"] != "completed" or job["conclusion"] != "success":
            errors.append(f"{name}: {job['status']} / {job['conclusion']}")

    errors.extend(f"{name}: missing job" for name in sorted(EXPECTED - seen))
    return errors


def main(path: Path) -> int:
    response = json.loads(path.read_text(encoding="utf-8"))
    errors = check_jobs(response, int(os.environ["GITHUB_RUN_ID"]), int(os.environ["GITHUB_RUN_ATTEMPT"]))
    for error in errors:
        print(f"CI gate: {error}", file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
