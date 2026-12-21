from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sybermem_core.project_refresh import refresh_project
from sybermem_core.uninstall import deactivate_project_sybermem
from sybermem_core import claude_hook_contract


@pytest.fixture(autouse=True)
def isolated_claude_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYBERMEM_HOME", str(tmp_path / "user-state"))
    launcher = tmp_path / ".claude" / "sybermem" / "launch_hook.py"
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.touch()
    monkeypatch.setattr(claude_hook_contract, "LAUNCHER_PATH", launcher)
    monkeypatch.setattr(claude_hook_contract, "probe_claude_version", lambda: (2, 1, 280))


def git(project_root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(project_root), *args],
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def init_git_project(project_root: Path) -> None:
    git(project_root, "init")
    git(project_root, "config", "user.email", "tests@example.com")
    git(project_root, "config", "user.name", "SyberMem Tests")


def write_template(template_root: Path, relative_path: str, content: str) -> None:
    target = template_root / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def seed_templates(template_root: Path) -> None:
    write_template(
        template_root,
        ".claude/settings.json",
        json.dumps(
            {
                "env": {"SYBERMEM_RECORD_MODE": "remind"},
                "hooks": {
                    "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "python .sybermem/hooks/user_prompt.py", "timeout": 30}]}],
                    "SessionStart": [{"hooks": [{"type": "command", "command": "python .sybermem/hooks/session_start_context.py", "timeout": 30}]}],
                    "Stop": [{"hooks": [{"type": "command", "command": "python .sybermem/hooks/record_change_on_stop.py", "timeout": 60}, {"type": "command", "command": "python .sybermem/hooks/recall_outcome_on_stop.py", "timeout": 30}]}],
                },
            },
            indent=2,
        )
        + "\n",
    )
    write_template(template_root, ".sybermem/hooks/user_prompt.py", "# current user prompt hook\n")
    for name in ("session_start_context.py", "record_change_on_stop.py", "recall_outcome_on_stop.py"):
        write_template(template_root, f".sybermem/hooks/{name}", "# harmless managed fixture\n")
    write_template(template_root, ".sybermem/templates/change-template.md", "record_id:\nkey_conclusion:\ntopics:\n")
    write_template(template_root, ".sybermem/templates/digest-template.md", "coverage_hash:\n")
    write_template(template_root, ".sybermem/analysis/phase-index.md", "# Phase Index\n")


