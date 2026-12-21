#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final


ROOT: Final = Path(os.environ.get("SYBERMEM_CHECK_ROOT", Path(__file__).resolve().parent.parent)).resolve()

DISTRIBUTION_SCRIPTS: Final = [
    Path("scripts/install.sh"),
    Path("scripts/install.ps1"),
    Path("scripts/install-remote.sh"),
    Path("scripts/install-remote.ps1"),
    Path("scripts/install-remote.py"),
    Path("scripts/update.sh"),
    Path("scripts/update.ps1"),
    Path("scripts/update.py"),
    Path("scripts/uninstall.sh"),
    Path("scripts/uninstall.ps1"),
]
# Skills that were removed from the source tree. Every distribution script (install,
# install-remote, update, uninstall) MUST clean these from existing user installs so a
# user upgrading to a newer version never ends up with a stale retired skill. Keeping this
# list forces us to remember retirement when we delete a skill.
RETIRED_SKILL_NAMES: Final = ["sybermem-phase-confirm", "sybermem-team-publish", "sybermem-team-summary", "sybermem-link"]
VISIBLE_SKILL_SCRIPTS: Final = [
    Path("scripts/install.sh"),
    Path("scripts/install.ps1"),
    Path("scripts/install-remote.sh"),
    Path("scripts/install-remote.ps1"),
    Path("scripts/install-remote.py"),
    Path("scripts/update.sh"),
    Path("scripts/update.ps1"),
    Path("scripts/update.py"),
]
OPENCODE_PLUGIN_UPDATE_SCRIPTS: Final = [
    Path("scripts/install.sh"),
    Path("scripts/install.ps1"),
    Path("scripts/install-remote.sh"),
    Path("scripts/install-remote.ps1"),
    Path("scripts/install-remote.py"),
    Path("scripts/update.sh"),
    Path("scripts/update.ps1"),
    Path("scripts/update.py"),
]
CODEX_SKILL_SCRIPTS: Final = [
    Path("scripts/install.sh"),
    Path("scripts/install.ps1"),
    Path("scripts/install-remote.sh"),
    Path("scripts/install-remote.ps1"),
    Path("scripts/install-remote.py"),
    Path("scripts/update.sh"),
    Path("scripts/update.ps1"),
    Path("scripts/update.py"),
]
CODEX_HOOK_INSTALL_SCRIPTS: Final = [
    Path("scripts/install.sh"),
    Path("scripts/install.ps1"),
    Path("scripts/install-remote.sh"),
    Path("scripts/install-remote.ps1"),
    Path("scripts/install-remote.py"),
    Path("scripts/update.sh"),
    Path("scripts/update.ps1"),
    Path("scripts/update.py"),
]
RUNTIME_REFRESH_SCRIPTS: Final = [
    Path("scripts/install.sh"),
    Path("scripts/install.ps1"),
    Path("scripts/install-remote.sh"),
    Path("scripts/install-remote.ps1"),
    Path("scripts/install-remote.py"),
    Path("scripts/update.sh"),
    Path("scripts/update.ps1"),
    Path("scripts/update.py"),
]
MANAGED_REMOVAL_SCRIPTS: Final = [
    Path("scripts/install.sh"), Path("scripts/install.ps1"),
    Path("scripts/install-remote.sh"), Path("scripts/install-remote.ps1"),
    Path("scripts/update.sh"), Path("scripts/update.ps1"),
    Path("scripts/uninstall.sh"), Path("scripts/uninstall.ps1"),
    Path("scripts/install-remote.py"), Path("scripts/update.py"),
]
NO_CACHE_ROOTS: Final = [
    Path("packages/claude-skills"),
    Path("packages/core"),
    Path("packages/cli"),
    Path("packages/pi-extension"),
    Path("packages/gemini-extension"),
    Path("skills"),
]
PUBLIC_DOCS: Final = [
    Path("README.md"),
    Path("README.en.md"),
    Path("INSTALL.md"),
    Path("CHANGELOG.md"),
    Path("docs/feature_map.md"),
    Path("GEMINI.md"),
    Path(".codex/INSTALL.md"),
    Path(".opencode/INSTALL.md"),
]
PACKAGE_METADATA: Final = [
    Path(".claude-plugin/plugin.json"),
    Path(".claude-plugin/marketplace.json"),
    Path(".cursor-plugin/plugin.json"),
    Path(".codex-plugin/plugin.json"),
    Path(".kimi-plugin/plugin.json"),
    Path("gemini-extension.json"),
    Path("hooks/hooks.json"),
    Path("packages/core/pyproject.toml"),
    Path("packages/cli/pyproject.toml"),
    Path("packages/opencode-plugin/package.json"),
    Path("packages/pi-extension/sybermem.ts"),
    Path("packages/gemini-extension/gemini-extension.json"),
    Path("packages/gemini-extension/GEMINI.md"),
    Path("packages/gemini-extension/commands/sybermem/recall.toml"),
    Path("packages/gemini-extension/hooks/hooks.json"),
    Path("packages/gemini-extension/hooks/before_agent.js"),
    Path("packages/gemini-extension/hooks/before_agent.py"),
]
OPENCODE_PLUGIN_SOURCE_MODULES: Final = [
    Path("packages/opencode-plugin/src/index.ts"),
    Path("packages/opencode-plugin/src/v1.ts"),
    Path("packages/opencode-plugin/src/v2.ts"),
    Path("packages/opencode-plugin/src/tui.ts"),
    Path("packages/opencode-plugin/src/v2_feedback.ts"),
    Path("packages/opencode-plugin/src/plugin.ts"),
    Path("packages/opencode-plugin/src/injection_toast.ts"),
    Path("packages/opencode-plugin/src/runtime.ts"),
    Path("packages/opencode-plugin/src/project_state.ts"),
    Path("packages/opencode-plugin/src/followup.ts"),
    Path("packages/opencode-plugin/src/state.ts"),
    Path("packages/opencode-plugin/src/prompt_context.ts"),
    Path("packages/opencode-plugin/src/compaction.ts"),
    Path("packages/opencode-plugin/src/record_intent.ts"),
    Path("packages/opencode-plugin/src/recall_debug.ts"),
    Path("packages/opencode-plugin/src/startup_context.ts"),
    Path("packages/opencode-plugin/src/recall_health_signal.ts"),
    Path("packages/opencode-plugin/src/session_activity.ts"),
    Path("packages/opencode-plugin/src/recall_outcome.ts"),
    Path("packages/opencode-plugin/src/habit_intent.ts"),
    Path("packages/opencode-plugin/src/digest_backlog_signal.ts"),
    Path("packages/opencode-plugin/src/norm_signal.ts"),
    Path("packages/opencode-plugin/src/memory_usage.ts"),
]
CLI_USING_SKILLS: Final = [
    Path("packages/claude-skills/using-sybermem/SKILL.md"),
    Path("packages/claude-skills/sybermem-record/SKILL.md"),
    Path("packages/claude-skills/sybermem-search/SKILL.md"),
    Path("packages/claude-skills/sybermem-habit/SKILL.md"),
    Path("packages/claude-skills/sybermem-init-project/SKILL.md"),
    Path("packages/claude-skills/sybermem-update/SKILL.md"),
    Path("packages/claude-skills/sybermem-summary/SKILL.md"),
    Path("packages/claude-skills/sybermem-phase-analyze/SKILL.md"),
    Path("packages/claude-skills/sybermem-uninstall/SKILL.md"),
]
CODEX_HEALTH_CHECK_FILES: Final = [
    Path("packages/claude-skills/sybermem-init-project/project-files/.sybermem/hooks/check_project_health.py"),
    Path("skills/sybermem-init-project/project-files/.sybermem/hooks/check_project_health.py"),
]
UNSUPPORTED_CLAIM_DOCS: Final = [
    Path("CONTRIBUTING.md"),
    Path("CHANGELOG.md"),
    Path(".opencode/INSTALL.md"),
    Path(".codex/INSTALL.md"),
    Path("README.md"),
    Path("README.en.md"),
    Path("docs/feature_map.md"),
]
UNSUPPORTED_RUNTIME_CLAIMS: Final = [
    "hidden auto-resume",
    ".codex/config.toml",
    "background automation",
    '"agent"',
    '"prompt" handler',
]
LIMITATION_MARKERS: Final = [
    "unsupported",
    "不支持",
    "blocked",
    "限制",
    "does not",
    "does **not**",
    "do not",
    "not install",
    "not** install",
    "no hooks",
    "无 hooks",
    "没有",
    "不能",
]


