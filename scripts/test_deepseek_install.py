import json
from pathlib import Path
import runpy


ROOT = Path(__file__).resolve().parents[1]
INSTALL = runpy.run_path(str(ROOT / "scripts" / "_install_common.py"))
REMOVE = runpy.run_path(str(ROOT / "scripts" / "safe-managed-remove.py"))


def test_deepseek_uses_dedicated_skills_and_preserves_custom_skills(tmp_path):
    home = tmp_path / "home"
    custom = home / ".dsh/skills/custom-skill/SKILL.md"
    custom.parent.mkdir(parents=True)
    custom.write_text("# custom\n", encoding="utf-8")

    remover = ROOT / "scripts/safe-managed-remove.py"
    INSTALL["_sync_skills"](ROOT / "packages/claude-skills", home, remover, "deepseek")
    skills = home / ".dsh/skills"
    assert {path.name for path in skills.iterdir() if path.is_dir()} >= set(INSTALL["SKILLS"])
    assert custom.read_text(encoding="utf-8") == "# custom\n"
    assert not (home / ".agents/skills").exists()
    assert not (home / ".claude/skills").exists()
    assert not (home / ".config/opencode").exists()
    assert not (home / ".gemini").exists()

    first = (skills / "sybermem-search/SKILL.md").read_bytes()
    INSTALL["_sync_skills"](ROOT / "packages/claude-skills", home, remover, "deepseek")
    assert (skills / "sybermem-search/SKILL.md").read_bytes() == first

    manifest = json.loads((ROOT / "scripts/managed-install.json").read_text(encoding="utf-8"))
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    REMOVE["uninstall"](home, manifest_path)
    assert not (skills / "sybermem-search").exists()
    assert custom.exists()
