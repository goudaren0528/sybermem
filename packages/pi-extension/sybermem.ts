// SyberMem Pi extension
// Read-only project recall plus a dedicated skill path. No session writes.

import { homedir } from "node:os"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent"

const EXTENSION_DIR = dirname(fileURLToPath(import.meta.url))
const AGENT_DIR = dirname(EXTENSION_DIR)
const SKILLS_DIR = join(AGENT_DIR, "sybermem", "skills")
const CLI = join(
	homedir(),
	".claude",
	"sybermem",
	"cli",
	process.platform === "win32" ? "sybermem.cmd" : "sybermem",
)

function bounded(value: string, limit: number): string {
	return value.length > limit ? `${value.slice(0, limit)}\n… (truncated)` : value
}

export default function sybermemPi(pi: ExtensionAPI) {
	pi.on("resources_discover", async () => ({ skillPaths: [SKILLS_DIR] }))

	pi.registerCommand("sybermem-recall", {
		description: "Read-only SyberMem lookup for the current project",
		handler: async (args, ctx) => {
			const query = args.trim()
			if (!query) {
				ctx.ui.notify("Usage: /sybermem-recall <question or record ID>", "warning")
				return
			}
			try {
				const result = await pi.exec(
					CLI,
					["context", "recall", "--query", query, "--format", "markdown"],
					{ cwd: ctx.cwd, timeout: 5000, maxBuffer: 64 * 1024 },
				)
				if (result.code !== 0) {
					ctx.ui.notify(bounded(result.stderr.trim() || "SyberMem recall failed.", 4000), "error")
					return
				}
				const output = result.stdout.trim()
				ctx.ui.notify(
					output ? bounded(output, 12000) : "No reliable SyberMem recall for this query.",
					output ? "info" : "warning",
				)
			} catch (error) {
				const detail = error instanceof Error ? error.message : String(error)
				ctx.ui.notify(bounded(detail || "SyberMem recall failed.", 4000), "error")
			}
		},
	})
}
