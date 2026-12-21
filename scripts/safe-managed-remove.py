from __future__ import annotations

import argparse
import inspect
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import sys
from uuid import uuid4


PI_EXTENSION_MARKER = "// SyberMem Pi extension"
GEMINI_EXTENSION_NAME = "sybermem"
ANTIGRAVITY_PLUGIN_NAME = "sybermem"


_RMTREE_HAS_DIR_FD = "dir_fd" in inspect.signature(shutil.rmtree).parameters


def _is_link_or_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & reparse)


def _remove_link(path: Path) -> None:
    if path.is_symlink():
        path.unlink()
    elif path.is_dir():
        os.rmdir(path)
    else:
        path.unlink()


def _assert_no_linked_ancestor(path: Path) -> None:
    # Walk every existing ancestor and refuse if any component is a symlink /
    # reparse point. A linked ANCESTOR (e.g. ~/.config) can redirect an
    # otherwise-valid final component to a location outside the home tree.
    seen: set[Path] = set()
    current = path
    while current not in seen:
        seen.add(current)
        if _is_link_or_reparse(current):
            raise RuntimeError(f"refusing linked ancestor on managed path: {current}")
        parent = current.parent
        if parent == current:
            break
        current = parent


def _assert_direct_child(root: Path, target: Path) -> None:
    root = root.absolute()
    target = target.absolute()
    if target.parent != root:
        raise RuntimeError(f"refusing path outside managed root: {target}")
    _assert_no_linked_ancestor(root)


def _identity(path: Path) -> tuple[int, int]:
    info = path.stat(follow_symlinks=False)
    return info.st_dev, info.st_ino


def _rmtree_at(parent_fd: int, name: str, expected: os.stat_result | None = None) -> None:
    # Python 3.10 has no shutil.rmtree(dir_fd=...). Keep the fallback anchored
    # to open directories rather than reconstructing a path or changing cwd.
    try:
        info = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError:
        return
    if expected is not None and not os.path.samestat(expected, info):
        raise RuntimeError(f"directory changed during removal: {name}")
    if not stat.S_ISDIR(info.st_mode):
        raise RuntimeError(f"refusing changed directory during removal: {name}")
    flags = os.O_RDONLY | os.O_DIRECTORY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    directory_fd = os.open(name, flags, dir_fd=parent_fd)
    try:
        if not os.path.samestat(info, os.fstat(directory_fd)):
            raise RuntimeError(f"directory changed during removal: {name}")
        with os.scandir(directory_fd) as entries:
            for entry in entries:
                try:
                    child = os.stat(entry.name, dir_fd=directory_fd, follow_symlinks=False)
                except FileNotFoundError:
                    continue
                if stat.S_ISDIR(child.st_mode):
                    _rmtree_at(directory_fd, entry.name, child)
                else:
                    # Includes dangling links: unlink the entry, never its target.
                    try:
                        os.unlink(entry.name, dir_fd=directory_fd)
                    except FileNotFoundError:
                        pass
        # Keep the descriptor open until the final identity check and rmdir.
        # If a writer replaced this entry, leave the replacement untouched.
        try:
            current = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            return
        if not os.path.samestat(os.fstat(directory_fd), current):
            raise RuntimeError(f"directory changed during removal: {name}")
        os.rmdir(name, dir_fd=parent_fd)
    finally:
        os.close(directory_fd)


def remove_child(root: Path, name: str) -> None:
    if Path(name).name != name or name in {"", ".", ".."}:
        raise RuntimeError(f"invalid managed child name: {name}")
    target = root / name
    if not target.exists() and not _is_link_or_reparse(target):
        return
    _assert_direct_child(root, target)
    if os.name != "nt" and hasattr(os, "O_DIRECTORY"):
        flags = os.O_RDONLY | os.O_DIRECTORY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        root_fd = os.open(root, flags)
        quarantine_name = f".sybermem-remove-{uuid4().hex}"
        try:
            try:
                info = os.stat(name, dir_fd=root_fd, follow_symlinks=False)
            except FileNotFoundError:
                return
            if stat.S_ISLNK(info.st_mode):
                os.unlink(name, dir_fd=root_fd)
                return
            os.rename(name, quarantine_name, src_dir_fd=root_fd, dst_dir_fd=root_fd)
            moved = os.stat(quarantine_name, dir_fd=root_fd, follow_symlinks=False)
            if stat.S_ISDIR(moved.st_mode):
                if _RMTREE_HAS_DIR_FD:
                    shutil.rmtree(quarantine_name, dir_fd=root_fd)
                else:
                    _rmtree_at(root_fd, quarantine_name, moved)
            else:
                os.unlink(quarantine_name, dir_fd=root_fd)
        finally:
            os.close(root_fd)
        return

    # Windows stdlib has no dir_fd deletion API. Revalidate root identity immediately
    # around an atomic rename, then delete only the randomized quarantine entry.
    root_identity = _identity(root)
    if _is_link_or_reparse(target):
        _remove_link(target)
        return
    quarantine = root / f".sybermem-remove-{uuid4().hex}"
    if _identity(root) != root_identity:
        raise RuntimeError(f"managed root changed during removal: {root}")
    os.replace(target, quarantine)
    if _identity(root) != root_identity:
        raise RuntimeError(f"managed root changed after quarantine rename: {root}")
    mode = quarantine.lstat().st_mode
    if _is_link_or_reparse(quarantine):
        _remove_link(quarantine)
    elif stat.S_ISDIR(mode):
        shutil.rmtree(quarantine, ignore_errors=False)
    else:
        quarantine.unlink()


