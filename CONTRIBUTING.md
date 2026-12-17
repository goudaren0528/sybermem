# Contributing to SyberMem

Start with the [roadmap](docs/ROADMAP.md) and [open issues](https://github.com/goudaren0528/sybermem/issues).
Small fixes and documentation improvements can go straight to a PR. For a new host,
public API or storage migration, discuss the proposal first. Follow the
[code of conduct](CODE_OF_CONDUCT.md). Report security concerns [privately](SECURITY.md).

## Issues

Use public issues for reproducible bugs, feature proposals and decisions that need community input.
An issue number is not required for a PR. Keep local plans and maintenance checklists out of issues and commits.
Search open and closed issues before [opening a report](https://github.com/goudaren0528/sybermem/issues/new/choose).
Use one issue per problem. Reports in English or Chinese are welcome.

- **Bug:** include the host and version, installation method, OS, SyberMem version or commit, minimal steps, expected result and actual result. Identify fresh installs versus upgrades.
- **Feature:** explain the blocked workflow, proposed behavior and testable acceptance criteria. For a new host, link its public integration documentation if available.
- Use synthetic data. Never paste a real conversation, memory store, full settings, tokens or private repository paths. When information is missing, ask for a minimal reproduction rather than assuming a cause.

## Development setup

Use Python 3.10+ in an activated virtual environment, Git, and the exact Bun version in
[.bun-version](.bun-version). Run from the repository root. Development does not require
a live AI account or running a global installer.

```bash
python -m pip install -e packages/core -e packages/cli pytest build
python scripts/check-plugin-package.py
pytest packages/core packages/cli
pytest scripts -rs
```

Run the package check before tests or in a clean checkout. It rejects Python caches
in distribution paths, including `packages/core/.pytest_cache`. If iterating locally,
use `python -B -m pytest -p no:cacheprovider` with the relevant test paths.
To run one regression, for example:

```bash
pytest packages/core/tests/test_project_refresh.py::test_shared_agent_instructions_survive_refresh_and_deactivation -q
```

For agent-assisted work, [AGENTS.md](AGENTS.md) is the shared repository guide.
`CLAUDE.md` is a relative symlink to it. On checkouts without symlink support,
read `AGENTS.md` directly instead of maintaining a second copy. Keep local rules in
`AGENTS.override.md` or `CLAUDE.local.md`, not in the shared guide.

## Supported platforms

See the [feature map](docs/feature_map.md) for implementation details and the
[roadmap](docs/ROADMAP.md) for known gaps. OpenCode has a TypeScript plugin.
Claude Code and Codex have skills and lifecycle integrations, but version-specific
loader behavior must be checked in the actual host. A manifest alone does not
demonstrate runtime support for Gemini CLI, Cursor or Kimi.

Use disposable projects and isolated homes for installer and hook tests. Report
the host version, what it discovered, whether the user trusted the hook, and what
the hook delivered as separate observations. Do not auto-trust hooks or infer model
adoption from an emitted packet. An untested host is **unverified**, not passing.

## Skills are synced, not hand-edited in two places

The **source of truth for skills is `packages/claude-skills/`**. The `skills/`
tree is a generated mirror used by the plugin.

- Edit skills under `packages/claude-skills/<skill>/`.
- Run `python scripts/sync-plugin-skills.py` to regenerate `skills/`.
- Never hand-edit `skills/` directly — it will be overwritten.

## Hook templates and generated bundles

Edit Claude project hook templates in
`packages/claude-skills/sybermem-init-project/project-files/.sybermem/hooks/` and
sync the skill mirror. The checkout's `.sybermem/` is local runtime state, not a
third source. Dedicated Codex hooks live in `.codex/hooks/`. Hook failures must
not block normal work; test both a meaningful hit and a miss.

Edit OpenCode sources under `packages/opencode-plugin/src/`, not the generated
bundles. Run `bun test tests` from `packages/opencode-plugin/`. Regenerate affected
bundles from the repository root:

```bash
bun scripts/build-opencode-plugin.mjs
bun scripts/build-opencode-plugin.mjs --v1
bun scripts/build-opencode-plugin.mjs --tui
bun scripts/build-opencode-plugin.mjs --package
bun scripts/build-opencode-plugin.mjs --package --tui
```

## Versioning is single-sourced

The version lives in the root `VERSION` file. To bump it:

```bash
# 1. edit VERSION
# 2. propagate to all 8 manifests (2 pyprojects + 5 plugin manifests + gemini)
python scripts/sync-version.py
```

`scripts/check-plugin-package.py` fails if any manifest diverges from `VERSION`.

## Before opening a PR

Run the relevant development checks above. For packaging changes, also run:

```bash
python -m build packages/core
python -m build packages/cli
python scripts/smoke_install.py
```

Also ensure:

- The package checker prints `OK`. It runs native Claude manifest validation only when that CLI is available.
- No cache artifacts committed (`__pycache__`, `.pytest_cache`, `dist/`).
- If you changed skills, you ran `sync-plugin-skills.py`.
- If you bumped the version, you ran `sync-version.py`.
- Dual-language docs (`README.md` / `README.en.md`) are kept in sync when you
  change user-facing behavior.

Codex distribution or habit-hook changes should also run the non-mutating smoke set:

```bash
python -m pytest packages/core/tests/test_package_integrity_scripts.py packages/core/tests/test_init_project_distribution.py -q
python scripts/check-plugin-package.py
```

## Project INDEX workflow (`.sybermem/INDEX.md`)

`.sybermem/INDEX.md` is a machine-local, Git-ignored derived file, not a canonical source file for normal record work. Rebuild it with `sybermem project index build`; never commit or review it.

- Canonical record content lives in the record markdown files under `.sybermem/changes/`, `.sybermem/decisions/`, `.sybermem/requirements/`, and `.sybermem/bugs/`.
- New records should use generated UUID-backed `record_id` values. Legacy numeric records remain readable.
- Record creation is still handled by `/sybermem-record` skill orchestration. Do not document or add a separate record-creation CLI in PRs.
- In PRs, merge the canonical record files first, then rebuild the derived project index with `sybermem project index build` or verify it with `sybermem project index check`.
- Do not hand-edit `.sybermem/INDEX.md` as part of the normal record workflow.

## Pull requests

Fork the repository, use a focused branch and target `main`. Keep each change
reviewable. Use an English conventional title for PRs and commits, for example
`fix(codex): preserve user hooks during upgrades` or `docs: clarify project setup`.
Accepted types: `build`, `chore`, `ci`, `docs`, `feat`, `fix`, `perf`, `refactor`,
`revert`, `style`, `test`. A lowercase scope and a breaking-change `!` are optional.

Keep the three required headings from the [PR template](.github/pull_request_template.md):

- **Summary:** describe the problem, changed behavior and affected hosts. Use `Closes #123` only when the PR fully resolves that verified issue on the default branch; otherwise use `Refs #123` or omit it.
- **Verification:** list exact commands and results. State what was skipped or not run and why. Include a regression test for behavior changes.
- **Risks and rollback:** explain impact on existing installations, stored data and recovery. For docs-only work, a short explanation is enough.

CI checks the title and nonempty sections, not the truth of a claim. Maintainers
review the evidence and any outstanding failures. The [workflow](.github/workflows/ci.yml)
also runs the Python matrix, script suites, Bun tests, package checks, builds and
fresh-install tests. Keep `CI gate` as the required branch check. It reads the
current workflow attempt and verifies every expected job individually, since a
cancelled matrix job can leave its aggregate green. When changing matrix axes
or job names, update `scripts/check_ci_gate.py` and its tests together. If GitHub
could not assign a runner, rerun the affected jobs and verify the new attempt.
Fork workflows may need maintainer approval before they run.
