# Gemini Tool Mapping

- Install the dedicated extension with `python scripts/update.py --host gemini`.
- Resolve the project root from the current workspace and `.sybermem/`.
- List available skills with `/skills list`; activate one by name when needed.
- Refresh project files with the `sybermem-init-project` or `sybermem-update` skill.
- Use `/sybermem:recall <question>` for a read-only lookup.
- Automatic `BeforeAgent` recall is opt-in with `SYBERMEM_GEMINI_AUTO_RECALL=1`.
- Session guidance is loaded from the extension's `GEMINI.md`.

Antigravity uses `python scripts/update.py --host antigravity`; `agy plugin install`
converts this extension into `~/.gemini/config/plugins/sybermem`.

DeepSeek Harness uses `python scripts/update.py --host deepseek`; its
`skill-filesystem` provider discovers the 13 skills from `~/.dsh/skills`.
