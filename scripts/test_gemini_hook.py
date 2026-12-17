import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "packages/gemini-extension/hooks/before_agent.py"


def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    decisions = root / ".sybermem/decisions"
    decisions.mkdir(parents=True)
    (root / ".sybermem/project.yaml").write_text(
        "project_id: gemini-hook\nslug: gemini-hook\n", encoding="utf-8"
    )
    (decisions / "cache.md").write_text(
        "---\ntype: decision\nrecord_id: decision-001\ndate: 2026-01-01\n"
        "title: 商品缓存刷新\ntopics: [商品缓存]\n"
        "key_conclusion: 商品缓存刷新使用消息队列\n---\n",
        encoding="utf-8",
    )
    return root


def run_hook(root: Path, prompt: str, *, enabled: bool, home: Path):
    env = {
        **os.environ,
        "HOME": str(home),
        "SYBERMEM_HOME": str(home / ".sybermem"),
        "SYBERMEM_NO_REMOTE_CHECK": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if enabled:
        env["SYBERMEM_GEMINI_AUTO_RECALL"] = "1"
    else:
        env.pop("SYBERMEM_GEMINI_AUTO_RECALL", None)
    result = subprocess.run(
        [sys.executable, str(HOOK)],
        cwd=root,
        env=env,
        input=json.dumps({"hook_event_name": "BeforeAgent", "prompt": prompt}),
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0
    return json.loads(result.stdout)


def test_gemini_before_agent_is_opt_in_and_emits_recall(tmp_path):
    root = project(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    assert run_hook(root, "请说明商品缓存的刷新逻辑", enabled=False, home=home) == {}
    payload = run_hook(root, "请说明商品缓存的刷新逻辑", enabled=True, home=home)
    context = payload["hookSpecificOutput"]["additionalContext"]
    assert "decision-001" in context and "商品缓存刷新" in context
    assert run_hook(root, "unrelated tulip garden itinerary", enabled=True, home=home) == {}
