---
name: sybermem-habit
description: Use when the user wants SyberMem to remember, review, search, pause, delete, or be reminded about cross-project personal preferences or project-scoped personal engineering habits, distinguishing them from shared project norms.
---

# sybermem-habit Skill

**Announce at start:** "I'm using the sybermem-habit skill to manage personal habit memory."

Manage explicit personal habits. Global habits live under `~/.sybermem/user-habits/` or `SYBERMEM_HOME/user-habits/`. Project-scoped personal engineering habits live under `~/.sybermem/project-habits/<project_id>/` and never enter the repository's shared `.sybermem/` records.

## Hard Rules

- Propose the normalized statement in the user's language for this request unless an explicit memory language is specified. Use English when unclear. Keep CLI options, identifiers, enum values and code unchanged. Save the confirmed wording without translating it again.
- Confirmation first: do not create an active habit unless the user explicitly asks to remember it or confirms your normalized statement.
- Never use `/sybermem-record` for personal habits.
- A project habit is personal and applies only to its bound `project_id`. A shared team rule belongs in a `norm` record after separate confirmation. Never turn repetition of a personal habit into a team rule.
- An unapproved checkout or a copied `project.yaml` must not disclose project habits. Explicit `habit bind` or an explicit project-scope save establishes the local binding; automatic recall never binds.
- Never write raw prompt text into project records.
- Do not infer habits silently from behavior.
- Prefer normalized, durable statements over verbatim user phrasing.
- A pending candidate carries a bounded `summary` of the user's own words (a short, filtered fragment — not the full prompt) plus a suggested type/scope. Use it as a proposal to normalize from, never as an already-active habit.
- OpenCode supports bounded prompt-time habit reminders through `chat.message` + `experimental.chat.system.transform`; this skill and the CLI remain the explicit management path.

## CLI Resolution

Before running SyberMem CLI commands, resolve a command variable first. On Windows PowerShell, prefer `$env:USERPROFILE\.claude\sybermem\cli\sybermem.cmd` and store the chosen command in `$SyberMemCli`; on Unix, prefer `$HOME/.claude/sybermem/cli/sybermem` and store the chosen command in `"$SYBERMEM_CLI"`. If the fixed launcher is unavailable, fall back to bare `sybermem`. Do not modify persistent PATH automatically. Command examples below use `$SyberMemCli` / `"$SYBERMEM_CLI"`.

## Commands

| Intent | Command |
|---|---|
| Add global habit | `$SyberMemCli habit add --scope user --type <type> --applies-to <tag> "<normalized statement>"` |
| Add project habit | `$SyberMemCli habit add --scope project --type <type> --applies-to <tag> "<normalized statement>"` |
| Bind current checkout | `$SyberMemCli habit bind --format json` |
| List active | `$SyberMemCli habit list --scope all` (omit scope for the same available view; explicit `user` or `project` narrows it) |
| List all statuses | `$SyberMemCli habit list --scope all --all --format json` |
| Search | `$SyberMemCli habit search --scope all "<query>" --format json` |
| Pause / delete | `$SyberMemCli habit pause --scope <user\|project> <habit-id>`; delete uses the same scope flag |
| Visible reminder / injection | `$SyberMemCli habit remind --scope all --context "<bounded context>" --format markdown`; `inject` accepts the same scope |
| Test / explain | `$SyberMemCli habit test --scope all --context "<bounded context>"`; `explain --scope <user\|project\|all> --id <habit-id>` |
| Pending candidates | `$SyberMemCli habit intent-status --scope all --format json` |
| Discard ONE candidate | `$SyberMemCli habit intent-discard --scope <user\|project> <candidate-id>` |
| Clear scoped candidates | `$SyberMemCli habit intent-clear --scope <user\|project>` |
| Awareness snapshot | `$SyberMemCli habit awareness --scope all --format json` |
| Quiet global reminders | `$SyberMemCli habit config --global-delivery disabled --format json` |

For Unix, use `"$SYBERMEM_CLI"` with the same arguments. `--scope project` resolves the current checkout and requires a valid local binding; it fails clearly instead of falling back to a global habit.