def rel(path: Path, root: Path) -> str:
    """Return a stable repository-relative path for diagnostics."""
    return path.relative_to(root).as_posix()


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def check_json(path: Path, root: Path) -> None:
    if not path.is_file():
        fail(f"Missing file: {rel(path, root)}")
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"Invalid JSON in {rel(path, root)}: {exc}")


def check_hook_wiring(root: Path) -> None:
    hook_path = root / "hooks" / "user-prompt-submit"
    if not hook_path.is_file():
        fail("Missing file: hooks/user-prompt-submit")
    if hook_path.suffix:
        fail("hooks/user-prompt-submit must remain extensionless")

    hook_text = hook_path.read_text(encoding="utf-8")
    required_fragments = [
        "CLAUDE_PROJECT_DIR:-$(pwd)",
        "$root/.sybermem/hooks/user_prompt.py",
        "$root/.sybermem/hooks/task_recall.py",
        'python "$script" "$@"',
        "2>/dev/null || exit 0",
    ]
    for fragment in required_fragments:
        if fragment not in hook_text:
            fail(f"hooks/user-prompt-submit is missing required wiring: {fragment}")

    hooks_path = root / "hooks" / "hooks.json"
    hooks = json.loads(hooks_path.read_text(encoding="utf-8"))["hooks"]
    for event_name in ["SessionStart", "Stop", "UserPromptSubmit"]:
        if event_name not in hooks:
            fail(f"hooks/hooks.json is missing {event_name} hook entry")

    prompt_hooks = hooks["UserPromptSubmit"]
    commands = [
        hook["command"]
        for group in prompt_hooks
        for hook in group.get("hooks", [])
        if hook.get("type") == "command"
    ]
    expected_command = '"${CLAUDE_PLUGIN_ROOT}/hooks/run-hook.cmd" user-prompt-submit'
    if expected_command not in commands:
        fail(f"hooks/hooks.json is missing command entry: {expected_command}")


def top_level_skill_dirs(root: Path) -> list[Path]:
    if not root.is_dir():
        fail(f"Missing directory: {rel(root, ROOT)}")
    return sorted(path for path in root.iterdir() if path.is_dir())


def skill_names(source_root: Path) -> list[str]:
    names = [path.name for path in top_level_skill_dirs(source_root)]
    if not names:
        fail(f"No skill directories found in {rel(source_root, ROOT)}")
    for name in names:
        skill_file = source_root / name / "SKILL.md"
        if not skill_file.is_file():
            fail(f"Skill {name} is missing {rel(skill_file, ROOT)}")
    return names


def relative_files(root: Path) -> list[Path]:
    return sorted(path.relative_to(root) for path in root.rglob("*") if path.is_file())


def distribution_script_text(root: Path, script: Path) -> str:
    text = (root / script).read_text(encoding="utf-8")
    if script.suffix == ".py":
        text += (root / "scripts" / "_install_common.py").read_text(encoding="utf-8")
    if script.name in {"install.sh", "install.ps1", "update.sh", "update.ps1", "install-remote.sh", "install-remote.ps1", "install-remote.py", "update.py"}:
        text += (root / "scripts" / "claude-runtime-deploy.py").read_text(encoding="utf-8")
    return text


def check_skill_tree_parity(root: Path) -> list[str]:
    source_root = root / "packages" / "claude-skills"
    source_names = skill_names(source_root)
    for mirror in (Path("skills"), Path("packages/gemini-extension/skills")):
        mirror_root = root / mirror
        mirror_names = skill_names(mirror_root)
        if source_names != mirror_names:
            fail(
                f"Skill directory mismatch between packages/claude-skills and {mirror}:\n"
                f"  source={source_names}\n"
                f"  mirror={mirror_names}"
            )

        for skill_name in source_names:
            source_dir = source_root / skill_name
            mirror_dir = mirror_root / skill_name
            source_files = relative_files(source_dir)
            mirror_files = relative_files(mirror_dir)
            if source_files != mirror_files:
                fail(
                    f"Skill file mismatch for {skill_name} in {mirror}:\n"
                    f"  source={','.join(path.as_posix() for path in source_files)}\n"
                    f"  mirror={','.join(path.as_posix() for path in mirror_files)}"
                )
            for relative_path in source_files:
                source_file = source_dir / relative_path
                mirror_file = mirror_dir / relative_path
                if source_file.read_bytes() != mirror_file.read_bytes():
                    fail(f"Skill mirror content differs: {rel(mirror_file, root)} != {rel(source_file, root)}")

    return source_names


def check_distribution_script_coverage(root: Path, names: list[str]) -> None:
    for script in DISTRIBUTION_SCRIPTS:
        script_path = root / script
        if not script_path.is_file():
            fail(f"Missing distribution script: {script.as_posix()}")
        script_text = distribution_script_text(root, script)
        if script.name.startswith("uninstall"):
            if "managed-install.json" not in script_text:
                fail(f"{script.as_posix()} must consume managed-install.json")
            continue
        missing = [name for name in names if name not in script_text]
        if missing:
            fail(f"{script.as_posix()} is missing skill inventory entries: {', '.join(missing)}")

    for script in VISIBLE_SKILL_SCRIPTS:
        script_text = distribution_script_text(root, script)
        missing = [name for name in names if name not in script_text]
        if missing:
            fail(f"{script.as_posix()} is missing user-facing skill output: {', '.join(missing)}")
        if script.suffix == ".py" and "updated: /{name}" not in script_text:
            fail(f"{script.as_posix()} is missing user-facing dynamic skill output")
        if script.suffix != ".py":
            missing_visible = [name for name in names if f"/{name}" not in script_text]
            if missing_visible:
                fail(f"{script.as_posix()} is missing user-facing skill output: {', '.join(missing_visible)}")


def check_retired_skill_cleanup(root: Path) -> None:
    """Every distribution script must clean retired skills from existing user installs.

    When a skill is removed from the source tree, an old user upgrading still has the
    retired skill on disk unless the install/update/uninstall scripts explicitly remove
    it. If a retired skill is not referenced for cleanup in every distribution script,
    this fails so retirement is never silently forgotten.
    """
    if not RETIRED_SKILL_NAMES:
        return
    manifest = json.loads((root / "scripts" / "managed-install.json").read_text(encoding="utf-8"))
    manifest_retired = manifest.get("retired_skills", [])
    manifest_missing = [name for name in RETIRED_SKILL_NAMES if name not in manifest_retired]
    if manifest_missing:
        fail(f"scripts/managed-install.json retired_skills is missing: {', '.join(manifest_missing)}")
    active_overlap = sorted(set(skill_names(root / "packages" / "claude-skills")) & set(manifest_retired))
    if active_overlap:
        fail(f"scripts/managed-install.json retired_skills includes active skills: {', '.join(active_overlap)}")
    for script in DISTRIBUTION_SCRIPTS:
        script_path = root / script
        script_text = distribution_script_text(root, script)
        if script.name.startswith("uninstall"):
            if "managed-install.json" not in script_text:
                fail(f"{script.as_posix()} must consume the managed install manifest")
            continue
        missing = [name for name in RETIRED_SKILL_NAMES if name not in script_text]
        if missing:
            fail(f"{script.as_posix()} is missing retired-skill cleanup entries: {', '.join(missing)}")


