**中文** · [English](README.en.md)

# SyberMem

[![CI](https://github.com/goudaren0528/sybermem/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/goudaren0528/sybermem/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**把工程决策和原因留在仓库里。下次换会话、换工具，仍能查到当时为什么这样做。**

SyberMem 把决策、需求、变更、故障和项目规范保存为 `.sybermem/` 下的 Markdown。你可以直接读原文、用 Git 审查修改，也可以让 Claude Code、Codex 和 OpenCode 在同一个项目里查这份记录。本地检索无需模型密钥或常驻服务。

[快速开始](#快速开始) · [宿主支持](#宿主支持) · [安装与排障](INSTALL.md) · [路线图](docs/ROADMAP.md) · [参与贡献](CONTRIBUTING.md)

## 一次决策，两次会话

**今天，在 Claude Code 里记录：**

> /sybermem-record 记录一项决策：商品缓存通过消息队列异步刷新。同步重算会阻塞结算请求。相关文件是 `src/catalog/cache.py`。

**明天，在同一仓库的 Codex 新会话里查询：**

> $sybermem-search 商品缓存为什么不在请求里刷新？请引用原记录，并检查是否有更新的决定。

要找回的是“**同步重算会阻塞结算**”这个原因，而不只是“用了消息队列”。决策原文位于 `.sybermem/decisions/`。如果客户端没有加载技能，仍可在项目终端执行 `sybermem search "商品缓存" --format json`，查看 `key_conclusion` 和 `path`。

这个示例使用显式调用，不依赖自动召回。换机器时，需要先同步已提交的记录，并在新机器上安装所需工具。

## 快速开始

需要 Git 和 Python 3.10+。先获取源码，再按用途选择一种安装方式：

```bash
git clone https://github.com/goudaren0528/sybermem.git
cd sybermem
```

### 只读已有项目

在已激活的虚拟环境中安装 CLI，不改客户端配置：

```bash
python -m pip install ./packages/core ./packages/cli
sybermem version
```

切换到已有 `.sybermem/project.yaml` 和记录的**目标项目**，运行：

```bash
sybermem resume
sybermem search "商品缓存"
sybermem search "商品缓存" --format json
```

`resume` 给出最近进展和下一步建议。`search` 用于定位记录，JSON 结果还包含原文与来源。把示例关键词换成项目里的术语即可。没有记录？按下面的步骤初始化并保存第一条决策。

### 安装技能并初始化新项目

在 **SyberMem 源码目录**选择宿主。下面以 Codex 为例，使用 Claude Code、OpenCode、Pi、Gemini CLI、Antigravity 或 DeepSeek Harness 时把 `codex` 换成 `claude`、`opencode`、`pi`、`gemini`、`antigravity` 或 `deepseek`。`--host all` 安装 Claude Code、OpenCode 和 Codex；其他宿主使用独立的 `--host` 路径，不会改写彼此配置。各宿主共用 `~/.claude/sybermem/cli` 下的运行环境，不需要安装 Claude Code 才能用其他宿主。请先备份自定义配置。下面的 `PATH` 调整只影响当前终端。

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

1. 在要保存记忆的**目标项目根目录**打开新会话，而不是在刚克隆的 SyberMem 目录里初始化。
2. 用下表的初始化技能确认写入目录，或在目标项目根目录执行 `sybermem project refresh --host codex --root "." --format json`。它会创建 `.sybermem/` 并按需更新 `.gitignore`。指定 `codex`、`opencode` 或 `pi` 不会改写 `.claude/settings.json`。
3. 用记录技能保存上面的示例决策，再执行 `sybermem search "商品缓存"`。看到带 ID 的决策后，打开 Markdown 核对原因。

**从旧版升级：** 先更新所用宿主，再对每个旧项目执行一次上述刷新命令，把受管钩子副本换成启动器。此后只需全局更新，下次调用即生效，不会改写项目文件。新克隆、设置或模板迁移仍需刷新；接入 Claude Code 时指定 `--host claude`。可用 `sybermem doctor --runtime` 查看本机接入状态。

## 宿主支持

以下是通过脚本安装的用户级技能。若使用插件安装，请以客户端实际显示的命名空间为准。

| 客户端 | 初始化 | 记录 | 续接 | 检索 |
|---|---|---|---|---|
| Claude Code | `/sybermem-init-project` | `/sybermem-record` | `/sybermem-resume` | `/sybermem-search` |
| Codex | `$sybermem-init-project` | `$sybermem-record` | `$sybermem-resume` | `$sybermem-search` |
| OpenCode | `sybermem-init-project` | `sybermem-record` | `sybermem-resume` | `sybermem-search` |
| Pi | `/skill:sybermem-init-project` | `/skill:sybermem-record` | `/skill:sybermem-resume` | `/skill:sybermem-search` 或 `/sybermem-recall` |
| Gemini CLI | `sybermem-init-project` 技能 | `sybermem-record` 技能 | `sybermem-resume` 技能 | `/sybermem:recall` 或 `sybermem-search` 技能 |
| Antigravity | `sybermem-init-project` 技能 | `sybermem-record` 技能 | `sybermem-resume` 技能 | `recall` 技能或 `/sybermem:recall` |
| DeepSeek Harness | `sybermem-init-project` 技能 | `sybermem-record` 技能 | `sybermem-resume` 技能 | `sybermem-search` 技能 |

- **Claude Code**：用 `claude doctor` 检查项目设置。已在 2.1.348 验证生成的四个钩子不再报告无效类型。请在 Git 仓库中验证实际触发，避免同时加载重复的插件钩子。
- **Codex**：CLI 0.172.0 在隔离安装中识别出 13 个技能和 5 个钩子。用 `/skills` 和 `/hooks` 核对，只信任你审阅过的定义。识别不代表已执行。见 [Codex 指南](.codex/INSTALL.md)。
- **OpenCode**：按技能名请求调用。自动召回需要与宿主版本匹配的插件。重启后检查加载状态，再用已知记录验证。见 [OpenCode 指南](.opencode/INSTALL.md)。
- **Pi**：已在 1.9.1 验证 13 个技能发现和 `/sybermem-recall` 只读查询。当前不自动注入提示；用 `/sybermem-recall <问题>` 主动检索。扩展和专用技能位于 `~/.pi/agent/`，不会安装 Codex 或 Claude 配置。
- **Gemini CLI**：已在 0.74.0 验证扩展校验、安装和 13 个技能发现。扩展位于 `~/.gemini/extensions/sybermem`；用 `/skills list` 查看，或 `/sybermem:recall <问题>` 主动检索。`BeforeAgent` 自动召回默认关闭，设置 `SYBERMEM_GEMINI_AUTO_RECALL=1` 后启用。若同时使用 Codex，`~/.agents/skills/sybermem-*` 可能优先于扩展副本，安装器会给出提示。
- **Antigravity CLI**：`--host antigravity` 将 Gemini 扩展转换为 14 个技能（含 `recall`），安装到 `~/.gemini/config/plugins/sybermem`。`agy` 1.6.1 会忽略 Gemini 的 `BeforeAgent` 事件，请主动调用 `recall`。桌面客户端的实际投递尚未验证。
- **DeepSeek Harness**：`--host deepseek` 将 13 个技能安装到 `~/.dsh/skills`。DeepSeek 的本地 skill provider 会自动发现该目录，且其优先级高于 Codex 的 `~/.agents/skills`。当前未安装 DeepSeek CLI，未做真实运行时或模型回复验证。

## 常用操作

| 你想做什么 | 入口 |
|---|---|
| 不确定下一步 | `/using-sybermem` 或 `sybermem next-step --format json` |
| 了解进展、风险及建议阅读的文件 | `sybermem resume --mode deep --format json` |
| 核对记录索引 | `sybermem project index check`；缺失或过期时运行 `sybermem project index build` |
| 查看记忆使用情况 | `sybermem project memory-stats`；没有日志不代表使用次数为零 |
| 整理阶段、检查摘要是否过期 | `sybermem project phase analyze` 会写入阶段索引；`sybermem digest status` 只读 |
| 查看项目规范或个人习惯 | `sybermem norms list`，或 `sybermem habit list --scope all` |
| 跨项目检索 | 在每个已有项目中执行 `sybermem project init --register`，再执行 `sybermem index build` 和 `sybermem search "cache" --scope workspace` |

`resume` 和 `next-step` 是仓库工程续接视图：先给出最近技术记录和下一项工程记忆维护动作，不表示个人目标、跨项目优先级或执行授权。阶段索引过期只会降低置信度，不会把续接强行改成阶段分析。`search` 的文本结果在标题后先显示 `key_conclusion`，再显示来源、权威性和生命周期；需要原文时加 `--format json`。`portfolio` 同样只读汇总工程状态，不包含个人习惯或私人承诺。

记录技能负责创建完整记录。`sybermem record id --type decision` **只生成 ID**，不会写入决策。搜索历史时请核对原文、日期和替代关系，不要把旧方案直接当成现行规则。

宿主在会话结束时可能显示一份只读记录草稿。它不会写入工程记忆。明确调用 `/sybermem-record` 后，单条明确记录会直接保存并返回回执。

**记忆语言**：写入技能默认按你提问的语言撰写新记录、摘要和偏好，无法判断时使用英语。也可以明确说“这条决策用英语保存”。已有记录不会被自动翻译，字段名、ID、路径和代码保持原样。

## 数据与共享

- **项目记录**：只提交审阅过的记录、摘要、规范和项目身份文件。提交前检查 `.sybermem/project.yaml` 的远端地址和记录正文，避免包含凭据、私人路径或原始对话。
- **本机文件**：`.sybermem/INDEX.md` 可重建。运行日志、钩子和客户端配置不应随项目共享。Git 同步的是文件，不是客户端的安装或信任设置。
- **个人工程习惯**：跨项目习惯存放在 `~/.sybermem/user-habits/`；只适用于一个仓库的个人习惯存放在 `~/.sybermem/project-habits/<project_id>/`。项目级习惯是用户本地数据，不进入 Git，不共享给协作者，也不会从复制了 `project.yaml` 的未绑定工作副本自动读取。共享团队规则应单独确认并保存为 `.sybermem/norms/`。本地保存不等于内容永不离开设备：交给 AI 客户端的记忆会进入该客户端的模型上下文。

<details>
<summary>手动初始化、升级与排障</summary>

先确认目标是已存在的项目根目录。若祖先目录已有 SyberMem 项目，先决定是否需要独立的嵌套项目。将 `<confirmed-target>` 替换为确认过的绝对路径：

```bash
sybermem project refresh --root "<confirmed-target>" --format json
```

```powershell
$SyberMemCli = "$env:USERPROFILE\.claude\sybermem\cli\sybermem.cmd"
& $SyberMemCli project refresh --root "<confirmed-target>" --format json
```

核对退出码为 0、`root` 与目标相同、`overall` 为 `fresh` 或 `updated`。显式目标拒绝软链接路径、祖先 Git 工作树内的普通子目录和非空 `GIT_*` 环境覆盖。失败可能已有部分写入，先检查差异。不要改用 `sybermem project refresh --format json` 重试：它向上查找已有项目，可能选中另一个目录。

刷新和停用支持根目录 `CLAUDE.md` 精确指向同目录普通文件 `AGENTS.md` 的相对软链接。其他指引文件软链接不受支持。

`sybermem doctor --runtime --format json` 可检查 CLI 和项目版本。`host_loaded` 或 `current_turn_delivery` 为 `unknown` 表示 CLI 缺少现场证据，并不代表召回失败。升级后请新开会话验证。

</details>

<details>
<summary>停用或卸载</summary>

`sybermem uninstall --scope project` 保留记录，移除受管的 Claude 项目钩子，并在本机暂停此路径的 Codex 钩子。再次成功刷新项目即可恢复。停用后请检查 `.gitignore` 的变动，避免提交本机文件。`sybermem uninstall --scope global --yes` 移除用户级组件；使用自定义 `CODEX_HOME` 时请保持与安装时一致。

</details>

[功能参考](docs/feature_map.md) · [CLI 参考](packages/cli/README.md) · [更新日志](CHANGELOG.md) · [反馈问题](https://github.com/goudaren0528/sybermem/issues/new/choose) · [私下报告安全问题](SECURITY.md) · [MIT](LICENSE)
