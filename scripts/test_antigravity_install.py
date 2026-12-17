import json
from pathlib import Path
import runpy
import shutil

import pytest


ROOT = Path(__file__).resolve().parents[1]
INSTALL = runpy.run_path(str(ROOT / "scripts" / "_install_common.py"))
REMOVE = runpy.run_path(str(ROOT / "scripts" / "safe-managed-remove.py"))


def test_antigravity_refuses_custom_sybermem_plugin(tmp_path):
    home = tmp_path / "home"
    managed = home / ".gemini/config/plugins/sybermem"
    managed.mkdir(parents=True)
    (managed / "plugin.json").write_text('{"name":"custom"}\n', encoding="utf-8")
    with pytest.raises(RuntimeError, match="custom Antigravity plugin"):
        INSTALL["_install_antigravity"](ROOT, home)


def test_antigravity_removes_managed_plugin_and_preserves_custom_plugin(tmp_path):
    home = tmp_path / "home"
    custom_dir = home / ".gemini/config/plugins/custom"
    custom_dir.mkdir(parents=True)
    (custom_dir / "plugin.json").write_text('{"name":"custom"}\n', encoding="utf-8")
    managed = home / ".gemini/config/plugins/sybermem"
    managed.mkdir()
    (managed / "plugin.json").write_text('{"name":"sybermem","version":"0.13.0"}\n', encoding="utf-8")
    (managed / "skills/sybermem-search").mkdir(parents=True)

    manifest = json.loads((ROOT / "scripts/managed-install.json").read_text(encoding="utf-8"))
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    REMOVE["uninstall"](home, manifest_path)
    assert not managed.exists()
    assert custom_dir.exists()


@pytest.mark.skipif(shutil.which("agy") is None, reason="agy CLI is not installed")
def test_antigravity_install_converts_gemini_extension(tmp_path):
    home = tmp_path / "home"
    INSTALL["_install_antigravity"](ROOT, home)
    target = home / ".gemini/config/plugins/sybermem"
    data = json.loads((target / "plugin.json").read_text(encoding="utf-8"))
    assert data["name"] == "sybermem"
    assert len([path for path in (target / "skills").iterdir() if path.is_dir()]) >= 13
