from __future__ import annotations

import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import pytest

from sybermem_core import claude_hook_contract as contract
from sybermem_core import project_refresh
from sybermem_core.project_index import check_project_index
from sybermem_core.project_refresh import refresh_project
from sybermem_core.uninstall import deactivate_project_sybermem


ROOT = Path(__file__).resolve().parents[3]
TEMPLATES = ROOT / "packages/claude-skills/sybermem-init-project/project-files"
INSTALL = runpy.run_path(str(ROOT / "scripts/_install_common.py"))
REMOVE = runpy.run_path(str(ROOT / "scripts/safe-managed-remove.py"))


@pytest.fixture(autouse=True)
def isolate_user_state(monkeypatch, tmp_path):
    monkeypatch.setenv("SYBERMEM_HOME", str(tmp_path / "home/.sybermem"))


def test_codex_migration_round_trip(tmp_path, monkeypatch):
    profile = tmp_path / "custom profile"
    profile.mkdir()
    monkeypatch.setenv("CODEX_HOME", str(profile))
    home = tmp_path / "home"
    registry = profile / "hooks.json"
    target = profile / "hooks/sybermem_session_start.py"
    owned = {"type": "command", "command": f'python "{target}"'}
    custom = {"type": "command", "command": "python other/sybermem_session_start.py"}
    mixed = {"matcher": "startup", "hooks": [custom, owned]}
    registry.write_text(json.dumps({"other": True, "hooks": {"SessionStart": [owned, mixed]}}), encoding="utf-8-sig")
    install = INSTALL["_install_codex_hooks"]
    install(ROOT, home)
    first = registry.read_bytes()
    install(ROOT, home)
    assert registry.read_bytes() == first
    data = json.loads(first)
    assert data["other"] and not (home / ".codex").exists()
    assert len(data["hooks"]) == 5
    assert len(data["hooks"]["SessionStart"]) == 1
    assert data["hooks"]["SessionStart"][0]["matcher"] == "startup"
    assert data["hooks"]["SessionStart"][0]["hooks"][0] == custom
    for event, groups in data["hooks"].items():
        managed = [handler for group in groups for handler in group["hooks"] if handler != custom]
        assert len(managed) == 1 and managed[0]["type"] == "command"
        assert "sybermem_" in managed[0]["command"]
        assert bool(managed[0].get("additionalContextLimit")) == (event in {"SessionStart", "UserPromptSubmit"})
    data["hooks"]["Stop"][0]["hooks"].append(custom)
    registry.write_text(json.dumps(data), encoding="utf-8")
    REMOVE["uninstall"](home, ROOT / "scripts/managed-install.json")
    assert not target.exists()
    assert json.loads(registry.read_bytes()) == {"other": True, "hooks": {
        "SessionStart": [{"matcher": "startup", "hooks": [custom]}], "Stop": [{"hooks": [custom]}],
    }}


