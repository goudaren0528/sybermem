# SyberMem for Gemini CLI

This extension adds project memory from the current repository's `.sybermem/`
directory. Use the bundled skills for on-demand workflows:

- `sybermem-search` for read-only lookup.
- `sybermem-resume` for a bounded project handoff.
- `sybermem-record` only when the user explicitly asks to save or change a record.

Prefer the installed CLI:

- macOS/Linux: `"$HOME/.claude/sybermem/cli/sybermem"`
- Windows: `"%USERPROFILE%\.claude\sybermem\cli\sybermem.cmd"`

For `/sybermem:recall`, use the command instructions to run a read-only
`context recall` lookup. Do not invent a record when the lookup is empty.
Distinguish current guidance from historical or superseded records. Never
create, update or delete project memory unless the user explicitly asks and the
record skill's write gates pass.
