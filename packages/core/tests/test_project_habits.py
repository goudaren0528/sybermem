from __future__ import annotations

from pathlib import Path
import json
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sybermem_core.project_habit_bindings import bind_project_habit_context
from sybermem_core.habit_diagnostics import evaluate_prompt_habits
from sybermem_core.user_habits import (
    HabitType,
    InvalidHabitError,
    add_habit,
    bind_current_project_habits,
    capture_habit_intent,
    habit_awareness_summary,
    list_habit_candidates,
    list_habits,
    list_visible_habits,
    render_habit_reminder_markdown,
    set_global_habit_delivery,
)


def make_project(root: Path, project_id: str = "prj_0123456789abcdef") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    sybermem = root / ".sybermem"
    sybermem.mkdir()
    (sybermem / "project.yaml").write_text(
        f"project_id: {project_id}\nslug: same-name\n",
        encoding="utf-8",
    )
    return root


def test_project_habit_isolated_from_global_other_projects_and_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYBERMEM_HOME", str(tmp_path / "home"))
    first = make_project(tmp_path / "first", "prj_0123456789abcdef")
    second = make_project(tmp_path / "second", "prj_fedcba9876543210")

    habit = add_habit(
        statement="Review migration tests first",
        habit_type=HabitType.WORKFLOW,
        applies_to=("migration",),
        scope="project",
        project_root=first,
    )

    assert habit.scope == "project"
    assert habit.project_id == "prj_0123456789abcdef"
    assert list_habits(status=None) == []
    assert list_habits(status=None, scope="project", project_root=first) == [habit]
    with pytest.raises(InvalidHabitError, match="not bound"):
        list_habits(status=None, scope="project", project_root=second)
    assert list_visible_habits(status=None, project_root=second) == []
    assert habit.habit_id in render_habit_reminder_markdown(context="migration review", project_root=first)
    assert list((first / ".sybermem").glob("habit*")) == []
    assert not (first / ".sybermem" / "habits").exists()
    assert (tmp_path / "home" / "project-habits" / habit.project_id / "habits.jsonl").is_file()


