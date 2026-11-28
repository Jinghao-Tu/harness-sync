# 新机跨平台部署与复现指南

本指南覆盖 **Windows / macOS / Linux**，目标是在安装完基础 AI 软件后，通过 **Magpie（通用 Agent 能力中枢）+ `harness-sync`（源码、宿主配置与独立压缩配置）**快速复现一致的使用环境。架构原理见 [架构设计方案](architecture.md)。

## 0. 前置软件清单

开始同步前，请先在本机安装并完成账号登录：

| 类别 | 软件 / 工具 | 用途 | 就绪检查 |
| --- | --- | --- | --- |
| 基础环境 | Git、`uv` | 拉取仓库、运行同步与验收脚本 | `git --version`、`uv --version` |
| 主 Agent（Gemini） | Antigravity App、Antigravity CLI（`agy`） | 上层规划、编排、T3 Code 接入 | `agy --version` 并完成 Gemini 订阅登录 |
| 执行 Agent（GPT） | Codex Desktop、Codex CLI（`codex`） | 编码执行、`codex exec` 子任务、T3 Code 接入 | `codex --version` 并完成 GPT 订阅登录 |
| 统一控制面板 | T3 Code（`t3code`） | 统一管理 `agy` 与 `codex` 会话及 worktree | 客户端可正常启动 |
| 通用能力控制面 | Magpie（`yetone/magpie`） | 统一分发 Rules、Skills、MCP、Hooks/Plugins | `magpie --version` 或桌面端可打开 |
| 独立压缩插件 | RTK（`rtk`）、Billion Context（`bili`） | 独立安装与接入的上下双边界上下文压缩 | `rtk --version`、`bili --version` |

## 1. 拉取本仓库

本仓库不再使用 Git submodule（外部技能由 Magpie 直接通过 GitHub 链接导入并监控更新），普通克隆即可：

```bash
git clone <your-harness-sync-repo-url> harness-sync
cd harness-sync
```

## 2. 配置 Magpie（通用 Agent 能力同步）

Magpie 专职管理通用能力（`AGENTS.md`、Skills、MCP Servers、Hooks/Plugins）并写入 `antigravity`、`agy` 与 `codex`。其 Library 配置目录默认位于 `~/.config/magpie/`（包含 `library.json` 与 `library/`）。

> **职责约束**：不在 Magpie 中启用 `magpie library rtk` 或将其网关用于 Billion Context；这两类上下文压缩插件在第 4 节独立安装与接入。

### 2.1 方式一：优先用 Magpie 原生加密同步恢复全量状态（推荐老用户换机）

若已有配置好的旧机器，建议通过 Magpie 原生加密通道同步 Library、Settings、MCP 及其密钥：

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

   该脚本仅操作通用能力（`magpie library instructions set`、`instructions agents`、`skill auto-update`、`mcp router` 与 `magpie library sync`），不会触碰 RTK 或 Billion Context。

2. **在 Magpie Library 中接入技能与 MCP**：对照 [configs/magpie/manifest.toml](../configs/magpie/manifest.toml) 与 [skills/list.md](../skills/list.md) 完成绑定：
   - **自研技能（本地导入）**：
     - `skills/codex-worker` → 仅勾选 `antigravity`、`agy`（禁止勾选 `codex`）。
     - `skills/git-commit` → 勾选 `codex`。
   - **外部技能（GitHub 链接导入）**：在 Magpie 的 Library 页面直接填入 GitHub 链接（如 `https://github.com/obra/superpowers`、`https://github.com/HKUSTDial/Supervisor-Skills`），并保持 `skill auto-update` 开启以自动追踪更新。
   - **MCP Servers 与 Hooks**：在 Magpie Library 中添加所需 MCP / Hooks，敏感密钥通过环境变量或 Magpie 加密同步保管。

3. **触发一次全量分发并确认状态**：

   ```bash
   magpie library sync
   magpie library
   ```

## 3. 同步 Codex 客户端配置

Magpie 不覆盖 Codex Desktop 外观、禁用嵌套子代理与 goal 模式等宿主细项。先预览差异再增量合并至 `~/.codex/config.toml`（保留本机独有键）：

