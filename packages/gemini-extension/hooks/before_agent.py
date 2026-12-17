from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys


def emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def main() -> int:
    if os.environ.get("SYBERMEM_GEMINI_AUTO_RECALL") != "1":
        emit({})
        return 0
    try:
        request = json.load(sys.stdin)
    except (UnicodeError, json.JSONDecodeError):
        emit({})
        return 0
    prompt = request.get("prompt") if isinstance(request, dict) else None
    if not isinstance(prompt, str) or not prompt.strip():
        emit({})
        return 0
    cwd = request.get("cwd") if isinstance(request, dict) else None
    cwd_path = Path(cwd) if isinstance(cwd, str) and Path(cwd).is_dir() else Path.cwd()
    python = Path(sys.executable)
    launcher = python.parent / ("sybermem.exe" if os.name == "nt" else "sybermem")
    command = (
        [str(launcher)]
        if launcher.is_file()
        else [sys.executable, "-m", "sybermem_cli.main"]
    )
    command += ["context", "recall", "--query", prompt[:4000], "--format", "markdown"]
    env = {**os.environ, "SYBERMEM_NO_REMOTE_CHECK": "1"}
    try:
        result = subprocess.run(
            command,
            cwd=cwd_path,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        emit({})
        return 0
    context = result.stdout.strip()
    if result.returncode != 0 or not context:
        emit({})
        return 0
    emit(
        {
            "hookSpecificOutput": {
                "hookEventName": "BeforeAgent",
                "additionalContext": context[:8000],
            }
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
