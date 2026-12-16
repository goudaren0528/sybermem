# Codex Installation Notes

SyberMem Codex support is **user skills plus bounded SessionStart/UserPromptSubmit/SessionEnd/Stop/PostCompact hooks**.

The global install and update scripts copy the canonical SyberMem skills from
`packages/claude-skills/` into the Codex user skills directory:

- macOS / Linux: `$HOME/.agents/skills`
- Windows: `%USERPROFILE%\.agents\skills`

Use `/skills` to discover installed user skills. Invoke them with `$`, including
`$sybermem-init-project`, `$sybermem-record`, `$sybermem-resume`,
`$sybermem-search`, `$using-sybermem`, and `$sybermem-habit`, when their Codex
environment loads user skills from `~/.agents/skills`.

Codex support includes discoverability and release verification around the
skills path, plus conservative managed hooks for startup project context,
prompt-time project recall, User Habit Memory reminders, record-intent capture,
bounded recall/memory observability journals, SessionEnd edit-alignment
outcomes, Stop-time record nudges, and compact re-seed markers. Hidden
auto-resume, background workers, and broader Codex runtime automation remain
unsupported.

## Install and update

For Codex alone, run `python scripts/update.py --host codex` from the checkout.
The shared CLI is installed under `~/.claude/sybermem/cli` even when Claude Code is absent.
Set `CODEX_HOME` to an absolute profile directory before installing, upgrading or removing
hooks if you use a custom profile. Replace `~/.codex` in the examples below with that
profile; user skills remain under `~/.agents/skills`. Older flat SyberMem command entries
are migrated to nested handler groups. Invalid JSON stops the update instead of replacing it.

The following global alternatives install all clients:

```bash
# macOS / Linux
curl -sSL https://raw.githubusercontent.com/goudaren0528/sybermem/main/scripts/install-remote.sh | bash

# Windows (PowerShell)
irm https://raw.githubusercontent.com/goudaren0528/sybermem/main/scripts/install-remote.ps1 | iex
```

Clone-based installs use `bash scripts/install.sh` or `./scripts/install.ps1`.
Clone-based updates use `bash scripts/update.sh` or `./scripts/update.ps1`.

Each all-client install/update path refreshes:

- Claude Code user skills
- OpenCode user skills and plugin
- Codex user skills at `~/.agents/skills`
- the Codex `SessionStart` startup context hook at `~/.codex/hooks/sybermem_session_start.py`
- the Codex `UserPromptSubmit` prompt context hook at `~/.codex/hooks/sybermem_user_prompt.py`
- the Codex `SessionEnd` observability hook at `~/.codex/hooks/sybermem_session_end.py`
- the Codex `Stop` record nudge hook at `~/.codex/hooks/sybermem_stop.py`
- the Codex `PostCompact` marker hook at `~/.codex/hooks/sybermem_post_compact.py`
- the shared Codex observability helper at `~/.codex/hooks/_codex_observability.py`
- the Codex hook registry merge in `~/.codex/hooks.json`
- the SyberMem CLI / Core runtime
- the fixed SyberMem CLI launcher

The fixed launcher remains in the existing SyberMem location:

- macOS / Linux: `$HOME/.claude/sybermem/cli/sybermem`
- Windows: `%USERPROFILE%\.claude\sybermem\cli\sybermem.cmd`

CLI-using skills and the Codex hooks include fallback guidance for that launcher
when a subprocess cannot resolve bare `sybermem`. Install scripts do not modify
persistent PATH automatically.

The Codex hooks are merged under `SessionStart`, `UserPromptSubmit`,
`SessionEnd`, `Stop`, and `PostCompact`. `SessionStart` and `UserPromptSubmit`
return bounded context through `hookSpecificOutput.additionalContext`. When
context is injected, the managed hooks lead with a SyberMem marker
(`## SyberMem Codex Startup` or `## SyberMem Codex Context`) so Codex transcripts
can distinguish SyberMem startup context, recall, habits, and scoped norms
without relying on desktop notifications. A complete miss emits no output. The
prompt hook does not ask the assistant to repeat status text. Set
`SYBERMEM_CODEX_SYSTEM_MESSAGE=0` to suppress optional count notifications.
The prompt hook combines high-signal project recall and User Habit Memory
reminders when either one qualifies, and it writes bounded
`.sybermem/.record-intent.json` classifier metadata for explicit record requests
without persisting the raw prompt. Prompt-time injection/abstention and memory
lane counts are recorded as metadata-only rows in `.sybermem/.recall-debug.jsonl`
and `.sybermem/.memory-usage.jsonl`, so `sybermem project memory-stats --format
json` can quantify Codex recall/lane activity. `SessionEnd` best-effort records
edit-alignment evidence by comparing injected record IDs with edited files via
`related_files`; if evidence cannot be collected within the tight SessionEnd
budget, it writes a no-evidence outcome or stays silent without blocking session
close. `Stop` emits at most one bounded `$sybermem-record` continuation nudge per
changed-file fingerprint and returns nothing when `stop_hook_active` is true.
`PostCompact` writes only `.sybermem/.codex-compact-marker.json`; it does not
inject direct compaction context.

