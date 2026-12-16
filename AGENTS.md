# Working on SyberMem

## Commands (Exact)

Run from the repository root in a Python 3.10+ virtual environment. Use the Bun version in `.bun-version`.

- Install: `python -m pip install -e packages/core -e packages/cli pytest build`
- Single test: `pytest packages/core/tests/test_project_refresh.py::test_shared_agent_instructions_survive_refresh_and_deactivation -q`
- Core and CLI: `pytest packages/core packages/cli`
- Distribution scripts: `pytest scripts`
- OpenCode: `cd packages/opencode-plugin && bun test tests`
- Package check: `python scripts/check-plugin-package.py` in a clean checkout without Python caches.
- Build: `python -m build packages/core` and `python -m build packages/cli`.
- No standalone lint or typecheck command is configured. Do not report them as passed.

## Hard Constraints

- Edit `packages/claude-skills/`, then run `python scripts/sync-plugin-skills.py`. Never edit the generated `skills/` mirror or require a local `.sybermem/` copy.
- Edit OpenCode sources under `packages/opencode-plugin/src/`. Regenerate bundles with pinned Bun using the commands in `CONTRIBUTING.md`.
- Change versions in `VERSION` first, then run `python scripts/sync-version.py`.
- Preserve canonical Markdown records, custom hooks and instructions. Test installers, refresh and removal only with isolated homes and disposable projects.
- Keep hook failures non-blocking and journals free of raw prompts. Distinguish static checks, host discovery and live delivery.

## Workflow & Escalation

- For non-trivial work, use `tasks/template.md` to start a local `tasks/todo.md` if missing. Wait for confirmation before implementation. Keep working notes and archives local; do not open public issues for internal checklists.
- Add a focused regression test, then run the affected suites. Report failures and skipped checks; stop after three unsuccessful retries on the same failure.
- Ask before expanding scope, using missing credentials, publishing GitHub changes, pushing or performing destructive operations.

## Orientation (Read on Demand)

- `CONTRIBUTING.md` and `.github/`: contribution requirements, PR checks and CI.
- `docs/ROADMAP.md` and `docs/feature_map.md`: planned milestones versus documented capabilities.
- `.agents/skills/`: repository development workflows only, not distributed product skills.
- `CLAUDE.md` is a relative symlink to this file. Use `AGENTS.override.md` or `CLAUDE.local.md` for local instructions.
