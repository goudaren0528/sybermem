from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess

from .user_habit_model import InvalidHabitError


PROJECT_HABITS_DIR = "project-habits"
PROJECT_BINDINGS_FILE = "bindings.json"
PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")


@dataclass(frozen=True, slots=True)
class ProjectHabitContext:
    root: Path
    project_id: str
    locator: str


def _project_id(root: Path) -> str:
    sybermem = root / ".sybermem"
    project_file = sybermem / "project.yaml"
    if sybermem.is_symlink() or project_file.is_symlink() or not project_file.is_file():
        raise InvalidHabitError("a valid local SyberMem project binding is required for project habits")
    try:
        text = project_file.read_text(encoding="utf-8")
    except OSError as exc:
        raise InvalidHabitError("project habit metadata could not be read") from exc
    values = [
        line.split(":", 1)[1].strip().strip("'\"")
        for line in text.splitlines()
        if line.startswith("project_id:")
    ]
    if len(values) != 1 or not PROJECT_ID_RE.fullmatch(values[0]):
        raise InvalidHabitError("a valid project_id is required for project habits")
    return values[0]


def _workspace_locator(root: Path) -> str:
    """Identify a checkout without trusting a directory name or copied project ID."""
    try:
        top_level = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
            timeout=3,
        )
        if top_level.returncode != 0 or not top_level.stdout.strip() or Path(top_level.stdout.strip()).resolve() != root:
            # A SyberMem project nested below an unrelated outer repository is not
            # automatically the same approved workspace as another sibling.
            return f"path:{root}"
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True,
            text=True,
            check=False,
            timeout=3,
        )
        common = result.stdout.strip()
        if result.returncode == 0 and common:
            return f"git:{Path(common).resolve()}"
    except (OSError, subprocess.SubprocessError):
        pass
    return f"path:{root}"


def _bindings_path(user_home: Path) -> Path:
    return user_home / PROJECT_HABITS_DIR / PROJECT_BINDINGS_FILE


def _load_bindings(user_home: Path) -> dict[str, list[str]]:
    path = _bindings_path(user_home)
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    bindings = raw.get("bindings") if isinstance(raw, dict) else None
    if not isinstance(bindings, dict):
        return {}
    result: dict[str, list[str]] = {}
    for project_id, locators in bindings.items():
        if isinstance(project_id, str) and PROJECT_ID_RE.fullmatch(project_id) and isinstance(locators, list):
            result[project_id] = [locator for locator in locators if isinstance(locator, str) and locator]
    return result


def _write_bindings(user_home: Path, bindings: dict[str, list[str]]) -> None:
    path = _bindings_path(user_home)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    temporary.write_text(
        json.dumps({"schema_version": 1, "bindings": bindings}, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def bind_project_habit_context(root: Path, user_home: Path) -> ProjectHabitContext:
    """Explicitly associate this checkout (or linked worktree) with its project store."""
    try:
        resolved = root.resolve(strict=True)
    except OSError as exc:
        raise InvalidHabitError("project root is unavailable for project habits") from exc
    project_id = _project_id(resolved)
    locator = _workspace_locator(resolved)
    bindings = _load_bindings(user_home)
    locators = bindings.setdefault(project_id, [])
    if locator not in locators:
        locators.append(locator)
        locators.sort()
        try:
            _write_bindings(user_home, bindings)
        except OSError as exc:
            raise InvalidHabitError("project habit binding could not be saved") from exc
    return ProjectHabitContext(root=resolved, project_id=project_id, locator=locator)


def resolve_project_habit_context(root: Path, user_home: Path, *, bind: bool = False) -> ProjectHabitContext:
    """Resolve only an approved checkout; copied YAML or another clone is not approved."""
    if bind:
        return bind_project_habit_context(root, user_home)
    try:
        resolved = root.resolve(strict=True)
    except OSError as exc:
        raise InvalidHabitError("project root is unavailable for project habits") from exc
    project_id = _project_id(resolved)
    locator = _workspace_locator(resolved)
    if locator not in _load_bindings(user_home).get(project_id, []):
        raise InvalidHabitError("project habit store is not bound to this checkout; run sybermem habit bind")
    return ProjectHabitContext(root=resolved, project_id=project_id, locator=locator)


def project_habit_home(user_home: Path, project_id: str) -> Path:
    if not PROJECT_ID_RE.fullmatch(project_id):
        raise InvalidHabitError("invalid project_id for project habits")
    return user_home / PROJECT_HABITS_DIR / project_id