## Project setup

After installation, open a new session in the confirmed target repository.
Use `$sybermem-init-project` or `$sybermem-update`, or run this in the project root:

```bash
sybermem project refresh --host codex --root "." --format json
```

Check exit code 0, the returned root, and `overall` (`updated` or `fresh`).
This mode does not modify Claude settings. A missing index is built from the
checkout's records. Do not retry a failed targeted refresh using
`sybermem project refresh --format json`: it can select a parent project.
Project deactivation pauses these hooks for this checkout on this machine;
a successful refresh reactivates them. Manual history remains readable.

## Hook-backed and manual context workflow

Codex receives bounded SyberMem startup context through `SessionStart` and
high-signal project recall through `UserPromptSubmit` when the shared CLI helpers
find relevant context. Manual commands remain useful for explicit review or when
you want more context than the hot-path hooks inject:

```text
$sybermem-resume
$sybermem-search <topic>
sybermem context prompt --query "<what you are about to do>" --format markdown
$sybermem-record
```

`sybermem context prompt` emits a copy/paste-safe manual context brief from the
current project's SyberMem records. `sybermem context session --format markdown`
is useful at the start of a Codex session, and `sybermem context habit --context
planning --format markdown` can surface user habits explicitly. The managed hooks
use `context session` and `context hook`, fail open, and do not install or require
`.codex/config.toml`.

## Verify

Check that the user skills directory contains SyberMem skills:

```bash
ls ~/.agents/skills/sybermem-resume
ls ~/.agents/skills/sybermem-record
```

On Windows PowerShell:

```powershell
Test-Path "$env:USERPROFILE\.agents\skills\sybermem-resume"
Test-Path "$env:USERPROFILE\.agents\skills\sybermem-record"
```

Then run `$sybermem-init-project` or `$sybermem-update` in a target project. A
successful project setup creates or refreshes `.sybermem/` and removes any legacy
SyberMem protocol block from `AGENTS.md`; a
healthy `$sybermem-update` reports the `sybermem project refresh --format json`
summary rather than performing a slow file-by-file agent refresh.

Verify the Codex managed hooks too:

```bash
ls ~/.codex/hooks/sybermem_user_prompt.py
ls ~/.codex/hooks/sybermem_session_start.py
ls ~/.codex/hooks/sybermem_session_end.py
ls ~/.codex/hooks/sybermem_stop.py
ls ~/.codex/hooks/sybermem_post_compact.py
ls ~/.codex/hooks/_codex_observability.py
cat ~/.codex/hooks.json
```

On Windows PowerShell:

```powershell
Test-Path "$env:USERPROFILE\.codex\hooks\sybermem_user_prompt.py"
Test-Path "$env:USERPROFILE\.codex\hooks\sybermem_session_start.py"
Test-Path "$env:USERPROFILE\.codex\hooks\sybermem_session_end.py"
Test-Path "$env:USERPROFILE\.codex\hooks\sybermem_stop.py"
Test-Path "$env:USERPROFILE\.codex\hooks\sybermem_post_compact.py"
Test-Path "$env:USERPROFILE\.codex\hooks\_codex_observability.py"
Test-Path "$env:USERPROFILE\.codex\hooks.json"
```

The installed `hooks.json` should contain `SessionStart`, `UserPromptSubmit`,
`SessionEnd`, `Stop`, and `PostCompact` entries that point to the SyberMem hooks
and use Codex `statusMessage` for visible in-client status. Review new or changed definitions in `/hooks` before trusting them. Discovery alone is not execution. Only `SessionStart` and `UserPromptSubmit` write bounded context
through `hookSpecificOutput.additionalContext`; injected context starts with a
SyberMem Codex marker and stays model-visible. `UserPromptSubmit` and
`SessionStart` append bounded observability rows; `SessionEnd` is side-effect-only
and can append best-effort edit-alignment outcomes. `Stop` can return a bounded
continuation nudge, and `PostCompact` is side-effect-only.

## Repository verification

For repository release checks, run the Codex-safe smoke set from a checkout:

```bash
python -m pytest packages/core/tests/test_package_integrity_scripts.py packages/core/tests/test_init_project_distribution.py -q
python scripts/check-plugin-package.py
```

