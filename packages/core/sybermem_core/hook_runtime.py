"""Shared layout, read-only probes and standalone global hook dispatch."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import runpy
import stat
import sys


HOOKS = Path(".sybermem/hooks")
CORE = Path("packages/core/sybermem_core")
HOOK_NAMES = (
    "detect_record_intent.py", "task_recall.py", "user_prompt.py",
    "session_start_context.py", "record_change_on_stop.py",
    "launch_record_change_on_stop.py", "recall_outcome_on_stop.py", "check_project_health.py",
)
VERSION_PATTERN = r"[0-9]+\.[0-9]+\.[0-9]+"
LAUNCHER = '''"""SyberMem shared hook v1"""
from pathlib import Path
import runpy

try:
    entry = Path.home() / ".claude/sybermem/run_hook.py"
    if entry.is_absolute() and entry.is_file() and not any(
        part.is_symlink() or getattr(part.lstat(), "st_file_attributes", 0) & 0x400
        for part in (entry, *entry.parents)
    ):
        runpy.run_path(str(entry), run_name="__main__", init_globals={"hook_name": Path(__file__).name})
except BaseException:
    raise SystemExit(0)
'''


def plain(path: Path) -> None:
    for part in (path, *path.parents):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("linked path in managed hook runtime")


def pointer_target(pointer: Path) -> Path:
    plain(pointer.parent)
    if pointer.is_symlink():
        relative = pointer.readlink()
    else:
        plain(pointer)
        if not pointer.is_file() or pointer.stat().st_size > 128:
            raise ValueError("invalid runtime pointer")
        relative = Path(pointer.read_text(encoding="ascii").strip())
    if relative.parent != Path("releases") or not re.fullmatch(VERSION_PATTERN + r"(?:-[a-f0-9]{16})?", relative.name):
        raise ValueError("invalid runtime target")
    release = pointer.parent / relative
    plain(release)
    return release


def active_release(runtime: Path) -> tuple[Path, str]:
    release = pointer_target(runtime / "current")
    marker = release / "runtime.json"
    plain(release / HOOKS)
    plain(release / CORE)
    for path in (marker, release / "VERSION"):
        plain(path)
        if not path.is_file():
            raise ValueError("incomplete shared hook release")
    if marker.stat().st_size > 65536 or (release / "VERSION").stat().st_size > 128:
        raise ValueError("invalid runtime metadata")
    metadata = json.loads(marker.read_text(encoding="utf-8"))
    version = release.name.split("-", 1)[0]
    if (not isinstance(metadata, dict) or metadata.get("managed_by") != "sybermem"
            or metadata.get("schema_version") != 1 or metadata.get("version") != version
            or metadata.get("hooks") != list(HOOK_NAMES)
            or (release / "VERSION").read_text(encoding="ascii").strip() != version):
        raise ValueError("inconsistent shared hook release")
    files = metadata.get("files")
    required = {(HOOKS / name).as_posix() for name in HOOK_NAMES}
    required.update((CORE / name).as_posix() for name in ("__init__.py", "hook_runtime.py", "search.py"))
    if not isinstance(files, dict) or len(files) > 256 or not required.issubset(files):
        raise ValueError("incomplete shared hook manifest")
    for name, digest in files.items():
        relative = Path(name)
        if relative.parent not in (HOOKS, CORE) or relative.suffix != ".py":
            raise ValueError("invalid runtime asset")
        target = release / relative
        info = target.lstat()
        if (not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400
                or info.st_size > 2_000_000 or hashlib.sha256(target.read_bytes()).hexdigest() != digest):
            raise ValueError("damaged shared hook release")
    return release, version


def is_launcher(path: Path) -> bool:
    plain(path)
    return path.is_file() and path.stat().st_size <= 1024 and path.read_text(encoding="utf-8") == LAUNCHER


def installed_release() -> tuple[Path, str] | None:
    runtime = Path.home() / ".claude/sybermem"
    plain(runtime / "run_hook.py")
    pointer = runtime / "current"
    if not pointer.is_symlink() and not pointer.exists() and not (runtime / "run_hook.py").exists():
        return None
    if not (runtime / "run_hook.py").is_file():
        raise ValueError("missing shared hook dispatcher")
    return active_release(runtime)


def hook_runtime_report(root: Path | None) -> dict[str, str]:
    if root is None:
        return {"status": "not_found", "version": "", "reason": "No project to check for launchers."}
    try:
        bound = [is_launcher(root / HOOKS / name) for name in HOOK_NAMES]
        if not any(bound):
            return {"status": "local", "version": "", "reason": "No shared project launchers detected."}
        if not all(bound):
            return {"status": "partial", "version": "", "reason": "Missing or customized project launchers."}
        active = installed_release()
        if active:
            return {"status": "global", "version": active[1], "reason": f"Project launchers use shared release {active[1]}."}
    except (OSError, RuntimeError, ValueError):
        pass
    return {"status": "invalid", "version": "", "reason": "Unsafe or incomplete binding. Repair the global install."}


def dispatch(name: str) -> None:
    if name not in HOOK_NAMES:
        return
    release, _ = active_release(Path(__file__).parent)
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(release / HOOKS), str(release / CORE.parent)]
    runpy.run_path(str(release / HOOKS / name), run_name="__main__", init_globals={"shared_release": release})


if __name__ == "__main__":
    dispatch(globals().get("hook_name", ""))
