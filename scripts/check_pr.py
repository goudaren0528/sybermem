"""Validate pull request metadata from a GitHub event without network access."""

import json
import os
import re
from pathlib import Path


TITLE = re.compile(
    r"(?:build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test)"
    r"(?:\([a-z0-9][a-z0-9._/-]*\))?!?: \S.*"
)
SECTIONS = ("Summary", "Verification", "Risks and rollback")


def check_pr(title: str, body: str) -> list[str]:
    errors = []
    if not TITLE.fullmatch(title.strip()):
        errors.append("Use a conventional PR title, e.g. fix(codex): preserve user hooks")
    visible = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    sections = re.split(r"^##[ \t]+(.+)$", visible, flags=re.MULTILINE)
    filled = {
        heading.strip() for heading, content in zip(sections[1::2], sections[2::2])
        if content.strip()
    }
    for heading in SECTIONS:
        if heading not in filled:
            errors.append(f"Add details under '## {heading}' in the PR body.")
    return errors


def main() -> int:
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    request = event["pull_request"]
    errors = check_pr(request["title"], request.get("body") or "")
    for error in errors:
        print(f"::error::{error}")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
