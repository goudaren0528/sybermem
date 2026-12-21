"""Stage immutable hook releases and atomically activate a verified release."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import tempfile


RUNTIME_ROOT = Path(".claude/sybermem")
PROJECT_HOOK_SOURCE = Path("packages/claude-skills/sybermem-init-project/project-files/.sybermem/hooks")
LAYOUT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "packages/core/sybermem_core/hook_runtime.py"))
HOOK_NAMES = LAYOUT["HOOK_NAMES"]
CORE = LAYOUT["CORE"]
plain = LAYOUT["plain"]


def current_path(home: Path) -> Path:
    return home / RUNTIME_ROOT / "current"


def _build_release(root: Path, staging: Path, version: str) -> str:
    sources = {LAYOUT["HOOKS"] / name: root / PROJECT_HOOK_SOURCE / name for name in HOOK_NAMES}
    sources.update({CORE / path.name: path for path in sorted((root / CORE).glob("*.py"))})
    if not {CORE / "__init__.py", CORE / "hook_runtime.py", CORE / "search.py"}.issubset(sources):
        raise ValueError("missing shared Core sources")
    digests = {}
    for relative, source in sources.items():
        plain(source)
        data = source.read_bytes()
        compile(data, str(relative), "exec")
        target = staging / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        digests[relative.as_posix()] = hashlib.sha256(data).hexdigest()
    (staging / "VERSION").write_bytes((version + "\n").encode("ascii"))
    metadata = {"schema_version": 1, "managed_by": "sybermem", "version": version,
                "hooks": list(HOOK_NAMES), "files": digests}
    manifest = json.dumps(metadata, sort_keys=True, indent=2).encode("utf-8") + b"\n"
    (staging / "runtime.json").write_bytes(manifest)
    return hashlib.sha256(manifest).hexdigest()[:16]


def _matches(release: Path, staging: Path) -> bool:
    for source in staging.rglob("*"):
        target = release / source.relative_to(staging)
        plain(target)
        if source.is_file() and (not target.is_file() or target.read_bytes() != source.read_bytes()):
            return False
    return True


def _switch_current(runtime: Path, release: Path, temporary: Path) -> None:
    pointer = runtime / "current"
    relative = release.relative_to(runtime)
    if pointer.exists() or pointer.is_symlink():
        LAYOUT["pointer_target"](pointer)
    if os.name == "nt" or (pointer.is_file() and not pointer.is_symlink()):
        temporary.write_text(relative.as_posix(), encoding="ascii")
    else:
        try:
            temporary.symlink_to(relative, target_is_directory=True)
        except (NotImplementedError, OSError):
            temporary.write_text(relative.as_posix(), encoding="ascii")
    os.replace(temporary, pointer)


def install_release(root: Path, home: Path) -> Path:
    root = root.resolve()
    runtime = home.absolute() / RUNTIME_ROOT
    releases = runtime / "releases"
    plain(releases)
    entry = runtime / "run_hook.py"
    plain(entry)
    if entry.exists() and not entry.read_bytes().startswith(b'"""Shared layout, read-only probes and standalone global hook dispatch.'):
        raise ValueError("refusing to replace a custom hook dispatcher")
    pointer = runtime / "current"
    if pointer.exists() or pointer.is_symlink():
        LAYOUT["pointer_target"](pointer)
    version = (root / "VERSION").read_text(encoding="ascii").strip()
    if not re.fullmatch(LAYOUT["VERSION_PATTERN"], version):
        raise ValueError("invalid SyberMem version")
    releases.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stage-", dir=runtime) as directory:
        staging = Path(directory) / "payload"
        fingerprint = _build_release(root, staging, version)
        release = releases / version
        plain(release)
        if release.exists() and not _matches(release, staging):
            release = releases / f"{version}-{fingerprint}"
            plain(release)
        if release.exists():
            if not _matches(release, staging):
                raise ValueError("conflicting release; refusing to overwrite")
        else:
            os.rename(staging, release)
        dispatcher = Path(directory) / entry.name
        dispatcher.write_bytes((release / CORE / "hook_runtime.py").read_bytes())
        previous = Path(directory) / "previous.py"
        if entry.is_file():
            previous.write_bytes(entry.read_bytes())
        os.replace(dispatcher, entry)
        try:
            _switch_current(runtime, release, Path(directory) / "pointer")
        except (OSError, ValueError):
            if previous.exists():
                os.replace(previous, entry)
            else:
                entry.unlink()
            raise
    return release


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--home", type=Path, required=True)
    options = parser.parse_args()
    try:
        install_release(options.root, options.home)
    except (OSError, ValueError, SyntaxError, RuntimeError):
        raise SystemExit("Shared hook deployment failed; current release was not switched.") from None