def test_refresh_final_health_gates_stamp_and_ignores_third_party(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    template = tmp_path / "templates"
    root = tmp_path / "project"
    seed_templates(template)
    first = refresh_project(root, template_roots=(template,))
    assert first["claude_hook_health"]["status"] == "fresh"
    settings_path = root / ".claude" / "settings.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    marker = tmp_path / "thirdparty-ran"
    settings["hooks"]["Stop"].append({"hooks": [{"type": "command", "command": f"python {marker}"}]})
    settings_path.write_text(json.dumps(settings), encoding="utf-8")
    assert refresh_project(root, template_roots=(template,))["claude_hook_health"]["status"] == "fresh"
    assert not marker.exists()
    stamp = root / ".sybermem" / "project.yaml"
    stamp.write_text(stamp.read_text(encoding="utf-8").replace("sybermem_version:", "old_version:"), encoding="utf-8")
    from sybermem_core import project_refresh as refresh_module
    original = refresh_module._refresh_managed_file
    monkeypatch.setattr(refresh_module, "_refresh_managed_file", lambda r, p, t: ({"status": "fresh"} if p.endswith("recall_outcome_on_stop.py") else original(r, p, t)))
    (root / ".sybermem" / "hooks" / "recall_outcome_on_stop.py").unlink()
    report = refresh_project(root, template_roots=(template,))
    assert report["overall"] == "failed"
    assert report["claude_hook_health"]["status"] == "error"
    assert "sybermem_version:" not in stamp.read_text(encoding="utf-8")
    assert not marker.exists()


def test_refresh_health_rejects_missing_launcher_after_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    template = tmp_path / "templates"
    root = tmp_path / "project"
    seed_templates(template)
    from sybermem_core import project_refresh as refresh_module
    original = refresh_module._refresh_settings_file

    def remove_launcher_after_migration(project: Path, text: str, **kwargs: object) -> dict:
        outcome = original(project, text, **kwargs)
        claude_hook_contract.LAUNCHER_PATH.unlink()
        return outcome

    monkeypatch.setattr(refresh_module, "_refresh_settings_file", remove_launcher_after_migration)
    report = refresh_project(root, template_roots=(template,))
    assert report["overall"] == "failed"
    assert report["claude_hook_health"]["status"] == "error"
    assert any("launcher" in error for error in report["claude_hook_health"]["errors"])
    assert "sybermem_version:" not in (root / ".sybermem" / "project.yaml").read_text(encoding="utf-8")


def test_refresh_project_is_idempotent_when_project_is_fresh(tmp_path: Path) -> None:
    # Given: a project refreshed once from deterministic templates
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    first = refresh_project(project_root, template_roots=(template_root,))

    # When: the same project is refreshed again
    second = refresh_project(project_root, template_roots=(template_root,))

    # Then: the second refresh reports no changes
    assert first["overall"] == "updated"
    assert second["overall"] == "fresh"
    assert second["actions_applied"] == []
    assert second["actions_needed"] == []
    assert second["actions_skipped"] == []
    assert second["files"][".sybermem/INDEX.md:git-tracking"]["status"] == "skipped"


def test_refresh_project_creates_missing_managed_file_from_template(tmp_path: Path) -> None:
    # Given: a template-owned hook is absent from the project
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: the missing hook is copied from the template
    hook_path = project_root / ".sybermem" / "hooks" / "user_prompt.py"
    assert hook_path.read_text(encoding="utf-8") == "# current user prompt hook\n"
    assert ".sybermem/hooks/user_prompt.py" in report["files"]
    assert "create .sybermem/hooks/user_prompt.py from template" in report["actions_applied"]


@pytest.mark.parametrize("host", ["claude", "codex", "opencode", "pi", "gemini", "antigravity", "deepseek"])
def test_shared_launchers_and_project_health(tmp_path: Path, monkeypatch, host: str) -> None:
    import runpy
    from sybermem_core import hook_runtime

    checkout = Path(__file__).resolve().parents[3]
    templates = checkout / "packages/claude-skills/sybermem-init-project/project-files"
    home = tmp_path / "home"
    for key in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(key, str(home))
    install = runpy.run_path(str(checkout / "scripts/global-runtime.py"))["install_release"]
    release = install(checkout, home)
    project = tmp_path / "project"
    project.mkdir()
    init_git_project(project)
    report = refresh_project(project, (templates,), host=host)
    assert report["hook_runtime"]["status"] == "global"
    assert report["overall"] == "updated"
    assert (project / ".claude/settings.json").exists() == (host == "claude")
    assert refresh_project(project, (templates,), host=host)["overall"] == "fresh"
    hooks = project / hook_runtime.HOOKS
    assert all(hook_runtime.is_launcher(hooks / name) for name in hook_runtime.HOOK_NAMES)
    health = hooks / "check_project_health.py"
    if host != "claude":
        result = subprocess.check_output([sys.executable, "-I", "-S", health, "--host", host], cwd=project)
        assert json.loads(result)["overall"] == "fresh"
    assert (release / hook_runtime.HOOKS / health.name).read_bytes() == (templates / hook_runtime.HOOKS / health.name).read_bytes()
    if host == "claude":
        settings = project / ".claude/settings.json"
        before = settings.read_bytes()
        refresh_project(project, (templates,), host="codex")
        assert settings.read_bytes() == before


def test_migration_preserves_custom_files_and_removes_only_launchers(tmp_path, monkeypatch):
    import runpy
    from sybermem_core import hook_runtime

    checkout = Path(__file__).resolve().parents[3]
    templates = checkout / "packages/claude-skills/sybermem-init-project/project-files"
    home = tmp_path / "home"
    for key in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(key, str(home))
    project = tmp_path / "project"
    refresh_project(project, (templates,), host="codex")
    hooks = project / hook_runtime.HOOKS
    original = (hooks / "user_prompt.py").read_bytes()
    custom = hooks / "record_change_on_stop.py"
    custom.write_text("print('my hook')\n", encoding="utf-8")
    record = project / ".sybermem/decisions/choice.md"
    record.parent.mkdir(exist_ok=True)
    record.write_text("Keep this decision.", encoding="utf-8")
    settings = project / ".claude/settings.json"
    settings.parent.mkdir()
    settings.write_bytes(b'{"env":{"OTHER":"keep"}}')
    runpy.run_path(str(checkout / "scripts/global-runtime.py"))["install_release"](checkout, home)
    report = refresh_project(project, (templates,), host="codex")
    assert report["hook_runtime"]["status"] == "partial"
    assert ".sybermem/hooks/record_change_on_stop.py" in report["preserved_custom"]
    assert (hooks / "user_prompt.py.bak").read_bytes() == original
    assert hook_runtime.is_launcher(hooks / "user_prompt.py")
    assert settings.read_bytes() == b'{"env":{"OTHER":"keep"}}'
    deactivate_project_sybermem(project)
    assert not (hooks / "user_prompt.py").exists()
    assert custom.read_text() == "print('my hook')\n"
    assert record.read_text() == "Keep this decision."
    assert (hooks / "user_prompt.py.bak").read_bytes() == original


def test_refresh_project_backs_up_and_replaces_stale_managed_file(tmp_path: Path) -> None:
    # Given: a stale SyberMem-managed hook already exists
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    stale_hook = project_root / ".sybermem" / "hooks" / "user_prompt.py"
    stale_hook.parent.mkdir(parents=True, exist_ok=True)
    stale_hook.write_text("# stale hook\n", encoding="utf-8")

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: the stale hook is backed up and replaced with the template copy
    assert stale_hook.read_text(encoding="utf-8") == "# current user prompt hook\n"
    assert stale_hook.with_suffix(".py.bak").read_text(encoding="utf-8") == "# stale hook\n"
    assert "replace .sybermem/hooks/user_prompt.py from template" in report["actions_applied"]


def test_refresh_project_removes_protocol_block_preserving_custom_content(tmp_path: Path) -> None:
    # Given: AGENTS.md has custom content and a legacy SyberMem protocol block
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    agents = project_root / "AGENTS.md"
    agents.parent.mkdir(parents=True, exist_ok=True)
    agents.write_text(
        "# Custom Agent Notes\n\n"
        "Keep this local workflow.\n\n"
        "<!-- SYBERMEM_SESSION_PROTOCOL:START -->\nold protocol\n<!-- SYBERMEM_SESSION_PROTOCOL:END -->\n\n"
        "Custom footer.\n",
        encoding="utf-8",
    )

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: custom content remains and the protocol block is removed
    content = agents.read_text(encoding="utf-8")
    assert "Keep this local workflow." in content
    assert "Custom footer." in content
    assert "SYBERMEM_SESSION_PROTOCOL" not in content
    assert "old protocol" not in content
    assert report["files"]["AGENTS.md"]["status"] == "updated"
    assert "remove protocol block from AGENTS.md (preserve content outside block)" in report["actions_applied"]


def test_refresh_project_removes_purely_sybermem_instruction_file(tmp_path: Path) -> None:
    # Given: AGENTS.md is purely the SyberMem-managed template (no user content)
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    agents = project_root / "AGENTS.md"
    agents.parent.mkdir(parents=True, exist_ok=True)
    agents.write_text(
        "# SyberMem Project Record System\n\n"
        "<!-- SYBERMEM_SESSION_PROTOCOL:START -->\nold protocol\n<!-- SYBERMEM_SESSION_PROTOCOL:END -->\n\n"
        "## Core Rule\n\nAfter completing meaningful work, run `/sybermem-record` to create a record.\n\n"
        "## Directories\n\n- `.sybermem/changes/` — Feature changes\n"
        "- `.sybermem/decisions/` — Technical decisions\n"
        "- `.sybermem/requirements/` — Requirements / discussions\n"
        "- `.sybermem/bugs/` — Bug fixes\n"
        "- `.sybermem/INDEX.md` — Master index\n\n"
        "## No Record Needed\n\nFormatting adjustments, comment edits, config tweaks with no functional impact.\n",
        encoding="utf-8",
    )

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: the purely SyberMem-managed file is deleted (with a backup)
    assert not agents.exists()
    assert agents.with_suffix(".md.bak").exists()
    assert report["files"]["AGENTS.md"]["status"] == "removed"
    assert "remove AGENTS.md (purely SyberMem-managed)" in report["actions_applied"]


def test_refresh_project_leaves_instruction_file_without_protocol_untouched(tmp_path: Path) -> None:
    # Given: AGENTS.md has user content and no SyberMem protocol block
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    agents = project_root / "AGENTS.md"
    agents.parent.mkdir(parents=True, exist_ok=True)
    agents.write_text("# Team Agent Guide\n\n## Workflow\n\nCustom release workflow.\n", encoding="utf-8")

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: the file is left untouched and reported fresh
    content = agents.read_text(encoding="utf-8")
    assert "Custom release workflow." in content
    assert report["files"]["AGENTS.md"]["status"] == "fresh"
    assert not agents.with_suffix(".md.bak").exists()


def test_refresh_project_creates_missing_claude_settings_from_template(tmp_path: Path) -> None:
    # Given: the project has no Claude settings file
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: settings.json is created from the operational template with global launchers
    settings_path = project_root / ".claude" / "settings.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    hooks = [hook for event in ("UserPromptSubmit", "SessionStart", "Stop")
             for group in settings["hooks"][event] for hook in group["hooks"]]
    assert [hook["args"][1] for hook in hooks] == [
        "user_prompt", "session_start_context", "record_change_on_stop", "recall_outcome_on_stop"
    ]
    assert all(hook["type"] == "command" and Path(hook["command"]).is_absolute()
               and Path(hook["args"][0]) == claude_hook_contract.LAUNCHER_PATH for hook in hooks)
    assert all(hook["args"][2:] == ["--timeout-seconds", "20"] for hook in hooks)
    assert report["files"][".claude/settings.json"]["status"] == "created"
    assert "create .claude/settings.json from template" in report["actions_applied"]


