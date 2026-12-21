from __future__ import annotations

import os
from pathlib import Path
import json
import runpy
import shlex
import shutil
import subprocess
import sys
from typing import Final
from uuid import uuid4


SKILLS: Final = (
    "sybermem-init-project", "sybermem-record", "sybermem-summary", "sybermem-resume",
    "sybermem-digest", "sybermem-phase-analyze", "using-sybermem", "sybermem-update",
    "sybermem-search", "sybermem-theme-digest", "sybermem-habit",
    "sybermem-uninstall", "sybermem-install",
)
RETIRED_SKILLS: Final = ("sybermem-phase-confirm", "sybermem-team-publish", "sybermem-team-summary", "sybermem-link")
PI_EXTENSION_MARKER: Final = "// SyberMem Pi extension"
GEMINI_EXTENSION_NAME: Final = "sybermem"
ANTIGRAVITY_PLUGIN_NAME: Final = "sybermem"
# (event, source file, installed name, statusMessage shown in Codex UI, additionalContextLimit)
# statusMessage is Codex's per-handler UI status line — the one visibility channel that
# is reliably rendered in Codex Desktop, so the wording tells the user SyberMem is
# actively injecting memory this turn (B1).
CODEX_EVENTS: Final = (
    ("UserPromptSubmit", "user_prompt.py", "sybermem_user_prompt.py", "SyberMem：召回相关项目记忆…", 6000),
    ("SessionStart", "session_start.py", "sybermem_session_start.py", "SyberMem：加载项目记忆与规范…", 6000),
    ("SessionEnd", "session_end.py", "sybermem_session_end.py", "SyberMem：结算本会话召回命中…", None),
    ("Stop", "stop.py", "sybermem_stop.py", "SyberMem：检查是否需要记录本次改动…", None),
    ("PostCompact", "post_compact.py", "sybermem_post_compact.py", "SyberMem：标记 compaction 以便下次会话续接…", None),
)


def _copy_tree(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target, dirs_exist_ok=True)


def _remove_managed(root: Path, name: str, remover: Path) -> None:
    subprocess.run(
        [sys.executable, str(remover), "child", "--root", str(root), "--name", name],
        check=True,
    )


def _sync_skills(source: Path, home: Path, remover: Path, host: str = "all") -> None:
    for client, target, label in (
        ("claude", home / ".claude" / "skills", "Claude Code"),
        ("opencode", home / ".config" / "opencode" / "skills", "OpenCode"),
        ("codex", home / ".agents" / "skills", "Codex"),
        ("deepseek", home / ".dsh" / "skills", "DeepSeek Harness"),
    ):
        if host not in ("all", client):
            continue
        target.mkdir(parents=True, exist_ok=True)
        for name in RETIRED_SKILLS:
            _remove_managed(target, name, remover)
        for name in SKILLS:
            skill_source = source / name
            if skill_source.is_dir():
                _remove_managed(target, name, remover)
                _copy_tree(skill_source, target / name)
                if client == "codex":
                    print(f"  [{label}] updated: ${name}")
                else:
                    print(f"  [{label}] updated: /{name}")


def pi_agent_dir(home: Path) -> Path:
    raw = os.environ.get("PI_CODING_AGENT_DIR")
    path = Path(raw).expanduser() if raw else home / ".pi" / "agent"
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("PI_CODING_AGENT_DIR must be an absolute path without '..'")
    return path


def gemini_home(home: Path) -> Path:
    raw = os.environ.get("GEMINI_CLI_HOME")
    path = Path(raw).expanduser() if raw else home
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("GEMINI_CLI_HOME must be an absolute path without '..'")
    return path


