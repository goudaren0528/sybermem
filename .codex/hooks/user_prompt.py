from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Final, TypeAlias, TypedDict
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import _codex_observability as _obs
except Exception:  # pragma: no cover - observability is optional/fail-open
    _obs = None  # type: ignore[assignment]


HOOK_EVENT_NAME: Final = "UserPromptSubmit"
CODEX_CONTEXT_HEADING: Final = "## SyberMem Codex Context"
RECALL_HEADING: Final = "## SyberMem Recall Hints"
REMINDER_HEADING: Final = "## User Habit Reminder"
NORMS_HEADING: Final = "## Relevant Project Norms"
SYBERMEM_TIMEOUT_SECONDS: Final = 5
RECORD_INTENT_PATH: Final = ".sybermem/.record-intent.json"


def _system_message_enabled() -> bool:
    """B2 gate. Default ON; explicit falsey values turn the per-turn systemMessage off."""
    raw = os.environ.get("SYBERMEM_CODEX_SYSTEM_MESSAGE", "").strip().lower()
    return raw not in {"0", "false", "no", "off"}


class HookInput(TypedDict, total=False):
    prompt: str
    userPrompt: str


class HookSpecificOutput(TypedDict):
    hookEventName: str
    additionalContext: str


class HookOutput(TypedDict, total=False):
    hookSpecificOutput: HookSpecificOutput
    systemMessage: str


JsonScalar: TypeAlias = str | int | float | bool | None
JsonValue: TypeAlias = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]


def _fixed_launcher() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".claude" / "sybermem" / "cli" / "sybermem.cmd"
    return Path(os.environ.get("HOME", str(Path.home()))) / ".claude" / "sybermem" / "cli" / "sybermem"


def _sybermem_command() -> list[str] | None:
    fixed = _fixed_launcher()
    installed = fixed.parent / "venv" / ("Scripts/sybermem.exe" if os.name == "nt" else "bin/sybermem")
    if installed.is_file():
        return [str(installed)]
    if fixed.is_file():
        return [str(fixed)]
    bare = shutil.which("sybermem")
    if bare:
        return [bare]
    return None


def _parse_stdin(stdin_text: str) -> tuple[str | None, str]:
    """Return (prompt, session_id). session_id is "" when absent."""
    data: JsonValue = json.loads(stdin_text)
    if not isinstance(data, dict):
        return None, ""
    event = data.get("hook_event_name") or data.get("hookEventName")
    if event not in (None, HOOK_EVENT_NAME):
        return None, ""
    prompt = _string_field(data, "userPrompt") or _string_field(data, "prompt")
    session_id = _string_field(data, "session_id") or _string_field(data, "sessionId") or ""
    return (prompt if prompt else None), session_id


def _string_field(data: dict[str, JsonValue], key: str) -> str | None:
    value = data.get(key)
    if isinstance(value, str):
        return value
    return None


def _prompt_context(prompt: str) -> dict:
    command = _sybermem_command()
    if command is None:
        raise FileNotFoundError("SyberMem CLI not installed")
    result = subprocess.run(
        [*command, "context", "hook"], input=json.dumps({"prompt": prompt}),
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        text=True, encoding="utf-8", capture_output=True, check=False,
        timeout=SYBERMEM_TIMEOUT_SECONDS,
    )
    if result.returncode or not result.stdout.strip():
        raise ValueError("SyberMem CLI returned no hook response")
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict):
        raise ValueError("Invalid SyberMem hook response")
    return payload


