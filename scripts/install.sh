#!/bin/bash
set -e

# SyberMem - 安装脚本
# 将 skills 复制到 Claude Code、OpenCode 和 Codex 用户级目录

ADR_PATH="$(cd "$(dirname "$0")/.." && pwd)"
SKILL_SOURCE="$ADR_PATH/packages/claude-skills"
CLAUDE_SKILLS="$HOME/.claude/skills"
OPENCODE_SKILLS="$HOME/.config/opencode/skills"
CODEX_SKILLS="$HOME/.agents/skills"
LAUNCHER_DIR="$HOME/.claude/sybermem"
UNIFIED_LAUNCHER_SOURCE="$ADR_PATH/scripts/global-hook-launcher.py"
UNIFIED_LAUNCHER_PATH="$LAUNCHER_DIR/launch_hook.py"
LAUNCHER_PATH="$LAUNCHER_DIR/launch_record_change_on_stop.py"
LAUNCHER_SOURCE="$ADR_PATH/scripts/global-stop-hook-launcher.py"
SESSION_LAUNCHER_SOURCE="$ADR_PATH/scripts/global-session-start-launcher.py"
SESSION_LAUNCHER_PATH="$LAUNCHER_DIR/launch_session_start_context.py"
MANIFEST_SOURCE="$ADR_PATH/scripts/managed-install.json"
MANIFEST_PATH="$LAUNCHER_DIR/managed-install.json"
REMOVER_SOURCE="$ADR_PATH/scripts/safe-managed-remove.py"
REMOVER_PATH="$LAUNCHER_DIR/safe-managed-remove.py"
CLI_DIR="$HOME/.claude/sybermem/cli"
CLI_VENV="$CLI_DIR/venv"
CLI_WRAPPER="$CLI_DIR/sybermem"
PLUGIN_SOURCE="$ADR_PATH/packages/opencode-plugin/sybermem.ts"
OPENCODE_PLUGIN_DIR="$HOME/.config/opencode/plugins"
LEGACY_LOCAL_SKILLS="$ADR_PATH/.claude/skills"

# Probe without importing SyberMem or executing a hook. Reject PATH shims which
# report success as a file but fail when invoked (including python.cmd exit 2).
CLAUDE_PYTHON=""
for candidate in python python3; do
    command -v "$candidate" >/dev/null 2>&1 || continue
    executable="$("$candidate" -c 'import os,sys; p=os.path.realpath(sys.executable); assert os.path.isabs(p) and os.path.isfile(p) and os.access(p,os.X_OK) and (os.name != "nt" or p.lower().endswith(".exe")); print(p)' 2>/dev/null)" || continue
    [ -n "$executable" ] || continue
    if command -v cygpath >/dev/null 2>&1; then executable="$(cygpath -u "$executable")" || continue; fi
    [ -f "$executable" ] && [ -x "$executable" ] && "$executable" -c 'import sys; sys.exit(0)' >/dev/null 2>&1 || continue
    CLAUDE_PYTHON="$executable"
    break
done
[ -n "$CLAUDE_PYTHON" ] || { echo "Error: no working real Python executable (python/python3); Claude runtime not verified" >&2; exit 1; }
python() { "$CLAUDE_PYTHON" "$@"; }

echo "=== SyberMem 安装 ==="

safe_remove_managed_dir() {
    python "$REMOVER_SOURCE" child --root "$1" --name "$(basename "$2")"
}

install_skills() {
    local target="$1"
    local label="$2"
    mkdir -p "$target"
    for retired in sybermem-phase-confirm sybermem-team-publish sybermem-team-summary sybermem-link; do
        safe_remove_managed_dir "$target" "$target/$retired"
    done
    for skill in sybermem-init-project sybermem-record sybermem-summary sybermem-resume sybermem-digest sybermem-phase-analyze using-sybermem sybermem-update sybermem-search sybermem-theme-digest sybermem-habit sybermem-uninstall sybermem-install; do
        if [ -d "$SKILL_SOURCE/$skill" ]; then
            safe_remove_managed_dir "$target" "$target/$skill"
            cp -r "$SKILL_SOURCE/$skill" "$target/"
            echo "  [$label] 已安装: /$skill"
        fi
    done
}

install_skills "$CLAUDE_SKILLS" "Claude Code"
install_skills "$OPENCODE_SKILLS" "OpenCode"
install_skills "$CODEX_SKILLS" "Codex"


# Global launchers: only needed by the Claude Code lifecycle hooks.
    python "$ADR_PATH/scripts/claude-runtime-deploy.py" --root "$ADR_PATH" --home "$HOME" || exit 1

