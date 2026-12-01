# Harness 架构设计方案

本文档定义个人 AI Agent 编排架构、层次边界与配置控制面模型，作为 `harness-sync` 仓库的顶层设计依据。

## 设计目标

1. **双订阅职责分离**：使用 Gemini 订阅承担上层规划、架构讨论、文档撰写、提示词编制与验收；使用 GPT 订阅承担下层代码实现、重构、调试、测试与代码审查。
2. **多入口行为一致**：无论通过 Antigravity App、Codex Desktop 还是 T3 Code 发起任务，底层共享同一套 CLI Runtime、全局规则、角色技能与通用能力配置。
3. **控制面职责单一**：Magpie 专职管理与分发**通用 Agent 能力**（Rules、Skills、MCP、Hooks/Plugins）并自动追踪外部 GitHub 技能更新；RTK、Billion Context 与 Antigravity 专属插件（`agy-fast`、`codex-delegation`）均独立安装或同步，避免与 Magpie 耦合。
4. **稳定可复现的压缩分流**：RTK 全局透明覆盖全部 5 个入口；Billion Context 仅挂载在按会话隔离代理的 **T3 Code + CLI** 路径，两个原生桌面端保持直连，无需维护常驻代理守护进程。

## 分层架构图

系统按**运行数据面（L1–L4）**与**两条独立控制链（Magpie 通用能力控制面 + 宿主/压缩独立配置链）**划分：

```mermaid
flowchart TD
    User(["用户"])

    subgraph L1["L1 · 交互入口层 (GUI Surfaces)"]
        AGY_APP["Antigravity App (主 Agent 原生 GUI · 默认直连)"]
        T3["T3 Code (统一多 Agent 面板 · 接入 bili wrapper)"]
        CDX_APP["Codex Desktop (执行 Agent 原生 GUI · 原生压缩直连)"]
    end

    subgraph L2["L2 · 编排与运行时层 (Orchestration & Runtime)"]
        AGY_RT["Antigravity / agy — 主 Agent (规划 · 讨论 · 文档 · 派单 · 验收)"]
        AGY_FAST["agy-fast · 本地 MCP 工具与 SessionStart 钩子"]
        CDX_RT["Codex CLI / Runtime — 执行 Agent (编码 · 重构 · 调试 · 测试)"]
    end

    subgraph L3["L3 · 独立上下文压缩插件层 (独立安装与接入，不经 Magpie)"]
        BC["Billion Context (T3 Code & CLI 专用：会话级代理 · 自动回收)"]
        RTK["RTK (全入口全局 Hook：终端输出去噪与失败保留)"]
    end

    subgraph L4["L4 · 模型订阅与执行环境层 (Models & Workspace)"]
        GEMINI["Gemini 订阅 (主 Agent 模型)"]
        GPT["GPT 订阅 (执行 Agent 模型)"]
        WS["本地工作区 (Git Worktrees · Shell · MCP Servers)"]
    end

    subgraph CP["控制面 · 资产同步与配置管理 (Control Plane)"]
        REPO["harness-sync (明文 Git 单一事实源)"]
        MAGPIE["Magpie Library & Config (通用能力中枢：Rules · Skills · MCP · Hooks)"]
        EXT_GH["外部 GitHub 技能源 (Magpie 直接导入并追踪更新)"]
        HOST_CFG["独立配置与 Wrapper (Codex 配置 · RTK 配置 · bin/bili-*)"]
    end

    User --> AGY_APP
    User --> T3
    User --> CDX_APP

    AGY_APP --> AGY_RT
    T3 -- "bin/t3/agy" --> BC
    T3 -- "bin/bili-codex" --> BC
    CDX_APP --> CDX_RT

    AGY_RT -- "codex-worker (T3 原生委派 / codex exec)" --> CDX_RT

    BC -- "CLOUD_CODE_URL 改写 (agy)" --> GEMINI
    BC -- "cert-MITM 隔离代理 (codex)" --> GPT
    AGY_RT -- "原生直连 (App)" --> GEMINI
    CDX_RT -- "原生直连 + context_management (Desktop)" --> GPT

    AGY_RT -- "App / CLI / T3 Antigravity" --> AGY_FAST
    AGY_FAST -- "搜索、读取、编辑、检查" --> WS

    AGY_RT -- "Antigravity rtk 插件" --> RTK
    CDX_RT -- "Codex PreToolUse Hook" --> RTK
    RTK --> WS

    REPO -- "规则 / 自研技能 / 行为基线" --> MAGPIE
    EXT_GH -- "GitHub 链接导入 + auto-update" --> MAGPIE
    MAGPIE -. "分发通用能力 (antigravity / agy)" .-> AGY_RT
    MAGPIE -. "分发通用能力 (codex)" .-> CDX_RT

    REPO --> HOST_CFG
    HOST_CFG -. "同步桌面与子代理开关" .-> CDX_APP
    HOST_CFG -. "同步过滤与保留规则" .-> RTK
    HOST_CFG -. "提供跨平台启动包装" .-> T3
```

