[中文](README.md) | **English**

# SyberMem

[Roadmap](docs/ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Report an issue](https://github.com/goudaren0528/sybermem/issues/new/choose) · [CI](https://github.com/goudaren0528/sybermem/actions/workflows/ci.yml)

SyberMem is a project engineering-memory system for AI coding workflows. It stores context, decisions, rationale, and phase conclusions as local Markdown so the next session does not have to rebuild project history from scratch.

## Why It Exists

AI agents can move quickly inside one context window, but cross-session work often loses three important signals:

- why a design was chosen
- which problems were already found or fixed
- what the safest next step is now

SyberMem preserves those signals through structured records, derived indexes, phase/theme digests, and bounded read-only resume views. Data lives in the project's `.sybermem/` directory, so humans and AI agents can inspect it directly without relying on a black-box service.

## Architecture at a Glance

```mermaid
flowchart TD
    subgraph Hosts["AI hosts"]
        C[Claude Code]
        O["OpenCode (most complete)"]
        X[Codex]
    end
    Hosts -->|hooks / plugin| Core["sybermem CLI / Core<br/>recall · digest · norm governance"]
    Core -->|read/write| Proj["project memory .sybermem/<br/>records · digests · norms · INDEX"]
    Core -->|read/write| Habit["user habits ~/.sybermem/<br/>cross-project preferences"]
    Core -->|read-only rollup| Hub["Hub registry<br/>portfolio cross-project view"]
    Proj -.->|shared via Git| Team["team<br/>clone/pull = full memory"]
```

Memory is project-local Markdown shared through Git; each host injects the relevant memory into the model during a session via its own hook/plugin, all through the same CLI/Core — no second black-box store.

## Quick Start

```bash
# macOS / Linux
curl -sSL https://raw.githubusercontent.com/goudaren0528/sybermem/main/scripts/install-remote.sh | bash

# Windows (PowerShell)
irm https://raw.githubusercontent.com/goudaren0528/sybermem/main/scripts/install-remote.ps1 | iex

# Windows OpenCode / cmd.exe (PowerShell-free)
python -c "import urllib.request; exec(urllib.request.urlopen('https://raw.githubusercontent.com/goudaren0528/sybermem/main/scripts/install-remote.py').read())"
```

Open the target project and choose the entrypoint for your task:

| Task | Entrypoint |
|---|---|
| Initialize a new project | `/sybermem-init-project` |
| Unsure what to do next | `/using-sybermem`: read-only orientation using the existing `sybermem next-step --format json` router |
| Resume existing work | `/sybermem-resume` |
| Record meaningful work at closeout | `/sybermem-record` |

**Just installed in this session?** Newly installed skills are not hot-loaded. First confirm the target existing directory with the user; cwd alone is not authorization. If a SyberMem ancestor exists, ask whether the user wants an independent nested project. Verify the [fixed launcher](#one-line-install) and `--root` support in `project refresh --help`, then the authorized install flow can run `sybermem project refresh --root "<confirmed-target>" --format json`. Using only recommends it; use the slash skill in a new session. If the CLI is missing, recover installation first; doctor cannot run without it.

PowerShell: `& $SyberMemCli project refresh --root "<confirmed-target>" --format json`; Bash: `"$SYBERMEM_CLI" project refresh --root "<confirmed-target>" --format json` (resolve the launcher variable for that shell first and replace the quoted placeholder). Explicit `--root` uses exactly that existing directory: no upward resolution, implicit mkdir, or fallback. Require exit 0, valid JSON, returned `root` matching the authorized target, and `overall` equal to `fresh` or `updated`. Failure may leave partial writes; stop to inspect, do not blindly retry. If an older CLI rejects `--root`, stop and recommend upgrading or using the skill in a new session; never downgrade to a no-argument refresh.

Legacy `sybermem project refresh --format json` is unchanged: it searches physical ancestors for project markers and exits 1 when no root resolves; it does not initialize cwd. Changing HOME does not prevent that search. `project init` only provides identity for an existing resolved root, not a full fresh-project initialization.

These are task choices, not an automatic execution chain. `using` does not initialize, write records, or execute downstream actions; an empty project is reported honestly as having no records. Existing entrypoints remain available without forced reinitialization or re-recording. Legacy `sybermem project init` is not a full managed-project refresh. The usual loop is init → work → record, then resume next time for phase, progress, risks, confidence, and freshness.

### Inspect Runtime Evidence on Demand

```text
sybermem doctor --runtime --format json
```

This displays three evidence layers and their limits on demand; it does not automatically detect the current host and need not run every turn. Plain `sybermem doctor` retains its existing behavior.

| Layer | What it can establish |
|---|---|
| Installed | Current CLI/core installation evidence, not a general claim of plugin installation |
| Loaded in the current host | Ordinary CLI has no live host/session identity; reports `unknown` with the reason |
| Actually injected this turn | Ordinary CLI has no live turn association; reports `unknown`; files or the latest log cannot substitute |

`unknown` means missing evidence; `unsupported` requires an explicit capability boundary; `unmatched` requires affirmative evidence of no match in that turn. Empty results/packets alone do not establish unmatched. Even delivery to host context does not prove model consumption or adoption. Updating disk files does not update a running session: open a new session to verify loading. If the CLI rejects the option, follow the existing global upgrade → project update → new-session sequence; if the CLI is missing, recover installation first.

## What a Memory Record Looks Like

`/sybermem-record` writes Markdown records under `.sybermem/changes/`, `.sybermem/decisions/`, `.sybermem/requirements/`, or `.sybermem/bugs/`:

```markdown
---
type: change
record_id: change-6a3ab8a0e44e4c41843b66bde8b7134a
date: 2026-08-07
title: UUID-backed record IDs and derived project index
key_conclusion: Use UUID record IDs and a derived INDEX so parallel records merge safely
topics: [architecture, collaboration, quality]
implements: [requirement-002]
---

## Change Content
...

## Reason
...

## Impact Scope
...
```

`.sybermem/INDEX.md` is derived from canonical records and acts as the navigation and session-start key-conclusion layer. Long-term compression lives in phase digests and theme digests.

## Current Capabilities

### Project Memory

- structured records: `change` / `decision` / `requirement` / `bug` / `norm`
- UUID-backed `record_id` values, with legacy numeric record IDs still readable
- local derived `.sybermem/INDEX.md` from canonical records; it is Git-ignored, rebuilt per machine, and never committed
- phase digests and theme digests for phase/topic compression
- record relations: `implements` / `fixes` / `related` / `superseded_by` / `crystallized_from`
- read-only resume: `/sybermem-resume` and `sybermem resume`
- memory stats: `sybermem project memory-stats` prints 7d/30d terminal tables (record counts, type distribution, recall, Edit Alignment, digest/norm coverage, memory-injection lane distribution); `--format json` feeds `/sybermem-summary` and automation. See [Indexing and Search](#indexing-and-search)
- recall relevance feedback: at `session.idle`, OpenCode matches injected records against edited files; Codex does the same best-effort at `SessionEnd`. Both write bounded `.sybermem/.recall-outcomes.jsonl` / `.memory-usage.jsonl` rows via `related_files`, yielding precision-based `low_relevance` and anchor-coverage-based `low_measurability` verdicts distinct from frequency. See the [Feature Map](docs/feature_map.md)
- injection observability: OpenCode and Codex write metadata about memory delivered to host context to `.sybermem/.memory-usage.jsonl` (lane totals, injected record ids, `session_outcome` summaries; no raw prompts or full injected text; write failures stay fail-open). This does not prove model consumption or adoption, and the latest log alone cannot establish the current turn. See the [Feature Map](docs/feature_map.md)
- project search: `/sybermem-search` and `sybermem search`
- next-step guidance: `/using-sybermem` and `sybermem next-step`

### Digest Compression and Feedback

- phase/theme digests use a coverage hash for mechanical staleness detection: `sybermem digest status` reports current/stale/unknown verdicts
- digest backlog signal: `sybermem digest status --format json` carries a `backlog` object (records not covered by any digest + days since the last digest). A project that keeps recording but never digests gets a proactive "N records not yet in any digest" `⭐` heads-up at OpenCode `session.idle` and Claude/Codex `SessionStart`; the first-digest next-step recommendation now uses a digest-specific record threshold rather than the publish threshold
- digest results actually feed back: digests are in the search/recall corpus (with `related_digest` continuity links and stale conflict notes); `sybermem digest latest` returns the newest phase digest's Core Conclusions, which **all three hosts inject into model-visible context** — OpenCode at startup/compaction, Claude Code and Codex at `SessionStart` — so digest content is model-visible, not just a "go read it" pointer

### Project Norms (binding rules)

- first-class `norm` record type under `.sybermem/norms/`, distinct from user habits (user-level) and ordinary decisions
- fields: `scope` (`global` / `topic:x` / `path:x` / `tool:x`), an imperative `statement`, `authority: authoritative`, reusing the existing lifecycle + supersede machinery
- two feedback lanes: the always-on **constitution** (active global norms, max 5, injected once per session regardless of prompt relevance) plus **scoped recall** (non-global norms matched by scope tag or >=2 strong statement overlaps, without lowering the recall gate)
- identification (both confirmation-first, never auto-promote): explicit — the `/sybermem-record` closing step crystallizes a binding rule into a `norm` (with `crystallized_from` provenance); emergent — `sybermem norms nominate` deterministically detects constraints recurring across >=3 decision/requirement records and not covered by an active norm, surfaced at `/sybermem-digest` / `/sybermem-theme-digest`
- feedback reaches all three hosts: OpenCode (startup constitution + per-prompt scoped recall + `📏` toast + compaction constitution reuse), Claude Code (`SessionStart` constitution + `UserPromptSubmit` scoped), Codex (`SessionStart` constitution + `UserPromptSubmit` scoped)
- governance: `sybermem norms doctor` flags 2+ active norms in the same scope with overlapping statements (likely contradiction/duplication; non-zero exit for CI gating; advisory only, never edits); `sybermem norms list --scope global|scoped|all --context <text> --format json` is the single source of truth every host consumes

### Workspace / Hub

- project registry
- workspace SQLite FTS5 search index: `sybermem index build`
- workspace search with project, type, and status filters
- recovery guidance for missing, incompatible, or stale indexes
- portfolio view: `sybermem portfolio`
- cross-project view: `sybermem portfolio` aggregates each registered project (phase, open bugs/requirements, digest coverage, latest record date) read-only from the Hub registry — no separate Team repo or publish pipeline

### User Habit Memory

- user-level habit storage: `~/.sybermem/user-habits/`, or `SYBERMEM_HOME/user-habits/` in tests/custom environments
- explicit capture: `sybermem habit add --type workflow --applies-to planning "Prefer plans before implementation"`
- review and governance: `sybermem habit list`, `search`, `pause`, and `delete`
- visible reminders: `sybermem habit remind --context planning --format markdown` and `/sybermem-habit`
- manual/compaction injection: `sybermem habit inject --context planning --format markdown`
- prompt-time perceptible by default: `habit add` now defaults `injection_policy=prompt_ok_when_supported`, so a confirmed habit is injected at prompt time (`🧠`) on supported hosts without extra flags; relevance uses CJK-aware weighted matching (an `applies_to` tag match is a strong boost, otherwise >=2 distinct multi-char statement overlaps), so Chinese contexts match while unrelated habits stay silent
- passive candidate capture (candidate-only, never auto-written): when OpenCode `chat.message` detects reusable-preference language ("always…", "I prefer…"), it calls `sybermem habit intent --prompt <text>` to append a candidate to a **bounded candidate list** in the user-level `~/.sybermem/.habit-intent.json` (last 5, 10-day expiry, deduped by summary; never an active habit). Each candidate carries a `candidate_id`, a suggested type/scope, and a **bounded, secret/injection-filtered summary** of the triggering prompt (not the full raw text, mirroring the record-intent summary contract) so the confirm step can propose a normalized statement. `/sybermem-habit` opens with a status view of active habits + pending candidates; `habit intent-status` lists candidates; the user confirms one into a habit in a step (then `habit intent-discard <id>` removes that one), or `habit intent-clear` drops all
- injection visibility: once recall/habit/norms actually land in the same prompt, the plugin emits one bounded post-injection summary (total items / chars / lane counts); candidate capture emits a separate scope-aware `💡` (personal habit → `/sybermem-habit`, project convention → `/sybermem-record`, or asks when ambiguous), and startup context keeps its own one-shot notice
- awareness surface: `sybermem habit awareness` and the OpenCode first-turn startup context report the active-habit count, type distribution, and whether a candidate is pending (counts only, never statements, never duplicating prompt-time reminders)
- conservative gates: only active, high-confidence, directly relevant, non-excluded habits are injected, with a maximum of three
- habits are not stored in project `.sybermem/` records; a personal preference → habit, a binding project rule → crystallize a `norm` (see Project Norms)

## CLI vs Skill Boundaries

SyberMem has two execution paths with different reliability properties:

| Path | Representative capabilities | Notes |
|---|---|---|
| CLI / Core | `sybermem resume`, `search`, `next-step`, `portfolio`, `index build`, `project index build/check`, `project memory-stats`, `record id`, `habit add/list/search/pause/delete/remind/inject`, `digest status/latest`, `norms list/nominate/doctor`, `uninstall --scope project|global`, `project uninstall` | Programmatic and scriptable; best for deterministic queries |
| Skill orchestration | `/sybermem-record`, `/sybermem-habit`, `/sybermem-digest`, `/sybermem-theme-digest`, `/sybermem-phase-analyze`, `/sybermem-uninstall` | AI creates or corrects `.sybermem/` records and relations, invokes user-level habit CLI, or asks/confirms project vs global uninstall scope; best for work that requires judgment and synthesis |

`sybermem record id --type <change|decision|requirement|bug>` only mints a canonical record ID. Full record creation still happens through `/sybermem-record`.

## Platform Support

The table describes implemented integrations, not guaranteed automatic loading in every client version. Script-installed hooks in 0.9.0 have known compatibility issues with Claude Code 2.1.348 and Codex CLI 0.172.0. See the [host verification plan](docs/ROADMAP.md#b1-restore-claude-code-and-codex-retain-opencode). Installation alone is not evidence of automatic recall.

| Platform | Automation | Integration |
|---|---|---|
| **OpenCode** | Most complete: automatic per-prompt recall + habit injection + injection observability | native TypeScript plugin (`chat.message` / `system.transform` seams) + skills |
| **Claude Code** | Session-start context + per-prompt reminders (verify host loading) | plugin metadata + `SessionStart` / `UserPromptSubmit` / `Stop` hooks + skills |
| **Codex** | Bounded: startup context + per-prompt recall/reminders + metadata-only observability | `~/.agents/skills` + `SessionStart` / `UserPromptSubmit` / `SessionEnd` / `Stop` / `PostCompact` hooks (no hidden automation) |

All three share the same records, CLI/Core, and `.sybermem/` data; the difference is only the depth of injection automation. Per-host hook details and the full capability matrix live in the [Feature Map](docs/feature_map.md), [`.opencode/INSTALL.md`](.opencode/INSTALL.md), and [`.codex/INSTALL.md`](.codex/INSTALL.md).

## Install and Upgrade

### One-Line Install

See the install commands in [Quick Start](#quick-start) above (macOS / Linux, Windows PowerShell, and Windows PowerShell-free).

This refreshes user-level Claude Code skills, OpenCode skills, Codex skills (`~/.agents/skills`), the OpenCode plugin, the Codex `SessionStart` / `UserPromptSubmit` / `SessionEnd` / `Stop` / `PostCompact` hooks, and the CLI / Core runtime. The installer creates a fixed CLI launcher at `$HOME/.claude/sybermem/cli/sybermem` on macOS / Linux and `%USERPROFILE%\.claude\sybermem\cli\sybermem.cmd` on Windows. SyberMem's OpenCode plugin, Codex hooks, and CLI-using skills prefer this fixed launcher when a subprocess cannot resolve bare `sybermem`; install scripts do not modify persistent PATH by default.

### Validating from Source

Validation differs per platform:

- **OpenCode**: re-run the installer (or `python scripts/update.py` in a checkout), then verify in stages: (1) installer result and deployed-file SHA-256 against build artifacts; (2) restart/reload the host and inspect its plugin loader; (3) send a real memory-matching prompt and check recall and visible feedback. Files alone cannot prove a toast or model use. V1 has a separate single-file `sybermem-v1.ts` entry; V2 needs the complete `package.json`/`server.js`/`tui.js` directory package. Do not dual-load old and new entries. See [OpenCode installation](.opencode/INSTALL.md).
- **Claude Code**: `claude --plugin-dir .` loads the plugin, hooks, and skills straight from the checkout.
- **Codex**: re-run the installer and confirm the skills under `~/.agents/skills` and the `~/.codex/hooks/*.py` files (plus the `~/.codex/hooks.json` merge) are in place.

### Upgrade Order

1. Re-run the global install / update command first.
2. Open each existing project and run `/sybermem-update`.
3. For new projects, run `/sybermem-init-project`.

Installers write the installed version to `~/.claude/sybermem/VERSION`, and `sybermem project refresh` stamps `sybermem_version` into the project's `.sybermem/project.yaml`. When a project trails the installed SyberMem, session-start surfaces a throttled, fail-open `⭐ run /sybermem-update` nudge (OpenCode `session.created` toast; Claude/Codex `SessionStart` context). Run `sybermem doctor` any time to see installed vs project version.

Global refresh updates user-level runtime, skills, the host-major-specific OpenCode plugin, and Codex hooks. Project-local files require `/sybermem-update`, which confirms scope and uses explicit `project refresh --root "<confirmed-target>" --format json` with the result checks above. On failure, stop and inspect possible partial writes before separately authorized recovery; offer `/sybermem-init-project` in a new session when needed. Codex health checks also recognize installed project templates. Refresh global components first, then each project. Project refresh does not scaffold runtime logs. V2 has **not** restored V1's background remote-version refresh; local version nudges are not remote refresh.

## Initialize a Project

Normalize the user-confirmed target to an absolute path and show it before execution; reconfirm if it differs from the intended scope. Compare returned `root` with that normalized target and retain the ancestor/nested-project approval check. The fixed Git locale is `C`. Only `doctor --runtime` and `project refresh --root` are authorized interface additions in this change; these checks do not prove model consumption.

The explicit branch rejects nonempty `GIT_*` environment overrides, uses a fixed Git locale and strictly recognizes non-repository results. Unavailable Git or an unknown boundary is rejected. An independent repository at the target is allowed; an ancestor-worktree subdirectory is rejected. Stop on rejection, never fall back to a no-argument call. `--root` is a static exact-target check, not an OS sandbox or a race-safety/full-chain-redaction guarantee. Real refresh still requires VM/OS-isolated validation and remains unverified.

Explicit `--root` rejects target or ancestor symlink/reparse points, targets inside an ancestor Git worktree without their own independent repository, and an unconfirmed Git boundary: Core's `git rm --cached` could affect the ancestor index. Nested-project approval does not bypass these checks. Stop on rejection; never fall back to no-argument refresh. Not every nested directory is supported.

Run this in the target project:

```text
/sybermem-init-project
```

It creates or refreshes:

- `.sybermem/`
- `.sybermem/digests/`
- `.sybermem/theme-digests/`
- `.sybermem/analysis/phase-index.md`
- `.sybermem/project.yaml`
- `.sybermem/hooks/`
- `.claude/settings.json`

If a project already has custom `.claude/settings.json` content, SyberMem patches only recognized managed entries and does not overwrite unrelated hooks, env, or instructions. Initialization and updates remove legacy protocol blocks while preserving user content. When the root `CLAUDE.md` is a relative symlink to the regular file `AGENTS.md` with that exact target, refresh and deactivation process only the source and preserve both files. Other instruction symlinks are unsupported.

## Daily Usage

Start with the Core entrypoints. The advanced/lifecycle tier stays directly
invocable — it is just less frequent, never deprecated. `docs/feature_map.md`
holds the canonical classification.

### Core entrypoints

- `using-sybermem`: read-only orientation — resolve the project, report compact installation/project state, and present the one canonical next command.
- `sybermem-init-project`: initialize or re-scaffold SyberMem in a project.
- `sybermem-record`: record a meaningful round of work as a canonical record; at closeout, crystallize a binding project rule into a `norm` (with `crystallized_from` provenance), and add or correct relations between existing records.
- `sybermem-resume`: bounded read-only continuity brief — current phase, recent progress, risks, suggested next step, confidence, and freshness.
- `sybermem-search`: find historical records, decisions, and digests inside the project.
- `sybermem-digest`: compress a settled phase into durable phase-level conclusions.
- `sybermem-habit`: add, review, pause, or delete user-level habits and pending candidates, or trigger a visible reminder.

### Advanced / lifecycle

- `sybermem-install`: first-time installation of the SyberMem system on a machine.
- `sybermem-update`: refresh an existing project's managed SyberMem files after a version upgrade.
- `sybermem-uninstall`: natural-language uninstall entrypoint; it asks project vs global scope when unclear, requires explicit confirmation for global uninstall, and project scope preserves `.sybermem/` history.
- `sybermem-summary`: project status and memory/recall health panel for weekly or monthly review.
- `sybermem-phase-analyze`: build or refresh the structural phase index from full record history.
- `sybermem-theme-digest`: synthesize a cross-phase, topic-level conclusion from related records and phases.

Related CLI, not a Skill: `sybermem norms list/nominate/doctor` views the
project-norm constitution, nominates recurring constraints, and detects
same-scope conflicts.

### Cross-Project View

- `sybermem portfolio`: read-only aggregate of each registered project (phase, open bugs/requirements, digest coverage, latest record date)

### When Unsure What To Do Next

- `/sybermem-resume` (slash skill): restore current context first
- `/using-sybermem` (slash skill): inspect state and get the recommended command
- `sybermem next-step` (terminal CLI command, **not** a slash command — there is no `/sybermem-next-step`): get next-step guidance directly; `/using-sybermem` calls it internally, and it shares the same router as `/sybermem-resume`, so they agree

## Indexing and Search

- `.sybermem/INDEX.md` is a local derived project navigation file, ignored by Git, rebuilt by `sybermem project index build`, and checked by `sybermem project index check`; do not commit or review it.
- `sybermem project phase analyze` deterministically groups records and atomically rewrites `.sybermem/analysis/phase-index.md` (confirmed phases + coverage map + `status: analyzed`), so phase analysis is never silently lost to a hand-written Markdown step. Phase grouping is an agent judgement: the agent reads the full record history and produces a semantic grouping, persisted with `sybermem project phase analyze --from-json <file>` (`{ "phases": [ { "title": "...", "covered_records": [...] } ] }`) after coverage validation; mechanical grouping (without `--from-json`, month+topic buckets) is only a fallback when the agent cannot produce a semantic grouping. `/sybermem-phase-analyze` prefers this CLI and falls back to agent orchestration only when the CLI is missing, broken, or emits invalid JSON.
- `sybermem project coverage-hash --phase-id phase-NNN --format json` resolves a phase's covered records to real file paths (by each record's frontmatter `record_id:`, never by filename) and returns `source_records` plus a deterministic `coverage_hash`, which `/sybermem-digest` uses to fill the digest `coverage_hash` field; `--source-records <relpaths>` hashes an explicit source set instead.
- `sybermem project memory-stats` renders 7d/30d tables for record counts, type distribution, recall events, injected/abstained counts, recall rate, Edit Alignment, and Memory injection turns/items/chars, avg chars/turn, p95 chars/turn, plus 30d lane distribution; `--format json` is available for skills and automation. Recall frequency comes from `.sybermem/.recall-debug.jsonl`, while Edit Alignment and memory-injection observability come from the OpenCode/Codex-written `.sybermem/.recall-outcomes.jsonl` and `.sybermem/.memory-usage.jsonl`. A missing log means stats are unavailable, not that recall activity was zero. Edit Alignment is an edit-anchored proxy based on `related_files`, not semantic accuracy, and it exposes hit, measurable, unmeasurable, and evidence availability. Codex Edit Alignment comes from a `SessionEnd` git-diff approximation, not OpenCode's per-event edit telemetry. The `recall_health` `low_relevance` verdict fires only when injected samples are sufficient and this proxy is below the floor, distinct from frequency-based `low_signal`; `low_measurability` separately flags projects where recall fires but too many records lack verifiable `related_files` anchors.
- `sybermem project record-files --ids <a,b> --format json` maps record ids to their `related_files`, so OpenCode recall relevance reuses Core's Markdown parsing.
- `sybermem index build` builds the workspace SQLite FTS5 index for cross-project search.
- Project search defaults to lexical matching and scoring over parsed Markdown records. Alongside `title` / `topics` / relations / body, `key_conclusion` is now a first-class high-weight signal, and `related_files` adds a capped path/module boost and tie-break. Explicit project search can also do one-hop typed relation expansion: when a query directly hits a `record_id`, or reaches a typed relation match first, search may surface the linked record with `match: relation-expanded` plus `expanded_from` and `expansion_relation` provenance in JSON or other machine-readable outputs. `sybermem context recall --format json` exposes machine-readable matched fields, score breakdowns, and that expansion provenance, while prompt-time Markdown packets stay compact and do not include verbose explanations. Use the workspace index for cross-project search.
- Prompt-time recall keeps the stricter shared `context recall` gate: only after a high-signal seed qualifies may it append at most one non-evidence one-hop relation expansion per seed, with at most two total expansions in the packet. Weak keyword-only, topic-only, or semantic-only matches do not expand and do not auto-inject into every prompt.
- Optional `SYBERMEM_SEMANTIC_RECALL=1` enables a local char n-gram recall supplement for explicit search. It does not trigger weak expansion and does not automatically inject recall into every prompt.

## Cross-Project Collaboration

Teams collaborate by sharing each repo's `.sybermem/` directly through Git: anyone who clones/pulls gets the full project engineering memory locally, and the agent hooks/plugins apply it during their own development. For a read-only view across multiple repos, use `sybermem portfolio` (Hub-registry based — no separate Team repo or publish pipeline).

> Note: the earlier standalone "Team memory" publication subsystem (`sybermem team`/`publish`, `/sybermem-team-*`) has been removed — it was redundant for a single team sharing one repo via Git (see CHANGELOG). Existing external Team repositories and `.sybermem/` history are unaffected.

## Repository Structure

```text
.claude-plugin/                      # Claude Code plugin metadata and marketplace manifest
hooks/                               # Claude Code hook declarations and delegators
skills/                              # Plugin-facing skills tree
packages/claude-skills/              # Skill source for distribution
packages/core/                       # Core memory / norm & digest governance logic
packages/cli/                        # sybermem CLI
packages/opencode-plugin/            # OpenCode plugin
.codex-plugin/                       # Codex marketplace/entry metadata
.codex/                              # Codex install notes and bounded habit hook
scripts/                             # Install, update, uninstall, and package-check scripts
```

## Uninstall

### Project-Level Uninstall

```text
sybermem project uninstall
sybermem uninstall --scope project
```

This deactivates SyberMem runtime management in the project while preserving `.sybermem/` history and removing only managed hook / env / instruction-block content where possible.

### Global Uninstall

```text
sybermem uninstall --scope global --yes
```

```bash
# Windows (PowerShell)
.\scripts\uninstall.ps1

# macOS / Linux
./scripts/uninstall.sh
```

Global uninstall removes user-level skills, CLI, launchers, and the OpenCode plugin. It does not delete `.sybermem/` history from any project. Use `/sybermem-uninstall` for natural-language uninstall routing; when scope is unclear, it asks whether you want project-level deactivation or global removal, and global removal requires explicit confirmation.

## Compatibility

- `.sybermem/` is the canonical project data directory, shareable via Git; `.sybermem/INDEX.md` itself is a machine-local ignored derived artifact rebuilt on each machine, not shared or committed.
- Per-host prompt-time recall and injection differences are covered in [Platform Support](#platform-support); implementation details live in each platform's INSTALL.
- For more installation, upgrade, and compatibility details, see [INSTALL.md](INSTALL.md).

## License

MIT
