import json
from pathlib import Path
import runpy

import pytest


ROOT = Path(__file__).resolve().parents[1]
INSTALL = runpy.run_path(str(ROOT / "scripts" / "_install_common.py"))
REMOVE = runpy.run_path(str(ROOT / "scripts" / "safe-managed-remove.py"))


def test_pi_install_is_isolated_idempotent_and_preserves_custom_files(tmp_path, monkeypatch):
    home = tmp_path / "home"
    custom_extension = home / ".pi/agent/extensions/custom.ts"
    custom_extension.parent.mkdir(parents=True)
    custom_extension.write_text("// custom extension\n", encoding="utf-8")
    custom_skill = home / ".pi/agent/sybermem/skills/custom-skill/SKILL.md"
    custom_skill.parent.mkdir(parents=True)
    custom_skill.write_text("# custom\n", encoding="utf-8")

    INSTALL["_install_pi"](ROOT, home, ROOT / "scripts/safe-managed-remove.py")
    agent = home / ".pi/agent"
    extension = agent / "extensions/sybermem.ts"
    skills = agent / "sybermem/skills"
    assert extension.read_text(encoding="utf-8").startswith("// SyberMem Pi extension")
    assert {path.name for path in skills.iterdir() if path.is_dir()} >= set(INSTALL["SKILLS"])
    assert custom_extension.read_text(encoding="utf-8") == "// custom extension\n"
    assert custom_skill.read_text(encoding="utf-8") == "# custom\n"
    assert not (home / ".claude/skills").exists()
    assert not (home / ".agents/skills").exists()
    assert not (home / ".config/opencode").exists()
    assert not (home / ".codex").exists()

    first = extension.read_bytes()
    INSTALL["_install_pi"](ROOT, home, ROOT / "scripts/safe-managed-remove.py")
    assert extension.read_bytes() == first

    manifest = json.loads((ROOT / "scripts/managed-install.json").read_text(encoding="utf-8"))
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    extension.write_text("// modified by user\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="modified Pi extension"):
        REMOVE["uninstall"](home, manifest_path)
    assert (skills / "sybermem-search").is_dir()

    extension.unlink()
    INSTALL["_install_pi"](ROOT, home, ROOT / "scripts/safe-managed-remove.py")
    REMOVE["uninstall"](home, manifest_path)
    assert not extension.exists()
    assert not any((skills / name).exists() for name in INSTALL["SKILLS"])
    assert custom_skill.exists()
    assert custom_extension.exists()


def test_pi_agent_dir_honors_custom_profile(tmp_path, monkeypatch):
    custom = tmp_path / "custom-pi-agent"
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(custom))
    assert INSTALL["pi_agent_dir"](tmp_path / "home") == custom
    monkeypatch.setenv("PI_CODING_AGENT_DIR", "relative/path")
    with pytest.raises(ValueError, match="absolute"):
        INSTALL["pi_agent_dir"](tmp_path / "home")


def test_pi_runtime_has_uninstall_manifest_but_no_claude_launchers(tmp_path, monkeypatch):
    home = tmp_path / "home"
    venv = home / ".claude/sybermem/cli/venv/bin"
    venv.mkdir(parents=True)
    (venv / "python").write_text("", encoding="utf-8")
    (venv / "pip").write_text("", encoding="utf-8")
    monkeypatch.setattr(INSTALL["subprocess"], "run", lambda *args, **kwargs: None)

    INSTALL["_install_runtime"](ROOT, home, deploy_hooks=False)

    runtime = home / ".claude/sybermem"
    assert (runtime / "managed-install.json").is_file()
    assert (runtime / "safe-managed-remove.py").is_file()
    assert (runtime / "VERSION").is_file()
    assert not (runtime / "launch_hook.py").exists()
    assert not (home / ".pi/agent/extensions/sybermem.ts").exists()
