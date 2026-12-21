from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sybermem_cli.main import main


def run_cli(argv: list[str], monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(sys, "argv", ["sybermem", *argv])
    return main()


def make_project(root: Path, project_id: str = "prj_0123456789abcdef") -> Path:
    (root / ".sybermem").mkdir(parents=True)
    (root / ".sybermem" / "project.yaml").write_text(
        f"project_id: {project_id}\nslug: demo\n",
        encoding="utf-8",
    )
    return root


def test_cli_project_habit_add_list_and_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("SYBERMEM_HOME", str(home))
    project = make_project(tmp_path / "project")
    monkeypatch.chdir(project)

    assert run_cli(
        [
            "habit", "add", "--scope", "project", "--type", "workflow",
            "--applies-to", "migration", "--format", "json",
            "Review migration tests first",
        ],
        monkeypatch,
    ) == 0
    added = json.loads(capsys.readouterr().out)["habit"]
    assert added["scope"] == "project"
    assert added["project_id"] == "prj_0123456789abcdef"

    assert run_cli(["habit", "list", "--scope", "project", "--format", "json"], monkeypatch) == 0
    listed = json.loads(capsys.readouterr().out)
    assert [habit["habit_id"] for habit in listed["habits"]] == [added["habit_id"]]
    assert (home / "project-habits" / "prj_0123456789abcdef" / "habits.jsonl").is_file()
    assert (home / ".habit-intent.json").exists() is False

    second = make_project(tmp_path / "second", "prj_fedcba9876543210")
    monkeypatch.chdir(second)
    assert run_cli(["habit", "list", "--scope", "project", "--format", "json"], monkeypatch) == 1
    captured = capsys.readouterr()
    assert "not bound" in captured.err
    assert "Traceback" not in captured.err


def test_cli_bind_and_project_only_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("SYBERMEM_HOME", str(home))
    project = make_project(tmp_path / "project")
    monkeypatch.chdir(project)

    assert run_cli(["habit", "bind", "--format", "json"], monkeypatch) == 0
    bound = json.loads(capsys.readouterr().out)
    assert bound["project_id"] == "prj_0123456789abcdef"
    assert bound["binding"] == "approved"
    assert run_cli(["habit", "config", "--global-delivery", "disabled", "--format", "json"], monkeypatch) == 0
    assert json.loads(capsys.readouterr().out) == {"global_delivery": "disabled"}
    assert run_cli(["habit", "awareness", "--format", "json"], monkeypatch) == 0
    assert json.loads(capsys.readouterr().out)["by_scope"] == {"user": 0, "project": 0}