`habit intent-status --scope all --format json` returns the visible candidates, newest first (bounded to the last few, expired entries pruned). Candidates include `candidate_id`, `habit_type`, `scope`, `suggested_scope`, `suggested_destination`, `project_id` for project entries, `summary`, and `created_at`.

Types: `workflow`, `style`, `tooling`, `communication`, `review`, `avoidance`.

Injection policy controls WHERE a user-confirmed habit may surface, not whether it may be remembered (confirmation-first still gates creation). The default is now `prompt_ok_when_supported`, so a confirmed habit is perceptible at prompt time (🧠) on supported hosts such as Claude Code, OpenCode, or Codex — bounded by the conservative selection gate (active, high-confidence, directly relevant, `not_applies_to`-excluded, at most 3). Pass `--injection-policy compaction_ok` when the user wants a habit carried forward only at compaction, or `--injection-policy manual_only` to keep it out of automatic injection entirely.

Use `habit test` when the user asks what would recall for a given context, or why no habit appeared. Use `habit explain` when a specific habit did not appear. Both commands are dry-run diagnostics over the same prompt-time gate: they explain confidence, policy, review expiry, tag matches, score/floor, and reasons without writing habit events, candidates, injection logs, or model context. Pending candidates remain separate and never count as active habits until confirmed.

## Workflow

**Always start by reading BOTH active habits and pending candidates with `--scope all`**, then branch on intent. If a project store is unbound, report that fact rather than switching to global scope.

1. Read state:
   - `$SyberMemCli habit list --scope all --format json` → active global and approved project habits.
   - `$SyberMemCli habit intent-status --scope all --format json` → pending candidates (list, newest first).
2. **Default status view (no explicit add/confirm/discard/pause/delete request).** When the user just invoked `/sybermem-habit` (or said something vague like "看看我的习惯"), present a compact status view and ask what they want — do NOT jump straight to adding:
   ```
   Active habits (N):
   - [habit-…] (<global|project>) <statement>  (<type>, applies_to=…)
   Pending candidates (M):
   1. [cand-…] <age> ago (<type>/<scope>): "<summary>"
   2. …
   下一步：确认某条候选激活 / 舍弃某条候选 / 新增一个习惯 / 什么都不做？
   ```
   Render `created_at` as a relative age (e.g. "2h ago", "昨天"). If there are 0 active and 0 pending, say so and offer to add one.
3. Classify the request: **confirm-candidate**, **discard-candidate**, add, list, search, pause, delete, remind, inject, test, or explain.
4. For add / confirm requests, normalize the habit into ONE short statement and choose type/tags. If the user did not explicitly authorize saving, ask one confirmation question and stop (confirmation-first).
5. Run the matching CLI command.
6. Summarize the result with the habit id / candidate id and current status.

## Confirming a pending candidate

The passive capture is candidate-only and never creates a habit on its own. To turn a specific pending candidate into a real habit in one confirmed step:

1. Read the list: `$SyberMemCli habit intent-status --scope all --format json`. Each candidate carries a bounded summary and suggested scope/destination. If more than one is pending, ask which one unless the user already pointed at one.
2. Propose ONE normalized statement. **Prefer the current conversation** (freshest, most complete wording); fall back to the candidate's `summary` when the triggering context has scrolled away. Never present the summary as an already-active habit — it is a proposal to confirm.
3. Route by scope and audience. The user decides:
   - `user` → a cross-project personal habit. Confirm and add with `--scope user`.
   - `project` + personal wording (`suggested_destination=habit`) → a personal project habit. Confirm and add with `--scope project`.
   - `project` + team obligation (`suggested_destination=norm`) → suggest `/sybermem-record` as a shared `norm`; alternatively confirm a personal project habit only if the user explicitly says it is personal.
   - `ambiguous` → ask once whether this is a global personal habit, a project-personal habit, or a shared project norm. Do not persist unresolved scope automatically.
4. On confirmation, use the chosen explicit scope. Project writes bind the current checkout on the first explicit save.
5. Discard only the matching candidate with its scope after a successful save or explicit dismissal. Preserve it when a write fails.

## Discarding a candidate

If the user wants to drop a candidate without activating it, discard just that one with its scope:

```
$SyberMemCli habit intent-discard --scope <user|project> <candidate-id>
```

Use `$SyberMemCli habit intent-clear --scope <user|project>` only when the user wants to drop all pending candidates in that scope.