def codex_profile(home: Path) -> Path:
    profile = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser()
    if not profile.is_absolute() or ".." in profile.parts:
        raise ValueError("CODEX_HOME must be an absolute directory")
    _assert_no_linked_ancestor(profile / "hooks")
    _assert_no_linked_ancestor(profile / "hooks.json")
    return profile


def pi_agent_dir(home: Path) -> Path:
    agent = Path(os.environ.get("PI_CODING_AGENT_DIR") or home / ".pi" / "agent").expanduser()
    if not agent.is_absolute() or ".." in agent.parts:
        raise ValueError("PI_CODING_AGENT_DIR must be an absolute directory")
    return agent


def gemini_home(home: Path) -> Path:
    path = Path(os.environ.get("GEMINI_CLI_HOME") or home).expanduser()
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("GEMINI_CLI_HOME must be an absolute directory")
    return path


def _remove_gemini(home: Path, manifest: dict) -> None:
    extension_rel = manifest.get("gemini_extension_dir")
    name = manifest.get("gemini_extension_name")
    if extension_rel is None and name is None:
        return
    if extension_rel != ".gemini/extensions/sybermem" or name != GEMINI_EXTENSION_NAME:
        raise RuntimeError("managed manifest contains an invalid Gemini layout")
    root = gemini_home(home)
    target = root / extension_rel
    if target.exists() or _is_link_or_reparse(target):
        if target.is_symlink() or not target.is_dir():
            raise RuntimeError("refusing to remove unsafe Gemini extension path")
        manifest_path = target / "gemini-extension.json"
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RuntimeError("refusing to remove a custom Gemini extension") from exc
        if data.get("name") != GEMINI_EXTENSION_NAME or data.get("metadata", {}).get("managedBy") != "sybermem":
            raise RuntimeError("refusing to remove a custom Gemini extension")
        remove_child(target.parent, target.name)
    try:
        target.parent.rmdir()
    except OSError:
        pass


