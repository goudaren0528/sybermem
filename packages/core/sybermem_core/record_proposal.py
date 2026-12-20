from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from .records import iter_record_files, parse_project_yaml, parse_record_file


SKIP_PREFIXES = (".git/", ".sybermem/", ".claude/", ".codex/", "node_modules/")
AREA_RULES = (
    ("skills", re.compile(r"^(packages/(claude-skills|gemini-extension)|skills)/", re.IGNORECASE)),
    ("tests", re.compile(r"(^|/)(tests?|test_)", re.IGNORECASE)),
    ("docs", re.compile(r"^(docs/|README|INSTALL)", re.IGNORECASE)),
    ("scripts", re.compile(r"^scripts/", re.IGNORECASE)),
)


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    return result.stdout if result.returncode == 0 else ""


def changed_files(root: Path) -> list[str]:
    found: list[str] = []
    for output in (
        _git(root, "diff", "--name-only"),
        _git(root, "diff", "--cached", "--name-only"),
        _git(root, "ls-files", "--others", "--exclude-standard"),
    ):
        for raw in output.splitlines():
            path = raw.strip().replace("\\", "/")
            if not path or path.startswith(SKIP_PREFIXES) or path in found:
                continue
            found.append(path)
    return found


def _intent(root: Path) -> dict[str, Any]:
    path = root / ".sybermem" / ".record-intent.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _areas(files: list[str]) -> list[str]:
    areas = [name for name, pattern in AREA_RULES if any(pattern.search(path) for path in files)]
    return (areas or ["project"])[:4]


def _classification(intent: dict[str, Any]) -> str:
    value = str(intent.get("classification") or "").lower()
    return value if value in {"change", "decision", "requirement", "bug"} else "change"


def _recent_records(root: Path, limit: int = 3) -> list[dict[str, str]]:
    meta = parse_project_yaml(root)
    rows: list[dict[str, str]] = []
    for path in iter_record_files(root):
        row = parse_record_file(path, meta.get("project_id", ""), meta.get("slug", root.name))
        if row.get("type") not in {"change", "decision", "requirement", "bug"}:
            continue
        if row.get("authority") == "evidence":
            continue
        rows.append(row)
    rows.sort(key=lambda row: (row.get("created_at", ""), row.get("record_id", "")), reverse=True)
    return rows[:limit]


def propose_record(root: Path) -> dict[str, Any] | None:
    root = root.resolve()
    files = changed_files(root)
    intent = _intent(root)
    if not files and not intent:
        return None
    classification = _classification(intent)
    areas = _areas(files)
    area_text = ", ".join(areas)
    title = f"Record current {area_text} work"
    conclusion = f"Capture the rationale and impact of the current {area_text} work."
    recent = _recent_records(root)
    return {
        "write_authorized": False,
        "classification": classification,
        "title": title[:120],
        "key_conclusion": conclusion[:240],
        "topics": areas,
        "changed_files": files[:20],
        "related_records": [],
        "recent_records": [row["record_id"] for row in recent if row.get("record_id")],
        "reason": "Draft only. Invoke /sybermem-record to save this proposal.",
    }