## 层次职责说明

### L1 · 交互入口层（薄壳视图）

三款 GUI 软件仅承担人机交互、并行会话视图与 diff 审阅职责，行为一致性由底层 Runtime 与控制面保证：

- **Antigravity App**：Gemini 主 Agent 的原生桌面端，默认直连运行，承接深度讨论、方案规划与文档工作流。
- **Codex Desktop**：GPT 执行 Agent 的原生桌面端，默认直连运行并启用原生 `features.context_management = true`，承接原子代码执行与 diff 审查。
- **T3 Code**：统一多 Agent 控制面板，通过 `scripts/sync_t3_config.py` 按本仓库实际克隆位置自动将 Codex 与 Antigravity 的 `binaryPath` 分别指向 `bin/bili-codex` 与 `bin/t3/agy`（不依赖系统 `PATH`，且 `bin/t3/agy` 满足 T3 Code 的 `isAntigravityCli` 文件名校验），在多线程 worktree 视图中同时获得 Billion Context 会话级压缩。

### L2 · 编排与运行时层（主/执分离）

- **主 Agent（Antigravity / `agy`，Gemini 订阅）**：负责理解问题、规划设计、撰写自包含的执行 Prompt、调用执行 Agent 并在完成后独立检查 `git status`、`git diff` 与验证输出。
- **执行 Agent（Codex CLI / Runtime，GPT 订阅）**：负责具体实现、多文件重构、测试执行、调试与独立代码审查。在 [configs/codex/config.toml](../configs/codex/config.toml) 中关闭嵌套子代理（`agents.enabled = false`、`features.multi_agent_v2 = false`），保持执行链路扁平可控。
- **跨层编排桥**：主 Agent 遵循 [skills/codex-worker/SKILL.md](../skills/codex-worker/SKILL.md) 统一委派规范与自包含 Prompt 结构。在 T3 Code 中优先调用宿主原生跨模型委派工具（如 `delegate_work` / `delegate_task`）直连 Codex 子线程并自动复用 `bili-codex`；在 Antigravity App 与独立 `agy` CLI 中回退至非交互 `codex exec`，显式指定 `--sandbox` 权限级别并通过 stdin 传参、`-o` 输出摘要文件以隔离上下文；并行写入任务按是否依赖未提交改动选择共享工作区不相交文件边界或独立 worktree。

