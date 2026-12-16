"""Exercise the installed CLI outside the checkout and the developer's home."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import venv


ROOT = Path(__file__).resolve().parents[1]


def check_install(base: Path) -> None:
    environment = base / "venv"
    venv.create(environment, with_pip=True)
    binaries = environment / ("Scripts" if os.name == "nt" else "bin")
    python = binaries / ("python.exe" if os.name == "nt" else "python")
    cli = binaries / ("sybermem.exe" if os.name == "nt" else "sybermem")
    subprocess.run(
        [python, "-m", "pip", "install", ROOT / "packages/core", ROOT / "packages/cli"],
        cwd=base, check=True,
    )
    home = base / "home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "SYBERMEM_HOME": str(home / ".sybermem")}
    env.pop("PYTHONPATH", None)
    subprocess.run([cli, "--help"], cwd=base, env=env, check=True)
    command = [cli, "resume", "--format", "json"]
    missing = subprocess.run(command, cwd=base, env=env, capture_output=True, text=True)
    if missing.returncode != 1 or "No SyberMem project root found" not in missing.stderr:
        raise RuntimeError("Expected a missing-project error outside a project")

    project = base / "project with spaces"
    memory = project / ".sybermem"
    decisions = memory / "decisions"
    decisions.mkdir(parents=True)
    (memory / "project.yaml").write_text("project_id: prj_smoke\nslug: smoke\n", encoding="utf-8")
    (decisions / "2026-01-01-001-cache.md").write_text(
        "---\ntype: decision\nrecord_id: decision-001\ndate: 2026-01-01\n"
        "title: Cache policy\nstatus: accepted\n---\n\nRefresh asynchronously.\n",
        encoding="utf-8",
    )
    checkpoint = json.loads(subprocess.check_output(command, cwd=project, env=env))
    if checkpoint["project"]["project_id"] != "prj_smoke" or checkpoint["progress"][0]["record_id"] != "decision-001":
        raise RuntimeError("Installed CLI did not resume the fixture decision")
    print("OK: installed CLI, missing-project diagnostic and decision resume")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check_install(Path(directory).resolve())
