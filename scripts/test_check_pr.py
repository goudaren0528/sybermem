import json
from pathlib import Path

import pytest

from check_pr import SECTIONS, check_pr, main


TEMPLATE = Path(__file__).resolve().parents[1] / ".github" / "pull_request_template.md"
TITLE = "fix(codex): preserve user hooks"
BODY = "## Summary\nKeep existing commands.\n## Verification\nTested upgrade.\n## Risks and rollback\nRestore the backup."


@pytest.mark.parametrize("title", [TITLE, "ci: check the package", "feat(cli)!: change output format"])
def test_filled_template_accepts_optional_issue_links(title):
    assert not check_pr(title, BODY)
    assert not check_pr(title, BODY.replace("\n", "\r\n") + "\r\n## Notes\r\nRefs #42")


@pytest.mark.parametrize("title", ["Update hooks", "fix(): missing scope", "ci:  ", "unknown: change"])
def test_invalid_title(title):
    assert len(check_pr(title, BODY)) == 1


def test_template_instructions_are_not_evidence():
    template = TEMPLATE.read_text(encoding="utf-8")
    assert len(check_pr(TITLE, template)) == len(SECTIONS)
    for heading in SECTIONS:
        marker = f"## {heading}\n"
        assert marker in template
        template = template.replace(marker, marker + "Details.\n")
    assert not check_pr(TITLE, template)


def test_missing_section_and_empty_event_body(tmp_path, monkeypatch):
    assert len(check_pr(TITLE, BODY.replace("Tested upgrade.", "<!-- TODO -->"))) == 1
    event = tmp_path / "event.json"
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    for body, expected in [(None, 1), (BODY, 0)]:
        event.write_text(json.dumps({"pull_request": {"title": TITLE, "body": body}}), encoding="utf-8")
        assert main() == expected