**Antigravity 工具扩展与路由插件。** App、原生 CLI 和 T3 的 Antigravity provider 共用完整的 `agy-fast` 插件（由上游安装器独立管理）以及本仓库维护的 Antigravity 专属规则插件 [codex-delegation](../configs/antigravity/plugins/codex-delegation/)（由 `scripts/sync_antigravity_plugins.py` 独立同步至 `~/.gemini/config/plugins` 与已有 T3 隔离 profile，均不经 Magpie、不进入 Codex）。`agy-fast` 在本地批量操作工作区，减少主 Agent 在检索、轻量编辑与验收时的往返次数；`codex-delegation` 则在 Antigravity 侧显式固化主/执委派边界，避免 `agy-fast` 的多文件 `apply_edits` 路由表或原生 `invoke_subagent` / `superpowers` 替代本应交由 Codex 执行的实质代码工作。`agy-fast` 的 `run_checks` 与 `apply_edits(verify)` 在插件内部直接执行并自带精简与溢写机制，不经过 RTK；RTK 仍负责 Antigravity 原生 `run_command` 的输出去噪，Billion Context 在已接入的入口折叠会话历史，模型请求继续沿各入口原有路径发送。部署步骤见[新机部署指南](deployment.md#agy-fast)。

### L3 · 独立上下文压缩插件层（脱离 Magpie 单独管理）

RTK 与 Billion Context 分别把守不同方向的数据流，脱离 Magpie 独立安装与接入：

- **RTK（下行工具出口，全入口覆盖）**：位于 Agent Runtime 与本地 Shell 之间，通过 Hook 在终端输出进入上下文前剥离噪声，并通过 `[retriever]` 保留失败日志。
  - Codex 侧通过 `rtk init -g --codex` 写入 `~/.codex/hooks.json` 与 `~/.codex/RTK.md`，覆盖 Codex CLI、Codex Desktop、T3 Code（Codex）与 `codex exec`。
  - Antigravity 侧通过 `rtk init -g --agent antigravity` 在 `~/.gemini/config/plugins/rtk/` 安装独立插件，与 Magpie 维护的 `GEMINI.md` 零冲突，覆盖 Antigravity App、`agy` 与 T3 Code（Antigravity）。
  - 过滤与保留策略由 [configs/rtk/config.toml](../configs/rtk/config.toml) 维护。
- **Billion Context（上行会话出口，T3 Code & CLI 专用）**：通过 `bili` 启动器在每次启动时拉起会话级独立代理、退出时自动回收，且全部启动日志输出至 `stderr`、保持 `stdout` 协议流纯净（兼容 T3 Code 的 JSON-RPC / ACP 通信）。
  - `bin/bili-codex`（`.cmd` / POSIX sh）：通过 `bili --no-auto-update codex -- -c features.context_management=false ...` 启用会话隔离通道（`.codex-bili-s*`）、自动注入原生 `bili` MCP 工具并按次关闭 Codex 原生 `context_management` 避免双重压缩。
  - `bin/bili-agy`（`.cmd` / POSIX sh）：通过 `bili --no-auto-update antigravity -- ...` 走 `CLOUD_CODE_URL` 纯 URL 改写（无需 MITM 证书）。
  - 原生桌面端（Codex Desktop / Antigravity App）默认不接入 Billion Context，避免强依赖后台常驻 `bili start` 守护进程导致的断连与维护开销。

### L4 · 模型订阅与执行环境层

- **模型订阅后端**：直接复用个人 Gemini 与 GPT 官方订阅认证。
- **本地工作区**：承载代码仓库、Git Worktrees、本地终端工具链以及按需启用的 MCP Servers。

### 控制面（`harness-sync` + Magpie + 独立宿主配置）

- **`harness-sync`（明文 Git 单一事实源）**：版本化存储架构文档、部署指南、全局规则源码（[rules/AGENTS.md](../rules/AGENTS.md)）、自研技能源码（[skills/](../skills/)）、外部技能链接清单（[skills/list.md](../skills/list.md)）、Magpie 通用能力声明清单（[configs/magpie/manifest.toml](../configs/magpie/manifest.toml)）、宿主配置模板（[configs/codex/config.toml](../configs/codex/config.toml)、[configs/rtk/config.toml](../configs/rtk/config.toml)）、跨平台启动包装（[bin/](../bin/)）与同步验收脚本（[scripts/](../scripts/)）。
- **Magpie（通用 Agent 能力中枢）**：负责统一接收与分发通用能力——全局指令（`instructions`）、本地与 GitHub 外部技能（`skill`，原生追踪更新，无需 Git submodule）、MCP Servers（含 `mcp router`）与 Hooks/Plugins，经 `magpie library sync` 写入 `antigravity`、`agy` 与 `codex`。跨机全量状态与密钥同步可叠加使用 `magpie github`（私有加密库）或 `magpie backup/restore`。
- **独立宿主配置同步**：承接 Magpie 覆盖不到的宿主细项设置（Codex Desktop 外观、禁用嵌套子代理与 goal 模式；RTK 过滤排除规则；Antigravity 专属插件 [configs/antigravity/plugins/](../configs/antigravity/plugins/)），通过幂等增量同步脚本落地，保留每台机器独有的本地项。

## 核心架构边界与约束

1. **Magpie 职责边界**：Magpie 仅管理通用 Agent 能力（Rules、Skills、MCP、Hooks/Plugins）与跨机同步，不通过 Magpie 启用或代理 RTK、Billion Context、上游 `agy-fast` 以及本仓库维护的 Antigravity 专属插件（`configs/antigravity/plugins/`）。
2. **外部技能去 submodule 化**：上游外部技能仅在 [skills/list.md](../skills/list.md) 与 [configs/magpie/manifest.toml](../configs/magpie/manifest.toml) 中记录 GitHub URL，由 Magpie 直接导入并开启 `skill auto-update` 追踪上游变更。
3. **资产角色定向分发**：全局规则 [rules/AGENTS.md](../rules/AGENTS.md) 在 Magpie 中同步绑定 `antigravity`、`agy` 与 `codex`；Skills 与 MCP 按角色定向绑定：`codex-worker`、`qmd`、`zhihu` 仅分发给主 Agent（`antigravity`、`agy`，禁止在 `codex` 侧启用 `codex-worker`），`git-commit` 面向执行 Agent（`codex`），其余通用技能分发给三者。
4. **密钥与本机状态隔离**：本仓库仅保存可公开评审的声明式配置与源码；API Key、OAuth 凭据、本机绝对路径与运行时日志一律留在本机或交由 Magpie 加密同步保管。
5. **TUN 代理与压缩冲突控制**：
   - 本机开启 TUN 代理时，回环地址（`127.0.0.1`、`localhost`、`::1`）应排除在 TUN 之外，此时 `bin/bili-*` 无需额外上游代理参数；若在 `fake-ip` 模式或非 TUN 环境下需要显式串联上游代理，只需设置环境变量 `BILI_UPSTREAM_PROXY=http://127.0.0.1:<端口>`。
   - [configs/codex/config.toml](../configs/codex/config.toml) 保持 `features.context_management = true` 供 Codex Desktop 原生直连使用，而 `bin/bili-codex` 在启动参数中按次覆盖 `-c features.context_management=false`，确保两种模式互不干扰。
6. **验证与验收归主 Agent 负责**：执行 Agent 产出改动后，由主 Agent 通过 `git diff` 与真实命令输出独立验收，单任务自动重试上限为 2 次，失败后由用户介入决策。