```bash
uv run scripts/sync_codex_config.py --dry-run
uv run scripts/sync_codex_config.py
```

如需写入非默认路径，可直接追加目标文件路径作为参数。

## 4. 独立安装与配置上下文压缩插件（RTK 与 Billion Context）

这两款工具**不经由 Magpie 管理**，按各目标 Agent 的实际支持情况单独安装、配置和调整接入方式。

### 4.1 RTK（终端输出去噪）

1. **同步跨平台过滤策略**：脚本自动解析当前系统的 RTK 配置路径（Windows `%APPDATA%\rtk\config.toml`、macOS `~/Library/Application Support/rtk/config.toml`、Linux `${XDG_CONFIG_HOME:-~/.config}/rtk/config.toml`）：

   ```bash
   uv run scripts/sync_rtk_config.py --dry-run
   uv run scripts/sync_rtk_config.py
   ```

2. **按目标 Agent 独立挂载 Hook（按实际可用性验证调整）**：

   ```bash
   rtk init -g --codex
   rtk init -g --agent antigravity
   rtk init --show
   ```

   日常通过 `rtk gain` 检查收益；若某些命令不应被过滤，将其加入 [configs/rtk/config.toml](../configs/rtk/config.toml) 的 `hooks.exclude_commands` 后重新同步。

### 4.2 Billion Context（长会话历史折叠）

按目标 Agent 单独试验和接入，以下为当前参考方式：

1. **启动器模式（零手动代理配置）**：

   ```bash
   bili codex
   bili antigravity
   ```

2. **插件 + 代理分离模式（按需选用）**：

   ```bash
   bili plugin install codex
   ```

   为目标会话设置本地代理环境变量（默认端口 `8787`）：

   - **macOS / Linux**：

     ```bash
     export HTTP_PROXY=http://localhost:8787
     export HTTPS_PROXY=http://localhost:8787
     ```

   - **Windows PowerShell**：

     ```powershell
     $env:HTTP_PROXY = "http://localhost:8787"
     $env:HTTPS_PROXY = "http://localhost:8787"
     ```

   验证代理健康状态：

   ```bash
   curl -s http://localhost:8787/__bili/health
   ```

> **压缩防重叠提示**：[configs/codex/config.toml](../configs/codex/config.toml) 默认开启 `features.context_management = true`。在 Codex 接入 Billion Context 后，若观察到重复折叠，可将本地 `~/.codex/config.toml` 中的 `features.context_management` 调整为 `false`。

## 5. 配置 T3 Code 双 Provider 入口

打开 T3 Code，进入 **Settings → Providers**：

1. **Antigravity Provider**：保持 **Binary path** 留空以使用 T3 Code 托管的 Antigravity ACP Runtime，或显式指向本机 `agy` 可执行文件，使用 Gemini 订阅完成认证。
2. **Codex Provider**：指向本机已登录的 `codex` 可执行文件，自动复用 `~/.codex/config.toml` 及 Magpie 分发的通用资产。

## 6. 环境验收清单

### 6.1 自动检查

运行仓库内置只读验收脚本，检查仓库完整性、Manifest 声明、CLI 可用性与本机配置漂移：

```bash
uv run scripts/check_env.py
```

在已完成全部软件与配置的新机上，可使用严格模式要求所有检测项通过：

```bash
uv run scripts/check_env.py --strict
```

### 6.2 端到端冒烟验收

1. **Magpie 通用资产**：执行 `magpie library`，确认 `rules/AGENTS.md`、自研技能与外部 GitHub 技能的目标 Agent 勾选正确。
2. **主 → 执行编排链路**：在 Antigravity App 或 T3 Code（Antigravity 线程）中确认可见 `codex-worker`，并触发一次只读 `codex exec -s read-only` 任务，确认 GPT 执行 Agent 返回结果且未拉起嵌套子代理。
3. **执行 Agent 与独立压缩**：在 Codex Desktop 或 T3 Code（Codex 线程）中确认 `git-commit` 技能可用；按需验证独立挂载的 RTK（`rtk gain`）与 Billion Context 接入状态。
4. **同步幂等性**：重复运行 `uv run scripts/sync_codex_config.py` 与 `uv run scripts/sync_rtk_config.py`，均应输出 `Already in sync`。
