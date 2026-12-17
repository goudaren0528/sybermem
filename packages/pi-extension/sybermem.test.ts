import { describe, expect, test } from "bun:test"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

import sybermemPi from "./sybermem"

function harness(execResult: { stdout: string; stderr: string; code: number }) {
	const handlers = new Map<string, (...args: unknown[]) => unknown>()
	const commands = new Map<string, { description?: string; handler: (args: string, ctx: unknown) => Promise<void> }>()
	const notices: Array<{ message: string; type?: string }> = []
	const calls: Array<{ command: string; args: string[]; options: unknown }> = []
	const pi = {
		on(name: string, handler: (...args: unknown[]) => unknown) {
			handlers.set(name, handler)
		},
		registerCommand(name: string, options: { description?: string; handler: (args: string, ctx: unknown) => Promise<void> }) {
			commands.set(name, options)
		},
		async exec(command: string, args: string[], options: unknown) {
			calls.push({ command, args, options })
			return execResult
		},
	}
	const ctx = {
		cwd: "/tmp/project",
		ui: {
			notify(message: string, type?: string) {
				notices.push({ message, type })
			},
		},
	}
	return { pi, ctx, handlers, commands, notices, calls }
}

describe("SyberMem Pi extension", () => {
	test("contributes a dedicated skill directory", async () => {
		const testHarness = harness({ stdout: "", stderr: "", code: 0 })
		sybermemPi(testHarness.pi as never)
		const handler = testHarness.handlers.get("resources_discover")
		expect(handler).toBeDefined()
		const result = (await handler?.({}, testHarness.ctx)) as { skillPaths: string[] }
		const extensionFile = fileURLToPath(import.meta.url)
		expect(result.skillPaths).toEqual([join(dirname(dirname(extensionFile)), "sybermem", "skills")])
	})

	test("runs the read-only recall command with a bounded timeout", async () => {
		const testHarness = harness({ stdout: "## Recall\n- decision-001", stderr: "", code: 0 })
		sybermemPi(testHarness.pi as never)
		const command = testHarness.commands.get("sybermem-recall")
		expect(command).toBeDefined()
		await command?.handler("  decision-001  ", testHarness.ctx)
		expect(testHarness.calls).toHaveLength(1)
		expect(testHarness.calls[0].args).toEqual([
			"context",
			"recall",
			"--query",
			"decision-001",
			"--format",
			"markdown",
		])
		expect(testHarness.calls[0].options).toEqual({ cwd: "/tmp/project", timeout: 5000, maxBuffer: 64 * 1024 })
		expect(testHarness.notices).toEqual([{ message: "## Recall\n- decision-001", type: "info" }])
	})

	test("keeps empty and failed lookups silent in session history", async () => {
		const empty = harness({ stdout: "", stderr: "", code: 0 })
		sybermemPi(empty.pi as never)
		await empty.commands.get("sybermem-recall")?.handler("unrelated", empty.ctx)
		expect(empty.notices[0].type).toBe("warning")

		const missing = harness({ stdout: "", stderr: "No SyberMem project root found.", code: 1 })
		sybermemPi(missing.pi as never)
		await missing.commands.get("sybermem-recall")?.handler("decision-001", missing.ctx)
		expect(missing.notices[0]).toEqual({ message: "No SyberMem project root found.", type: "error" })
	})
})
