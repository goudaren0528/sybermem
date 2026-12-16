from __future__ import annotations

import hashlib
import os
from pathlib import Path
from .identity import derive_slug, generate_project_id, render_project_yaml


def shared_agent_instructions(root: Path) -> bool:
    agents = root / "AGENTS.md"
    claude = root / "CLAUDE.md"
    if agents.is_symlink():
        raise ValueError(f"managed path is a symlink: {agents}")
    if not claude.is_symlink():
        return False
    if os.readlink(claude) != "AGENTS.md" or not agents.is_file():
        raise ValueError(f"managed path is a symlink: {claude}")
    return True


def resolve_project_root(start: Path | None = None) -> Path | None:
    current = (start or Path.cwd()).resolve()
    while True:
        if (current / ".sybermem").is_dir() and (
            (current / ".sybermem" / "project.yaml").is_file()
            or (current / ".claude" / "settings.json").is_file()
        ):
            return current
        parent = current.parent
        if parent == current:
            return None
        current = parent


def ensure_project_yaml(root: Path, *, stamp_version: bool = True) -> tuple[str, str, str]:
    proj = root / ".sybermem" / "project.yaml"
    if proj.is_file():
        text = proj.read_text(encoding="utf-8")
        project_id = next((l.split(":", 1)[1].strip() for l in text.splitlines() if l.startswith("project_id:")), "")
        slug = next((l.split(":", 1)[1].strip() for l in text.splitlines() if l.startswith("slug:")), root.name)
        return ("existing", project_id, slug)
    project_id = generate_project_id()
    slug = derive_slug(root)
    content = render_project_yaml(project_id, slug, root)
    if not stamp_version:
        content = "\n".join(line for line in content.splitlines()
                            if not line.startswith("sybermem_version:")) + "\n"
    proj.write_text(content, encoding="utf-8")
    return ("created", project_id, slug)


def is_sybermem_project(root: Path) -> bool:
    return (root / ".sybermem").is_dir()


def disabled_marker(root: Path) -> Path:
    home = Path(os.environ.get("SYBERMEM_HOME") or Path.home() / ".sybermem").expanduser()
    identity = os.path.normcase(str(root.resolve())).encode("utf-8")
    return home / "disabled-projects" / hashlib.sha256(identity).hexdigest()