## Semantic nomination (you judge intent, not keywords)

A pending candidate is only ONE trigger. The keyword prefilter that writes it
(`always/habit/prefer/以后/习惯/...`) is a cheap hot-path guard, NOT the decision:
many reusable preferences and norms are phrased without any trigger word. YOU
decide, from the conversation's meaning, whether something is worth fixing down.

Nominate a candidate (confirmation-first) when EITHER holds:

- The user states a reusable preference or a reasonable standing requirement, even
  without a trigger word (e.g. "回复用中文", "先出计划再写代码", "PR 要小而聚焦").
- The same constraint is expressed **two or more times** in this session/section —
  repetition is a strong signal it should become a norm.

Route by both audience and boundary:

- Cross-project personal preference → a **user habit** (`habit add --scope user`).
- Personal engineering workflow in this repository → a **project habit**
  (`habit add --scope project`); it remains local to this user and project.
- Shared team/repository obligation → suggest a **`norm` record** via
  `/sybermem-record` after separate confirmation. Do not infer team authority from
  a personal habit.

Friction rules (keep it friendly, never nagging):

- Only nominate when you are reasonably confident; when unsure, stay silent.
- Never interrupt mid-task. Raise a nomination at a natural stopping point.
- Batch multiple candidates into ONE offer; each is one-step to confirm.
- If the user declines, drop it and do not re-raise the same nomination this session.
- Confirmation-first always (L1): a nomination is a hint, never authorization to write.

## Examples

User: "以后改代码前先给方案，帮我记住。"

Run:

```bash
$SyberMemCli habit add --scope user --type workflow --applies-to planning --applies-to implementation "Prefer plans before code changes"
```

User: "这个偏好只在压缩时带上就行，别每轮都提醒。"

Run (opt into the more conservative compaction-only policy; prompt-time is the default):

```bash
$SyberMemCli habit add --scope user --type workflow --applies-to planning --applies-to implementation --injection-policy compaction_ok "Prefer plans before code changes"
```

User (inside a bound project): "我在这个项目里习惯先看 migration tests，记成个人习惯。"

Run:

```bash
$SyberMemCli habit add --scope project --type workflow --applies-to migration "Review migration tests first"
```

User (team rule): "本仓库所有 schema PR 都必须包含 rollback test，确认记成规范。"

Run `/sybermem-record` to confirm and create a shared `norm`; do not save it as a personal project habit.

User: "这像不像一个要记住的习惯？"

Run:

```bash
$SyberMemCli habit remind --context "planning implementation preference" --format markdown
```

## Common Mistakes

| Mistake | Correct behavior |
|---|---|
| Writing a personal habit through `/sybermem-record` | Use `habit add --scope user` for global preferences or `--scope project` for project-personal preferences. |
| Writing a team obligation as a personal habit | Confirm and record a shared `norm` separately. |
| Reading project habits from an unbound/copied checkout | Run explicit `habit bind` or an explicit project-scope save first; automatic recall must stay silent. |
| Saving a habit after observing repeated behavior | Ask for confirmation first. |
| Storing the user's raw prompt as the habit | Store a normalized statement. |
| Treating a pending candidate as already active | Explain that candidates require confirmation; use `habit test` to show pending count and selected=0. |
| Guessing why a habit did not appear | Run `$SyberMemCli habit explain --id <habit-id> --context "<bounded context>" --format json` and report the concrete reason codes. |
| Claiming unsupported platform reminders | State the actual boundary: Claude Code, OpenCode, and Codex support prompt-time habit reminders on their supported prompt seams; Codex also supports bounded startup context, prompt recall, record-intent capture, Stop record nudges, and compact re-seed markers, but not hidden auto-resume or direct compaction prompt injection. Gemini/Cursor/Kimi do not have runtime reminder wiring. |
| Forcing a habit to compaction-only without reason | Prompt-time (`prompt_ok_when_supported`) is the default so confirmed habits stay perceptible; only downgrade to `compaction_ok`/`manual_only` when the user asks for quieter delivery. |

## Completion

After a successful add/list/search/pause/delete/remind/test/explain operation, report only the relevant habit ids, status, diagnostic reason codes, and next available action. Do not create project records for habit-only work.
