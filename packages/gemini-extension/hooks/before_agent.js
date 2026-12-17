import { spawn } from "node:child_process"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const helper = join(dirname(fileURLToPath(import.meta.url)), "before_agent.py")
const home = process.env.HOME || process.env.USERPROFILE || ""
const python = join(
	home,
	".claude",
	"sybermem",
	"cli",
	"venv",
	process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
)

let input = ""
process.stdin.setEncoding("utf8")
process.stdin.on("data", (chunk) => {
	input += chunk
})
process.stdin.on("end", () => {
	let finished = false
	const finish = (value) => {
		if (finished) return
		finished = true
		process.stdout.write(value)
	}
	const child = spawn(python, [helper], {
		cwd: process.cwd(),
		env: process.env,
		stdio: ["pipe", "pipe", "pipe"],
	})
	let output = ""
	child.stdout.on("data", (chunk) => {
		output += chunk
	})
	child.stderr.resume()
	child.on("error", () => finish("{}"))
	child.on("close", (code) => finish(code === 0 && output.trim() ? output : "{}"))
	child.stdin.end(input)
})
