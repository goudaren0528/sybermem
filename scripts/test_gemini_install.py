import json
from pathlib import Path
import runpy
import shutil

import pytest


ROOT = Path(__file__).resolve().parents[1]
INSTALL = runpy.run_path(str(ROOT / "scripts" / "_install_common.py"))
REMOVE = runpy.run_path(str(ROOT / "scripts" / "safe-managed-remove.py"))


def test_gemini_install_is_isolated_idempotent_and_preserves_custom_extensions(tmp_path):
    home = tmp_path / "home"
    custom = home / ".gemini/extensions/custom/gemini-extension.json"
    custom.parent.mkdir(parents=True)
    custom.write_text('{"name":"custom","version":"1.0.0"}\n', encoding="utf-8")

    INSTALL["_install_gemini"](ROOT, home, ROOT / "scripts/safe-managed-remove.py")
    extension = home / ".gemini/extensions/sybermem"
    manifest = json.loads((extension / "gemini-extension.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "sybermem" and manifest["metadata"]["managedBy"] == "sybermem"
    assert (extension / "GEMINI.md").is_file()
    assert (extension / "commands/sybermem/recall.toml").is_file()
    assert len([path for path in (extension / "skills").iterdir() if path.is_dir()]) == 13
    assert custom.read_text(encoding="utf-8") == '{"name":"custom","version":"1.0.0"}\n'
    assert not (home / ".claude/skills").exists()
    assert not (home / ".agents/skills").exists()
    assert not (home / ".config/opencode").exists()
    assert not (home / ".codex").exists()

    first = (extension / "gemini-extension.json").read_bytes()
    INSTALL["_install_gemini"](ROOT, home, ROOT / "scripts/safe-managed-remove.py")
    assert (extension / "gemini-extension.json").read_bytes() == first

    full_manifest = json.loads((ROOT / "scripts/managed-install.json").read_text(encoding="utf-8"))
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(full_manifest), encoding="utf-8")
    (extension / "gemini-extension.json").write_text('{"name":"custom"}\n', encoding="utf-8")
    with pytest.raises(RuntimeError, match="custom Gemini extension"):
        REMOVE["uninstall"](home, manifest_path)
    assert (extension / "skills/sybermem-search").is_dir()

    shutil.rmtree(extension)
    INSTALL["_install_gemini"](ROOT, home, ROOT / "scripts/safe-managed-remove.py")
    REMOVE["uninstall"](home, manifest_path)
    assert not extension.exists()
    assert custom.exists()


def test_gemini_home_honors_custom_profile(tmp_path, monkeypatch):
    custom = tmp_path / "gemini-config"
    monkeypatch.setenv("GEMINI_CLI_HOME", str(custom))
    assert INSTALL["gemini_home"](tmp_path / "home") == custom
    monkeypatch.setenv("GEMINI_CLI_HOME", "relative/path")
    with pytest.raises(ValueError, match="absolute"):
        INSTALL["gemini_home"](tmp_path / "home")


def test_gemini_install_warns_when_codex_skills_take_precedence(tmp_path, capsys):
    home = tmp_path / "home"
    (home / ".agents/skills/sybermem-search").mkdir(parents=True)
    INSTALL["_install_gemini"](ROOT, home, ROOT / "scripts/safe-managed-remove.py")
    output = capsys.readouterr().out
    assert "Gemini may prefer those Codex copies" in output
    assert "1 SyberMem skills" in output
