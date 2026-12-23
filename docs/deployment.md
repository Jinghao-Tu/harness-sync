# 新机跨平台部署与复现指南

本指南覆盖 **Windows / macOS / Linux**，目标是在安装完基础 AI 软件后，通过 **Magpie（通用 Agent 能力中枢）+ `harness-sync`（源码、配置模板与验收脚本）**复现一致的 Antigravity 使用环境。架构原理与职责边界见 [架构设计方案](architecture.md)。

## 0. 前置软件清单

开始同步前，请先在本机安装并完成账号登录：

| 类别 | 软件 / 工具 | 用途 | 就绪检查 |
| --- | --- | --- | --- |
| 基础环境 | Git、`uv` | 拉取仓库、运行同步与验收脚本 | `git --version`、`uv --version` |
| 主力 Agent（Gemini） | Antigravity App、Antigravity CLI（`agy`） | App 承担日常规划与开发；`agy` 供 Magpie `antigravity-bridge` 监控额度与 `agy-fast` 自检 | `agy --version` 并完成 Gemini 订阅登录 |
| 通用能力控制面 | Magpie（`yetone/magpie`） | 统一分发 Rules、Skills、MCP、Hooks/Plugins 并监控额度 | `magpie --version` 或桌面端可打开 |
| Antigravity 本地工具 | Node.js 20+、`agy-fast`（可选安装 ripgrep） | 为 Antigravity 提供五个批量工作区工具 | `node --version`，插件自检见[第 4 节](#agy-fast) |
| 独立终端去噪插件 | RTK（`rtk`） | 终端输出去噪与失败保留 | `rtk --version` |

## 1. 拉取本仓库

本仓库不使用 Git submodule（外部技能由 Magpie 直接通过 GitHub 链接导入并监控更新），普通克隆即可：

```bash
git clone <your-harness-sync-repo-url> harness-sync
cd harness-sync
```

## 2. 配置 Magpie（通用 Agent 能力同步与额度监控）

Magpie 专职管理通用能力（`AGENTS.md`、Skills、MCP Servers、Hooks/Plugins）并写入 `antigravity` 与 `agy`。其 Library 配置目录默认位于 `~/.config/magpie/`（包含 `library.json` 与 `library/`）。

> **职责约束**：不在 Magpie 中启用 `magpie library rtk`，也不经由 Magpie 管理 `agy-fast`；RTK 在第 3 节独立安装，`agy-fast` 在第 4 节独立安装。

### 2.1 方式一：通过 Magpie 原生加密同步恢复全量状态（推荐老用户换机）

若已有配置好的旧机器，优先通过 Magpie 原生加密通道同步 Library、Settings、Plugins、MCP 及其密钥：

- 持续同步到私有加密 GitHub 仓库：

  ```bash
  magpie github on github://<owner>/<private-magpie-repo>
  magpie github restore
  ```

- 或离线加密备份恢复：

  ```bash
  magpie restore <backup-file>
  ```

### 2.2 方式二：从本仓库向 Magpie 推送明文基线（首次建机或规则更新后）

1. **推送全局规则与通用行为基线**：先用 `--dry-run` 预览，再将 [rules/AGENTS.md](../rules/AGENTS.md) 与 [configs/magpie/manifest.toml](../configs/magpie/manifest.toml) 中的行为基线同步给 Magpie 并触发分发：

   ```bash
   uv run scripts/sync_magpie.py --dry-run
   uv run scripts/sync_magpie.py
   ```

   该脚本仅操作通用能力（`magpie library instructions set`、`instructions agents`、`skill auto-update`、`mcp router` 与 `magpie library sync`），不会触碰 RTK。

2. **在 Magpie Library 中接入技能与 MCP**：对照 [configs/magpie/manifest.toml](../configs/magpie/manifest.toml) 与 [skills/list.md](../skills/list.md) 完成绑定：
   - **外部技能（GitHub 链接导入）**：对照 [configs/magpie/manifest.toml](../configs/magpie/manifest.toml) 在 Magpie 的 Library 页面填入全局技能的 GitHub 链接（如 `https://github.com/obra/superpowers`、`https://github.com/HKUSTDial/Supervisor-Skills`），勾选 `antigravity` 与 `agy`，保持 `skill auto-update` 开启以自动追踪更新；[skills/list.md](../skills/list.md) 中标注为按需项目的技能不全局分发，按具体仓库单独安装。
   - **MCP Servers 与 Hooks**：在 Magpie Library 中添加所需 MCP / Hooks，敏感密钥通过环境变量或 Magpie 加密同步保管。

3. **安装 Antigravity 额度监控插件（`antigravity-bridge`）**：
   - 插件名：`antigravity-bridge`（包名 `@magpie-community/opencode-antigravity-bridge`）
   - GitHub 源仓库：[DylanLIiii/opencode-antigravity-bridge](https://github.com/DylanLIiii/opencode-antigravity-bridge)（Magpie 插件 spec：`github:DylanLIiii/opencode-antigravity-bridge`）
   - 在 Magpie 中安装该插件后，添加 `antigravity-bridge` Provider 并选择复用本机已登录的 `agy` CLI 账号即可在 Magpie 面板实时查看 Antigravity 订阅额度。

4. **触发一次全量分发并确认状态**：

   ```bash
   magpie library sync
   magpie library
   ```

## 3. 独立安装与接入 RTK（终端输出去噪）

RTK **不经由 Magpie 管理**，透明覆盖 Antigravity App（及共用配置目录的 `agy`）。

1. **同步跨平台过滤策略**：自动解析当前系统的 RTK 配置路径（Windows `%APPDATA%\rtk\config.toml`、macOS `~/Library/Application Support/rtk/config.toml`、Linux `${XDG_CONFIG_HOME:-~/.config}/rtk/config.toml`）：

   ```bash
   uv run scripts/sync_rtk_config.py --dry-run
   uv run scripts/sync_rtk_config.py
   ```

2. **挂载 Antigravity 全局插件**：

   ```bash
   rtk init -g --agent antigravity
   ```

   - 该命令在 `~/.gemini/config/plugins/rtk/` 创建标准插件（`plugin.json`、`hooks.json`、`rules/AGENTS.md`），不修改 `GEMINI.md`。
   - 安装后在 Antigravity App 的 Plugins 列表确认 `rtk` 已启用，并确认 `rtk` 在系统/用户 `PATH` 中。
   - 日常可通过 `rtk gain` 查看压缩统计；需排除特定命令时，编辑 [configs/rtk/config.toml](../configs/rtk/config.toml) 的 `hooks.exclude_commands` 后重新同步。

<a id="agy-fast"></a>

## 4. 安装 Antigravity 本地工具插件（agy-fast）

安装器会把插件部署到 `~/.gemini/config/plugins/agy-fast`，供 Antigravity App（及共用配置目录的 `agy`）加载。[上游安装器 v0.3.3](https://github.com/INK-Q/agy-fast/blob/v0.3.3/scripts/install.mjs)

以下命令可在 macOS、Linux 或 Windows PowerShell 运行。基线固定为 `0.3.3`，更新策略为仅通知；`install` 结尾会自动跑一遍健康检查，`doctor` 可用于后续独立复检：

```bash
npx --yes agy-fast@0.3.3 install --auto-update notify
npx --yes agy-fast@0.3.3 doctor
```

自检应显示 MCP 握手成功、五个工具全部列出、`SessionStart: OK`；当 `agy` 位于 `PATH` 中时，还会输出 `agy validate: PASSED (--strict)`。打开 Antigravity App 的 **Customizations → Installed** 确认插件已启用，已打开的桌面窗口可在保存当前工作后重新加载。

| 工具 | 适用任务 |
| --- | --- |
| `batch_search` | 一次执行多条文本、路径或只读 Git 搜索 |
| `quick_outline`、`read_slices` | 获取文件符号大纲、分段读取代码 |
| `apply_edits`、`run_checks` | 批量编辑文件、运行构建或测试并收集精简输出 |

更新时把安装命令中的版本换成已选定的发布版，再跑自检；回退时用相同方式安装之前的版本。需要卸载时运行 `npx --yes agy-fast@0.3.3 uninstall`。若更新或卸载时在 Windows 上遇到文件占用（`EBUSY` / `EPERM`），先关闭正在运行的 Antigravity 会话再重试。

## 5. Antigravity Marketplace 插件（账号云同步）

通过 Antigravity Marketplace 安装的插件（如 Google Workspace 系列、GitHub 等）由 Antigravity 按登录账号自动云同步，**不经由 Magpie 或 `harness-sync` 管理**。

- 新机登录同一 Antigravity 账号后，在 **Customizations / Plugins** 确认所需 Marketplace 插件已同步并启用。
- OAuth 授权与可选 API Key 不会随明文配置同步，需在新机对应插件页面重新完成账号授权（如 Google Workspace、GitHub 登录态）。
- 若个别插件未自动拉齐，直接在 Marketplace 搜索重装即可。

## 6. 环境验收清单

### 6.1 自动检查

运行仓库内置只读验收脚本，检查仓库完整性、Manifest 声明、CLI 可用性与本机配置、RTK 插件及 `agy-fast` 插件状态：

```bash
uv run scripts/check_env.py
```

在已完成全部软件与配置的新机上，可使用严格模式要求所有检测项通过：

```bash
uv run scripts/check_env.py --strict
```

### 6.2 端到端冒烟验收

1. **Magpie 通用资产与额度监控**：执行 `magpie library`，确认 `rules/AGENTS.md` 与外部 GitHub 技能的目标 Agent 勾选正确；在 Magpie 面板确认 `antigravity-bridge` 插件已正常通过本机 `agy` 读取到 Antigravity 额度。
2. **RTK 终端去噪**：在 Antigravity App 中运行一次只读命令（如 `git status`），再执行 `rtk gain` 确认拦截计数增长。
3. **同步幂等性**：重复运行 `uv run scripts/sync_rtk_config.py`，应输出 `Already in sync`。
4. **agy-fast 实调用**：在测试目录准备一个含已知函数名的源文件，在 Antigravity App 新会话中要求只用 `quick_outline` 列出该文件的函数名；按宿主提示批准本次只读调用，核对工具事件和实际返回的函数名。
