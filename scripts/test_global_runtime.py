from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("global_runtime", ROOT / "scripts/global-runtime.py")
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)


def fixture_checkout(tmp_path: Path, version: str) -> Path:
    checkout = tmp_path / f"checkout-{version}"
    for relative in (runtime.CORE, runtime.PROJECT_HOOK_SOURCE):
        shutil.copytree(ROOT / relative, checkout / relative, ignore=shutil.ignore_patterns("__pycache__"))
    (checkout / "VERSION").write_text(version, encoding="ascii")
    (checkout / runtime.PROJECT_HOOK_SOURCE / "user_prompt.py").write_text(
        "from pathlib import Path\nimport sybermem_core\n"
        "assert Path(sybermem_core.__file__).is_relative_to(shared_release)\n"
        "print((shared_release / 'VERSION').read_text().strip(), Path.cwd().name)\n", encoding="utf-8")
    return checkout


@pytest.mark.parametrize("fallback", [False, True])
def test_two_projects_follow_switch_and_rollback_without_writes(tmp_path, monkeypatch, fallback):
    home = tmp_path / "isolated home"
    environment = {**os.environ, "HOME": str(home), "USERPROFILE": str(home)}
    if fallback:
        def unavailable(*args, **kwargs):
            raise OSError("links unavailable")
        monkeypatch.setattr(Path, "symlink_to", unavailable)
    first = fixture_checkout(tmp_path, "1.0.0")
    second = fixture_checkout(tmp_path, "2.0.0")
    projects = [tmp_path / "one", tmp_path / "two"]
    for project in projects:
        hooks = project / runtime.LAYOUT["HOOKS"]
        hooks.mkdir(parents=True)
        (hooks / "user_prompt.py").write_text(runtime.LAYOUT["LAUNCHER"], encoding="utf-8")
    before = {path: path.stat().st_mtime_ns for project in projects for path in project.rglob("*")}
    for checkout in (first, second, second, first):
        release = runtime.install_release(checkout, home)
        pointer = runtime.current_path(home)
        if fallback:
            assert pointer.is_file() and not pointer.is_symlink()
        assert runtime.LAYOUT["pointer_target"](pointer) == release
        assert not list(release.rglob("*.pyc"))
        for project in projects:
            result = subprocess.check_output([sys.executable, "-I", "-S", ".sybermem/hooks/user_prompt.py"],
                                             cwd=project, env=environment, text=True)
            assert result.strip() == f"{release.name} {project.name}"
    assert (pointer.parent / "releases/2.0.0/VERSION").is_file()
    assert before == {path: path.stat().st_mtime_ns for project in projects for path in project.rglob("*")}
    pointer.unlink()
    result = subprocess.run([sys.executable, ".sybermem/hooks/user_prompt.py"], cwd=projects[0], env=environment,
                            input=b"private data", capture_output=True)
    assert (result.returncode, result.stdout, result.stderr) == (0, b"", b"")


def test_failed_build_and_switch_keep_previous_release(tmp_path, monkeypatch):
    home = tmp_path / "home"
    source = fixture_checkout(tmp_path, "1.0.0")
    original = runtime.install_release(source, home)
    hook = source / runtime.PROJECT_HOOK_SOURCE / "user_prompt.py"
    hook.write_text("invalid (", encoding="utf-8")
    with pytest.raises(SyntaxError):
        runtime.install_release(source, home)
    hook.write_text("print('replacement')", encoding="utf-8")
    pointer = runtime.current_path(home)
    replace = os.replace

    def fail_activation(source, destination):
        if destination == pointer:
            raise OSError("switch refused")
        replace(source, destination)

    monkeypatch.setattr(os, "replace", fail_activation)
    with pytest.raises(OSError, match="switch refused"):
        runtime.install_release(source, home)
    assert runtime.LAYOUT["pointer_target"](pointer) == original
    assert "replacement" not in (original / ".sybermem/hooks/user_prompt.py").read_text()
    assert not list(pointer.parent.glob(".stage-*"))


@pytest.mark.parametrize("name", ["current", "releases", "run_hook.py"])
def test_rejects_redirected_paths(tmp_path, name):
    home = tmp_path / "home"
    target = home / runtime.RUNTIME_ROOT / name
    target.parent.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", target, outside], check=True, capture_output=True)
    else:
        target.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        runtime.install_release(ROOT, home)
    assert not list(outside.iterdir())


def test_uninstall_removes_owned_releases_only(tmp_path, monkeypatch):
    home = tmp_path / "home"
    for key in ("CODEX_HOME", "GEMINI_CLI_HOME", "PI_CODING_AGENT_DIR"):
        monkeypatch.delenv(key, raising=False)
    release = runtime.install_release(ROOT, home)
    extra = release.parent / "other/notes.md"
    extra.parent.mkdir()
    extra.write_text("keep", encoding="utf-8")
    remover = runpy.run_path(str(ROOT / "scripts/safe-managed-remove.py"))
    remover["uninstall"](home, ROOT / "scripts/managed-install.json")
    assert extra.read_text() == "keep"
    assert not release.exists()
    assert not (home / runtime.RUNTIME_ROOT / "run_hook.py").exists()
    assert not os.path.lexists(runtime.current_path(home))
