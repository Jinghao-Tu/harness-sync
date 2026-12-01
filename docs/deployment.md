# 新机跨平台部署与复现指南

本指南覆盖 **Windows / macOS / Linux**，目标是在安装完基础 AI 软件后，通过 **Magpie（通用 Agent 能力中枢）+ `harness-sync`（源码、宿主配置、压缩包装脚本）**复现一致的使用环境。架构原理与分流策略见 [架构设计方案](architecture.md)。

## 0. 前置软件清单

开始同步前，请先在本机安装并完成账号登录：

| 类别 | 软件 / 工具 | 用途 | 就绪检查 |
| --- | --- | --- | --- |
| 基础环境 | Git、`uv` | 拉取仓库、运行同步与验收脚本 | `git --version`、`uv --version` |
| 主 Agent（Gemini） | Antigravity App、Antigravity CLI（`agy`） | 上层规划、编排、T3 Code 接入 | `agy --version` 并完成 Gemini 订阅登录 |
| 执行 Agent（GPT） | Codex Desktop、Codex CLI（`codex`） | 编码执行、`codex exec` 子任务、T3 Code 接入 | `codex --version` 并完成 GPT 订阅登录 |
| 统一控制面板 | T3 Code（`t3code`） | 统一管理 `agy` 与 `codex` 会话及 worktree | 客户端可正常启动 |
| 通用能力控制面 | Magpie（`yetone/magpie`） | 统一分发 Rules、Skills、MCP、Hooks/Plugins | `magpie --version` 或桌面端可打开 |
| Antigravity 本地工具 | Node.js 20+、agy-fast（可选安装 ripgrep） | 为 App、CLI、T3 Antigravity 提供五个批量工具 | `node --version`，插件自检见[第 6 节](#agy-fast) |
| 独立压缩插件 | RTK（`rtk`）、Billion Context（`bili`） | 全局终端输出去噪与 T3 Code / CLI 长会话折叠 | `rtk --version`、`bili --version` |

## 1. 拉取本仓库

本仓库不使用 Git submodule（外部技能由 Magpie 直接通过 GitHub 链接导入并监控更新），普通克隆即可：

```bash
git clone <your-harness-sync-repo-url> harness-sync
cd harness-sync
```

在 macOS / Linux 上如脚本缺少执行权限，赋予 `bin/` 包装脚本可执行位：

```bash
chmod +x bin/bili-codex bin/bili-agy bin/t3/agy
```

## 2. 配置 Magpie（通用 Agent 能力同步）

Magpie 专职管理通用能力（`AGENTS.md`、Skills、MCP Servers、Hooks/Plugins）并写入 `antigravity`、`agy` 与 `codex`。其 Library 配置目录默认位于 `~/.config/magpie/`（包含 `library.json` 与 `library/`）。

> **职责约束**：不在 Magpie 中启用 `magpie library rtk` 或将其网关用于 Billion Context，也不经由 Magpie 管理 `agy-fast` 与 `configs/antigravity/plugins/`；上下文压缩插件在第 4 节独立安装，Antigravity 专属插件在第 6 节独立安装与同步。

### 2.1 方式一：通过 Magpie 原生加密同步恢复全量状态（推荐老用户换机）

若已有配置好的旧机器，优先通过 Magpie 原生加密通道同步 Library、Settings、MCP 及其密钥：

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
   - **外部技能（GitHub 链接导入）**：在 Magpie 的 Library 页面填入 GitHub 链接（如 `https://github.com/obra/superpowers`、`https://github.com/HKUSTDial/Supervisor-Skills`），保持 `skill auto-update` 开启以自动追踪更新。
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

## 4. 独立安装与接入上下文压缩插件（最稳组合）

这两款工具**不经由 Magpie 管理**，按“RTK 全局覆盖全部入口 + Billion Context 专供 T3 Code 与 CLI、原生桌面端直连”的稳定组合落地。

### 4.1 RTK（全局透明覆盖全部 5 个入口）

> **顺序建议**：在完成第 2 节 `magpie library sync` 之后执行 RTK 初始化，确保 `~/.codex/AGENTS.md` 同时保留 Magpie 同步块与 `@...\RTK.md` 引用。

1. **同步跨平台过滤策略**：自动解析当前系统的 RTK 配置路径（Windows `%APPDATA%\rtk\config.toml`、macOS `~/Library/Application Support/rtk/config.toml`、Linux `${XDG_CONFIG_HOME:-~/.config}/rtk/config.toml`）：

   ```bash
   uv run scripts/sync_rtk_config.py --dry-run
   uv run scripts/sync_rtk_config.py
   ```

2. **分别挂载 Codex 与 Antigravity 全局 Hook / 插件**：

   ```bash
   rtk init -g --codex
   rtk init -g --agent antigravity
   ```

   - `rtk init -g --codex` 写入 `~/.codex/hooks.json`、`~/.codex/RTK.md` 与 `~/.codex/AGENTS.md` 引用，同时覆盖 Codex CLI、Codex Desktop、T3 Code（Codex）与 `codex exec`。
   - `rtk init -g --agent antigravity` 在 `~/.gemini/config/plugins/rtk/` 创建标准插件（`plugin.json`、`hooks.json`、`rules/AGENTS.md`），不修改 `GEMINI.md`，同时覆盖 Antigravity App、`agy` 与 T3 Code（Antigravity）。安装后在 Antigravity App 的 Plugins 列表确认 `rtk` 已启用，并确认 `rtk` 在系统/用户 `PATH` 中。
   - 日常可通过 `rtk gain` 查看压缩统计；需排除特定命令时，编辑 [configs/rtk/config.toml](../configs/rtk/config.toml) 的 `hooks.exclude_commands` 后重新同步。

### 4.2 Billion Context（T3 Code + CLI 会话级接入，桌面端直连）

本仓库在 [bin/](../bin/) 提供跨平台薄包装脚本（**无需修改用户 `PATH`**），每次启动自动拉起会话级独立代理并在退出时回收（日志仅走 `stderr`，`stdout` 保持纯净以兼容 JSON-RPC / ACP 通信）：

- **终端 CLI 与 T3 Code Codex 入口**：
  - Windows：`bin/bili-codex.cmd`、`bin/bili-agy.cmd`
  - macOS / Linux：`bin/bili-codex`、`bin/bili-agy`
- **T3 Code 专用 Antigravity 入口**（**切勿**将 `<repo>/bin/t3` 加入 `PATH`，避免遮蔽真实的 `agy` 引发递归）：
  - `bin/t3/agy.cmd`（Windows）与 `bin/t3/agy`（macOS / Linux）：T3 Code 内置 `isAntigravityCli` 校验要求可执行文件 basename 必须为 `agy` / `antigravity`。

具体分工与用法：

1. **终端 CLI 直接使用**：
   - 无需改动 `PATH`，直接按路径运行 `<repo>/bin/bili-codex`（自动附加 `-c features.context_management=false`，与 Codex Desktop 的原生配置互不干扰）或 `<repo>/bin/bili-agy`（自动通过 `CLOUD_CODE_URL` 重写接入，无需 MITM 证书）。
2. **原生桌面端保持直连**：
   - **Codex Desktop**：直接启动，使用 [configs/codex/config.toml](../configs/codex/config.toml) 中的原生 `features.context_management = true`。
   - **Antigravity App**：直接启动，无需维护后台 `bili start` 守护进程。
3. **TUN 代理与上游代理串联说明**：
   - **开启 TUN 代理时**：通常无需设置任何额外代理参数，只需确认本地环回地址（`127.0.0.1`、`localhost`、`::1`）排除在 TUN 之外且保留 `NO_PROXY=127.0.0.1,localhost,::1`。
   - **非 TUN 或遇到 TUN `fake-ip` 转发异常时**：设置环境变量 `BILI_UPSTREAM_PROXY=http://127.0.0.1:<代理端口>`，包装脚本会自动为 `bili` 注入 `-F` 显式上游转发（也可写入 `~/.config/billion-context/billion-context.json`）。

> **可选进阶（仅在确需桌面端强接 Billion Context 时）**：需先将 `bili start`（默认端口 `8787`）配置为后台常驻服务；Codex Desktop 需在 `~/.codex/.env` 配置 `HTTP_PROXY` / `HTTPS_PROXY=http://127.0.0.1:8787`、`NO_PROXY=localhost,127.0.0.1,::1` 及 `SSL_CERT_FILE` / `CODEX_CA_CERTIFICATE`（指向 `bili` MITM CA `.pem`），同时关闭 `~/.codex/config.toml` 的 `features.context_management`；Antigravity App 需带 `CLOUD_CODE_URL=http://127.0.0.1:8787/bili/https://daily-cloudcode-pa.googleapis.com` 启动并实测兼容性。停掉常驻 `bili start` 会导致已绑定桌面端断连，默认不推荐启用。

## 5. 配置 T3 Code 双 Provider 与默认模型

运行跨平台增量同步脚本将配置写入 `~/.t3/userdata/settings.json`（保留本机已有收藏、隐藏模型与界面设置，且 T3 Code 本身不依赖 `<repo>/bin` 是否在 `PATH` 中）：

```bash
uv run scripts/sync_t3_config.py --dry-run
uv run scripts/sync_t3_config.py
```

脚本按本仓库当前克隆位置（`REPO_ROOT`）动态生成路径——位于 `$HOME` 下时写入 `~/<相对路径>/bin/...`，位于 `$HOME` 之外（如其他盘符或 `/opt`）时写入系统原生绝对路径，均不带 `.cmd`（T3 Code 原生支持 `~/` 展开与 Windows `PATHEXT` 解析）：

1. **Codex Provider**：`config.setupMode = "existing"`（避免被 T3 托管运行时覆盖）且 `config.binaryPath = "<repo>/bin/bili-codex"`。
2. **Antigravity Provider**：`config.binaryPath = "<repo>/bin/t3/agy"`（切勿将 `<repo>/bin/t3` 加入 `PATH`）。
3. **默认模型**：将 `defaultModelSelection` 设为 `antigravity`（`gemini-4-neon`）。

配置完成后重启 T3 Code 生效。（若某台机器暂不需要 Billion Context，可在 T3 Code 的 **Settings → Providers** 中将 Binary path 清空以恢复默认直连。）

<a id="agy-fast"></a>

## 6. 安装 Antigravity 本地工具插件（agy-fast）

本步骤安排在 T3 Code 配置之后：先在 T3 启用 Antigravity 并打开一次该 provider，让 T3 创建独立的配置目录。安装器会把插件部署到 `~/.gemini/config/plugins/agy-fast`，供原生 CLI 和 App 加载，并同步到已有的 T3 Antigravity profile（Windows 下优先以 NTFS junction 链接）。后续新增或重建 profile 时，重新执行同一安装命令即可。默认目录下无需手改 T3 的 `mcp_config.json` 或另行注册 stdio 服务。[上游安装器 v0.3.3](https://github.com/INK-Q/agy-fast/blob/v0.3.3/scripts/install.mjs)

以下命令可在 macOS、Linux 或 Windows PowerShell 运行。基线固定为 `0.3.3`，更新策略为仅通知；`install` 结尾会自动跑一遍健康检查，`doctor` 可用于后续排障或新增 T3 profile 后的独立复检：

```bash
npx --yes agy-fast@0.3.3 install --auto-update notify
npx --yes agy-fast@0.3.3 doctor
```

自检应显示 MCP 握手成功、五个工具全部列出、`SessionStart: OK`，并为使用中的 T3 profile 显示 `OK`；当原生 `agy` 位于 `PATH` 中时，还会输出 `agy validate: PASSED (--strict)`。打开 Antigravity App 的 **Customizations → Installed** 确认插件已启用。CLI 和 T3 用新会话，已打开的桌面窗口可在保存当前工作后重新加载。

| 工具 | 适用任务 |
| --- | --- |
| `batch_search` | 一次执行多条文本、路径或只读 Git 搜索 |
| `quick_outline`、`read_slices` | 获取文件符号大纲、分段读取代码 |
| `apply_edits`、`run_checks` | 批量编辑文件、运行构建或测试并收集精简输出 |

更新时把安装命令中的版本换成已选定的发布版，再跑自检。回退时用相同方式安装之前的版本。需要卸载时运行 `npx --yes agy-fast@0.3.3 uninstall`，安装器会移除全局插件和它在已有 T3 profile 中的副本或链接。若更新或卸载时在 Windows 上遇到文件占用（`EBUSY` / `EPERM`），先关闭正在运行的 Antigravity 或 T3 会话再重试。

### 同步仓库内置 Antigravity 专属插件（codex-delegation）

[configs/antigravity/plugins/codex-delegation/](../configs/antigravity/plugins/codex-delegation/) 仅用于 Antigravity 侧（不污染 Codex），显式声明主/执委派边界及对 `agy-fast` 多文件 `apply_edits` 与原生子代理的优先级，防止绕过 `codex-worker`。先预览差异再增量同步到 `~/.gemini/config/plugins` 及所有已发现的 T3 Code 隔离 Antigravity profile（保留目录内本地独有文件；新增 T3 profile 后重新执行即可；若只需同步全局目录可追加 `--no-t3`）：

```bash
uv run scripts/sync_antigravity_plugins.py --dry-run
uv run scripts/sync_antigravity_plugins.py
```

同步完成后运行 `agy plugin list` 确认 `codex-delegation (enabled, 1.0.0)` 列出 `1 rule`。

## 7. 环境验收清单

### 7.1 自动检查

运行仓库内置只读验收脚本，检查仓库完整性、Manifest 声明、包装脚本、CLI 可用性与本机配置、RTK Hook、Antigravity 专属插件及 `agy-fast` 插件状态：

```bash
uv run scripts/check_env.py
```

在已完成全部软件与配置的新机上，可使用严格模式要求所有检测项通过：

```bash
uv run scripts/check_env.py --strict
```

### 7.2 端到端冒烟验收

1. **Magpie 通用资产**：执行 `magpie library`，确认 `rules/AGENTS.md`、自研技能与外部 GitHub 技能的目标 Agent 勾选正确。
2. **RTK 全链路**：分别在 Codex 与 Antigravity 中运行一次只读命令（如 `git status`），再执行 `rtk gain` 确认拦截计数增长。
3. **Billion Context 包装脚本**：在终端运行 `bin/bili-codex --version` 与 `bin/bili-agy --version`（Windows 对应 `.cmd`），确认标准输出仅返回干净版本号且无代理报错；随后在 T3 Code 分别新建 Antigravity 与 Codex 线程验证正常收发消息。
4. **主 → 执行编排链路**：确认 Antigravity 侧可见 `codex-worker`；在 Antigravity App 中触发一次只读 `codex exec -s read-only` 任务，在 T3 Code（Antigravity 线程）中通过宿主原生跨模型委派工具（如 `delegate_work` / `delegate_task`）触发一次只读 Codex 子线程，确认 GPT 执行 Agent 返回结果且未拉起嵌套子代理。
5. **同步幂等性**：重复运行 `uv run scripts/sync_codex_config.py`、`uv run scripts/sync_rtk_config.py` 与 `uv run scripts/sync_antigravity_plugins.py`，均应输出 `Already in sync`。
6. **agy-fast 实调用**：在测试目录准备一个含已知函数名的源文件。分别在 App、交互式 `agy` 和 T3 Antigravity 新会话中要求只用 `quick_outline` 列出该文件的函数名。按宿主提示批准本次只读调用；核对工具事件和实际返回的函数名。非交互模式可能因无法确认权限而拒绝调用。
