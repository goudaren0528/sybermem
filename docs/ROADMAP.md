# SyberMem roadmap

**Goal:** save a decision in one coding tool and recover the current rationale and original record in another. Unrelated work should stay quiet.

The sequence below describes planned capabilities, not release dates. For what works today, see [host support](../README.en.md#host-support) and the [CLI reference](../packages/cli/README.md).

## Next: reliable handoffs between Claude Code and Codex

- Install either client independently without changing unrelated settings. Make it clear when hooks are missing, awaiting trust or ready to use.
- Ask for a decision in a fresh session and get its reason, source and any newer decision that replaces it. Support both directions and preserve the existing OpenCode workflow.
- Keep unrelated prompts silent. Never require a status line in the assistant's answer.

We will distinguish explicit lookups from automatic delivery and document the client versions tested for each.

## More coding tools

These clients are candidates, **not currently verified integrations**. A client may support explicit lookups without supporting automatic recall.

| Client | First use case to verify |
|---|---|

Pi 1.9.1 now has an opt-in read-only integration through `--host pi`. It installs a
dedicated extension and skills under `~/.pi/agent/` and supports `/sybermem-recall`
without changing Codex or Claude settings. Automatic prompt-time delivery for Pi
remains planned.

Gemini CLI 0.74.0 now has an opt-in extension at
`~/.gemini/extensions/sybermem` through `--host gemini`. It bundles all 13 skills
and a read-only `/sybermem:recall` command. A `BeforeAgent` hook can deliver
recall automatically when `SYBERMEM_GEMINI_AUTO_RECALL=1` is set; it is off by
default.

Antigravity CLI 1.5.29 can install the same extension through
`agy plugin install`, which converts it to 14 skills plus the hook. The
`--host antigravity` path was validated in an isolated HOME. A live model
response and sibling-project isolation remain to be verified.

DeepSeek Harness exposes local skills from `~/.dsh/skills` through its
`skill-filesystem` provider, with higher precedence than `~/.agents/skills`.
`--host deepseek` installs the 13 skills there; runtime discovery and live model
use remain to be verified because the CLI is not installed here.

## Search quality and speed

An exact title, ID or file path should beat generic keyword overlap. Search should handle short Chinese queries and mixed-language records, reflect uncommitted updates and distinguish current decisions from superseded ones.

We plan to publish examples and measurements: how often a relevant record appears in the top three, how often unrelated records are shown, and p95 latency at 1,000 and 3,000 records.

## Everyday use and interoperability

Focus on three actions: **resume, remember, find**. Show a short answer first, expand the source on request and let users confirm or correct durable records. Explore optional read-only MCP access for clients without native hooks.

## Later: local review and stable releases

Explore a local view of stale summaries, conflicting decisions and proposed records. Provide versioned releases and a tested rollback path while keeping Markdown readable without SyberMem.

Have a workflow we should consider? See [how to contribute](../CONTRIBUTING.md).
