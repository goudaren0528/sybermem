#!/usr/bin/env python3
"""Merged UserPromptSubmit hook.

Combines record-intent capture and task recall into a single process so the
per-prompt cost is one Python startup + one root resolution + one core import
instead of two. Reuses the existing hook modules' pure helpers as the single
source of truth; only the orchestration lives here.

Contract:
- Reads stdin payload once.
- Resolves the project root once, imports core once.
- Intent capture runs first and only writes `.record-intent.json` (never stdout).
- Recall runs second and is the ONLY stdout writer (an `additionalContext` JSON).
- Fails open: any exception, bad input, or missing root returns 0 with no stdout.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HOOK_DIR = Path(__file__).resolve().parent
if str(HOOK_DIR) not in sys.path:
    sys.path.insert(0, str(HOOK_DIR))

import detect_record_intent as intent_hook  # noqa: E402
import task_recall as recall_hook  # noqa: E402


def _read_payload(raw: bytes) -> tuple[str, str]:
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return "", ""
    if not isinstance(payload, dict):
        return "", ""
    session_id = payload.get("session_id") or payload.get("sessionId") or ""
    return payload.get("prompt", "") or payload.get("userPrompt", "") or "", session_id if isinstance(session_id, str) else ""


def _journal_memory_usage(
    root: Path,
    session_id: str,
    record_ids: list[str],
    chars: int,
    *,
    habit_markdown: str = "",
    norm_markdown: str = "",
) -> None:
    """Write the Claude per-turn input journal consumed by the Stop collector."""
    habit_lines = [line for line in habit_markdown.splitlines() if line.startswith("- [habit-")]
    project_lines = [line for line in habit_lines if "Personal preference for this project only" in line]
    user_lines = [line for line in habit_lines if line not in project_lines]
    habit_items = len(habit_lines) or (1 if habit_markdown and "- " in habit_markdown else 0)
    norm_ids = [line.split("]", 1)[0][3:] for line in norm_markdown.splitlines() if line.startswith("- [norm-")]
    habit_chars = len(habit_markdown.strip())
    norm_chars = len(norm_markdown.strip())
    project_habit_chars = (
        habit_chars if len(user_lines) == 0 and project_lines else sum(len(line) + 1 for line in project_lines)
    )
    user_habit_chars = (
        habit_chars if len(project_lines) == 0 and user_lines else sum(len(line) + 1 for line in user_lines)
    )
    total_items = len(record_ids) + habit_items + len(norm_ids)
    if total_items <= 0:
        return
    try:
        from datetime import datetime, timezone

        path = root / ".sybermem" / ".memory-usage.jsonl"
        rows = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        rows.append(json.dumps({
            "schema_version": 1,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "host": "claude",
            "session_id": session_id[:80],
            "total_items": total_items,
            "total_chars": chars + habit_chars + norm_chars,
            "digest_items": sum(1 for rid in record_ids if rid.startswith("digest-")),
            "recall_items": len(record_ids),
            "recall_chars": chars,
            "habit_items": habit_items,
            "habit_chars": habit_chars,
            "user_habit_items": len(user_lines),
            "user_habit_chars": user_habit_chars,
            "project_habit_items": len(project_lines),
            "project_habit_chars": project_habit_chars,
            "norm_items": len(norm_ids),
            "norm_chars": norm_chars,
            "startup_items": 0,
            "startup_chars": 0,
            "injected_ids": record_ids,
            "startup_present": False,
        }, ensure_ascii=False))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(rows[-200:]) + "\n", encoding="utf-8")
    except Exception:
        return


def _run_intent_capture(root: Path, prompt: str) -> None:
    """Replicate detect_record_intent behavior; never writes stdout."""
    try:
        classifier = intent_hook.load_core_classifier()
        if classifier is None:
            return
        candidate = classifier(root, prompt)
        classification = candidate.get("classification", "")
        if not intent_hook.should_capture_classification(classification):
            return
        intent_path = root / ".sybermem" / ".record-intent.json"
        intent_path.write_text(
            json.dumps(
                {
                    "record_intent": True,
                    "source": "user-declared",
                    "created_at": intent_hook.now_iso(),
                    "classification": classification,
                    "action": candidate.get("action", "/sybermem-record"),
                    "reason": candidate.get("reason", ""),
                    "matched_pattern": "classifier",
                    "phrase": "",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    except Exception:  # noqa: BROAD_EXCEPT_OK - hook boundary must fail open.
        return


def _run_recall(root: Path, prompt: str) -> tuple[str, list[dict[str, str]]]:
    """Replicate task_recall behavior and return additionalContext on success.

    Routes through the SAME high-signal gate (E1) and inject/abstain logging (E6) as
    task_recall.main, so the merged production hook and the standalone hook behave
    identically. Uses task_recall's helpers as the single source of truth.
    """
    try:
        from sybermem_core.search import high_signal_recall_hints

        if recall_hook.should_skip(prompt):
            return "", []
        rows, abstention_reason = high_signal_recall_hints(prompt, limit=3)
        if not rows:
            if abstention_reason:
                recall_hook.log_recall_event(root, "abstain", reason=recall_hook.safe_field(abstention_reason, 160))
            return "", []
        injected = [
            {"record_id": recall_hook.safe_field(row.get("record_id", ""), 60), "match": recall_hook.safe_field(row.get("match", row.get("match_reason", "")), 24)}
            for row in rows[:3]
        ]
        return recall_hook.render_packet(prompt, rows), injected
    except Exception:  # noqa: BROAD_EXCEPT_OK - hook boundary must fail open.
        return "", []


def _run_habit_reminder(prompt: str) -> str:
    """Return bounded User Habit Memory reminders; never persist raw prompt text."""
    try:
        from sybermem_core.user_habits import render_habit_reminder_markdown

        return render_habit_reminder_markdown(context=prompt)
    except Exception:  # noqa: BROAD_EXCEPT_OK - hook boundary must fail open.
        return ""


def _run_scoped_norms(root: Path, prompt: str) -> str:
    """Return a bounded packet of binding project norms relevant to this prompt's area.

    Global norms are delivered by SessionStart (the constitution); here we surface only
    scoped norms whose scope tag / statement matches the prompt. Fail open to "".
    """
    try:
        from sybermem_core.norms import scoped_norms

        norms = scoped_norms(root, prompt)
        if not norms:
            return ""
        lines = ["## Relevant Project Norms"]
        for norm in norms:
            lines.append(f"- [{norm['record_id']}] ({norm['scope'] or 'scoped'}) {norm['statement']}")
        return "\n".join(lines)
    except Exception:  # noqa: BROAD_EXCEPT_OK - hook boundary must fail open.
        return ""


def _write_additional_context(parts: list[str]) -> None:
    packet = "\n\n".join(part.strip() for part in parts if part.strip())
    if not packet:
        return
    payload = json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": packet,
            }
        },
        ensure_ascii=False,
    )
    # Write UTF-8 to the byte buffer directly: the packet can carry non-ASCII (⭐ aha
    # markers, CJK titles), and a console locale like GBK would otherwise raise
    # UnicodeEncodeError and make this wired hook silently emit nothing.
    sys.stdout.buffer.write((payload + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def main() -> int:
    try:  # noqa: BROAD_EXCEPT_OK - top-level hook boundary must fail open.
        recall_hook.configure_import_path()
        from sybermem_core.project import resolve_project_root

        raw = sys.stdin.buffer.read()
        prompt, session_id = _read_payload(raw)

        root = resolve_project_root()
        if root is None:
            return 0

        _run_intent_capture(root, prompt)
        packet, injected = _run_recall(root, prompt)
        habit_markdown = _run_habit_reminder(prompt)
        norm_markdown = _run_scoped_norms(root, prompt)
        _write_additional_context([packet, habit_markdown, norm_markdown])
        if packet and injected:
            recall_hook.log_recall_event(root, "inject", records=injected)
        _journal_memory_usage(
            root,
            session_id,
            [item["record_id"] for item in injected] if packet and injected else [],
            len(packet) if packet and injected else 0,
            habit_markdown=habit_markdown,
            norm_markdown=norm_markdown,
        )
        return 0
    except Exception:  # noqa: BROAD_EXCEPT_OK - fail open, never block a prompt.
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
