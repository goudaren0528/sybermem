# Current Task

Status: phase A implemented and verified locally. Track GitHub rollout in [issue #5](https://github.com/goudaren0528/sybermem/issues/5). Baseline: `main` at `abe7393` (0.9.0). See the [public roadmap](../docs/ROADMAP.md) for milestones and exit criteria.

## Goal

Make contributions verifiable and enable a decision recorded in Claude Code to be recalled correctly in Codex and vice versa, without a second setup, irrelevant reminders, or a required external service.

## Plan

### A. Open-source workspace and CI

- [x] Test the `CLAUDE.md -> AGENTS.md` conflict first. Preserve the exact root alias without writing through it; continue to reject unsafe managed targets. Verify repeat refresh and deactivation preserve instructions.
- [x] Apply `init-agent-workspace`: track concise `AGENTS.md` and its relative `CLAUDE.md` symlink, preserve `docs/feature_map.md`, scaffold `.agents/skills/` and `tasks/archive/`, and ignore local overrides only. Do not publish personal settings or internal docs.
- [x] Align Issue forms, PR template and `CONTRIBUTING.md`: versions, reproduction, expected/actual behavior, acceptance criteria, conventional PR titles, verified issue references where applicable, test evidence, migration risks and private reporting via `SECURITY.md`.
- [x] Strengthen the existing Actions workflow: read-only permissions, PR metadata checks, isolated install assertions instead of `|| true`, script suites, and pinned Bun tests. Resolve temp-path and remote-version test isolation failures without skipping tests. Add a stable aggregate check for branch rules.
- [x] Validate the workspace, public templates, positive/negative PR examples and CI commands locally.
- [ ] Verify the aggregate check on the phase A pull request before merging. Branch protection and approval of fork runs remain separate maintainer decisions.

Pending maintainer review: confirm the [shared constraints](../AGENTS.md#hard-constraints), run a real PR through GitHub Actions and then decide whether to require `CI gate` on `main`.

### B. Host reliability and expansion — next

- [ ] Add installed-package host tests. Merge/migrate nested Codex hooks across installers and removal, respect `CODEX_HOME`, fix skill discovery, and verify five events plus 13 skills. Never auto-trust hooks.
- [ ] Migrate Claude `exec` entries to `command` with `args`, preserve the installed Python environment, and handle numeric scores. Validate with `claude doctor` and real hook payloads.
- [ ] Separate data initialization from host setup. Support either host alone and fresh clones. Preserve Git boundaries and unrelated settings during upgrades and removal.
- [ ] Share structured recall results. Silence complete misses, remove prompt echoes and forced prefixes, preserve successor guidance, and distinguish selection from output. Verify both handoff directions in approved live sessions before claiming end-to-end support.
- [ ] Evaluate Pi, Gemini CLI, Antigravity and DeepSeek Harness individually. Verify each host's supported integration surface, then implement and test adapters one at a time. Do not infer hook support from a manifest.

### C. Retrieval and UX — separate approval

- [ ] Review PR #4 separately. Evaluate exact titles, Chinese workspace recall, successor guidance and uncommitted index freshness on labeled cases.
- [ ] Reuse one query result, precompute reverse relations and benchmark broad and narrow matches before adding incremental indexing.
- [ ] Focus the default workflow on resume, remember and find. Keep durable writes explicit; defer optional MCP until the shared contract is stable.

## Verification

Local baseline after phase A (macOS arm64, Python 3.12.16, Bun 1.3.14):

- Core/CLI: 653 passed, 3 Windows-only skips. Scripts: 68 passed, 2 Windows-only skips. Bun: 208 passed, 1 optional OpenCode host-source check skipped, including a randomized run.
- Both Python packages built. The isolated CLI install, missing-project check and decision resume passed. Two refreshes and deactivation preserved the shared instructions byte for byte.
- Clean-export version and skill sync produced no drift. Package integrity passed with Claude manifest validation. This is not native runtime verification.
- PR metadata fixtures, Issue form schemas, local documentation links, workspace paths and `actionlint` passed. GitHub-hosted Linux and Windows jobs and branch protection are not verified locally.

Run `pytest packages/core packages/cli`, `pytest scripts/test_check_plugin_package_cli.py scripts/test_release.py -q`, `python scripts/check-plugin-package.py` in a clean export, `python -m unittest scripts/test_claude_runtime_distribution.py scripts/test_global_hook_launcher.py -v`, `python -m unittest scripts/test_opencode_install.py -v`, `python -m unittest scripts/test_opencode_build.py -v` and `bun test tests` from `packages/opencode-plugin` using `.bun-version`. Build with `python -m build packages/core` and `python -m build packages/cli`. No dedicated lint or typecheck command is configured.