def check_opencode_plugin_update_wiring(root: Path) -> None:
    for script in OPENCODE_PLUGIN_UPDATE_SCRIPTS:
        script_text = distribution_script_text(root, script)
        required_fragments = ["opencode-install.py", "install_from_checkout" if script.suffix == ".py" else "install"]
        missing = [fragment for fragment in required_fragments if fragment not in script_text]
        if missing:
            fail(f"{script.as_posix()} is missing OpenCode plugin update wiring: {', '.join(missing)}")
    manifest = json.loads((root / "scripts/managed-install.json").read_text(encoding="utf-8"))
    if "opencode-install.py" not in manifest["runtime_files"]:
        fail("managed remover must include OpenCode installer helper")
    package = json.loads((root / "scripts/opencode-v2-package.json").read_text(encoding="utf-8"))
    if package.get("exports", {}).get("./server") != "./server.js" or package.get("exports", {}).get("./tui") != "./tui.js":
        fail("V2 distribution must export both server and tui")
    if (root / "packages/opencode-plugin/dist-v2/package.json").read_bytes() != (root / "scripts/opencode-v2-package.json").read_bytes():
        fail("V2 distribution package.json differs from source manifest")


def check_codex_skill_install_wiring(root: Path) -> None:
    for script in CODEX_SKILL_SCRIPTS:
        script_text = distribution_script_text(root, script)
        required_fragments = [
            ".agents/skills" if script.suffix == ".sh" else ".agents\\skills" if script.suffix == ".ps1" else ".agents",
            "skills",
            "Codex",
        ]
        missing = [fragment for fragment in required_fragments if fragment not in script_text]
        if missing:
            fail(f"{script.as_posix()} is missing Codex skills install wiring: {', '.join(missing)}")


def check_codex_user_prompt_hook_install_wiring(root: Path) -> None:
    hook_source = root / ".codex" / "hooks" / "user_prompt.py"
    if not hook_source.is_file():
        fail("Missing Codex user prompt hook source: .codex/hooks/user_prompt.py")

    session_hook_source = root / ".codex" / "hooks" / "session_start.py"
    if not session_hook_source.is_file():
        fail("Missing Codex session start hook source: .codex/hooks/session_start.py")
    stop_hook_source = root / ".codex" / "hooks" / "stop.py"
    if not stop_hook_source.is_file():
        fail("Missing Codex stop hook source: .codex/hooks/stop.py")
    post_compact_hook_source = root / ".codex" / "hooks" / "post_compact.py"
    if not post_compact_hook_source.is_file():
        fail("Missing Codex post compact hook source: .codex/hooks/post_compact.py")
    session_end_hook_source = root / ".codex" / "hooks" / "session_end.py"
    if not session_end_hook_source.is_file():
        fail("Missing Codex session end hook source: .codex/hooks/session_end.py")
    observability_source = root / ".codex" / "hooks" / "_codex_observability.py"
    if not observability_source.is_file():
        fail("Missing Codex observability helper source: .codex/hooks/_codex_observability.py")

    hook_source_text = hook_source.read_text(encoding="utf-8")
    required_source_fragments = [
        "UserPromptSubmit",
        "hookSpecificOutput",
        "additionalContext",
        "context",
        '[*command, "context", "hook"]',
        'input=json.dumps({"prompt": prompt})',
        'payload.get("results"',
        'payload.get("habit"',
        'payload.get("norms"',
        "classify_record_intent",
        ".record-intent.json",
    ]
    missing_source = [fragment for fragment in required_source_fragments if fragment not in hook_source_text]
    if missing_source:
        fail(f".codex/hooks/user_prompt.py is missing Codex user prompt hook fragments: {', '.join(missing_source)}")

    session_source_text = session_hook_source.read_text(encoding="utf-8")
    required_session_fragments = [
        "SessionStart",
        "hookSpecificOutput",
        "additionalContext",
        "context",
        '"session"',
    ]
    missing_session = [fragment for fragment in required_session_fragments if fragment not in session_source_text]
    if missing_session:
        fail(f".codex/hooks/session_start.py is missing Codex SessionStart hook fragments: {', '.join(missing_session)}")

    stop_source_text = stop_hook_source.read_text(encoding="utf-8")
    required_stop_fragments = [
        "Stop",
        "stop_hook_active",
        '"systemMessage"',
        "/sybermem-record",
        ".nudge-state.json",
        "record",
        "propose",
    ]
    missing_stop = [fragment for fragment in required_stop_fragments if fragment not in stop_source_text]
    if missing_stop:
        fail(f".codex/hooks/stop.py is missing Codex Stop hook fragments: {', '.join(missing_stop)}")

    post_compact_source_text = post_compact_hook_source.read_text(encoding="utf-8")
    required_post_compact_fragments = [
        "PostCompact",
        ".codex-compact-marker.json",
        "hook_event_name",
        "trigger",
    ]
    missing_post_compact = [fragment for fragment in required_post_compact_fragments if fragment not in post_compact_source_text]
    if missing_post_compact:
        fail(f".codex/hooks/post_compact.py is missing Codex PostCompact hook fragments: {', '.join(missing_post_compact)}")

    session_end_source_text = session_end_hook_source.read_text(encoding="utf-8")
    required_session_end_fragments = [
        "SessionEnd",
        "record-files",
        "append_session_outcome",
        "evidence_available",
        ".memory-usage.jsonl",
        "_codex_observability",
    ]
    missing_session_end = [fragment for fragment in required_session_end_fragments if fragment not in session_end_source_text]
    if missing_session_end:
        fail(f".codex/hooks/session_end.py is missing Codex SessionEnd hook fragments: {', '.join(missing_session_end)}")

    observability_source_text = observability_source.read_text(encoding="utf-8")
    required_observability_fragments = [
        ".recall-debug.jsonl",
        ".memory-usage.jsonl",
        ".recall-outcomes.jsonl",
        '"codex"',
        "codex-user-prompt",
    ]
    missing_observability = [fragment for fragment in required_observability_fragments if fragment not in observability_source_text]
    if missing_observability:
        fail(f".codex/hooks/_codex_observability.py is missing journaling fragments: {', '.join(missing_observability)}")

    forbidden_source_fragments = [
        "请在你回复的第一行",
        '"--query", prompt',
        '"--context", prompt',
        "auto-resume",
        "background automation",
        '"agent"',
        '"prompt" handler',
    ]
    found_source = [fragment for fragment in forbidden_source_fragments if fragment in hook_source_text.lower()]
    if found_source:
        fail(f".codex/hooks/user_prompt.py contains unsupported Codex automation behavior: {', '.join(found_source)}")

    common = (root / "scripts/_install_common.py").read_text(encoding="utf-8")
    registry = (root / "scripts/safe-managed-remove.py").read_text(encoding="utf-8")
    if '"hooks": [handler]' not in registry or '"CODEX_HOME"' not in registry:
        fail("Codex registry must support nested hook groups and CODEX_HOME")
    required = ["_install_codex_hooks(root, home)", "codex_registry", "write_codex_registry",
                '"type": "command"', "statusMessage", "additionalContextLimit",
                "_codex_observability.py", "UserPromptSubmit", "SessionStart", "SessionEnd", "Stop", "PostCompact"]
    for source in (hook_source, session_hook_source, stop_hook_source, post_compact_hook_source, session_end_hook_source):
        required.extend([source.name, f"sybermem_{source.name}"])
    missing = [fragment for fragment in required if fragment not in common]
    if missing:
        fail(f"Shared Codex installer is missing: {', '.join(missing)}")
    for script in CODEX_HOOK_INSTALL_SCRIPTS:
        text = (root / script).read_text(encoding="utf-8")
        if script.suffix == ".py":
            wired = "from _install_common import install_from_checkout" in text and "install_from_checkout(" in text
        else:
            wired = '_install_common.py") codex-hooks' in text if script.suffix == ".ps1" else '_install_common.py" codex-hooks' in text
        if not wired:
            fail(f"{script.as_posix()} does not call the shared Codex installer")
        forbidden = [".codex/config.toml", '"startup"', '"session"', "background automation", "auto-resume"]
        combined = (text + common).lower().replace("\\", "/")
        found = [fragment for fragment in forbidden if fragment in combined]
        if found:
            fail(f"{script.as_posix()} contains unsupported Codex automation wiring: {', '.join(found)}")


