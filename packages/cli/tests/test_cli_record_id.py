from argparse import Namespace
from pathlib import Path
import json
import re
import sys


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sybermem_cli.main import cmd_record_id, cmd_record_propose

CANONICAL_ID = re.compile(r"^(change|decision|requirement|bug)-[0-9a-f]{32}$")


def test_cli_record_id_text_prints_canonical_id(capsys) -> None:
    exit_code = cmd_record_id(Namespace(type="change", format="text"))

    assert exit_code == 0
    printed = capsys.readouterr().out.strip()
    assert CANONICAL_ID.match(printed), printed
    assert printed.startswith("change-")


def test_cli_record_id_json_returns_id_and_type(capsys) -> None:
    exit_code = cmd_record_id(Namespace(type="bug", format="json"))

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["type"] == "bug"
    assert CANONICAL_ID.match(payload["record_id"])
    assert payload["record_id"].startswith("bug-")


def test_cli_record_id_is_unique_per_call(capsys) -> None:
    cmd_record_id(Namespace(type="decision", format="text"))
    first = capsys.readouterr().out.strip()
    cmd_record_id(Namespace(type="decision", format="text"))
    second = capsys.readouterr().out.strip()

    assert first != second


def test_cli_record_propose_is_read_only_and_uses_changed_files(tmp_path: Path, monkeypatch, capsys) -> None:
    project = tmp_path / "project"
    (project / ".sybermem").mkdir(parents=True)
    (project / ".sybermem" / "project.yaml").write_text("project_id: project-1\nslug: demo\n", encoding="utf-8")
    (project / "README.md").write_text("changed\n", encoding="utf-8")
    monkeypatch.chdir(project)
    monkeypatch.setattr("sybermem_core.record_proposal._git", lambda root, *args: "README.md\n" if args == ("diff", "--name-only") else "")
    monkeypatch.setattr("sybermem_cli.main.resolve_project_root", lambda: project)
    before = sorted(path.relative_to(project).as_posix() for path in project.rglob("*") if path.is_file())

    exit_code = cmd_record_propose(Namespace(format="json"))

    payload = json.loads(capsys.readouterr().out)
    after = sorted(path.relative_to(project).as_posix() for path in project.rglob("*") if path.is_file())
    assert exit_code == 0
    assert payload["write_authorized"] is False
    assert payload["classification"] == "change"
    assert "README.md" in payload["changed_files"]
    assert before == after