# sybermem CLI/runtime: install unconditionally. OpenCode skills (search/record/
# using-sybermem) call the `sybermem` CLI, so gating this on ~/.claude would leave
# OpenCode-only machines with skills that invoke a runtime that was never installed.
mkdir -p "$CLI_DIR"
python -m venv "$CLI_VENV"
"$CLI_VENV/bin/python" -m pip install --upgrade pip
"$CLI_VENV/bin/pip" install --upgrade --force-reinstall "$ADR_PATH/packages/core" "$ADR_PATH/packages/cli"
cat > "$CLI_WRAPPER" <<'EOF'
#!/bin/bash
# Do NOT export SYBERMEM_HOME: it used to split the user-habit store away from the
# documented ~/.sybermem home. The launcher only locates the venv now; Core resolves
# the canonical home so launcher and bare `sybermem` share one habit store.
exec "$HOME/.claude/sybermem/cli/venv/bin/sybermem" "$@"
EOF
chmod +x "$CLI_WRAPPER"
python "$ADR_PATH/scripts/_install_common.py" codex-hooks
echo "  [Global] 已安装 sybermem CLI: $CLI_WRAPPER"



# Make `sybermem` resolvable without editing the user's shell rc: symlink the
# wrapper into ~/.local/bin (a conventional per-user bin dir that is on PATH on
# most systems). We never rewrite .bashrc/.zshrc/.profile; if ~/.local/bin is not
# on PATH we print honest guidance instead of claiming the command is runnable.
LOCAL_BIN="$HOME/.local/bin"
SYBERMEM_ON_PATH=0
mkdir -p "$LOCAL_BIN"
if ln -sf "$CLI_WRAPPER" "$LOCAL_BIN/sybermem" 2>/dev/null; then
    echo "  [Global] 已链接 sybermem 到 PATH 目录: $LOCAL_BIN/sybermem"
    case ":$PATH:" in
        *":$LOCAL_BIN:"*) SYBERMEM_ON_PATH=1 ;;
    esac
fi

# OpenCode deployment is shared with Python and Windows entrypoints.
python "$ADR_PATH"/scripts/opencode-install.py install --root "$ADR_PATH"

echo ""
echo "=== 安装完成 ==="
echo ""
echo "可用 Skills："
echo "  /sybermem-init-project  — 初始化或刷新当前项目的 SyberMem 配置"
echo "  /sybermem-record        — 创建记录（自动判断类型）"
echo "  /sybermem-summary       — 基于现有记录生成周报/月报"
echo "  /sybermem-resume        — 基于当前项目状态生成只读续接视图"
echo "  /sybermem-digest        — 基于现有记录沉淀阶段摘要"
echo "  /sybermem-phase-analyze — 从项目历史构建或刷新持久化阶段索引"
echo "  /using-sybermem         — 显示当前 SyberMem 状态和建议的下一步命令"
echo "  /sybermem-update        — 更新全局 Skills 并重新检查当前项目"
echo "  /sybermem-search        — 按关键词、topic、phase 范围、日期范围或记录 ID 检索记录"
echo "  /sybermem-theme-digest  — 为单个 topic 创建跨多个 phase 的持久化高阶摘要"

echo "  /sybermem-habit         — 管理用户级习惯记忆与提醒"
echo "  /sybermem-uninstall     — 安全选择项目级或全局卸载"
echo "  /sybermem-install       — 在全新机器上安装完整的 SyberMem 系统（新用户入口）"
echo ""
if [ "$SYBERMEM_ON_PATH" = "1" ]; then
    echo "sybermem CLI 已安装并在 PATH 中，可直接运行：sybermem project init --register"
else
    echo "sybermem CLI 已安装：$CLI_WRAPPER"
    echo "已尝试链接到 $LOCAL_BIN/sybermem。如果 \`sybermem\` 仍无法直接运行，请将 $LOCAL_BIN 加入 PATH，"
    echo "或直接用完整路径运行：$CLI_WRAPPER project init --register"
fi
echo ""
echo "下一步：进入你的项目目录后执行 /sybermem-update"
echo "如果你只想初始化或刷新当前项目，可执行 /sybermem-init-project"
echo ""
echo "注意：更新全局 Skills 不会自动刷新项目里的受管文件；请在项目内运行 /sybermem-update 或 /sybermem-init-project（会移除旧版遗留的 AGENTS.md / CLAUDE.md 协议块）"
echo "注意：全局 Claude hook runtime 已部署；当前项目 settings 未迁移。请在项目内执行 sybermem project refresh；宿主行为未验收。"

if [ -d "$LEGACY_LOCAL_SKILLS/sybermem-init-project" ] || [ -d "$LEGACY_LOCAL_SKILLS/sybermem-record" ] || [ -d "$LEGACY_LOCAL_SKILLS/sybermem-summary" ] || [ -d "$LEGACY_LOCAL_SKILLS/sybermem-update" ]; then
    echo ""
    echo "迁移提示：当前仓库仍存在旧的项目级 SyberMem skills 副本 (.claude/skills/sybermem-*)。"
    echo "这些副本会和全局 skills 重复显示；确认已切换到全局安装模式后，可以安全删除它们。"
fi

echo ""
echo "注意：Windows 用户请使用 install.ps1"
