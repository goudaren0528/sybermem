"""Exercise the installed CLI outside the checkout and the developer's home."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import venv


ROOT = Path(__file__).resolve().parents[1]


def check_install(base: Path) -> None:
    home = base / "isolated home"
    environment = home / ".claude/sybermem/cli/venv"
    venv.create(environment, with_pip=True)
    binaries = environment / ("Scripts" if os.name == "nt" else "bin")
    python = binaries / ("python.exe" if os.name == "nt" else "python")
    cli = binaries / ("sybermem.exe" if os.name == "nt" else "sybermem")
    subprocess.run(
        [python, "-m", "pip", "install", ROOT / "packages/core", ROOT / "packages/cli"],
        cwd=base, check=True,
    )
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    env.update(HOME=str(home), USERPROFILE=str(home), SYBERMEM_HOME=str(home / ".sybermem"),
               CODEX_HOME=str(home / "codex profile"), CLAUDE_CONFIG_DIR=str(home / ".claude"),
               PYTHONUTF8="1", SYBERMEM_NO_REMOTE_CHECK="1")
    env.pop("PYTHONPATH", None)
    subprocess.run([cli, "--help"], cwd=base, env=env, check=True)
    command = [cli, "resume", "--format", "json"]
    missing = subprocess.run(command, cwd=base, env=env, capture_output=True, text=True)
    if missing.returncode != 1 or "No SyberMem project root found" not in missing.stderr:
        raise RuntimeError("Expected a missing-project error outside a project")

    project = base / "project with spaces"
    memory = project / ".sybermem"
    decisions = memory / "decisions"
    decisions.mkdir(parents=True)
    (memory / "project.yaml").write_text("project_id: prj_smoke\nslug: smoke\n", encoding="utf-8")
    (decisions / "2026-01-01-001-cache.md").write_text(
        "---\ntype: decision\nrecord_id: decision-001\ndate: 2026-01-01\n"
        "title: Cache policy\nstatus: accepted\n---\n\nRefresh asynchronously.\n",
        encoding="utf-8",
    )
    checkpoint = json.loads(subprocess.check_output(command, cwd=project, env=env))
    if checkpoint["project"]["project_id"] != "prj_smoke" or checkpoint["progress"][0]["record_id"] != "decision-001":
        raise RuntimeError("Installed CLI did not resume the fixture decision")
    print("OK: installed CLI, missing-project diagnostic and decision resume")
    check_hooks(project, home, env, cli, python)
    subprocess.run([cli, "uninstall", "--scope", "project", "--format", "json"], cwd=project, env=env, check=True)
    if not json.loads(subprocess.check_output(command, cwd=project, env=env))["progress"]:
        raise RuntimeError("Project deactivation made history unavailable")
    if os.name == "nt":
        uninstall = [sys.executable, home / ".claude/sybermem/safe-managed-remove.py", "uninstall", "--home", home,
                     "--manifest", home / ".claude/sybermem/managed-install.json"]
    else:
        uninstall = [cli, "uninstall", "--scope", "global", "--yes", "--format", "json"]
    subprocess.run(uninstall, cwd=project, env=env, check=True)
    profile = Path(env["CODEX_HOME"])
    if cli.exists() or json.loads((profile / "hooks.json").read_bytes())["hooks"] or not any(decisions.glob("*.md")):
        raise RuntimeError("Uninstall did not preserve history and remove managed components")
    print("OK: deactivation, manual history and global uninstall")


def check_hooks(project: Path, home: Path, env: dict[str, str], cli: Path, python: Path) -> None:
    profile = Path(env["CODEX_HOME"])
    subprocess.run(["git", "init", "-q"], cwd=project, env=env, check=True)
    subprocess.run([sys.executable, ROOT / "scripts/_install_common.py", "codex-hooks"], cwd=project, env=env, check=True)
    subprocess.run([sys.executable, ROOT / "scripts/claude-runtime-deploy.py", "--root", ROOT, "--home", home],
                   cwd=project, env=env, check=True)
    subprocess.run([sys.executable, ROOT / "scripts/global-runtime.py", "--root", ROOT, "--home", home],
                   cwd=project, env=env, check=True)
    template = "sybermem-init-project"
    shutil.copytree(ROOT / "packages/claude-skills" / template, home / ".agents/skills" / template)
    command = [cli, "project", "refresh", "--host", "codex", "--root", project, "--format", "json"]
    for expected in ("updated", "fresh"):
        report = json.loads(subprocess.check_output(command, cwd=project, env=env))
        if report["hook_runtime"]["status"] != "global":
            raise RuntimeError("Project launchers did not bind the global hook runtime")
        if report["overall"] != expected or (project / ".claude/settings.json").exists():
            raise RuntimeError("Unexpected host-specific project refresh result")
    subprocess.run([cli, "project", "index", "check"], cwd=project, env=env, check=True)
    hooks = json.loads((profile / "hooks.json").read_bytes())["hooks"]
    if set(hooks) != {"UserPromptSubmit", "SessionStart", "SessionEnd", "Stop", "PostCompact"}:
        raise RuntimeError("Missing Codex events")
    registered = hooks["UserPromptSubmit"][0]["hooks"][0]["command"]
    codex = [str(python), str(profile / "hooks/sybermem_user_prompt.py")]
    if registered != (subprocess.list2cmdline(codex) if os.name == "nt" else shlex.join(codex)):
        raise RuntimeError("Invalid Codex command")
    claude = [sys.executable, str(home / ".claude/sybermem/launch_hook.py"), "user_prompt"]
    successor = project / ".sybermem/decisions/2026-01-02-002-cache.md"
    successor.write_text(
        "---\ntype: decision\nrecord_id: decision-002\ndate: 2026-01-02\nsupersedes: decision-001\n"
        "title: 商品缓存刷新\ntopics: [商品缓存, catalog]\nkey_conclusion: 商品缓存刷新使用版本号\n---\nVersioned reads.\n",
        encoding="utf-8",
    )
    previous = "decision-32934a9f9d304b28877f16b97594a027"
    current = "decision-40262c2bd8db444aa1824f98b791922b"
    (successor.parent / f"2026-01-03-{previous}-report.md").write_text(
        f"---\ntype: decision\nrecord_id: {previous}\ndate: 2026-01-03\n"
        "title: Previous layout\nkey_conclusion: Sort columns alphabetically\n---\n", encoding="utf-8")
    (successor.parent / f"2026-01-04-{current}-report.md").write_text(
        f"---\ntype: decision\nrecord_id: {current}\ndate: 2026-01-04\nsupersedes: {previous}\n"
        "title: Shipping report export\ntopics: [运单导出, shipping]\n"
        "key_conclusion: Preserve carrier column order\n---\n", encoding="utf-8")
    subprocess.run([cli, "project", "index", "build"], cwd=project, env=env, check=True)
    subprocess.run([cli, "project", "index", "check"], cwd=project, env=env, check=True)
    nested = project / "src"
    nested.mkdir()
    for hook in (codex, claude):
        for query in ("请解释商品缓存刷新为什么使用版本号", "decision-001", "unrelated travel itinerary"):
            raw = subprocess.check_output(hook, input=json.dumps({"prompt": query}).encode(), cwd=nested, env=env, timeout=12)
            if query.startswith("unrelated"):
                if raw:
                    raise RuntimeError("Unexpected context on an unrelated prompt")
                continue
            context = json.loads(raw)["hookSpecificOutput"]["additionalContext"]
            if "decision-002" not in context or "版本号" not in context or "回复的第一行" in context or "请解释" in context:
                raise RuntimeError("Installed prompt hook returned incorrect context")
        for query in (previous, "Shipping report export", "运单导出", "请说明运单导出的格式"):
            raw = subprocess.check_output(hook, input=json.dumps({"prompt": query}).encode(), cwd=nested, env=env, timeout=12)
            if not raw:
                raise RuntimeError(f"{Path(hook[1]).name} returned no context for shipping fixture: {query}")
            context = json.loads(raw)["hookSpecificOutput"]["additionalContext"]
            if current not in context or "Preserve carrier column order" not in context or "Sort columns alphabetically" in context:
                raise RuntimeError("Installed prompt hook missed the current shipping decision")
    for journal in (".recall-debug.jsonl", ".memory-usage.jsonl"):
        text = (project / ".sybermem" / journal).read_text(encoding="utf-8")
        if "请解释" in text or "unrelated travel itinerary" in text:
            raise RuntimeError("Raw prompt appeared in a journal")
    print("OK: independent setup and installed Codex/Claude handlers, including supersession and abstention")
    (project / "INSTALL.md").write_text("New installation guidance.\n", encoding="utf-8")
    proposal = json.loads(subprocess.check_output([cli, "record", "propose", "--format", "json"], cwd=nested, env=env))
    if proposal.get("write_authorized") is not False or "INSTALL.md" not in proposal.get("changed_files", []):
        raise RuntimeError("Installed CLI did not return a bounded read-only record proposal")
    stop = [str(python), str(profile / "hooks/sybermem_stop.py")]
    stop_output = json.loads(subprocess.check_output(stop, input=b'{"hookEventName":"Stop","stop_hook_active":false}', cwd=nested, env=env, timeout=12))
    if set(stop_output) != {"systemMessage"}:
        raise RuntimeError("Installed Codex Stop must emit only a notification")
    message = stop_output["systemMessage"]
    if "SyberMem draft" not in message or "/sybermem-record" not in message or "INSTALL.md" in message:
        raise RuntimeError("Installed Codex Stop did not hand off a record draft")
    if list((project / ".sybermem/changes").glob("*.md")):
        raise RuntimeError("Read-only proposal unexpectedly created a durable record")
    print("OK: installed CLI proposal and Codex Stop draft handoff remain read-only")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check_install(Path(directory).resolve())