These checks are non-mutating: they do not copy files into your real
`~/.agents/skills` directory. They verify that the install/update scripts still
target Codex user skills, that project health checks can discover templates from
`~/.agents/skills/sybermem-init-project/project-files`, and that Codex docs and
metadata remain honest about the supported boundaries.

For an installed user environment, verify both layers:

1. Global skills exist under `~/.agents/skills` or `%USERPROFILE%\.agents\skills`.
2. The target project has fresh `.sybermem/` (and no legacy SyberMem protocol block in `AGENTS.md`) after running
   `$sybermem-init-project` or `$sybermem-update`.

## Troubleshooting

- **Codex does not show SyberMem skills**
  Re-run the global installer or updater, then confirm the skill directories
  exist under `~/.agents/skills`. If Codex uses a non-default user profile or
  home directory, check that Codex and the installer agree on the same home.
- **Codex sees stale project guidance after a global refresh**
  Run `$sybermem-update` inside the project. Global refresh updates user-level
  skills and runtime files; project-local `.sybermem/` refresh (and removal of any
  legacy SyberMem protocol block from `AGENTS.md`) happens only when the project
  update skill runs the CLI-first project refresh.
- **Codex startup context or prompt context never appears after an upgrade**
  Re-run the global installer or updater so `~/.codex/hooks/sybermem_user_prompt.py`,
  `~/.codex/hooks/sybermem_session_start.py`,
  `~/.codex/hooks/sybermem_session_end.py`, `~/.codex/hooks/sybermem_stop.py`,
  `~/.codex/hooks/sybermem_post_compact.py`,
  `~/.codex/hooks/_codex_observability.py`, and `~/.codex/hooks.json` are refreshed.
  Then run `$sybermem-update` in the project if you also need fresh project-managed files.
  If Codex reports hooks need review, open `/hooks` and trust the refreshed SyberMem
  hook definitions.
- **Codex memory-stats still shows no recall/lane data**
  Confirm the refreshed hooks have run inside a SyberMem project. New prompt-time
  events write `.sybermem/.recall-debug.jsonl` and `.sybermem/.memory-usage.jsonl`;
  `SessionEnd` can write `.sybermem/.recall-outcomes.jsonl`. Project init/update
  refreshes the `.gitignore` SyberMem block so these JSONL files remain local
  runtime logs rather than shared project memory.
- **A skill subprocess cannot resolve `sybermem`**
  Re-run the global installer or updater so the fixed launcher is refreshed.
  CLI-using skills include guidance for `$HOME/.claude/sybermem/cli/sybermem`
  and `%USERPROFILE%\.claude\sybermem\cli\sybermem.cmd` without modifying
  persistent PATH.
- **Project health still reports stale managed files**
  Confirm `$sybermem-update` was run from the target project after the global
  refresh. Codex support lets the health check read current templates from Codex's
  global skill install, but it still reports project-local freshness.

## Supported hook behavior

`SessionStart` uses `sybermem context session --format markdown`.
`UserPromptSubmit` sends JSON on stdin to `sybermem context hook` once per prompt.
The response contains high-signal records, applicable habits and scoped norms.
Only nonempty sections reach `additionalContext`; raw queries are not echoed.
The optional `systemMessage` count is separate from assistant replies.
It also captures explicit record intent into `.sybermem/.record-intent.json` using
bounded classifier metadata. The Codex `UserPromptSubmit`, `SessionStart`, and
`SessionEnd` hooks write only bounded metadata observability rows
(`.recall-debug.jsonl`, `.memory-usage.jsonl`, `.recall-outcomes.jsonl`) and never
raw prompt text. The Codex `Stop` hook can return one bounded `$sybermem-record`
continuation nudge and uses both Codex `stop_hook_active` and a local fingerprint
to avoid loops. The Codex `PostCompact` hook writes a marker so the next
compact-source `SessionStart` can re-seed ordinary session context; it does not
inject direct compaction prompt context. All hook paths fail open.

Manual commands stay documented and supported:

- `sybermem context session --format markdown`
- `sybermem context prompt --query "..." --format markdown`
- `sybermem context habit --context planning --format markdown`
- `$sybermem-resume`
- `$sybermem-search`

## Explicitly unsupported

Codex support does not add broad Codex runtime automation. It only adds bounded
managed command hooks through `SessionStart`, `UserPromptSubmit`, `SessionEnd`,
`Stop`, and `PostCompact`.

In particular, SyberMem does **not** install or claim:

- `.codex/config.toml`
- hidden auto-resume
- unsupported background automation
- prompt or agent handler runtimes
- direct compaction prompt injection
- plugin-copy lifecycle behavior
- a repository `.agents/skills` mirror
- OpenCode-style TUI toasts or default Windows desktop toast notifications

Codex users can still invoke project memory intentionally through the installed
user skills and the `sybermem` CLI when they want more context than the bounded
hot-path hooks provide.