def test_copied_project_metadata_requires_explicit_binding(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("SYBERMEM_HOME", str(home))
    original = make_project(tmp_path / "original")
    copied = make_project(tmp_path / "copied")
    habit = add_habit(
        statement="Run snapshot checks before editing migrations",
        habit_type=HabitType.WORKFLOW,
        applies_to=("migrations",),
        scope="project",
        project_root=original,
    )

    assert list_visible_habits(status=None, project_root=copied) == []
    assert "snapshot checks" not in render_habit_reminder_markdown(context="migrations", project_root=copied)
    assert measure_visible_matches(habit.habit_id, project_root=copied) == 0

    assert bind_current_project_habits(project_root=copied)["project_id"] == habit.project_id
    assert list_habits(status=None, scope="project", project_root=copied) == [habit]


def measure_visible_matches(habit_id: str, *, project_root: Path) -> int:
    return sum(1 for habit in list_visible_habits(status=None, project_root=project_root) if habit.habit_id == habit_id)


def test_invalid_project_id_never_creates_project_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("SYBERMEM_HOME", str(home))
    project = make_project(tmp_path / "project", "../escape")

    with pytest.raises(InvalidHabitError, match="valid project_id"):
        add_habit(
            statement="Keep tools local",
            habit_type=HabitType.TOOLING,
            scope="project",
            project_root=project,
        )
    assert not (home / "project-habits").exists()


def test_linked_git_worktree_reuses_approved_project_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("SYBERMEM_HOME", str(home))
    main = make_project(tmp_path / "main-repo")
    subprocess.run(["git", "init"], cwd=main, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=main, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=main, check=True)
    subprocess.run(["git", "add", ".sybermem/project.yaml"], cwd=main, check=True)
    subprocess.run(["git", "commit", "-m", "fixture"], cwd=main, check=True, capture_output=True)
    linked = tmp_path / "linked"
    subprocess.run(["git", "worktree", "add", "--detach", str(linked), "HEAD"], cwd=main, check=True, capture_output=True)
    habit = add_habit(
        statement="Check rollback scripts first",
        habit_type=HabitType.REVIEW,
        scope="project",
        project_root=main,
    )

    assert list_habits(status=None, scope="project", project_root=linked) == [habit]


def test_project_candidate_stays_in_project_partition_and_ambiguous_is_not_persisted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("SYBERMEM_HOME", str(home))
    project = make_project(tmp_path / "project")
    add_habit(
        statement="Unrelated bootstrap habit",
        habit_type=HabitType.WORKFLOW,
        scope="project",
        project_root=project,
    )

    candidate = capture_habit_intent(
        "我在这个项目里习惯修改 schema 前先检查 migration tests",
        scope=None,
        project_root=project,
    )

    assert candidate is not None
    assert candidate["scope"] == "project"
    assert candidate["suggested_destination"] == "habit"
    assert list_habit_candidates(scope="user") == []
    assert list_habit_candidates(scope="project", project_root=project)[0]["candidate_id"] == candidate["candidate_id"]
    assert not (home / ".habit-intent.json").exists()
    assert capture_habit_intent("以后先出方案再写代码", scope=None, project_root=project) is None


def test_project_habit_wins_identical_user_habit_and_norm_suppresses_both(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SYBERMEM_HOME", str(tmp_path / "home"))
    project = make_project(tmp_path / "project")
    global_habit = add_habit(
        statement="Review migration tests first",
        habit_type=HabitType.WORKFLOW,
        applies_to=("migration",),
    )
    project_habit = add_habit(
        statement="  review migration tests FIRST ",
        habit_type=HabitType.WORKFLOW,
        applies_to=("migration",),
        scope="project",
        project_root=project,
    )
    markdown = render_habit_reminder_markdown(context="migration review", project_root=project)
    assert markdown.count("- [habit-") == 1
    assert project_habit.habit_id in markdown
    assert global_habit.habit_id not in markdown
    diagnostic = evaluate_prompt_habits(context="migration review", scope="all", project_root=project)
    global_row = next(row for row in diagnostic["habits"] if row["habit_id"] == global_habit.habit_id)
    assert global_row["decision"] == "excluded"
    assert "excluded_duplicate_habit" in global_row["reasons"]

    norms = project / ".sybermem" / "norms"
    norms.mkdir()
    statement = "Review migration tests first"
    (norms / "norm.md").write_text(
        "\n".join([
            "---",
            "type: norm",
            "record_id: norm-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "date: 2026-12-21",
            f"title: {statement}",
            "authority: authoritative",
            "status: active",
            "scope: global",
            f"key_conclusion: {statement}",
            "---",
            "",
            statement,
            "",
        ]),
        encoding="utf-8",
    )
    suppressed = render_habit_reminder_markdown(context="migration review", project_root=project)
    assert "- [habit-" not in suppressed
    diagnostic = evaluate_prompt_habits(context="migration review", scope="all", project_root=project)
    assert all("excluded_duplicate_norm" in row["reasons"] for row in diagnostic["habits"])


def test_project_only_delivery_disables_global_recall_and_capture_but_keeps_project_habit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("SYBERMEM_HOME", str(home))
    project = make_project(tmp_path / "project")
    add_habit(
        statement="Prefer migration tests first",
        habit_type=HabitType.WORKFLOW,
        applies_to=("migration",),
    )
    project_habit = add_habit(
        statement="Prefer schema tests first",
        habit_type=HabitType.WORKFLOW,
        applies_to=("schema",),
        scope="project",
        project_root=project,
    )

    set_global_habit_delivery(False)
    summary = habit_awareness_summary(project_root=project)
    assert summary["by_scope"] == {"user": 0, "project": 1}
    assert project_habit.habit_id in render_habit_reminder_markdown(context="schema migration", project_root=project)
    assert "migration tests first" not in render_habit_reminder_markdown(context="migration", project_root=project)
    assert capture_habit_intent("always prefer plans before implementation", scope=None, project_root=project) is None
    assert len(list_habits(status=None, scope="user")) == 1