def test_codex_scoped_handler_is_not_broadened_on_upgrade(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    target = tmp_path / "hooks/sybermem_session_start.py"
    registry = tmp_path / "hooks.json"
    owned = {"type": "command", "command": f'python "{target}"', "timeout": 20}
    custom = {"type": "command", "command": "python other.py"}
    groups = [{"matcher": "startup", "hooks": [custom, owned]}, {"matcher": "resume", "hooks": [owned]}]
    registry.write_text(json.dumps({"hooks": {"SessionStart": groups}}), encoding="utf-8")
    install = INSTALL["_install_codex_hooks"]
    for _ in range(2):
        install(ROOT, tmp_path / "home")
        updated = json.loads(registry.read_bytes())["hooks"]["SessionStart"]
        assert [group.get("matcher") for group in updated] == ["startup", "resume"]
        assert updated[0]["hooks"][0] == custom
        for group in updated:
            assert group["hooks"][-1]["timeout"] == 20
            assert "venv" in group["hooks"][-1]["command"]


@pytest.mark.parametrize("bad", ["{", "[]", '{"hooks":[]}', '{"hooks":{"Stop":"invalid"}}'])
def test_invalid_codex_registry_is_not_replaced(tmp_path, monkeypatch, bad):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    registry = tmp_path / "hooks.json"
    registry.write_text(bad, encoding="utf-8")
    with pytest.raises(ValueError):
        INSTALL["_install_codex_hooks"](ROOT, tmp_path / "home")
    assert registry.read_text(encoding="utf-8") == bad
    assert not (tmp_path / "hooks").exists()


def test_skill_frontmatter_starts_at_byte_zero():
    for path in (ROOT / "packages/claude-skills").glob("*/SKILL.md"):
        assert path.read_bytes().startswith(b"---"), path.name


def test_codex_only_refresh_without_claude(tmp_path, monkeypatch):
    monkeypatch.setattr(contract, "probe_claude_version", lambda: None)
    report = refresh_project(tmp_path, (TEMPLATES,))
    assert report["overall"] == "updated"
    assert report["claude_hooks"] == "not_configured"
    assert not (tmp_path / ".claude").exists()
    assert (tmp_path / ".sybermem/project.yaml").is_file()
    assert refresh_project(tmp_path, (TEMPLATES,))["overall"] == "fresh"


def test_codex_only_health_does_not_require_claude_or_instruction_files(tmp_path, monkeypatch):
    monkeypatch.setattr(contract, "probe_claude_version", lambda: None)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    refresh_project(tmp_path, (TEMPLATES,), host="codex")
    hook = tmp_path / ".sybermem/hooks/check_project_health.py"
    report = json.loads(subprocess.check_output([sys.executable, hook, "--read-only", "--host", "codex"], cwd=tmp_path))
    assert report["overall"] == "fresh" and report["actions_needed"] == []
    assert report["files"][".claude/settings.json"]["status"] == "not_configured"
    assert not (tmp_path / ".claude").exists()


def test_explicit_codex_setup_preserves_claude_settings(tmp_path, monkeypatch):
    def unexpected_probe():
        raise AssertionError("Codex setup should not probe Claude Code")

    monkeypatch.setattr(contract, "probe_claude_version", unexpected_probe)
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    settings.write_bytes(b'{"custom":true}')
    report = refresh_project(tmp_path, (TEMPLATES,), host="codex")
    assert report["overall"] == "updated"
    assert settings.read_bytes() == b'{"custom":true}'
    assert not settings.with_suffix(".json.sybermem.bak").exists()


def test_pi_only_refresh_uses_its_templates_without_claude_wiring(tmp_path, monkeypatch):
    pi_templates = tmp_path / "pi/project-files"
    shutil.copytree(TEMPLATES, pi_templates)
    monkeypatch.setattr(project_refresh, "GLOBAL_TEMPLATE_PROJECT_FILES",
                        (tmp_path / "absent-claude", tmp_path / "absent-opencode",
                         tmp_path / "absent-codex", pi_templates))
    monkeypatch.setattr(contract, "probe_claude_version",
                        lambda: (_ for _ in ()).throw(AssertionError("Pi setup must not probe Claude Code")))
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    settings.write_bytes(b'{"custom":true}')

    report = refresh_project(tmp_path, host="pi")

    assert report["claude_hooks"] == "not_configured"
    assert settings.read_bytes() == b'{"custom":true}'
    assert (tmp_path / ".sybermem/hooks/user_prompt.py").is_file()
    assert not settings.with_suffix(".json.sybermem.bak").exists()


def test_gemini_only_refresh_uses_its_templates_without_claude_wiring(tmp_path, monkeypatch):
    gemini_templates = tmp_path / "gemini/project-files"
    shutil.copytree(TEMPLATES, gemini_templates)
    monkeypatch.setattr(project_refresh, "GLOBAL_TEMPLATE_PROJECT_FILES",
                        (tmp_path / "absent-claude", tmp_path / "absent-opencode",
                         tmp_path / "absent-codex", tmp_path / "absent-pi", gemini_templates))
    monkeypatch.setattr(contract, "probe_claude_version",
                        lambda: (_ for _ in ()).throw(AssertionError("Gemini setup must not probe Claude Code")))
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    settings.write_bytes(b'{"custom":true}')

    report = refresh_project(tmp_path, host="gemini")

    assert report["claude_hooks"] == "not_configured"
    assert settings.read_bytes() == b'{"custom":true}'
    assert (tmp_path / ".sybermem/hooks/user_prompt.py").is_file()
    assert not settings.with_suffix(".json.sybermem.bak").exists()


def test_antigravity_only_refresh_uses_its_templates_without_claude_wiring(tmp_path, monkeypatch):
    antigravity_templates = tmp_path / "antigravity/project-files"
    shutil.copytree(TEMPLATES, antigravity_templates)
    monkeypatch.setattr(project_refresh, "GLOBAL_TEMPLATE_PROJECT_FILES",
                        (tmp_path / "absent-claude", tmp_path / "absent-opencode",
                         tmp_path / "absent-codex", tmp_path / "absent-pi",
                         tmp_path / "absent-gemini", antigravity_templates))
    monkeypatch.setattr(contract, "probe_claude_version",
                        lambda: (_ for _ in ()).throw(AssertionError("Antigravity setup must not probe Claude Code")))
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    settings.write_bytes(b'{"custom":true}')

    report = refresh_project(tmp_path, host="antigravity")

    assert report["claude_hooks"] == "not_configured"
    assert settings.read_bytes() == b'{"custom":true}'
    assert (tmp_path / ".sybermem/hooks/user_prompt.py").is_file()
    assert not settings.with_suffix(".json.sybermem.bak").exists()


def test_deepseek_only_refresh_uses_its_templates_without_claude_wiring(tmp_path, monkeypatch):
    deepseek_templates = tmp_path / "deepseek/project-files"
    shutil.copytree(TEMPLATES, deepseek_templates)
    monkeypatch.setattr(project_refresh, "GLOBAL_TEMPLATE_PROJECT_FILES",
                        (tmp_path / "absent-claude", tmp_path / "absent-opencode",
                         tmp_path / "absent-codex", tmp_path / "absent-pi",
                         tmp_path / "absent-gemini", tmp_path / "absent-antigravity",
                         deepseek_templates))
    monkeypatch.setattr(contract, "probe_claude_version",
                        lambda: (_ for _ in ()).throw(AssertionError("DeepSeek setup must not probe Claude Code")))
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    settings.write_bytes(b'{"custom":true}')

    report = refresh_project(tmp_path, host="deepseek")

    assert report["claude_hooks"] == "not_configured"
    assert settings.read_bytes() == b'{"custom":true}'
    assert (tmp_path / ".sybermem/hooks/user_prompt.py").is_file()
    assert not settings.with_suffix(".json.sybermem.bak").exists()


def test_project_deactivation_silences_codex_until_refresh(tmp_path):
    root = tmp_path / "project"
    home = tmp_path / "home"
    refresh_project(root, (TEMPLATES,), host="codex")
    deactivate_project_sybermem(root)
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "SYBERMEM_HOME": str(home / ".sybermem")}
    for name in ("session_start", "user_prompt", "session_end", "stop", "post_compact"):
        result = subprocess.run([sys.executable, ROOT / f".codex/hooks/{name}.py"], cwd=root, env=env,
                                input=b'{"prompt":"Record this change to the cache policy"}', capture_output=True, check=True)
        assert not result.stdout and not result.stderr
    assert not (root / ".sybermem/.codex-compact-marker.json").exists()
    assert not (root / ".sybermem/.record-intent.json").exists()
    assert (root / ".sybermem/project.yaml").exists()
    assert refresh_project(root, (TEMPLATES,), host="codex")["overall"] == "updated"
    subprocess.run([sys.executable, ROOT / ".codex/hooks/post_compact.py"], cwd=root, env=env, input=b'{}', check=True)
    assert (root / ".sybermem/.codex-compact-marker.json").exists()