def test_refresh_project_surgically_merges_custom_claude_settings(tmp_path: Path) -> None:
    # Given: custom settings include unrelated keys/hooks plus stale SyberMem hook groups
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    settings_path = project_root / ".claude" / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        json.dumps(
            {
                "permissions": {"allow": ["Bash(pytest:*)"]},
                "env": {"CUSTOM_ENV": "keep", "SYBERMEM_RECORD_MODE": "auto"},
                "hooks": {
                    "PreToolUse": [{"hooks": [{"type": "command", "command": "python custom_pre.py"}]}],
                    "UserPromptSubmit": [
                        {"hooks": [{"type": "command", "command": "python custom_prompt.py"}]},
                        {"hooks": [{"type": "command", "command": "python .sybermem/hooks/detect_record_intent.py"}]},
                        {"hooks": [{"type": "command", "command": "python .sybermem/hooks/task_recall.py"}]},
                    ],
                    "SessionStart": [
                        {"hooks": [{"type": "command", "command": "python custom_session.py"}]},
                        {"hooks": [{"type": "command", "command": "python .sybermem/hooks/session_start_context.py", "timeout": 30}]},
                    ],
                    "Stop": [
                        {"hooks": [{"type": "command", "command": "python custom_stop.py"}]},
                        {"hooks": [{"type": "command", "command": "python .sybermem/hooks/record_change_on_stop.py", "timeout": 60}]},
                        {"hooks": [{"type": "command", "command": "python .sybermem/hooks/recall_outcome_on_stop.py", "timeout": 30}]},
                    ],
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: unrelated settings remain and SyberMem-managed settings are repaired
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    assert settings["permissions"] == {"allow": ["Bash(pytest:*)"]}
    assert settings["env"]["CUSTOM_ENV"] == "keep"
    assert settings["env"]["SYBERMEM_RECORD_MODE"] == "auto"
    assert settings["hooks"]["PreToolUse"] == [{"hooks": [{"type": "command", "command": "python custom_pre.py"}]}]

    user_prompt_commands = [hook["command"] for group in settings["hooks"]["UserPromptSubmit"] for hook in group["hooks"]]
    session_commands = [hook["command"] for group in settings["hooks"]["SessionStart"] for hook in group["hooks"]]
    stop_commands = [hook["command"] for group in settings["hooks"]["Stop"] for hook in group["hooks"]]
    assert "python custom_prompt.py" in user_prompt_commands
    assert len(user_prompt_commands) == 2
    assert "python .sybermem/hooks/detect_record_intent.py" not in user_prompt_commands
    assert "python .sybermem/hooks/task_recall.py" not in user_prompt_commands
    assert session_commands[0] == "python custom_session.py"
    assert session_commands[1] == str(claude_hook_contract.executable_python())
    assert stop_commands[0] == "python custom_stop.py"
    assert stop_commands[1:] == [str(claude_hook_contract.executable_python())] * 2
    assert [hook["args"][1] for group in settings["hooks"]["Stop"] for hook in group["hooks"]
            if hook["type"] == "command" and hook.get("args")] == ["record_change_on_stop", "recall_outcome_on_stop"]
    assert report["files"][".claude/settings.json"]["status"] == "updated"
    assert "merge .claude/settings.json from template" in report["actions_applied"]


def test_refresh_project_json_payload_contains_required_summary_keys(tmp_path: Path) -> None:
    # Given: a minimal project refresh fixture
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: the machine payload includes the CLI contract keys
    assert set(report) >= {
        "root",
        "overall",
        "files",
        "actions_needed",
        "actions_applied",
        "actions_skipped",
        "preserved_custom",
    }
    assert report["root"] == str(project_root.resolve()).replace("\\", "/")
    assert isinstance(report["files"], dict)
    assert isinstance(report["actions_needed"], list)
    assert isinstance(report["actions_applied"], list)
    assert isinstance(report["actions_skipped"], list)
    assert isinstance(report["preserved_custom"], list)


def test_failed_claude_migration_never_stamps_new_or_existing_project(tmp_path: Path, monkeypatch) -> None:
    template_root = tmp_path / "templates"
    seed_templates(template_root)
    monkeypatch.setattr(claude_hook_contract, "probe_claude_version", lambda: (2, 1, 138))
    for existing in (False, True):
        project = tmp_path / ("existing" if existing else "new")
        if existing:
            yaml = project / ".sybermem" / "project.yaml"
            yaml.parent.mkdir(parents=True)
            yaml.write_text("project_id: fixed\nslug: existing\nsybermem_version: 0.1.0\n")
        report = refresh_project(project, template_roots=(template_root,))
        assert report["overall"] == "failed"
        assert report["claude_hooks"] == "disabled_requires_upgrade"
        text = (project / ".sybermem" / "project.yaml").read_text()
        assert ("sybermem_version: 0.1.0" in text) if existing else ("sybermem_version:" not in text)
        monkeypatch.setattr(claude_hook_contract, "probe_claude_version", lambda: (2, 1, 280))
        repaired = refresh_project(project, template_roots=(template_root,))
        assert repaired["overall"] != "failed"
        assert "sybermem_version:" in (project / ".sybermem" / "project.yaml").read_text()
        assert refresh_project(project, template_roots=(template_root,))["overall"] == "fresh"
        monkeypatch.setattr(claude_hook_contract, "probe_claude_version", lambda: (2, 1, 138))


def link_instruction(link: Path, target: str) -> None:
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlink creation unavailable: {exc}")


@pytest.mark.parametrize("guidance", ["# Project rules\n", ""])
def test_shared_agent_instructions_survive_refresh_and_deactivation(tmp_path: Path, guidance: str) -> None:
    root = tmp_path / "project"
    root.mkdir()
    templates = tmp_path / "templates"
    seed_templates(templates)
    agents = root / "AGENTS.md"
    claude = root / "CLAUDE.md"
    legacy = "<!-- SYBERMEM_SESSION_PROTOCOL:START -->\nold\n<!-- SYBERMEM_SESSION_PROTOCOL:END -->\n"
    agents.write_text(guidance + legacy, encoding="utf-8")
    link_instruction(claude, "AGENTS.md")

    assert refresh_project(root, (templates,))["overall"] == "updated"
    assert agents.read_text(encoding="utf-8").strip() == guidance.strip()
    assert refresh_project(root, (templates,))["overall"] == "fresh"
    agents.write_text(guidance + legacy, encoding="utf-8")
    report = deactivate_project_sybermem(root)
    assert claude.as_posix() not in report["changed_files"]
    assert agents.as_posix() in report["changed_files"]
    assert claude.readlink() == Path("AGENTS.md")
    assert claude.read_text(encoding="utf-8").strip() == guidance.strip()


@pytest.mark.parametrize("chain", [False, True])
def test_instruction_cleanup_rejects_other_links(tmp_path: Path, chain: bool) -> None:
    root = tmp_path / "project"
    (root / ".sybermem").mkdir(parents=True)
    outside = tmp_path / "outside.md"
    content = "<!-- SYBERMEM_SESSION_PROTOCOL:START -->private<!-- SYBERMEM_SESSION_PROTOCOL:END -->"
    outside.write_text(content, encoding="utf-8")
    if chain:
        link_instruction(root / "AGENTS.md", "../outside.md")
    link_instruction(root / "CLAUDE.md", "AGENTS.md" if chain else "../outside.md")

    with pytest.raises(ValueError, match="symlink"):
        refresh_project(root, template_roots=())
    with pytest.raises(ValueError, match="symlink"):
        deactivate_project_sybermem(root)
    assert outside.read_text(encoding="utf-8") == content


def test_refresh_project_rejects_managed_symlink_targets(tmp_path: Path) -> None:
    # Given: a project managed hook path is a symlink to a file outside the project
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    outside = tmp_path / "outside.py"
    seed_templates(template_root)
    outside.write_text("# outside\n", encoding="utf-8")
    hook = project_root / ".sybermem" / "hooks" / "user_prompt.py"
    hook.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(outside, hook)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlink creation unavailable: {exc}")

    # When / Then: refresh refuses to follow the symlink and leaves the outside file intact
    with pytest.raises(ValueError, match="managed path is a symlink"):
        refresh_project(project_root, template_roots=(template_root,))
    assert outside.read_text(encoding="utf-8") == "# outside\n"


def test_refresh_project_adds_gitignore_block_for_git_repo(tmp_path: Path) -> None:
    # Given: a git-tracked project with no .gitignore
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    project_root.mkdir()
    init_git_project(project_root)

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: a marker-bounded SyberMem ignore block is created that ignores runtime
    # and scripts but NOT shareable records
    gitignore = project_root / ".gitignore"
    content = gitignore.read_text(encoding="utf-8")
    assert "# >>> SyberMem >>>" in content and "# <<< SyberMem <<<" in content
    assert "/.sybermem/hooks/" in content
    assert "/.sybermem/.recall-debug.jsonl" in content
    assert "/.claude/settings.json" in content
    assert "/.sybermem/changes" not in content
    assert "/.sybermem/INDEX.md" in content
    assert report["files"][".gitignore"]["status"] == "created"
    assert "create .gitignore with SyberMem ignore block" in report["actions_applied"]


def test_refresh_project_skips_gitignore_for_non_git_project(tmp_path: Path) -> None:
    # Given: a project that is not a git repository (no .git)
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: no .gitignore is created and the step is reported fresh (no action)
    assert not (project_root / ".gitignore").exists()
    assert report["files"][".gitignore"]["status"] == "fresh"


def test_refresh_project_gitignore_is_idempotent(tmp_path: Path) -> None:
    # Given: a git repo refreshed once
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    project_root.mkdir()
    init_git_project(project_root)
    refresh_project(project_root, template_roots=(template_root,))

    # When: refreshed again
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: the ignore block is left untouched
    assert report["files"][".gitignore"]["status"] == "fresh"


def test_refresh_project_gitignore_preserves_user_content(tmp_path: Path) -> None:
    # Given: a git repo with an existing user .gitignore
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    project_root.mkdir()
    init_git_project(project_root)
    gitignore = project_root / ".gitignore"
    gitignore.write_text("node_modules/\n*.log\n", encoding="utf-8")

    # When: the project is refreshed
    report = refresh_project(project_root, template_roots=(template_root,))

    # Then: user content is preserved and the SyberMem block is appended
    content = gitignore.read_text(encoding="utf-8")
    assert "node_modules/" in content
    assert "*.log" in content
    assert "# >>> SyberMem >>>" in content
    assert "/.sybermem/INDEX.md" in content
    assert report["files"][".gitignore"]["status"] == "updated"


def test_refresh_project_untracks_tracked_index_without_touching_records_or_commit(tmp_path: Path) -> None:
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    project_root.mkdir()
    init_git_project(project_root)
    records = {
        ".sybermem/changes/one.md": "---\nrecord_id: one\n---\nOne\n",
        ".sybermem/decisions/two.md": "---\nrecord_id: two\n---\nTwo\n",
    }
    for relative, content in records.items():
        target = project_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    index = project_root / ".sybermem" / "INDEX.md"
    index.parent.mkdir(parents=True, exist_ok=True)
    index_bytes = b"# Existing local index\n\nKeep these bytes.\n"
    index.write_bytes(index_bytes)
    git(project_root, "add", ".")
    git(project_root, "commit", "-m", "seed")
    head_before = git(project_root, "rev-parse", "HEAD").stdout.strip()
    record_bytes = {path: (project_root / path).read_bytes() for path in records}

    report = refresh_project(project_root, template_roots=(template_root,))

    assert git(project_root, "check-ignore", ".sybermem/INDEX.md").returncode == 0
    assert git(project_root, "ls-files", "--error-unmatch", ".sybermem/INDEX.md", check=False).returncode != 0
    assert index.exists()
    assert index.read_bytes() == index_bytes
    assert {path: (project_root / path).read_bytes() for path in records} == record_bytes
    assert git(project_root, "rev-parse", "HEAD").stdout.strip() == head_before
    assert report["files"][".sybermem/INDEX.md:git-tracking"]["status"] == "untracked"
    assert "untrack .sybermem/INDEX.md from Git index (working file preserved)" in report["actions_applied"]


def test_refresh_project_skips_untracked_index_in_git_repo(tmp_path: Path) -> None:
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    project_root.mkdir()
    init_git_project(project_root)
    index = project_root / ".sybermem" / "INDEX.md"
    index.parent.mkdir(parents=True)
    original = b"# Untracked index\n"
    index.write_bytes(original)

    report = refresh_project(project_root, template_roots=(template_root,))

    assert index.read_bytes() == original
    assert report["files"][".sybermem/INDEX.md:git-tracking"]["status"] == "skipped"


def test_refresh_project_skips_index_migration_for_non_git_project(tmp_path: Path) -> None:
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    index = project_root / ".sybermem" / "INDEX.md"
    index.parent.mkdir(parents=True)
    original = b"# Non-git index\n"
    index.write_bytes(original)

    report = refresh_project(project_root, template_roots=(template_root,))

    assert index.read_bytes() == original
    assert report["files"][".sybermem/INDEX.md:git-tracking"]["status"] == "skipped"


def test_refresh_project_index_untracking_is_idempotent(tmp_path: Path) -> None:
    template_root = tmp_path / "templates"
    project_root = tmp_path / "project"
    seed_templates(template_root)
    project_root.mkdir()
    init_git_project(project_root)
    index = project_root / ".sybermem" / "INDEX.md"
    index.parent.mkdir(parents=True)
    index.write_bytes(b"# Stable index\n")
    git(project_root, "add", ".sybermem/INDEX.md")
    git(project_root, "commit", "-m", "seed index")

    refresh_project(project_root, template_roots=(template_root,))
    second = refresh_project(project_root, template_roots=(template_root,))

    assert second["files"][".sybermem/INDEX.md:git-tracking"]["status"] == "skipped"
    assert index.exists()
