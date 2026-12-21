[中文](README.md) · **English**

# SyberMem

[![CI](https://github.com/goudaren0528/sybermem/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/goudaren0528/sybermem/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Keep the reasons behind engineering decisions in your repository, even when you switch sessions or coding tools.**

SyberMem stores decisions, requirements, changes, bugs and project rules as Markdown under `.sybermem/`. Read the source, review changes in Git, or look up the same records from Claude Code, Codex and OpenCode. Local search needs no model API key or background service.

[Quick start](#quick-start) · [Host support](#host-support) · [Installation and troubleshooting](INSTALL.md) · [Roadmap](docs/ROADMAP.md) · [Contributing](CONTRIBUTING.md)

## One decision, two sessions

**Today, record a decision in Claude Code:**

> /sybermem-record Save this decision: refresh the catalog cache asynchronously through a queue. Recomputing it inline blocks checkout requests. The relevant file is `src/catalog/cache.py`.

**Tomorrow, ask in a new Codex session in the same repository:**

> $sybermem-search Why don't we refresh the catalog cache during a request? Cite the original record and check for a newer decision.

The detail worth recovering is **why checkout would block**, not just that the code uses a queue. The original decision lives in `.sybermem/decisions/`. If the client did not load the skill, run `sybermem search "catalog cache" --format json` in the project terminal and check `key_conclusion` and `path`.

This example uses explicit requests, not automatic recall. On another machine, sync the committed records first and install the tools you need there.

## Quick start

You need Git and Python 3.10+. Get the source, then choose one installation path:

```bash
git clone https://github.com/goudaren0528/sybermem.git
cd sybermem
```

### Read an existing project

Install the CLI in an activated virtual environment without changing client settings:

```bash
python -m pip install ./packages/core ./packages/cli
sybermem version
```

Switch to the **target project** containing `.sybermem/project.yaml` and records, then run:

```bash
sybermem resume
sybermem search "catalog cache"
sybermem search "catalog cache" --format json
```

`resume` summarizes recent progress and suggests a next step. `search` locates records; JSON also includes their content and source paths. Substitute a term from your project. No records yet? Follow the next steps to initialize a project and save a first decision.

### Install skills and initialize a new project

Choose a client in the **SyberMem checkout**. The examples use Codex; substitute `claude`, `opencode`, `pi`, `gemini`, `antigravity` or `deepseek` for another client. `--host all` installs Claude Code, OpenCode and Codex; other clients use independent `--host` paths and do not rewrite each other's settings. Clients share the runtime under `~/.claude/sybermem/cli`; none of the additional clients requires Claude Code. Back up custom settings first. The `PATH` change below lasts only for this terminal session.

**macOS / Linux**

```bash
python scripts/update.py --host codex
export PATH="$HOME/.claude/sybermem/cli:$PATH"
sybermem version
```

**Windows PowerShell**

```powershell
python scripts/update.py --host codex
$env:Path = "$env:USERPROFILE\.claude\sybermem\cli;$env:Path"
sybermem version
```

1. Start a fresh session in the **root of the project you want to remember**, not in the SyberMem checkout.
2. Confirm the destination with the initialization skill below or run `sybermem project refresh --host codex --root "." --format json` from the target project root. This creates `.sybermem/` and may update `.gitignore`. Choosing `codex` or `opencode` leaves `.claude/settings.json` untouched.
3. Save the example decision with the record skill. Run `sybermem search "catalog cache"` and open the matching Markdown record to verify the rationale.

**Upgrading:** update the selected host, then run project refresh once per legacy checkout to replace managed hook copies with launchers. Later runtime updates apply on the next invocation without changing project files. Refresh again for a fresh clone, an explicit template/settings migration, or to wire Claude Code with `--host claude`. Check the local binding with `sybermem doctor --runtime`.

## Host support

These are the user-level skills installed by the scripts. For plugin installations, use the namespace shown in your client.

| Client | Initialize | Record | Resume | Search |
|---|---|---|---|---|
| Claude Code | `/sybermem-init-project` | `/sybermem-record` | `/sybermem-resume` | `/sybermem-search` |
| Codex | `$sybermem-init-project` | `$sybermem-record` | `$sybermem-resume` | `$sybermem-search` |
| OpenCode | `sybermem-init-project` | `sybermem-record` | `sybermem-resume` | `sybermem-search` |
| Pi | `/skill:sybermem-init-project` | `/skill:sybermem-record` | `/skill:sybermem-resume` | `/skill:sybermem-search` or `/sybermem-recall` |
| Gemini CLI | `sybermem-init-project` skill | `sybermem-record` skill | `sybermem-resume` skill | `/sybermem:recall` or `sybermem-search` skill |
| Antigravity | `sybermem-init-project` skill | `sybermem-record` skill | `sybermem-resume` skill | `recall` skill or `/sybermem:recall` |
| DeepSeek Harness | `sybermem-init-project` skill | `sybermem-record` skill | `sybermem-resume` skill | `sybermem-search` skill |

- **Claude Code:** check project settings with `claude doctor`. Version 2.1.348 reported no invalid hook types for the four generated handlers in isolation. Verify execution in a Git repository and avoid loading duplicate plugin hooks.
- **Codex:** CLI 0.172.0 discovered 13 skills and five hooks in an isolated installation. Inspect `/skills` and `/hooks`. Trust only definitions you have reviewed. Discovery does not prove execution. See the [Codex guide](.codex/INSTALL.md).
- **OpenCode:** ask for a skill by name. Automatic recall requires the plugin for your host version. Restart, verify loading, then try a known record. See the [OpenCode guide](.opencode/INSTALL.md).
- **Pi:** version 1.9.1 discovered all 13 skills and the read-only `/sybermem-recall` command. Prompt-time injection is not automatic yet. The extension and dedicated skills live under `~/.pi/agent/` and do not install Codex or Claude configuration.
- **Gemini CLI:** version 0.74.0 validated, installed and discovered all 13 skills in an isolated profile. The extension lives at `~/.gemini/extensions/sybermem`; use `/skills list` or `/sybermem:recall <question>`. The `BeforeAgent` automatic recall hook is opt-in: set `SYBERMEM_GEMINI_AUTO_RECALL=1` to enable it. When Codex is also installed, `~/.agents/skills/sybermem-*` may take precedence over the extension copies; the installer reports this.
- **Antigravity CLI:** `--host antigravity` converts the Gemini extension into 14 skills (including `recall`) under `~/.gemini/config/plugins/sybermem`. Use explicit recall: `agy` 1.6.1 ignores Gemini's `BeforeAgent` event. Desktop delivery is unverified.
- **DeepSeek Harness:** `--host deepseek` installs the 13 skills under `~/.dsh/skills`. DeepSeek's local skill provider discovers that directory, and it takes precedence over Codex's `~/.agents/skills`. The DeepSeek CLI is not installed here, so runtime discovery and live model use remain unverified.

## Everyday commands

| Goal | Command |
|---|---|
| Decide what to do next | `/using-sybermem` or `sybermem next-step --format json` |
| Review progress, risks and suggested files | `sybermem resume --mode deep --format json` |
| Check the local index | `sybermem project index check`; run `sybermem project index build` if missing or stale |
| Inspect memory usage | `sybermem project memory-stats`; missing logs do not imply zero usage |
| Organize phases and check summary freshness | `sybermem project phase analyze` writes the phase index; `sybermem digest status` is read-only |
| Inspect project rules or personal preferences | `sybermem norms list` or `sybermem habit list --scope all` |
| Search across projects | Run `sybermem project init --register` in each existing project, then `sybermem index build` and `sybermem search "cache" --scope workspace` |

`resume` and `next-step` are repository engineering-continuity views. They lead with technical records and the next engineering-memory maintenance action; they do not represent owner goals, cross-project priority or authorization to act. A stale phase index lowers confidence but does not turn resume into a mandatory phase analysis. Text `search` results show `key_conclusion` immediately after the title, followed by source, authority and lifecycle; use `--format json` for the full record. `portfolio` likewise summarizes engineering state only and excludes personal habits and owner commitments.

The record skill creates complete records. `sybermem record id --type decision` **only generates an ID**. Check the original text, date and successor links before treating an older decision as current guidance.

A host may surface a read-only record draft at the end of a session. It does not write project memory. An explicit `/sybermem-record` request saves one clear record immediately and returns the receipt.

**Memory language:** Skills write new records, digests and preferences in the language of your request, falling back to English when unclear. You can also say “Save this decision in English.” Existing records are not automatically translated. Field names, IDs, paths and code stay unchanged.

## Data and sharing

- **Project records:** commit only reviewed records, digests, norms and project identity. Check the remote URL in `.sybermem/project.yaml` and the record text for credentials, private paths and raw conversations before sharing.
- **Machine-local files:** `.sybermem/INDEX.md` is rebuildable. Keep runtime logs, hooks and client settings out of shared memory. Git transfers files, not an installation or trust decisions.
- **Personal engineering habits:** global preferences live under `~/.sybermem/user-habits/`; preferences that apply only to one repository live under `~/.sybermem/project-habits/<project_id>/`. Project habits remain user-local, do not enter Git, are not shared with collaborators and are not disclosed by an unbound checkout that copied `project.yaml`. Team rules require separate confirmation and belong in `.sybermem/norms/`. Local storage does not guarantee all content stays on the machine: memories delivered to a client can enter model context.

<details>
<summary>Manual setup, upgrades and diagnostics</summary>

Confirm an existing project root first. If a parent directory already has a SyberMem project, decide whether you need a separate nested project. Replace `<confirmed-target>` with the confirmed absolute path:

```bash
sybermem project refresh --root "<confirmed-target>" --format json
```

```powershell
$SyberMemCli = "$env:USERPROFILE\.claude\sybermem\cli\sybermem.cmd"
& $SyberMemCli project refresh --root "<confirmed-target>" --format json
```

Verify exit code 0, the expected `root` and an `overall` value of `fresh` or `updated`. Explicit targets reject symlink paths, ordinary subdirectories of an ancestor Git worktree and nonempty `GIT_*` environment overrides. On failure inspect partial writes first. Do not retry with `sybermem project refresh --format json`: it searches ancestors for an existing project and may select another directory.

Refresh and deactivation support a root `CLAUDE.md` relative symlink whose exact target is the regular file `AGENTS.md` in the same directory. Other instruction symlinks are unsupported.

`sybermem doctor --runtime --format json` checks CLI and project versions. An `unknown` value for `host_loaded` or `current_turn_delivery` means the CLI lacks live evidence, not that recall failed. Verify upgrades in a fresh session.

</details>

<details>
<summary>Deactivate or uninstall</summary>

`sybermem uninstall --scope project` preserves records, removes managed Claude project hooks and pauses Codex hooks for this checkout on this machine until a successful refresh. Review `.gitignore` changes before committing local files. `sybermem uninstall --scope global --yes` removes user-level components. If you use a custom `CODEX_HOME`, use the same profile as for installation.

</details>

[Feature reference](docs/feature_map.md) · [CLI reference](packages/cli/README.md) · [Changelog](CHANGELOG.md) · [Report an issue](https://github.com/goudaren0528/sybermem/issues/new/choose) · [Report a security concern privately](SECURITY.md) · [MIT](LICENSE)