def _install_gemini(root: Path, home: Path, remover: Path) -> None:
    source = root / "packages" / "gemini-extension"
    manifest = json.loads((source / "gemini-extension.json").read_text(encoding="utf-8"))
    if manifest.get("name") != GEMINI_EXTENSION_NAME or manifest.get("metadata", {}).get("managedBy") != "sybermem":
        raise RuntimeError("Invalid managed Gemini extension source")
    if not (source / "GEMINI.md").is_file() or not (source / "skills").is_dir():
        raise FileNotFoundError("Gemini extension is missing GEMINI.md or skills")
    extensions = gemini_home(home) / ".gemini" / "extensions"
    target = extensions / GEMINI_EXTENSION_NAME
    registry = runpy.run_path(str(remover))
    registry["_assert_no_linked_ancestor"](target)
    extensions.mkdir(parents=True, exist_ok=True)
    exists = target.exists() or target.is_symlink()
    if exists:
        if target.is_symlink() or not target.is_dir():
            raise RuntimeError("refusing to replace unsafe Gemini extension path")
        existing = target / "gemini-extension.json"
        try:
            existing_data = json.loads(existing.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RuntimeError("refusing to replace a custom Gemini extension") from exc
        if existing_data.get("name") != GEMINI_EXTENSION_NAME or existing_data.get("metadata", {}).get("managedBy") != "sybermem":
            raise RuntimeError("refusing to replace a custom Gemini extension")
    temporary = extensions / f".sybermem-{uuid4().hex}.tmp"
    try:
        shutil.copytree(source, temporary)
        if exists:
            _remove_managed(extensions, GEMINI_EXTENSION_NAME, remover)
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    print("  [Gemini] Installed SyberMem extension. Restart Gemini, then use /skills or /sybermem:recall.")
    codex_skills = [name for name in SKILLS if (home / ".agents" / "skills" / name).is_dir()]
    if codex_skills:
        print(
            f"  [Gemini] Note: {len(codex_skills)} SyberMem skills also exist in ~/.agents/skills; "
            "Gemini may prefer those Codex copies. Run --host codex to refresh them or use /sybermem:recall. "
            "A clean Gemini profile uses the extension copies."
        )


def _install_antigravity(root: Path, home: Path) -> None:
    source = root / "packages" / "gemini-extension"
    target = home / ".gemini" / "config" / "plugins" / ANTIGRAVITY_PLUGIN_NAME
    if target.exists() or target.is_symlink():
        if target.is_symlink() or not target.is_dir():
            raise RuntimeError("refusing to replace unsafe Antigravity plugin path")
        try:
            existing = json.loads((target / "plugin.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RuntimeError("refusing to replace a custom Antigravity plugin") from exc
        if existing.get("name") != ANTIGRAVITY_PLUGIN_NAME:
            raise RuntimeError("refusing to replace a custom Antigravity plugin")
    agy = shutil.which("agy")
    if agy is None:
        raise FileNotFoundError("agy CLI is required for --host antigravity")
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "NO_COLOR": "1"}
    result = subprocess.run(
        [agy, "plugin", "install", str(source)],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"agy plugin install failed: {result.stderr.strip() or result.stdout.strip()}")
    try:
        installed = json.loads((target / "plugin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("agy did not create a readable SyberMem plugin") from exc
    if installed.get("name") != ANTIGRAVITY_PLUGIN_NAME:
        raise RuntimeError("agy installed an unexpected plugin")
    print("  [Antigravity] Installed converted SyberMem plugin. Restart agy and use the recall skill. Automatic recall is not verified.")


def _install_pi(root: Path, home: Path, remover: Path) -> None:
    manifest = json.loads((root / "scripts" / "managed-install.json").read_text(encoding="utf-8"))
    extension_rel = manifest.get("pi_extension")
    skills_rel = manifest.get("pi_skills_dir")
    marker = manifest.get("pi_extension_marker")
    if extension_rel != "extensions/sybermem.ts" or skills_rel != "sybermem/skills" or marker != PI_EXTENSION_MARKER:
        raise RuntimeError("managed manifest contains an invalid Pi layout")
    source = root / "packages" / "pi-extension" / "sybermem.ts"
    if not source.is_file() or not source.read_text(encoding="utf-8").startswith(marker):
        raise FileNotFoundError("Missing or invalid Pi extension source")

    agent = pi_agent_dir(home)
    registry = runpy.run_path(str(remover))
    extension = agent / extension_rel
    registry["_assert_no_linked_ancestor"](extension)
    extension.parent.mkdir(parents=True, exist_ok=True)
    if extension.exists() or extension.is_symlink():
        if extension.is_symlink() or not extension.is_file():
            raise RuntimeError("refusing to replace unsafe Pi extension path")
        if not extension.read_text(encoding="utf-8", errors="replace").startswith(marker):
            raise RuntimeError("refusing to replace a custom Pi extension")
    temporary = extension.with_name(f".{extension.name}.sybermem-{uuid4().hex}.tmp")
    try:
        temporary.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        os.replace(temporary, extension)
    finally:
        temporary.unlink(missing_ok=True)

    skills = agent / skills_rel
    skills.mkdir(parents=True, exist_ok=True)
    for name in RETIRED_SKILLS:
        _remove_managed(skills, name, remover)
    for name in SKILLS:
        skill_source = root / "packages" / "claude-skills" / name
        if skill_source.is_dir():
            _remove_managed(skills, name, remover)
            _copy_tree(skill_source, skills / name)
    print("  [Pi] Updated extension and dedicated skills. Use /sybermem-recall or /skill:sybermem-search.")


def _install_codex_hooks(root: Path, home: Path) -> None:
    registry_tools = runpy.run_path(str(Path(__file__).with_name("safe-managed-remove.py")))
    profile = registry_tools["codex_profile"](home)
    managed = {entry[2] for entry in CODEX_EVENTS}
    source_dir = root / ".codex" / "hooks"
    hook_dir = profile / "hooks"
    files = {source: name for _, source, name, _, _ in CODEX_EVENTS}
    files["_codex_observability.py"] = "_codex_observability.py"
    for source, filename in files.items():
        if not (source_dir / source).is_file():
            raise FileNotFoundError(f"Missing Codex hook source: {source}")
        registry_tools["_assert_no_linked_ancestor"](hook_dir / filename)
    replacements = {}
    python = home / ".claude/sybermem/cli/venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    for event, _, filename, status_message, context_limit in CODEX_EVENTS:
        argv = [str(python), str(hook_dir / filename)]
        command = subprocess.list2cmdline(argv) if os.name == "nt" else shlex.join(argv)
        handler = {"type": "command", "command": command, "statusMessage": status_message}
        if context_limit is not None:
            handler["additionalContextLimit"] = context_limit
        replacements[event] = handler
    data = registry_tools["codex_registry"](profile, managed, replacements)
    hook_dir.mkdir(parents=True, exist_ok=True)
    for source, filename in files.items():
        shutil.copy2(source_dir / source, hook_dir / filename)
    registry_tools["write_codex_registry"](profile, data)
    print("  [Codex] Updated hooks.json. Review the five SyberMem events in /hooks before use.")


def _install_runtime(root: Path, home: Path, *, deploy_hooks: bool = True) -> None:
    launcher_dir = home / ".claude" / "sybermem"
    if deploy_hooks:
        subprocess.run([sys.executable, str(root / "scripts" / "claude-runtime-deploy.py"),
                        "--root", str(root), "--home", str(home)], check=True)
    else:
        launcher_dir.mkdir(parents=True, exist_ok=True)
        for name, source in (
            ("managed-install.json", root / "scripts" / "managed-install.json"),
            ("safe-managed-remove.py", root / "scripts" / "safe-managed-remove.py"),
            ("VERSION", root / "VERSION"),
        ):
            shutil.copy2(source, launcher_dir / name)

    cli_dir = launcher_dir / "cli"
    cli_dir.mkdir(parents=True, exist_ok=True)
    venv = cli_dir / "venv"
    python_exe = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    pip_exe = venv / ("Scripts/pip.exe" if os.name == "nt" else "bin/pip")
    if not python_exe.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    subprocess.run([str(python_exe), "-m", "pip", "install", "--upgrade", "pip"], check=True)
    subprocess.run([str(pip_exe), "install", "--upgrade", "--force-reinstall", str(root / "packages" / "core"), str(root / "packages" / "cli")], check=True)
    if os.name == "nt":
        # Do NOT export SYBERMEM_HOME here. It used to point at this install-managed
        # cli dir, which split the user-habit store from the documented ~/.sybermem
        # home (a habit added via a bare `sybermem` was invisible to host injection).
        # The launcher now only locates the venv; Core resolves the canonical home.
        (cli_dir / "sybermem.cmd").write_text(
            '@echo off\n"%USERPROFILE%\\.claude\\sybermem\\cli\\venv\\Scripts\\sybermem.exe" %*\n',
            encoding="ascii",
        )
    else:
        wrapper = cli_dir / "sybermem"
        wrapper.write_text('#!/bin/sh\nexec "$HOME/.claude/sybermem/cli/venv/bin/sybermem" "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)


def install_from_checkout(root: Path, opencode_major: str | None = None, *, host: str = "all") -> None:
    """Refresh the shared runtime and selected user-level integrations."""
    if host not in {"all", "claude", "codex", "opencode", "pi", "gemini", "antigravity", "deepseek"}:
        raise ValueError("Unknown installation host")
    home = Path.home()
    remover = root / "scripts" / "safe-managed-remove.py"
    _sync_skills(root / "packages" / "claude-skills", home, remover, host)
    _install_runtime(root, home, deploy_hooks=host not in {"pi", "gemini", "antigravity", "deepseek"})
    if host in ("all", "codex"):
        _install_codex_hooks(root, home)
    if host in ("all", "opencode"):
        subprocess.run([sys.executable, str(root / "scripts" / "opencode-install.py"), "install", "--root", str(root), "--home", str(home), *(["--opencode-major", opencode_major] if opencode_major else [])], check=True)
    if host == "pi":
        _install_pi(root, home, remover)
    if host == "gemini":
        _install_gemini(root, home, remover)
    if host == "antigravity":
        _install_antigravity(root, home)
    subprocess.run([sys.executable, str(root / "scripts" / "global-runtime.py"),
                    "--root", str(root), "--home", str(home)], check=True)
    runtime_label = "Global runtime deployed" if host in {"pi", "gemini", "antigravity", "deepseek"} else "Global hook runtime deployed"
    print(f"  [SyberMem] {runtime_label}; project settings NOT migrated. "
          "New or legacy projects: run `sybermem project refresh` once. Migrated projects follow global hook updates. "
          "Host acceptance remains unverified.")
    if host != "all":
        print(f'  Selected host: {host}. In the confirmed project root: sybermem project refresh --host {host} --root "." --format json')


if __name__ == "__main__":
    if sys.argv[1:] != ["codex-hooks"]:
        raise SystemExit("Expected codex-hooks")
    _install_codex_hooks(Path(__file__).resolve().parents[1], Path.home())
