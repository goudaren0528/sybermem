---
name: sybermem-init-project
description: Use when initializing SyberMem project records for a new or existing codebase, or when an older project has stale SyberMem managed files.
---

# sybermem-init-project Skill

**Announce at start:** "I'm using the sybermem-init-project skill to initialize or refresh the SyberMem system in this project."

Initialize or refresh the SyberMem project record system in the current project. `.sybermem/` is the canonical project data directory.

## Quick guide (for humans)

> This section is a plain-language overview for people. It is **not** the execution
> contract — the authoritative rules the agent must follow are the `<HARD-GATE>`,
> `## Flow`, and `## Red Flags` sections below. If anything here seems to conflict
> with those, the sections below win.

**What it does:** sets up (or refreshes) `.sybermem/` in your project — the record
directories, `INDEX.md`, hooks, templates, and project identity. It also migrates
legacy projects by removing any SyberMem-managed protocol blocks that older
versions injected into `CLAUDE.md` / `AGENTS.md`.

**When to run:** on a new project, on an existing project that has no SyberMem yet,
or to refresh an older project after upgrading SyberMem.

**What happens (typical):**
1. Finds your project root (won't nest inside an existing SyberMem project without asking).
2. On an already-set-up project, runs a fast health check and only fixes what's missing/stale.
3. On a fresh project, creates the full `.sybermem/` structure and managed config (hooks, `.claude/settings.json`, and a `.gitignore` block for git projects). It does NOT create `CLAUDE.md` / `AGENTS.md`.
4. Prints a summary of what it created or updated, and the commands you can use next.

**Safe by design:** existing records and your custom config are preserved; stale
managed files are backed up before refresh; repeated runs won't destroy valid data.

## Core Invariants

- **No file classification without file-system verification.**
- **No nested `.sybermem/` without explicit user approval.**
- **No stale SyberMem-managed file may remain classified as fresh if it is missing newly required managed behavior.**
- **No legacy SyberMem protocol block may remain in `CLAUDE.md` / `AGENTS.md` after init/update: remove the block, or the whole file when it is purely SyberMem-managed, while preserving any user content outside the block.**
<HARD-GATE>
Do NOT classify any file without first verifying its existence on disk with a file-system tool. Do NOT infer existence from settings.json references, previous tool output, or conversation context. If the tool confirms the file does not exist, classify it as `missing` regardless of what other signals suggest.

Do NOT create `.sybermem/` in a subdirectory when a parent SyberMem root already exists above cwd. Inform the user and ask before creating a nested project.
</HARD-GATE>

## Usage

Run `/sybermem-init-project` in the target project directory.

## Directory Resolution Rules

### Step 0: Resolve project root (with anti-nesting guard)

Before any other operation, inspect the target and its physical ancestors for `.sybermem/` plus either `.sybermem/project.yaml` or `.claude/settings.json`; this is scope discovery, not write authorization.

**If a parent SyberMem root is found above cwd:**
- Do NOT create a new `.sybermem/` in the current subdirectory.
- Inform the user: "A SyberMem project root already exists at `<parent-path>`. Confirm which target to use."
- Ask whether they want to operate on the parent root or create an independent nested project; neither is silently authorized.
- Only create a nested `.sybermem/` if the user explicitly confirms.

**If no SyberMem root is found:**
- First confirm the target existing directory with the user; cwd alone is not authorization.

**If cwd itself is the SyberMem root:**
- Confirm that this is the intended target before proceeding.

Before any writes, confirm the target existing directory, including independent nested
project approval when a SyberMem ancestor exists. Do not create the target directory.

## CLI Resolution

Before running SyberMem CLI commands, resolve a command variable first. On Windows PowerShell, prefer `$env:USERPROFILE\.claude\sybermem\cli\sybermem.cmd` and store the chosen command in `$SyberMemCli`; on Unix, prefer `$HOME/.claude/sybermem/cli/sybermem` and store the chosen command in `"$SYBERMEM_CLI"`. If the fixed launcher is unavailable, fall back to bare `sybermem`. Do not modify persistent PATH automatically. Command examples below use `$SyberMemCli` / `"$SYBERMEM_CLI"`.

## Flow

### Explicit-target CLI gate (before any managed-file writes)

Nested-project approval does not bypass CLI safety checks: `--root` rejects target
or ancestor symlink/reparse points, a target inside an ancestor Git worktree unless
it has its own independent repository, and an unconfirmed Git boundary. Core may
otherwise run `git rm --cached` against an ancestor index. On rejection, stop;
never fall back to no-argument refresh. Not every nested directory is supported.
The explicit branch rejects nonempty `GIT_*` environment overrides and unavailable
Git or an unknown boundary; Git probes use a fixed locale (`C`) and strictly recognize
non-repository results. An independent repository at the target is allowed, an
ancestor-worktree subdirectory is rejected. `--root` is a static exact-target check,
not an OS sandbox or a race-safety/full-chain-redaction guarantee. Real refresh
validation requires VM/OS isolation and has not yet been performed.
Normalize the user-confirmed target to an absolute path before running the command;
show that normalized path and reconfirm if it differs from the intended scope.
Compare returned `root` using that same normalized target. These checks do not prove
model consumption. For a single-host setup, append `--host codex`, `--host claude`,
`--host opencode`, `--host pi` or `--host gemini` to the refresh command after verifying the flag in `--help`.
When `claude_hooks` is `not_configured`, do not add or repair Claude settings for
another host. This is not a Claude installation success signal.

Verify the chosen launcher with `project refresh --help`, including support for
`--root`. Use `sybermem project refresh --root "<confirmed-target>" --format json`:

```powershell
& $SyberMemCli project refresh --root "<confirmed-target>" --format json
```

```bash
"$SYBERMEM_CLI" project refresh --root "<confirmed-target>" --format json
```

Explicit `--root` uses exactly that existing directory: no upward resolution,
implicit mkdir, or fallback. Require exit 0, valid JSON, returned `root` matching
the authorized target and `overall` equal to `fresh` or `updated`. Report actual
actions and any preserved/skipped files. Failure may leave partial writes; do not
blindly retry. Stop to inspect state and explain recovery instead.
If an older CLI rejects `--root`, stop and recommend upgrading or using the skill in
a new session; never downgrade to a no-argument refresh. Newly installed skills are
not hot-loaded. Legacy `sybermem project refresh --format json` walks physical
ancestors for markers and exits 1 if no root resolves; changing HOME does not prevent
that search. Legacy `sybermem project init` provides identity for an existing
resolved root, not a full fresh-project initialization.

The following managed-file details describe expected behavior and authorized recovery,
not extra writes to run after a successful CLI report. On success, go to the optional
sample-record offer and summary; on failure, stop rather than automatically applying
the manual flow. Any separately authorized recovery uses the same confirmed scope.

### Step 0.5: Fast-path health check (existing projects only)

**First, update the health check script itself.** Copy `project-files/.sybermem/hooks/check_project_health.py` from the installed skill template to the project's `.sybermem/hooks/check_project_health.py`, replacing the existing file unconditionally. This is safe because the script is SyberMem-owned and contains no user content. This ensures the health check always knows about the latest managed-file requirements, even when the project was initialized with an older version of SyberMem.

Then run it:

```bash
python .sybermem/hooks/check_project_health.py
```

Parse the JSON output and branch:

**If `overall == "fresh"`:**
- Output: "SyberMem project is up to date. No changes needed."
- Skip all subsequent steps. Skill is complete.

**If `overall == "needs_update"`:**
- Process only the `actions_needed` list. Each action specifies its update method:
  - `"create ..."` → create the file from the init-project template
  - `"insert ..."` → non-destructive partial update (see `file-classification-rules.md` Non-Destructive Update Rules)
  - `"replace ..."` → full replacement (only for SyberMem-owned files like hooks and templates)
  - `"add ..."` → surgical JSON patch (only for settings.json hook entries)
- After processing all actions, output a summary of what was changed and skip remaining steps.

**If `overall == "not_initialized"` or the script does not exist:**
- Proceed with the full initialization flow starting at Step 1.

### Step 1: Resolve existing state

- Apply the directory resolution rules above.
- If `.sybermem/project.yaml` already exists after resolution, treat the project as already initialized. A missing `.sybermem/INDEX.md` is only a missing local derived artifact, not an uninitialized project.
- Before scanning code or regenerating files, inspect project-root `AGENTS.md` and `CLAUDE.md` for any legacy SyberMem protocol block that must be removed.

Read `file-classification-rules.md` for the complete file classification logic, protocol-block handling rules, and non-destructive update rules.

Read `capability-checks.md` for the digest, analysis, theme-digest, and archived-conclusions capability checks.

### Step 2: Determine project type

Only if initialization has not happened yet, check for code files (excluding node_modules, .git, etc.):

| Condition | Action |
|-----------|--------|
| Empty directory / no code files | New project → create basic structure |
| Code files exist | Existing project → create structure + scan & analyze |

### Step 3: Create directory structure

```
.sybermem/
├── INDEX.md
├── changes/
├── decisions/
├── requirements/
├── bugs/
├── digests/
├── hooks/
│   └── record_change_on_stop.py
└── templates/
    ├── change-template.md
    ├── decision-template.md
    ├── requirement-template.md
    ├── bug-template.md
    └── digest-template.md
```

### Step 4: Generate INDEX.md

Use the standard format, including:
- `## Key Conclusions` section + `<!-- add new conclusions here -->` placeholder
- `## Phase Digests` section + `<!-- add new digest records here -->` placeholder
- 4 type tables + `<!-- add new records here -->` placeholder

Read `codebase-scan-rules.md` for the existing codebase scan and record detection logic.

### Step 7: Handle instruction files and create/refresh managed config

- Remove any legacy SyberMem protocol block from `CLAUDE.md` / `AGENTS.md`. If a file is purely SyberMem-managed (only the protocol block), delete it; if it carries user content outside the block, strip just the block and preserve the rest. Never create or inject a protocol block into these files.
- If the project is a git repository (`.git` exists), add a marker-bounded SyberMem block to `.gitignore` that ignores machine-local runtime and scripts (`.sybermem/hooks/`, `.sybermem/` runtime dotfiles, `.claude/settings.json`) and ignores `.sybermem/INDEX.md` as a machine-local derived artifact regenerated by `sybermem project index build`, while keeping shareable memory (records, digests, analysis, templates, `project.yaml`) committable. Preserve any existing `.gitignore` content; skip entirely for non-git projects.
- Never copy project-files `.claude/settings.json` directly to an active project. Its `sybermem-template` entries are non-executable seeds; render them through `sybermem project refresh` only after confirming Claude Code supports exec hooks and the actual Python executable and global `launch_hook.py` exist. On failure, report ERROR/upgrade or repair and do not claim healthy installation. Preserve custom/third-party hooks.
- Create missing `.sybermem/hooks/record_change_on_stop.py` from the template file when automatic mode is being installed.
- Create missing `.sybermem/hooks/user_prompt.py` from the template file: this is the merged UserPromptSubmit hook that runs record-intent capture and read-only task recall in a single process. Prefer wiring `.claude/settings.json` UserPromptSubmit to this single hook.
- Keep `.sybermem/hooks/detect_record_intent.py` and `.sybermem/hooks/task_recall.py` available from the template as backward-compatible modules that `user_prompt.py` reuses; do not delete them.
- If `.claude/settings.json` still wires the legacy dual UserPromptSubmit hooks (separate `detect_record_intent.py` + `task_recall.py` entries), migrate them to a single `user_prompt.py` entry surgically: replace only those two SyberMem-managed entries and preserve unrelated custom hooks, env, and instructions.
- Ensure the global launcher `~/.claude/sybermem/launch_record_change_on_stop.py` exists; if not, instruct the user to refresh global skills first or run `/sybermem-update`.
- Create missing `.sybermem/hooks/session_start_context.py` from the template file when startup context injection is being installed.
- Create missing `.sybermem/hooks/check_project_health.py` from the template file to enable fast-path updates on subsequent runs.
- Create missing `.sybermem/project.yaml` with project identity. Generate `project_id` as a ULID or UUID4 (once, never changes). Derive `slug` from `git remote get-url origin` (last path segment without `.git`) or fall back to the current directory name. Set `schema_version: 1`, `name` equal to `slug`, `repository.remote` and `repository.default_branch` from git (leave empty if unavailable), and `created_at` as current ISO8601 timestamp. If `project.yaml` already exists, do not overwrite it.
- After generating or confirming `project.yaml`, register the project in the user's Hub registry at `~/.sybermem/projects.yaml`. Read the existing registry (create the file and `~/.sybermem/` directory if missing). Look up the current `project_id`: if found, update its `path` to the current project root; if not found, append a new entry with `project_id`, `slug`, `path`, `remote`, and `registered_at`. Write the file back.
- Ensure the global session start launcher `~/.claude/sybermem/launch_session_start_context.py` exists; if not, instruct the user to refresh global skills first or run `/sybermem-update`.
- Create missing `.sybermem/hooks/launch_record_change_on_stop.py` from the template file.
- All four managed hooks (UserPromptSubmit, SessionStart, both Stop hooks) must use the verified absolute real Python executable as exec `command`, with absolute global `launch_hook.py`, hook ID, `--timeout-seconds` and safe child budget in `args`; do not publish relative executable settings. Use `sybermem project refresh` for surgical migration.
- Even if `.claude/settings.json` is otherwise custom, if the Stop or SessionStart hook contains a recognized old/relative SyberMem hook command, replace just that command with the global launcher path and leave the rest of the file unchanged.
- Run `python .sybermem/hooks/check_project_health.py --read-only` for a no-write diagnostic; inspect `.claude/settings.json` `errors` and `actions_needed`. Never run real memory hooks as a health test. Unknown/old Claude Code, missing Python, launcher, target, relative managed hooks or unsafe timeout require ERROR and repair before declaring healthy.
- If `.claude/settings.json` is otherwise custom, patch only the recognized SyberMem-managed `UserPromptSubmit`, `SessionStart`, and `Stop` hook entries that are missing or stale. Do not overwrite unrelated custom hooks, env, or instructions.
- The generated `.claude/settings.json` must set `SYBERMEM_RECORD_MODE`, install the default SessionStart hook for startup context injection, install the default `UserPromptSubmit` hook for both natural-language record-intent capture and read-only task recall, and install the default Stop hook for automatic `change` records / reminder-first nudges.
- If the user approved a refresh in Step 1.1, back up and overwrite the stale SyberMem-managed files.
- Treat an existing `.claude/settings.json` as custom unless it clearly matches the SyberMem-managed template. Do not overwrite unrelated custom hook settings automatically.
- Keep custom files unless the user explicitly approves replacement.

### Step 7.5: Offer a first sample record (fresh new projects only, opt-in)

On a **brand-new** project (Step 2 classified it as an empty/new project, not an
existing-codebase scan and not a refresh), a completely empty `.sybermem/` gives the
user nothing concrete to look at. After the structure is created, **offer** — do not
silently write — to create one small illustrative `change` record that captures
"Initialized SyberMem in this project", so the user immediately sees what a record and
`/sybermem-resume` look like.

- Ask once: "Want a sample record so you can see the format and try `/sybermem-resume`? (y/n)"
- Only if the user agrees, create it via the normal `/sybermem-record` fast path
   (generated `record_id`/`key_conclusion`/`topics`, then `& $SyberMemCli project index build` in PowerShell / `"$SYBERMEM_CLI" project index build` in Bash + `check`).
- Never create a sample record on an existing-codebase init or on a refresh, and never
  without explicit opt-in — this preserves the "scan but don't auto-create records" invariant.

### Step 8: Output summary

```markdown
## SyberMem System Initialized

**Project type:** [New project / Existing codebase / Existing project refreshed]

**Storage directory:** [.sybermem/ created / Existing .sybermem/ reused]

**Created or updated:**
- `.sybermem/` directory structure
- `INDEX.md` (with key conclusions)
- `INDEX.md` digest navigation when missing
- Template files
- `.sybermem/digests/` and digest template when digest support is enabled
- `.sybermem/theme-digests/` and theme digest template when theme-digest support is enabled
- `INDEX.md` theme digest navigation when missing
- `INDEX.md` archived conclusions section when missing
- `.sybermem/hooks/record_change_on_stop.py` when auto mode is installed
- `.sybermem/hooks/user_prompt.py` (merged record-intent + task-recall UserPromptSubmit hook) when prompt-time hook support is installed
- `.sybermem/hooks/detect_record_intent.py` and `.sybermem/hooks/task_recall.py` kept as backward-compatible modules reused by `user_prompt.py`
- `.sybermem/hooks/launch_record_change_on_stop.py` when root-resolving launcher support is installed
- managed Stop hook command updated to the launcher form when needed
- `.sybermem/hooks/session_start_context.py` when startup context injection is installed
- `.sybermem/hooks/check_project_health.py` for fast-path update detection
- managed `UserPromptSubmit` hook entries repaired when missing or stale, without overwriting unrelated custom hooks, env, or instructions
- `.sybermem/project.yaml` project identity when missing
- `~/.sybermem/projects.yaml` user Hub registry entry
- managed SessionStart hook command updated to the launcher form when needed
- legacy SyberMem protocol block removed from `CLAUDE.md` / `AGENTS.md` when present (whole file removed when purely SyberMem-managed)
- SyberMem ignore block added to `.gitignore` for git projects (machine-local runtime/scripts and derived `.sybermem/INDEX.md` ignored; records, digests, analysis, templates, and `project.yaml` kept committable; skipped for non-git projects)
- project-level `.claude/settings.json`

**Next steps:**
- Use `/sybermem-record` after meaningful work
- (Fresh projects) if you accepted the sample record, try `/sybermem-resume` now to see the continuity view in action
- Use `/sybermem-summary` for weekly or monthly progress reports
- Use `sybermem portfolio` for a read-only cross-project view of registered projects
- Use `/sybermem-update` later to refresh global skills and re-check this project
```

## Red Flags — STOP and Re-check

If you catch yourself doing any of these, STOP:

- Classifying a file as `fresh` or `custom` without first verifying it exists on disk with a filesystem tool
- Creating `.sybermem/` in a subdirectory when a parent SyberMem root already exists
- Reporting "kept local version" for a file that does not actually exist
- Skipping the launcher file creation because "the hook file already exists"
- Treating a pre-digest or pre-analysis managed file as `fresh` when it is missing newly required behavior
- Repairing a stale `UserPromptSubmit` hook by overwriting the whole `.claude/settings.json` file instead of patching only the recognized SyberMem-managed entry

**All of these mean: go back to Step 1.1, re-verify with filesystem tools, and re-classify.**

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "This file looks fresh, I don't need to check" | Without filesystem verification, you're guessing. HARD-GATE requires tool-verified classification. |
| "The project was just initialized, everything must be fine" | New features may have been added since initialization. Always verify against current templates. |
| "I'll skip the backup, the old file wasn't important" | The user may have custom content. Always backup stale files before replacing. |
| "This settings.json is custom, I'll overwrite it with the template" | Only replace SyberMem-owned entries. Preserve all other user configuration. |
| "The new task recall hook needs a full settings rewrite" | It does not. Repair only the recognized SyberMem-managed `UserPromptSubmit` entry and preserve unrelated custom hooks, env, and instructions. |

## Terminal State

This skill is complete when:
- the project root is resolved and all managed files are classified
- missing files are created, stale files are refreshed (with backup), and custom files are preserved
- the output summary has been shown to the user
- the user knows which commands are available next

## Key Principles

- **`.sybermem/` is canonical**: New writes always go to `.sybermem/`
- **`.sybermem/` is the only storage directory**: no legacy directory migration
- **Instruction refresh is explicit**: stale SyberMem-managed project files should be refreshed with backups, custom files only with user approval
- **Scan but don't auto-create records for existing code**: output suggestions and let the user decide
- **Idempotent safety**: repeated execution should not destroy valid `.sybermem/` records or custom project instructions

## Integration

**Related skills:**
- **sybermem-update** — Calls this skill as its Step 2
- **sybermem-record** — Available after initialization
- **sybermem-summary** — Available after initialization