def _core_paths() -> list[Path]:
    paths: list[Path] = []
    fixed = _fixed_launcher()
    if os.name == "nt":
        paths.append(fixed.parent / "venv" / "Lib" / "site-packages")
    else:
        lib = fixed.parent / "venv" / "lib"
        if lib.is_dir():
            paths.append(lib / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages")
    return paths


def _ensure_core_import_path() -> None:
    for path in _core_paths():
        if path.exists():
            value = str(path)
            if value not in sys.path:
                sys.path.insert(0, value)


def _capture_record_intent(prompt: str) -> None:
    _ensure_core_import_path()
    from sybermem_core.project import resolve_project_root
    from sybermem_core.record_intent import WRITE_CLASSIFICATIONS, classify_record_intent

    root = resolve_project_root()
    if root is None:
        return
    candidate = classify_record_intent(root, prompt)
    classification = candidate.get("classification", "defer")
    if classification not in WRITE_CLASSIFICATIONS:
        return
    payload = {
        "record_intent": True,
        "classification": classification,
        "action": candidate.get("action", "/sybermem-record"),
        "reason": candidate.get("reason", ""),
        "source": "codex-user-prompt-submit",
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "matched_pattern": classification,
        "phrase": "",
    }
    (root / RECORD_INTENT_PATH).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class Injection:
    """Per-turn injection summary: the sections plus the lane counts/ids for marker,
    systemMessage, and journaling. Keeps one source of truth so all three agree."""

    def __init__(self) -> None:
        self.sections: list[str] = []
        self.recall_ids: list[str] = []
        self.recall_match_classes: list[str] = []
        self.recall_abstention_reason = ""
        self.recall_chars = 0
        self.habit_count = 0
        self.habit_ids: list[str] = []
        self.habit_chars = 0
        self.user_habit_items = 0
        self.user_habit_chars = 0
        self.project_habit_items = 0
        self.project_habit_chars = 0
        self.norm_count = 0
        self.norm_ids: list[str] = []
        self.norm_chars = 0

    @property
    def recall_count(self) -> int:
        return len(self.recall_ids)

    @property
    def injected(self) -> bool:
        return bool(self.sections)

    @property
    def injected_ids(self) -> list[str]:
        merged: list[str] = []
        for rid in (*self.recall_ids, *self.habit_ids, *self.norm_ids):
            if rid not in merged:
                merged.append(rid)
        return merged


def _collect_injection(prompt: str) -> Injection:
    inj = Injection()
    payload = _prompt_context(prompt)
    inj.recall_abstention_reason = str(payload.get("abstention") or "")[:160]
    rows = payload.get("results", [])
    markdown = payload.get("markdown", "")
    if isinstance(rows, list) and isinstance(markdown, str) and markdown.startswith(RECALL_HEADING):
        for row in rows[:3]:
            if isinstance(row, dict) and row.get("record_id"):
                inj.recall_ids.append(str(row["record_id"])[:80])
                inj.recall_match_classes.append(str(row.get("match", ""))[:32])
        if inj.recall_ids:
            inj.sections.append(markdown.strip())
            inj.recall_chars = len(inj.sections[-1])
    habit = payload.get("habit", "")
    if isinstance(habit, str) and habit.startswith(REMINDER_HEADING) and "- " in habit:
        inj.sections.append(habit.strip())
        inj.habit_ids = re.findall(r"^- \[(habit-[a-z0-9-]+)\]", habit, re.MULTILINE)
        inj.habit_count = len(inj.habit_ids) or 1
        inj.habit_chars = len(inj.sections[-1])
        habit_lines = [line for line in inj.sections[-1].splitlines() if line.startswith("- [habit-")]
        project_lines = [line for line in habit_lines if "Personal preference for this project only" in line]
        user_lines = [line for line in habit_lines if line not in project_lines]
        inj.project_habit_items = len(project_lines)
        inj.user_habit_items = len(user_lines)
        inj.project_habit_chars = (
            inj.habit_chars
            if len(user_lines) == 0 and project_lines
            else sum(len(line) + 1 for line in project_lines)
        )
        inj.user_habit_chars = (
            inj.habit_chars
            if len(project_lines) == 0 and user_lines
            else sum(len(line) + 1 for line in user_lines)
        )
    norms = payload.get("norms", [])
    if isinstance(norms, list):
        lines = [NORMS_HEADING]
        for norm in norms[:5]:
            if not isinstance(norm, dict) or not norm.get("statement") or not norm.get("record_id"):
                continue
            record_id = str(norm["record_id"])[:80]
            scope = str(norm.get("scope") or "scoped")[:100]
            statement = " ".join(str(norm["statement"]).split())[:320]
            lines.append(f"- [{record_id}] ({scope}) {statement}")
            inj.norm_ids.append(record_id)
        if inj.norm_ids:
            inj.sections.append("\n".join(lines))
            inj.norm_count = len(inj.norm_ids)
            inj.norm_chars = len(inj.sections[-1])
    return inj


def _system_message(inj: Injection) -> str:
    return f"⭐ SyberMem 本轮注入 recall={inj.recall_count} habit={inj.habit_count} norm={inj.norm_count}"


def _hook_output(inj: Injection) -> HookOutput | None:
    if not inj.injected:
        return None
    additional_context = "\n\n".join([CODEX_CONTEXT_HEADING, *inj.sections]) + "\n"
    output: HookOutput = {
        "hookSpecificOutput": {
            "hookEventName": HOOK_EVENT_NAME,
            "additionalContext": additional_context,
        }
    }
    if _system_message_enabled():
        output["systemMessage"] = _system_message(inj)
    return output


def _journal(root_str: str, session_id: str, inj: Injection) -> None:
    """A1: write recall-debug + memory-usage rows. Fail-open."""
    if _obs is None:
        return
    try:
        root = Path(root_str)
        _obs.append_recall_debug(
            root,
            injected=inj.recall_count > 0,
            record_ids=inj.recall_ids,
            match_classes=inj.recall_match_classes,
            reason="high-signal-recall" if inj.recall_count > 0 else (inj.recall_abstention_reason or "no-high-signal-recall"),
        )
        _obs.append_memory_usage_turn(
            root,
            session_id=session_id,
            recall_items=inj.recall_count,
            recall_chars=inj.recall_chars,
            habit_items=inj.habit_count,
            habit_chars=inj.habit_chars,
            user_habit_items=inj.user_habit_items,
            user_habit_chars=inj.user_habit_chars,
            project_habit_items=inj.project_habit_items,
            project_habit_chars=inj.project_habit_chars,
            norm_items=inj.norm_count,
            norm_chars=inj.norm_chars,
            injected_ids=inj.injected_ids,
        )
    except Exception:
        pass


def _resolve_root_str() -> str:
    try:
        _ensure_core_import_path()
        from sybermem_core.project import resolve_project_root

        root = resolve_project_root()
        return str(root) if root is not None else ""
    except Exception:
        return ""


def main() -> int:  # noqa: BROAD_EXCEPT_OK
    try:
        prompt, session_id = _parse_stdin(sys.stdin.read())
        if prompt is None or not prompt.strip():
            return 0
        root_str = _resolve_root_str()
        if root_str:
            from sybermem_core.project import disabled_marker

            if disabled_marker(Path(root_str)).is_file():
                return 0
        try:
            _capture_record_intent(prompt)
        except Exception:
            pass
        inj = _collect_injection(prompt)
        output = _hook_output(inj)
        if output is not None:
            sys.stdout.buffer.write(json.dumps(output, ensure_ascii=False).encode("utf-8"))
            sys.stdout.buffer.flush()
        if root_str:
            _journal(root_str, session_id, inj)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