def check_runtime_refresh_wiring(root: Path) -> None:
    for script in RUNTIME_REFRESH_SCRIPTS:
        script_text = distribution_script_text(root, script)
        required_fragments = [
            "packages/core" if script.suffix == ".sh" else "packages\\core" if script.suffix == ".ps1" else "packages",
            "packages/cli" if script.suffix == ".sh" else "packages\\cli" if script.suffix == ".ps1" else "core",
            "cli" if script.suffix == ".py" else "packages",
            "--upgrade",
            "--force-reinstall",
            "global-runtime.py",
        ]
        missing = [fragment for fragment in required_fragments if fragment not in script_text]
        if missing:
            fail(f"{script.as_posix()} is missing runtime refresh wiring: {', '.join(missing)}")


def check_managed_removal_wiring(root: Path) -> None:
    for required in (Path("scripts/managed-install.json"), Path("scripts/safe-managed-remove.py"), Path("scripts/opencode-install.py")):
        if not (root / required).is_file():
            fail(f"Missing managed removal source: {required.as_posix()}")
    manifest = json.loads((root / "scripts/managed-install.json").read_text(encoding="utf-8"))
    claude_runtime = {
        "launch_hook.py", "launch_record_change_on_stop.py", "launch_session_start_context.py",
        "launch_user_prompt.py", "launch_recall_outcome_on_stop.py", "run_hook.py",
    }
    missing_runtime = sorted(claude_runtime - set(manifest.get("runtime_files", [])))
    if missing_runtime:
        fail(f"scripts/managed-install.json missing Claude runtime: {', '.join(missing_runtime)}")
    for source in ("global-hook-launcher.py", "claude-runtime-deploy.py", "global-runtime.py"):
        if not (root / "scripts" / source).is_file():
            fail(f"Missing Claude hook runtime source: {source}")
    for script in (Path("scripts/install.sh"), Path("scripts/update.sh"), Path("scripts/install-remote.sh"),
                   Path("scripts/install.ps1"), Path("scripts/update.ps1"), Path("scripts/install-remote.ps1")):
        text = distribution_script_text(root, script)
        for marker in ("claude-runtime-deploy.py",):
            if marker not in text:
                fail(f"{script.as_posix()} missing Claude runtime marker: {marker}")
    common = (root / "scripts/_install_common.py").read_text(encoding="utf-8")
    for marker in ("claude-runtime-deploy.py",):
        if marker not in common:
            fail(f"scripts/_install_common.py missing Claude runtime marker: {marker}")
    active_names = set(skill_names(root / "packages" / "claude-skills"))
    missing_manifest = sorted(active_names - set(manifest.get("skills", [])))
    if missing_manifest:
        fail(f"scripts/managed-install.json is missing active skills: {', '.join(missing_manifest)}")
    required_codex_hooks = {
        "sybermem_user_prompt.py",
        "sybermem_session_start.py",
        "sybermem_session_end.py",
        "sybermem_stop.py",
        "sybermem_post_compact.py",
        "_codex_observability.py",
    }
    missing_codex_hooks = sorted(required_codex_hooks - set(manifest.get("codex_hook_files", [])))
    if missing_codex_hooks:
        fail(f"scripts/managed-install.json codex_hook_files is missing: {', '.join(missing_codex_hooks)}")
    for script in MANAGED_REMOVAL_SCRIPTS:
        text = distribution_script_text(root, script)
        missing = [name for name in ("managed-install.json", "safe-managed-remove.py", "opencode-install.py") if name not in text]
        if missing:
            fail(f"{script.as_posix()} is missing managed removal wiring: {', '.join(missing)}")


def check_pi_extension(root: Path) -> None:
    path = root / "packages" / "pi-extension" / "sybermem.ts"
    text = path.read_text(encoding="utf-8")
    required = (
        "// SyberMem Pi extension",
        'pi.registerCommand("sybermem-recall"',
        'pi.on("resources_discover"',
        "skillPaths",
        '"context", "recall"',
        "timeout: 5000",
        "maxBuffer: 64 * 1024",
    )
    missing = [marker for marker in required if marker not in text]
    if missing:
        fail(f"Pi extension is missing required behavior: {', '.join(missing)}")
    forbidden = ("child_process", "eval(", "fetch(", "writeFile", "appendFile")
    found = [marker for marker in forbidden if marker in text]
    if found:
        fail(f"Pi extension contains forbidden direct I/O or network calls: {', '.join(found)}")


