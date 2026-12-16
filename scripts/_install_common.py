from __future__ import annotations

import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import sys
from typing import Final


SKILLS: Final = (
    "sybermem-init-project", "sybermem-record", "sybermem-summary", "sybermem-resume",
    "sybermem-digest", "sybermem-phase-analyze", "using-sybermem", "sybermem-update",
    "sybermem-search", "sybermem-theme-digest", "sybermem-habit",
    "sybermem-uninstall", "sybermem-install",
)
RETIRED_SKILLS: Final = ("sybermem-phase-confirm", "sybermem-team-publish", "sybermem-team-summary", "sybermem-link")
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


def _install_runtime(root: Path, home: Path) -> None:
    launcher_dir = home / ".claude" / "sybermem"
    subprocess.run([sys.executable, str(root / "scripts" / "claude-runtime-deploy.py"),
                    "--root", str(root), "--home", str(home)], check=True)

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
    if host not in {"all", "claude", "codex", "opencode"}:
        raise ValueError("Unknown installation host")
    home = Path.home()
    remover = root / "scripts" / "safe-managed-remove.py"
    _sync_skills(root / "packages" / "claude-skills", home, remover, host)
    _install_runtime(root, home)
    if host in ("all", "codex"):
        _install_codex_hooks(root, home)
    if host in ("all", "opencode"):
        subprocess.run([sys.executable, str(root / "scripts" / "opencode-install.py"), "install", "--root", str(root), "--home", str(home), *(["--opencode-major", opencode_major] if opencode_major else [])], check=True)
    print("  [SyberMem] Global hook runtime deployed; project settings NOT migrated. "
          "Run `sybermem project refresh` inside each project. Host acceptance remains unverified.")
    if host != "all":
        print(f'  Selected host: {host}. In the confirmed project root: sybermem project refresh --host {host} --root "." --format json')


if __name__ == "__main__":
    if sys.argv[1:] != ["codex-hooks"]:
        raise SystemExit("Expected codex-hooks")
    _install_codex_hooks(Path(__file__).resolve().parents[1], Path.home())