def test_fresh_clone_rebuilds_index_and_uses_selected_templates(tmp_path, monkeypatch):
    root = tmp_path / "clone"
    decisions = root / ".sybermem/decisions"
    decisions.mkdir(parents=True)
    (root / ".sybermem/project.yaml").write_text("project_id: clone\nslug: clone\n", encoding="utf-8")
    (decisions / "cache.md").write_text(
        "---\ntype: decision\nrecord_id: decision-001\ndate: 2026-01-01\ntitle: Cache policy\n"
        "key_conclusion: Refresh asynchronously\n---\n", encoding="utf-8")
    stale = tmp_path / "old-claude"
    (stale / ".sybermem/hooks").mkdir(parents=True)
    (stale / ".sybermem/hooks/user_prompt.py").write_text("stale", encoding="utf-8")
    monkeypatch.setattr(project_refresh, "GLOBAL_TEMPLATE_PROJECT_FILES", (stale, tmp_path / "opencode", TEMPLATES))
    monkeypatch.setattr(project_refresh, "discover_template_roots", lambda: (stale, TEMPLATES))
    assert refresh_project(root, host="codex")["overall"] == "updated"
    assert check_project_index(root)
    assert "decision-001" in (root / ".sybermem/INDEX.md").read_text(encoding="utf-8")
    assert (root / ".sybermem/hooks/user_prompt.py").read_text(encoding="utf-8") == (TEMPLATES / ".sybermem/hooks/user_prompt.py").read_text(encoding="utf-8")
    assert refresh_project(root, host="codex")["overall"] == "fresh"