def _remove_antigravity(home: Path, manifest: dict) -> None:
    plugin_rel = manifest.get("antigravity_plugin_dir")
    name = manifest.get("antigravity_plugin_name")
    if plugin_rel is None and name is None:
        return
    if plugin_rel != ".gemini/config/plugins/sybermem" or name != ANTIGRAVITY_PLUGIN_NAME:
        raise RuntimeError("managed manifest contains an invalid Antigravity layout")
    target = home / plugin_rel
    if target.exists() or _is_link_or_reparse(target):
        if target.is_symlink() or not target.is_dir():
            raise RuntimeError("refusing to remove unsafe Antigravity plugin path")
        try:
            data = json.loads((target / "plugin.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RuntimeError("refusing to remove a custom Antigravity plugin") from exc
        if data.get("name") != ANTIGRAVITY_PLUGIN_NAME:
            raise RuntimeError("refusing to remove a custom Antigravity plugin")
        remove_child(target.parent, target.name)
    try:
        target.parent.rmdir()
    except OSError:
        pass


def _remove_pi(home: Path, manifest: dict) -> None:
    extension_rel = manifest.get("pi_extension")
    skills_rel = manifest.get("pi_skills_dir")
    marker = manifest.get("pi_extension_marker")
    if extension_rel is None and skills_rel is None and marker is None:
        return
    if extension_rel != "extensions/sybermem.ts" or skills_rel != "sybermem/skills" or marker != PI_EXTENSION_MARKER:
        raise RuntimeError("managed manifest contains an invalid Pi layout")
    agent = pi_agent_dir(home)
    skills = agent / skills_rel
    extension = agent / extension_rel
    extension_present = extension.exists() or _is_link_or_reparse(extension)
    if extension_present:
        _assert_direct_child(extension.parent, extension)
        if _is_link_or_reparse(extension) or not extension.is_file():
            raise RuntimeError("refusing to remove unsafe Pi extension path")
        if not extension.read_text(encoding="utf-8", errors="replace").startswith(marker):
            raise RuntimeError("refusing to remove a modified Pi extension")
    for name in [*manifest["skills"], *manifest.get("retired_skills", [])]:
        remove_child(skills, name)
    if extension_present:
        remove_child(extension.parent, extension.name)
    for path in (skills, skills.parent, agent / "extensions"):
        try:
            path.rmdir()
        except OSError:
            pass


def _owned_codex_command(handler: object, directory: Path, managed: set[str]) -> bool:
    if not isinstance(handler, dict) or handler.get("type") != "command":
        return False
    command = handler.get("command")
    if not isinstance(command, str):
        return False
    try:
        parts = shlex.split(command, posix=os.name != "nt")
    except ValueError:
        return False
    if len(parts) != 2:
        return False
    interpreter, script = (Path(part.strip('"')) for part in parts)
    if interpreter.name.lower() not in {"python", "python3", "python.exe", "python3.exe"}:
        return False
    return script.name in managed and script in (directory / script.name, Path(script.name))


def codex_registry(profile: Path, managed: set[str], replacements: dict | None = None) -> dict:
    registry = profile / "hooks.json"
    data = json.loads(registry.read_text(encoding="utf-8-sig")) if registry.exists() else {}
    if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
        raise ValueError("Invalid Codex hooks.json; existing settings were not replaced")
    hooks = data.get("hooks", {})
    for event, groups in list(hooks.items()):
        if not isinstance(groups, list):
            raise ValueError(f"Expected a list of Codex hook groups for {event}")
        kept = []
        replacement = replacements.get(event) if replacements else None
        seen = set()
        for group in groups:
            if isinstance(group, dict) and "hooks" in group:
                entries = group["hooks"]
                if not isinstance(entries, list):
                    raise ValueError(f"Invalid Codex hook group for {event}")
                others = []
                matcher = json.dumps(group.get("matcher"), sort_keys=True)
                for entry in entries:
                    if not _owned_codex_command(entry, profile / "hooks", managed):
                        others.append(entry)
                    elif replacement and matcher not in seen:
                        others.append({**entry, **replacement})
                        seen.add(matcher)
                if others or not entries:
                    kept.append({**group, "hooks": others})
            elif not _owned_codex_command(group, profile / "hooks", managed):
                kept.append(group)
        if replacement and not seen:
            kept.append({"hooks": [replacement]})
        if kept or not groups:
            hooks[event] = kept
        else:
            hooks.pop(event)
    for event, handler in (replacements or {}).items():
        data.setdefault("hooks", {}).setdefault(event, [{"hooks": [handler]}])
    return data


def write_codex_registry(profile: Path, data: dict) -> None:
    registry = profile / "hooks.json"
    _assert_no_linked_ancestor(registry)
    if registry.exists() and json.loads(registry.read_text(encoding="utf-8-sig")) == data:
        return
    temporary = registry.with_name(f".hooks.json.sybermem-{uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, registry)
    finally:
        temporary.unlink(missing_ok=True)


def _remove_fixed_plugin(home: Path, manifest: dict[str, object]) -> None:
    expected = ".config/opencode/plugins/sybermem.ts"
    if manifest.get("opencode_plugin") != expected:
        raise RuntimeError("managed manifest contains an invalid OpenCode plugin path")
    import subprocess
    import sys
    installer = Path(__file__).with_name("opencode-install.py")
    if installer.is_file():
        subprocess.run([sys.executable, str(installer), "uninstall", "--home", str(home)], check=True)
    else:
        legacy = home / ".config" / "opencode" / "plugins" / "sybermem.ts"
        _assert_no_linked_ancestor(legacy)
        if legacy.is_file() and "SyberMem OpenCode Plugin (generated bundle)" in legacy.read_text(encoding="utf-8", errors="replace")[:400]:
            remove_child(legacy.parent, legacy.name)


def _remove_hook_releases(runtime: Path) -> None:
    releases = runtime / "releases"
    _assert_no_linked_ancestor(releases)
    pointer = runtime / "current"
    pattern = r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-f0-9]{16})?"
    if pointer.is_symlink():
        relative = pointer.readlink()
    elif not _is_link_or_reparse(pointer) and pointer.is_file() and pointer.stat().st_size <= 128:
        relative = Path(pointer.read_text(encoding="utf-8", errors="replace").strip())
    else:
        relative = None
    if relative and relative.parent == Path("releases") and re.fullmatch(pattern, relative.name):
        remove_child(runtime, "current")
    if not releases.is_dir():
        return
    for release in releases.iterdir():
        if not re.fullmatch(pattern, release.name) or _is_link_or_reparse(release):
            continue
        marker = release / "runtime.json"
        if _is_link_or_reparse(marker) or not marker.is_file() or marker.stat().st_size > 65536:
            continue
        try:
            metadata = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (isinstance(metadata, dict) and metadata.get("managed_by") == "sybermem"
                and metadata.get("schema_version") == 1 and metadata.get("version") == release.name.split("-")[0]):
            remove_child(releases, release.name)
    if not any(releases.iterdir()):
        releases.rmdir()


def uninstall(home: Path, manifest_path: Path) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1:
        raise RuntimeError("unsupported managed-install manifest version")
    allowed_runtime = {
        "launch_hook.py", "launch_record_change_on_stop.py", "launch_session_start_context.py",
        "launch_user_prompt.py", "launch_recall_outcome_on_stop.py", "run_hook.py", "VERSION",
        "managed-install.json", "safe-managed-remove.py", "opencode-install.py",
    }
    if not isinstance(manifest.get("runtime_files"), list) or any(
        not isinstance(name, str) or name not in allowed_runtime for name in manifest["runtime_files"]
    ):
        raise RuntimeError("managed manifest contains an invalid runtime file")
    if not isinstance(manifest.get("runtime_dirs"), list) or any(
        name not in ("cli", "current", "releases") for name in manifest["runtime_dirs"]
    ):
        raise RuntimeError("managed manifest contains an invalid runtime directory")
    profile = codex_profile(home)
    registry = codex_registry(profile, set(manifest["codex_hook_files"]))
    _remove_fixed_plugin(home, manifest)
    if (profile / "hooks.json").is_file():
        write_codex_registry(profile, registry)
    _remove_pi(home, manifest)
    _remove_gemini(home, manifest)
    _remove_antigravity(home, manifest)
    skill_names = [*manifest["skills"], *manifest.get("retired_skills", [])]
    for root in (home / ".claude" / "skills", home / ".config" / "opencode" / "skills",
                 home / ".agents" / "skills", home / ".dsh" / "skills"):
        for name in skill_names:
            remove_child(root, name)
    runtime = home / ".claude" / "sybermem"
    if "releases" in manifest["runtime_dirs"]:
        _remove_hook_releases(runtime)
    if "cli" in manifest["runtime_dirs"]:
        remove_child(runtime, "cli")
    # Remove the helper and manifest last so this process can finish from installed files.
    runtime_files = [name for name in manifest["runtime_files"] if name not in {"managed-install.json", "safe-managed-remove.py", "opencode-install.py"}]
    for name in runtime_files:
        if name == "run_hook.py":
            dispatcher = runtime / name
            _assert_no_linked_ancestor(dispatcher)
            if dispatcher.is_file() and not dispatcher.read_bytes().startswith(b'"""Shared layout, read-only probes and standalone global hook dispatch.'):
                continue
        remove_child(runtime, name)
    codex_hooks = profile / "hooks"
    for name in manifest["codex_hook_files"]:
        remove_child(codex_hooks, name)
    link = home / ".local/bin/sybermem"
    if link.is_symlink() and link.readlink() == runtime / "cli/sybermem":
        _assert_no_linked_ancestor(link.parent)
        link.unlink()
    for name in ("managed-install.json", "safe-managed-remove.py", "opencode-install.py"):
        remove_child(runtime, name)
    try:
        runtime.rmdir()
    except OSError:
        pass


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    child = sub.add_parser("child")
    child.add_argument("--root", required=True)
    child.add_argument("--name", required=True)
    remove = sub.add_parser("uninstall")
    remove.add_argument("--home", required=True)
    remove.add_argument("--manifest", required=True)
    args = parser.parse_args()
    if args.command == "child":
        remove_child(Path(args.root), args.name)
    else:
        uninstall(Path(args.home), Path(args.manifest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