def check_gemini_extension(root: Path) -> None:
    base = root / "packages" / "gemini-extension"
    manifest = json.loads((base / "gemini-extension.json").read_text(encoding="utf-8"))
    if manifest.get("name") != "sybermem" or manifest.get("contextFileName") != "GEMINI.md":
        fail("Gemini extension manifest must name sybermem and load GEMINI.md")
    if manifest.get("metadata", {}).get("managedBy") != "sybermem":
        fail("Gemini extension manifest is missing the managedBy marker")
    settings = manifest.get("settings", [])
    if not any(item.get("envVar") == "SYBERMEM_GEMINI_AUTO_RECALL" for item in settings if isinstance(item, dict)):
        fail("Gemini extension must declare the opt-in automatic recall setting")
    hooks = json.loads((base / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    groups = hooks.get("hooks", {}).get("BeforeAgent", [])
    commands = [
        hook.get("command", "")
        for group in groups
        for hook in group.get("hooks", [])
        if isinstance(hook, dict)
    ]
    if not any("${extensionPath}/hooks/before_agent.js" in command for command in commands):
        fail("Gemini extension must register the BeforeAgent recall hook")
    if any("CLAUDE_PLUGIN_ROOT" in command or "UserPromptSubmit" in command for command in commands):
        fail("Gemini extension hooks must not reuse the Claude hook contract")
    command = (base / "commands" / "sybermem" / "recall.toml").read_text(encoding="utf-8")
    if "context recall" not in command or "read-only" not in command.lower():
        fail("Gemini recall command must be a read-only context recall instruction")


def check_cli_wrapper_wiring(root: Path) -> None:
    windows_scripts = [Path("scripts/install.ps1"), Path("scripts/update.ps1"), Path("scripts/install-remote.ps1")]
    posix_scripts = [Path("scripts/install.sh"), Path("scripts/update.sh"), Path("scripts/install-remote.sh")]
    for script in windows_scripts:
        text = (root / script).read_text(encoding="utf-8")
        required = [
            ".claude\\sybermem\\cli",
            "sybermem.cmd",
            "& $ClaudePython -m venv $CliVenv",
            "Scripts\\python.exe",
            "venv\\Scripts\\sybermem.exe",
            "Set-Content -Path $CliWrapper -Encoding ASCII",
        ]
        missing = [fragment for fragment in required if fragment not in text]
        if missing:
            fail(f"{script.as_posix()} is missing Windows CLI wrapper wiring: {', '.join(missing)}")
    for script in posix_scripts:
        text = (root / script).read_text(encoding="utf-8")
        required = [
            '.claude/sybermem/cli',
            'CLI_WRAPPER="$CLI_DIR/sybermem"',
            'python -m venv "$CLI_VENV"',
            'python() { "$CLAUDE_PYTHON" "$@"; }',
            '"$CLI_VENV/bin/python" -m pip',
            'venv/bin/sybermem',
            'cat > "$CLI_WRAPPER"',
        ]
        missing = [fragment for fragment in required if fragment not in text]
        if missing:
            fail(f"{script.as_posix()} is missing POSIX CLI wrapper wiring: {', '.join(missing)}")
    fake_fragments = ["Smoke habit applies", "sys.stdout.write("]
    for script in [*windows_scripts, *posix_scripts]:
        text = (root / script).read_text(encoding="utf-8")
        found = [fragment for fragment in fake_fragments if fragment in text]
        if found:
            fail(f"{script.as_posix()} contains fake launcher fragments: {', '.join(found)}")


def check_no_python_cache_artifacts(root: Path) -> None:
    offenders: list[str] = []
    for relative_root in NO_CACHE_ROOTS:
        tree = root / relative_root
        if not tree.exists():
            continue
        for path in tree.rglob("*"):
            if path.name == "__pycache__" or path.name == ".pytest_cache" or path.suffix == ".pyc":
                offenders.append(rel(path, root))
    if offenders:
        fail("Python cache artifacts must not be distributed:\n  " + "\n  ".join(sorted(offenders)))


def check_required_files(root: Path) -> None:
    for path in [*PUBLIC_DOCS, *PACKAGE_METADATA]:
        full_path = root / path
        if not full_path.is_file():
            fail(f"Missing file: {path.as_posix()}")
        if full_path.suffix == ".json":
            check_json(full_path, root)


def check_skill_cli_resolution_guidance(root: Path) -> None:
    required_fragments = [
        ".claude\\sybermem\\cli\\sybermem.cmd",
        ".claude/sybermem/cli/sybermem",
        "Do not modify persistent PATH automatically",
        "$SyberMemCli",
        "SYBERMEM_CLI",
    ]
    for relative_path in CLI_USING_SKILLS:
        skill_path = root / relative_path
        if not skill_path.is_file():
            fail(f"Missing file: {relative_path.as_posix()}")
        skill_text = skill_path.read_text(encoding="utf-8")
        missing = [fragment for fragment in required_fragments if fragment not in skill_text]
        if missing:
            fail(f"{relative_path.as_posix()} is missing CLI resolution guidance: {', '.join(missing)}")


def check_project_refresh_contract(root: Path) -> None:
    required_docs = [
        Path("README.md"),
        Path("README.en.md"),
        Path("docs/feature_map.md"),
        Path(".opencode/INSTALL.md"),
        Path(".codex/INSTALL.md"),
    ]
    for relative_path in required_docs:
        text = (root / relative_path).read_text(encoding="utf-8")
        if "sybermem project refresh --format json" not in text:
            fail(f"{relative_path.as_posix()} must document CLI-first project refresh")

    cli_main = (root / "packages" / "cli" / "sybermem_cli" / "main.py").read_text(encoding="utf-8")
    required_cli = ["cmd_project_refresh", 'project_sub.add_parser("refresh")', "refresh_project(root, **options)", 'refresh_cmd.add_argument("--host"']
    missing_cli = [fragment for fragment in required_cli if fragment not in cli_main]
    if missing_cli:
        fail(f"packages/cli/sybermem_cli/main.py is missing project refresh CLI wiring: {', '.join(missing_cli)}")

    for relative_path in (
        Path("packages/claude-skills/sybermem-update/SKILL.md"),
        Path("skills/sybermem-update/SKILL.md"),
    ):
        text = (root / relative_path).read_text(encoding="utf-8")
        required = [
            "sybermem project refresh --format json",
            "fixed launcher",
            "missing, broken, or emits invalid JSON",
            "/sybermem-init-project",
            "$SyberMemCli",
            "SYBERMEM_CLI",
        ]
        missing = [fragment for fragment in required if fragment not in text]
        if missing:
            fail(f"{relative_path.as_posix()} is missing project refresh fallback contract: {', '.join(missing)}")


def check_project_memory_stats_contract(root: Path) -> None:
    required_docs = [
        Path("README.md"),
        Path("README.en.md"),
        Path("docs/feature_map.md"),
        Path("packages/cli/README.md"),
    ]
    for relative_path in required_docs:
        text = (root / relative_path).read_text(encoding="utf-8")
        if "sybermem project memory-stats" not in text:
            fail(f"{relative_path.as_posix()} must document project memory stats CLI")

    cli_main = (root / "packages" / "cli" / "sybermem_cli" / "main.py").read_text(encoding="utf-8")
    required_cli = ["cmd_project_memory_stats", 'project_sub.add_parser("memory-stats")', "project_memory_stats(root)"]
    missing_cli = [fragment for fragment in required_cli if fragment not in cli_main]
    if missing_cli:
        fail(f"packages/cli/sybermem_cli/main.py is missing project memory-stats CLI wiring: {', '.join(missing_cli)}")

    for relative_path in (
        Path("packages/claude-skills/sybermem-summary/SKILL.md"),
        Path("skills/sybermem-summary/SKILL.md"),
    ):
        text = (root / relative_path).read_text(encoding="utf-8")
        required = [
            "sybermem project memory-stats --format json",
            "missing, broken, or emits invalid JSON",
            "recall.status == \"no_log\"",
            ".sybermem/.recall-debug.jsonl",
            "Do not modify persistent PATH automatically",
            "Try bare `sybermem` only as the final fallback",
        ]
        missing = [fragment for fragment in required if fragment not in text]
        if missing:
            fail(f"{relative_path.as_posix()} is missing project memory-stats summary contract: {', '.join(missing)}")


def check_project_phase_contract(root: Path) -> None:
    required_docs = [
        Path("README.md"),
        Path("README.en.md"),
        Path("docs/feature_map.md"),
    ]
    for relative_path in required_docs:
        text = (root / relative_path).read_text(encoding="utf-8")
        if "sybermem project phase analyze" not in text:
            fail(f"{relative_path.as_posix()} must document CLI-first phase analysis")

    cli_main = (root / "packages" / "cli" / "sybermem_cli" / "main.py").read_text(encoding="utf-8")
    required_cli = [
        "cmd_project_phase_analyze",
        "cmd_project_coverage_hash",
        'project_sub.add_parser("phase")',
        'project_sub.add_parser("coverage-hash")',
        "analyze_phases(root)",
        "apply_phase_payload(root",
        "resolve_record_paths(root",
    ]
    missing_cli = [fragment for fragment in required_cli if fragment not in cli_main]
    if missing_cli:
        fail(f"packages/cli/sybermem_cli/main.py is missing project phase CLI wiring: {', '.join(missing_cli)}")

    for relative_path in (
        Path("packages/claude-skills/sybermem-phase-analyze/SKILL.md"),
        Path("skills/sybermem-phase-analyze/SKILL.md"),
    ):
        text = (root / relative_path).read_text(encoding="utf-8")
        required = [
            "sybermem project phase analyze --format json",
            "sybermem project coverage-hash",
            "missing, broken, or emits invalid JSON",
            "Do not modify persistent PATH automatically",
            "Try bare `sybermem` only as the final fallback",
        ]
        missing = [fragment for fragment in required if fragment not in text]
        if missing:
            fail(f"{relative_path.as_posix()} is missing CLI-first phase contract: {', '.join(missing)}")


def check_opencode_plugin_cli_resolution(root: Path) -> None:
    plugin_path = root / "packages" / "opencode-plugin" / "sybermem.ts"
    if not plugin_path.is_file():
        fail("Missing file: packages/opencode-plugin/sybermem.ts")
    plugin_text = plugin_path.read_text(encoding="utf-8")

    required_fragments = [
        "resolveSybermemCommand",
        ".claude",
        "sybermem.cmd",
        '"sybermem", "cli", "sybermem"',
        "USERPROFILE",
        "HOME",
        "sybermemText",
    ]
    missing = [fragment for fragment in required_fragments if fragment not in plugin_text]
    if missing:
        fail(f"packages/opencode-plugin/sybermem.ts is missing CLI resolution support: {', '.join(missing)}")

    forbidden_fragments = [
        "$`sybermem digest status --format json`",
        "$`sybermem next-step --format json`",
        "$`sybermem habit inject --context ${habitContext} --format markdown`",
    ]
    found = [fragment for fragment in forbidden_fragments if fragment in plugin_text]
    if found:
        fail(f"packages/opencode-plugin/sybermem.ts still contains direct bare CLI calls: {', '.join(found)}")


def check_opencode_plugin_source_bundle(root: Path) -> None:
    plugin_path = root / "packages" / "opencode-plugin" / "sybermem.ts"
    plugin_text = plugin_path.read_text(encoding="utf-8")
    if "SyberMem OpenCode Plugin (generated bundle)" not in plugin_text:
        fail("packages/opencode-plugin/sybermem.ts must carry the generated-source header")
    forbidden_bundle_fragments = ['from "./src', "from './src", 'from "./plugin"', 'from "./runtime"']
    found_bundle = [fragment for fragment in forbidden_bundle_fragments if fragment in plugin_text]
    if found_bundle:
        fail(f"packages/opencode-plugin/sybermem.ts must be bundled without local source imports: {', '.join(found_bundle)}")

    for relative_path in OPENCODE_PLUGIN_SOURCE_MODULES:
        module_path = root / relative_path
        if not module_path.is_file():
            fail(f"Missing OpenCode plugin source module: {relative_path.as_posix()}")
        pure_loc = sum(
            1
            for line in module_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith(("//", "/*", "*"))
        )
        if pure_loc > 250 and relative_path.name not in {"v2.ts"}:
            fail(f"OpenCode plugin source module exceeds 250 pure LOC: {relative_path.as_posix()} ({pure_loc})")

    bun = shutil.which("bun") or shutil.which("bun.cmd")
    if bun is None:
        fail("bun is required to verify packages/opencode-plugin/sybermem.ts freshness")
    for flags in ((), ("--v1",), ("--tui",), ("--package",), ("--package", "--tui")):
        result = subprocess.run([bun, "scripts/build-opencode-plugin.mjs", *flags, "--check"], cwd=root, capture_output=True, text=True)
        if result.returncode:
            fail(result.stderr.strip() or f"OpenCode bundle {flags} is stale")


def check_opencode_plugin_prompt_recall(root: Path) -> None:
    """Guard the OpenCode plugin's per-prompt high-signal recall path.

    Requires the `chat.message` capture + `experimental.chat.system.transform` injection
    seam, the `client.tui.showToast` toast API (not the undocumented hook-return map),
    and the resolver-backed `sybermem context recall` + `context habit --delivery prompt-time`
    CLI routes so recall and habit reminders arrive on the same prompt turn.
    """
    plugin_path = root / "packages" / "opencode-plugin" / "sybermem.ts"
    if not plugin_path.is_file():
        fail("Missing file: packages/opencode-plugin/sybermem.ts")
    plugin_text = plugin_path.read_text(encoding="utf-8")

    required_fragments = [
        '"chat.message"',
        '"experimental.chat.system.transform"',
        "client.tui.showToast",
        "context recall",
        "context habit",
        "--delivery",
        "prompt-time",
        "## User Habit Reminder",
        "RECALL_STASH",
        "captureRecordIntent",
        ".record-intent.json",
        "appendRecallDebug",
        ".recall-debug.jsonl",
    ]
    missing = [fragment for fragment in required_fragments if fragment not in plugin_text]
    if missing:
        fail(f"packages/opencode-plugin/sybermem.ts is missing per-prompt recall wiring: {', '.join(missing)}")

    forbidden_fragments = [
        '"tui.toast.show"',
        "level:",
        "sybermem habit remind",
        "injected only at supported compaction",
        "undocumented per-prompt hook",
        "phrase: text",
        "prompt:",
    ]
    found = [fragment for fragment in forbidden_fragments if fragment in plugin_text]
    if found:
        fail(f"packages/opencode-plugin/sybermem.ts uses non-standard toast contract: {', '.join(found)}")


def check_opencode_memory_feedback_wiring(root: Path) -> None:
    """Guard the OpenCode first-turn context injection and recall-health advisory.

    Both are model/user-visible memory seams: `session.created` must stash a one-shot
    startup context that the first `chat.system.transform` prepends, and `session.idle`
    must consume `sybermem project memory-stats` recall health for a bounded advisory.
    """
    plugin_path = root / "packages" / "opencode-plugin" / "sybermem.ts"
    if not plugin_path.is_file():
        fail("Missing file: packages/opencode-plugin/sybermem.ts")
    plugin_text = plugin_path.read_text(encoding="utf-8")
    required_fragments = [
        "markPendingStartup",
        "consumePendingStartup",
        "buildStartupContext",
        "## SyberMem Startup Context",
        "project memory-stats --format json",
        "recall_health",
        "low_signal",
    ]
    missing = [fragment for fragment in required_fragments if fragment not in plugin_text]
    if missing:
        fail(f"packages/opencode-plugin/sybermem.ts is missing memory feedback wiring: {', '.join(missing)}")


def check_opencode_recall_relevance_wiring(root: Path) -> None:
    """Guard the edit-aware recall relevance feedback loop end to end.

    The bundle must subscribe to the edit/activity seams, remember injected
    records, and flush a bounded recall-outcome journal at idle; the record-files
    CLI and precision-backed recall_health must exist so relevance is measurable.
    """
    plugin_path = root / "packages" / "opencode-plugin" / "sybermem.ts"
    if not plugin_path.is_file():
        fail("Missing file: packages/opencode-plugin/sybermem.ts")
    plugin_text = plugin_path.read_text(encoding="utf-8")
    required_bundle = [
        "file.edited",
        "todo.updated",
        "tool.execute.after",
        "recordInjectedRecords",
        "flushRecallOutcome",
        ".recall-outcomes.jsonl",
        "project record-files",
        "triggerReason",
    ]
    missing = [fragment for fragment in required_bundle if fragment not in plugin_text]
    if missing:
        fail(f"packages/opencode-plugin/sybermem.ts is missing recall relevance wiring: {', '.join(missing)}")
    # Core/CLI backing: related_files parsing, the record-files command, and a
    # precision-aware recall_health verdict must all be present.
    records_text = (root / "packages" / "core" / "sybermem_core" / "records.py").read_text(encoding="utf-8")
    if "related_files" not in records_text or "related_files_by_record" not in records_text:
        fail("packages/core/sybermem_core/records.py must parse related_files and expose related_files_by_record")
    memory_stats_text = (root / "packages" / "core" / "sybermem_core" / "memory_stats.py").read_text(encoding="utf-8")
    if "low_relevance" not in memory_stats_text or "precision" not in memory_stats_text:
        fail("packages/core/sybermem_core/memory_stats.py must expose a precision-backed low_relevance verdict")
    cli_text = (root / "packages" / "cli" / "sybermem_cli" / "main.py").read_text(encoding="utf-8")
    if "record-files" not in cli_text or "related_files_by_record" not in cli_text:
        fail("packages/cli/sybermem_cli/main.py must register the project record-files command")


def check_habit_awareness_wiring(root: Path) -> None:
    """Guard candidate-only habit intent capture, prompt-time summary toast, and awareness.

    Habit perception must stay honest and privacy-safe: capture is candidate-only
    (never an active habit, never persists secrets), prompt-time success emits one
    bounded injection summary after actual model-visible insertion, and awareness
    surfaces only counts, not statements.
    """
    plugin_path = root / "packages" / "opencode-plugin" / "sybermem.ts"
    if not plugin_path.is_file():
        fail("Missing file: packages/opencode-plugin/sybermem.ts")
    plugin_text = plugin_path.read_text(encoding="utf-8")
    required_bundle = [
        "captureHabitIntentWithCli",
        "habit intent --prompt",
        "habit awareness",
        "user habit reminder",
        "prompt-memory-injected",
    ]
    lowered = plugin_text.lower()
    missing = [fragment for fragment in required_bundle if fragment.lower() not in lowered]
    if missing:
        fail(f"packages/opencode-plugin/sybermem.ts is missing habit awareness wiring: {', '.join(missing)}")
    if "habit-injected" in lowered or "norm-injected" in lowered or "recall-injected" in lowered:
        fail("packages/opencode-plugin/sybermem.ts must use the Phase 3 prompt-memory summary toast instead of separate success toasts")
    injection_toast_text = (root / "packages" / "opencode-plugin" / "src" / "injection_toast.ts").read_text(encoding="utf-8")
    required_summary_source = ["items=", "chars=", "laneCounts", "recall", "habit", "norm"]
    missing_summary_source = [fragment for fragment in required_summary_source if fragment not in injection_toast_text]
    if missing_summary_source:
        fail(f"packages/opencode-plugin/src/injection_toast.ts is missing Phase 3 summary toast fragments: {', '.join(missing_summary_source)}")
    # Core: candidate-only capture with a blocked-secret guard and awareness summary.
    habits_text = (root / "packages" / "core" / "sybermem_core" / "user_habits.py").read_text(encoding="utf-8")
    required_core = ["classify_habit_intent", "capture_habit_intent", "candidate_only", "habit_awareness_summary", "_BLOCKED_INTENT_RE", ".habit-intent.json"]
    missing_core = [fragment for fragment in required_core if fragment not in habits_text]
    if missing_core:
        fail(f"packages/core/sybermem_core/user_habits.py is missing habit-intent capture/awareness: {', '.join(missing_core)}")
    # Habit intent must never auto-create an active habit (candidate-only invariant).
    if "add_habit" in habits_text.split("def capture_habit_intent", 1)[-1].split("def read_habit_intent", 1)[0]:
        fail("capture_habit_intent must not create an active habit (candidate-only)")
    cli_text = (root / "packages" / "cli" / "sybermem_cli" / "habits.py").read_text(encoding="utf-8")
    for fragment in ("cmd_habit_intent", "intent-status", "intent-clear", "awareness"):
        if fragment not in cli_text:
            fail(f"packages/cli/sybermem_cli/habits.py must register habit {fragment}")


def check_opencode_prompt_privacy(root: Path) -> None:
    record_intent = (root / "packages" / "opencode-plugin" / "src" / "record_intent.ts").read_text(encoding="utf-8")
    recall_debug = (root / "packages" / "opencode-plugin" / "src" / "recall_debug.ts").read_text(encoding="utf-8")
    required_intent = ["source: \"opencode-chat-message\"", "phrase: \"\"", ".record-intent.json", "matched_pattern"]
    missing_intent = [fragment for fragment in required_intent if fragment not in record_intent]
    if missing_intent:
        fail(f"OpenCode record-intent source is missing bounded metadata fragments: {', '.join(missing_intent)}")
    required_debug = [".recall-debug.jsonl", "boundedJsonlAppend", "200", "record_ids", "match_classes", "abstain"]
    missing_debug = [fragment for fragment in required_debug if fragment not in recall_debug]
    if missing_debug:
        fail(f"OpenCode recall debug source is missing bounded log fragments: {', '.join(missing_debug)}")
    forbidden_privacy = ["raw_prompt", "prompt_text", "phrase: text", "prompt:"]
    combined = f"{record_intent}\n{recall_debug}"
    found_privacy = [fragment for fragment in forbidden_privacy if fragment in combined]
    if found_privacy:
        fail(f"OpenCode prompt-time metadata must not persist prompt text: {', '.join(found_privacy)}")


def check_codex_metadata_honesty(root: Path) -> None:
    metadata_path = root / ".codex-plugin" / "plugin.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    description = str(metadata.get("description", ""))
    keywords = metadata.get("keywords", [])
    if not isinstance(keywords, list):
        fail(".codex-plugin/plugin.json keywords must be a list")

    required_description_fragments = ["Codex", "skills"]
    missing_description = [fragment for fragment in required_description_fragments if fragment not in description]
    if missing_description:
        fail(f".codex-plugin/plugin.json description is missing Codex skills support: {', '.join(missing_description)}")

    required_keywords = ["codex", "agents"]
    keyword_values = {str(keyword).lower() for keyword in keywords}
    missing_keywords = [keyword for keyword in required_keywords if keyword not in keyword_values]
    if missing_keywords:
        fail(f".codex-plugin/plugin.json keywords are missing: {', '.join(missing_keywords)}")

    serialized = json.dumps(metadata, ensure_ascii=False).lower()
    forbidden_fragments = ["hook", "runtime", "prompt-time", "auto-resume", "background automation"]
    found = [fragment for fragment in forbidden_fragments if fragment in serialized]
    if found:
        fail(f".codex-plugin/plugin.json contains unsupported Codex automation claims: {', '.join(found)}")


def check_codex_runtime_discoverability(root: Path) -> None:
    codex_project_files_fragment = 'Path.home() / ".agents" / "skills" / "sybermem-init-project" / "project-files"'
    unsupported_codex_fragments = [
        ".codex/config.toml",
        "hidden auto-resume",
        "background automation",
        "prompt or agent handler runtime",
    ]

    health_contents: list[bytes] = []
    for relative_path in CODEX_HEALTH_CHECK_FILES:
        health_path = root / relative_path
        if not health_path.is_file():
            fail(f"Missing file: {relative_path.as_posix()}")
        health_text = health_path.read_text(encoding="utf-8")
        if codex_project_files_fragment not in health_text:
            fail(f"{relative_path.as_posix()} is missing Codex discoverability source: {codex_project_files_fragment}")
        health_contents.append(health_path.read_bytes())

    if health_contents[0] != health_contents[1]:
        fail(
            "Codex health-check copies drifted: "
            "skills/sybermem-init-project/project-files/.sybermem/hooks/check_project_health.py "
            "must stay byte-identical to packages/claude-skills/sybermem-init-project/project-files/.sybermem/hooks/check_project_health.py"
        )

    codex_install = root / ".codex" / "INSTALL.md"
    if not codex_install.is_file():
        fail("Missing file: .codex/INSTALL.md")
    codex_install_text = codex_install.read_text(encoding="utf-8")
    missing_doc_fragments = [fragment for fragment in unsupported_codex_fragments if fragment not in codex_install_text]
    if missing_doc_fragments:
        fail(f".codex/INSTALL.md must explicitly document unsupported Codex runtime claims: {', '.join(missing_doc_fragments)}")

    codex_config = root / ".codex" / "config.toml"
    if codex_config.exists():
        fail("Codex support must not distribute .codex/config.toml")

    metadata = json.loads((root / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    serialized_metadata = json.dumps(metadata, ensure_ascii=False).lower()
    forbidden_metadata_fragments = ["hook", "runtime", "prompt-time", "auto-resume", "background automation"]
    found_metadata = [fragment for fragment in forbidden_metadata_fragments if fragment in serialized_metadata]
    if found_metadata:
        fail(f".codex-plugin/plugin.json contains unsupported Codex automation claims: {', '.join(found_metadata)}")


def check_unsupported_platform_claims(root: Path) -> None:
    for relative_path in UNSUPPORTED_CLAIM_DOCS:
        path = root / relative_path
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for line_number, line in enumerate(lines, start=1):
            if not any(claim in line for claim in UNSUPPORTED_RUNTIME_CLAIMS):
                continue
            start = max(0, line_number - 7)
            end = min(len(lines), line_number + 2)
            normalized = "\n".join(lines[start:end]).lower()
            platform_doc = relative_path.parts[0] in {".opencode", ".codex"}
            platform_context = "opencode" in normalized or "codex" in normalized
            if not platform_doc and not platform_context:
                continue
            if not any(marker in normalized for marker in LIMITATION_MARKERS):
                fail(
                    f"{relative_path.as_posix()}:{line_number} mentions unsupported platform automation without limitation framing"
                )


def claude_validate(root: Path, target: Path, claude_cli: str) -> None:
    """Run `claude plugins validate` against a manifest when the CLI is available."""
    command = [claude_cli, "plugins", "validate", str(target)]
    # Windows batch shims require cmd.exe's command parsing. subprocess handles
    # the quoting of list arguments (including paths with spaces) with shell=True.
    batch_shim = os.name == "nt" and Path(claude_cli).suffix.lower() in {".cmd", ".bat"}
    result = subprocess.run(
        command,
        shell=batch_shim,
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        fail(f"claude plugins validate failed for {rel(target, root)}:\n{result.stdout}{result.stderr}")


VERSION_PYPROJECT_FILES: Final = [
    Path("packages/core/pyproject.toml"),
    Path("packages/cli/pyproject.toml"),
]
VERSION_JSON_FILES: Final = [
    Path(".claude-plugin/plugin.json"),
    Path(".claude-plugin/marketplace.json"),
    Path(".codex-plugin/plugin.json"),
    Path(".cursor-plugin/plugin.json"),
    Path(".kimi-plugin/plugin.json"),
    Path("gemini-extension.json"),
    Path("packages/gemini-extension/gemini-extension.json"),
]


def check_version_consistency(root: Path) -> None:
    import re

    version_file = root / "VERSION"
    if not version_file.is_file():
        fail("Missing file: VERSION (single-source version). Run scripts/sync-version.py.")
    expected = version_file.read_text(encoding="utf-8").strip()
    if not expected:
        fail("VERSION file is empty")

    pyproject_re = re.compile(r'(?m)^version\s*=\s*"([^"]*)"')
    for rel_path in VERSION_PYPROJECT_FILES:
        text = (root / rel_path).read_text(encoding="utf-8")
        match = pyproject_re.search(text)
        if not match or match.group(1) != expected:
            found = match.group(1) if match else "(none)"
            fail(f"{rel_path.as_posix()} version {found} != VERSION {expected}; run scripts/sync-version.py")

    for rel_path in VERSION_JSON_FILES:
        data = json.loads((root / rel_path).read_text(encoding="utf-8"))
        # marketplace.json nests the version under plugins[*]; others have it top-level.
        if "plugins" in data and isinstance(data["plugins"], list):
            versions = [p.get("version") for p in data["plugins"]]
            bad = [v for v in versions if v != expected]
            if bad or not versions:
                fail(f"{rel_path.as_posix()} plugin version {bad or '(none)'} != VERSION {expected}; run scripts/sync-version.py")
        elif data.get("version") != expected:
            fail(f"{rel_path.as_posix()} version {data.get('version')} != VERSION {expected}; run scripts/sync-version.py")

    # Core's bundled fallback (used when importlib.metadata is unavailable in a
    # source checkout) must also track VERSION so it never silently drifts.
    fallback_re = re.compile(r'FALLBACK_VERSION\s*=\s*"([^"]*)"')
    version_py = root / "packages" / "core" / "sybermem_core" / "version.py"
    text = version_py.read_text(encoding="utf-8")
    match = fallback_re.search(text)
    if not match or match.group(1) != expected:
        found = match.group(1) if match else "(none)"
        fail(f"packages/core/sybermem_core/version.py FALLBACK_VERSION {found} != VERSION {expected}; run scripts/sync-version.py")


def main(root: Path = ROOT) -> int:
    check_required_files(root)
    check_hook_wiring(root)
    check_no_python_cache_artifacts(root)
    check_version_consistency(root)
    check_opencode_plugin_source_bundle(root)
    check_opencode_plugin_cli_resolution(root)
    check_opencode_plugin_prompt_recall(root)
    check_opencode_memory_feedback_wiring(root)
    check_opencode_recall_relevance_wiring(root)
    check_habit_awareness_wiring(root)
    check_opencode_prompt_privacy(root)
    names = check_skill_tree_parity(root)
    check_skill_cli_resolution_guidance(root)
    check_project_refresh_contract(root)
    check_project_memory_stats_contract(root)
    check_project_phase_contract(root)
    check_distribution_script_coverage(root, names)
    check_retired_skill_cleanup(root)
    check_opencode_plugin_update_wiring(root)
    check_codex_skill_install_wiring(root)
    check_codex_user_prompt_hook_install_wiring(root)
    check_codex_metadata_honesty(root)
    check_codex_runtime_discoverability(root)
    check_unsupported_platform_claims(root)
    check_runtime_refresh_wiring(root)
    check_managed_removal_wiring(root)
    check_pi_extension(root)
    check_gemini_extension(root)
    check_cli_wrapper_wiring(root)

    claude_cli = shutil.which("claude")
    if claude_cli:
        claude_validate(root, root / ".claude-plugin" / "plugin.json", claude_cli)
        claude_validate(root, root / ".claude-plugin" / "marketplace.json", claude_cli)
        print(f"OK ({len(names)} skills; static checks + claude plugins validate)")
    else:
        print(f"OK ({len(names)} skills; static checks only; claude CLI not found, skipped plugins validate)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
