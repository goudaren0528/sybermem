# SyberMem roadmap

**Goal:** record an engineering decision in one agent, continue in another, and retrieve the current rationale with a link to the original record. Unrelated work should remain quiet.

This is a sequence of acceptance milestones, not a release calendar. See the
[feature map](feature_map.md) for implementation details and [contribution guide](../CONTRIBUTING.md) for proposing a change.

## A — Open-source foundation

Share one repository guide across agents. Make bug reports reproducible, pull requests reviewable and CI runnable from a clean checkout. Preserve user instructions when refreshing a project with `CLAUDE.md -> AGENTS.md`.

**Exit:** a contributor can run the documented checks locally. A GitHub PR demonstrates the required metadata, tests, generated-file consistency and isolated installation; a failing job fails `CI gate`. Enabling branch rules is a separate maintainer action.

## B — Reliable host integrations and new adapters

### B1. Restore Claude Code and Codex, retain OpenCode

In 0.9.0 isolation tests, Claude Code 2.1.348 ignored generated `exec` hook types, and Codex CLI 0.172.0 discovered none of the five script-installed flat handlers. These results are specific to the tested versions and paths. Plugin discovery, CLI installation and actual execution are distinct.

- Make each host independently installable. Preserve unrelated configuration across repeated setup, upgrade and removal. Surface missing prerequisites and trust prompts explicitly.
- Share one structured response for retrieval, current guidance and abstention. Keep host adapters responsible for delivery, not for deciding which record is current.
- Test both directions: save a decision, start a fresh session in the other host, find its source, supersede it, and ask again. Verify that a true miss produces no extra output.

### B2. Expand one host at a time

| Candidate | First investigation | Evidence required before claiming support |
|---|---|---|
| Pi | Identify the target distribution and supported extension events. | A versioned extension or explicit tool can recall a shared fixture in a new session. |
| Gemini CLI | Audit the existing extension manifest and available lifecycle events. | The CLI discovers the packaged integration and reads a decision created outside Gemini. |
| Antigravity | Verify the target client, official tool interfaces and workspace boundaries. | An isolated project can query its own history without crossing into a sibling project. |
| DeepSeek Harness | Confirm the exact runtime, supported versions and documented extension contract. | A reproducible adapter test demonstrates supported operations without assuming another client's hooks. |

Use the smallest documented interface per host. Where only explicit tools are available, label that tier **manual**. Report automatic context delivery only after a host-native event test. A model provider is not a host integration.

**Exit per adapter:** document supported versions, install, discovery, trust, positive and negative recall, update and removal. Report unsupported lifecycle events and unverified platforms explicitly. No common score hides missing capabilities.

## C — Retrieval quality and speed

Prioritize exact titles, IDs, paths and bilingual queries. Evaluate Chinese workspace search, supersession, uncommitted updates and false matches. Reuse query results and index reverse links before adding dependencies. Benchmark cold and warm paths, broad and narrow matches, and misses separately.

**Exit:** publish a reproducible labeled fixture set, Recall@3, false-delivery rate, stale-only results and p95 latency at 1,000 and 3,000 records. No superseded record should be presented alone as current guidance.

## D — Everyday workflow and interoperability

Lead with **resume, remember, find**. Offer brief source-backed hints, explicit confirmation for durable writes and a correction path. Evaluate a read-only MCP adapter for clients that cannot use native lifecycle hooks. Keep Markdown canonical and indexes rebuildable.

**Exit:** a new user can complete a cross-host handoff without learning maintenance commands, configuring a background service or uploading project history.

## E — Review and release readiness

Consider a local review surface for stale summaries, competing decisions and suggested memories only after the workflow is reliable. Establish versioned release artifacts and a tested rollback path before promising stable compatibility.