def test_no_claude_template_is_not_a_successful_claude_install(tmp_path):
    with pytest.raises(ValueError, match="template"):
        refresh_project(tmp_path, (), host="claude")
    assert not (tmp_path / ".sybermem").exists()


def test_migrate_legacy_claude_exec_and_preserve_foreign_entries(tmp_path, monkeypatch):
    launcher = tmp_path / "home/launch_hook.py"
    launcher.parent.mkdir()
    launcher.touch()
    monkeypatch.setattr(contract, "LAUNCHER_PATH", launcher)
    monkeypatch.setattr(contract, "probe_claude_version", lambda: (2, 1, 348))
    root = tmp_path / "project"
    settings = root / ".claude/settings.json"
    settings.parent.mkdir(parents=True)
    custom = {"type": "command", "command": "my-tool", "args": ["other"]}
    old = {"type": "exec", "command": sys.executable, "args": [str(launcher), "user_prompt", "--timeout-seconds", "5"], "timeout": 10}
    settings.write_text(json.dumps({"hooks": {"UserPromptSubmit": [{"hooks": [old, custom]}]}}), encoding="utf-8")
    assert refresh_project(root, (TEMPLATES,))["overall"] == "updated"
    groups = json.loads(settings.read_bytes())["hooks"]
    assert groups["UserPromptSubmit"][0]["hooks"][1] == custom
    assert all(hook["type"] == "command" for entries in groups.values() for group in entries for hook in group["hooks"])
    assert refresh_project(root, (TEMPLATES,))["overall"] == "fresh"
    deactivate_project_sybermem(root)
    assert json.loads(settings.read_bytes())["hooks"] == {"UserPromptSubmit": [{"hooks": [custom]}]}


def test_claude_numeric_topic_hit_and_miss(tmp_path, monkeypatch):
    for key in ("HOME", "USERPROFILE", "SYBERMEM_HOME"):
        monkeypatch.setenv(key, str(tmp_path / "home"))
    monkeypatch.setattr(contract, "probe_claude_version", lambda: None)
    refresh_project(tmp_path, (TEMPLATES,))
    decisions = tmp_path / ".sybermem/decisions"
    decisions.mkdir(exist_ok=True)
    (decisions / "cache.md").write_text(
        "---\nrecord_id: decision-001\ntype: decision\ndate: 2026-12-01\ntitle: 商品缓存刷新\n"
        "topics: [商品缓存, catalog]\nkey_conclusion: 商品缓存刷新使用消息队列\n---\nQueue refresh.\n", encoding="utf-8")
    hook = tmp_path / ".sybermem/hooks/user_prompt.py"
    for prompt in ("请解释一下商品缓存刷新为什么要使用消息队列", "商品缓存", "商品缓存刷新", "decision-001",
                   "Tell me about an unrelated itinerary", "/商品缓存", "好的"):
        result = subprocess.run([sys.executable, str(hook)], cwd=tmp_path, text=True, capture_output=True,
                                encoding="utf-8", input=json.dumps({"prompt": prompt}), check=True, timeout=10)
        if prompt.startswith(("Tell", "/")) or prompt == "好的":
            assert not result.stdout
        else:
            assert "decision-001" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
