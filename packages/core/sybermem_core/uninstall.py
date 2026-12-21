from __future__ import annotations

from pathlib import Path

from .hook_runtime import HOOK_NAMES, HOOKS, is_launcher
from .project import disabled_marker, shared_agent_instructions
from .project_refresh_settings import _guard, deactivate_settings_file


def remove_sybermem_protocol_block(text: str) -> str:
    start = "<!-- SYBERMEM_SESSION_PROTOCOL:START -->"
    end = "<!-- SYBERMEM_SESSION_PROTOCOL:END -->"
    return _remove_marker_block(text, start, end)


def remove_sybermem_gitignore_block(text: str) -> str:
    start = "# >>> SyberMem >>>"
    end = "# <<< SyberMem <<<"
    return _remove_marker_block(text, start, end)


def _remove_marker_block(text: str, start: str, end: str) -> str:
    if start not in text or end not in text:
        return text
    before = text.split(start, 1)[0].rstrip()
    after = text.split(end, 1)[1].lstrip()
    pieces = []
    if before:
        pieces.append(before)
    if after:
        pieces.append(after)
    if not pieces:
        return ""
    return "\n\n".join(pieces).rstrip() + "\n"


def deactivate_project_sybermem(root: Path) -> dict[str, object]:
    changed = []

    sybermem_dir = root / ".sybermem"
    if not sybermem_dir.is_dir():
        raise ValueError(f"No .sybermem directory found at {root}")
    shared_instructions = shared_agent_instructions(root)
    marker = disabled_marker(root)
    _guard(marker)
    launchers = [root / HOOKS / name for name in HOOK_NAMES if is_launcher(root / HOOKS / name)]

    # 2) Remove SyberMem hook/env entries from .claude/settings.json (non-destructive)
    settings_path = root / ".claude" / "settings.json"
    if deactivate_settings_file(settings_path):
        changed.append(str(settings_path).replace('\\', '/'))

    # 3) Remove protocol block from CLAUDE.md / AGENTS.md (non-destructive)
    for name in (["AGENTS.md"] if shared_instructions else ["CLAUDE.md", "AGENTS.md"]):
        p = root / name
        if p.is_file():
            original = p.read_text(encoding="utf-8")
            updated = remove_sybermem_protocol_block(original)
            if updated != original:
                p.write_text(updated, encoding="utf-8")
                changed.append(str(p).replace('\\', '/'))

    # 4) Remove the SyberMem ignore block from .gitignore (non-destructive)
    gitignore_path = root / ".gitignore"
    if gitignore_path.is_file():
        original = gitignore_path.read_text(encoding="utf-8")
        updated = remove_sybermem_gitignore_block(original)
        if updated != original:
            gitignore_path.write_text(updated, encoding="utf-8")
            changed.append(str(gitignore_path).replace('\\', '/'))

    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch(exist_ok=True)
    for launcher in launchers:
        if is_launcher(launcher):
            launcher.unlink()
            changed.append(launcher.as_posix())
    return {
        "status": "project_deactivated",
        "root": str(root).replace('\\', '/'),
        "history_preserved": True,
        "changed_files": changed,
    }
