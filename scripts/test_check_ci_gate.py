import json

import pytest

from check_ci_gate import check_jobs, main


@pytest.fixture
def attempt():
    names = ["build distributions", "package integrity", "CI gate"]
    for platform in ("ubuntu-latest", "windows-latest", "macos-latest"):
        names.extend((f"test ({platform}, py3.10)", f"test ({platform}, py3.12)",
                      f"distribution and install ({platform})"))
    jobs = [dict(name=name, run_id=42, run_attempt=3, status="completed", conclusion="success")
            for name in names]
    return {"total_count": len(jobs), "jobs": jobs}


def test_complete_rerun_does_not_wait_for_itself(attempt):
    attempt["jobs"][2].update(status="in_progress", conclusion=None)
    assert not check_jobs(attempt, 42, 3)


@pytest.mark.parametrize("conclusion", ["cancelled", "failure", "skipped", "timed_out", "neutral", None])
def test_one_unsuccessful_leg_blocks_even_with_green_gate(attempt, conclusion):
    job = attempt["jobs"][-2]
    job["conclusion"] = conclusion
    assert job["name"] in " ".join(check_jobs(attempt, 42, 3))


@pytest.mark.parametrize("change", [dict(run_id=41), dict(run_attempt=2), dict(status="queued"),
                                    dict(name="unexpected"), dict(name="build distributions")])
def test_job_from_wrong_run_or_incomplete_matrix_blocks(attempt, change):
    attempt["jobs"][-1].update(change)
    assert check_jobs(attempt, 42, 3)


def test_missing_leg_and_extra_duplicate_block(attempt):
    missing = attempt["jobs"].pop()
    attempt["total_count"] -= 1
    assert missing["name"] in " ".join(check_jobs(attempt, 42, 3))
    attempt["jobs"].extend([missing, missing])
    attempt["total_count"] += 2
    assert check_jobs(attempt, 42, 3)


def test_cli_fails_closed_on_truncated_response(attempt, monkeypatch, tmp_path):
    path = tmp_path / "jobs.json"
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "3")
    for count, expected in [(12, 0), (13, 1)]:
        attempt["total_count"] = count
        path.write_text(json.dumps(attempt), encoding="utf-8")
        assert main(path) == expected
