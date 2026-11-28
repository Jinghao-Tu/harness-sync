# Harness 架构设计方案

本文档定义个人 AI Agent 编排架构、层次边界与配置控制面模型，作为 `harness-sync` 仓库的顶层设计依据。

## 设计目标

1. **双订阅职责分离**：使用 Gemini 订阅承担上层规划、架构讨论、文档撰写、提示词编制与验收；使用 GPT 订阅承担下层代码实现、重构、调试、测试与代码审查。
2. **多入口行为一致**：无论通过 Antigravity App、Codex Desktop 还是 T3 Code 发起任务，底层共享同一套 CLI Runtime、全局规则、角色技能与通用能力配置。
3. **控制面职责单一**：Magpie 专职管理与分发**通用 Agent 能力**（Rules、Skills、MCP、Hooks/Plugins）并自动追踪外部 GitHub 技能更新；RTK 与 Billion Context 等上下文压缩插件独立安装与接入各 Agent，避免与 Magpie 耦合。
4. **双通道跨机复现**：本仓库保存明文可评审的文档、自研资产源码、Magpie 行为基线与宿主细项配置，并可配合 Magpie 原生加密同步（`magpie github` / `backup`）在安装基础 AI 软件后快速复现一致环境。

## 分层架构图

系统按**运行数据面（L1–L4）**与**两条独立控制链（Magpie 通用能力控制面 + 宿主/压缩独立配置链）**划分：

```mermaid
flowchart TD
    User(["用户"])

    subgraph L1["L1 · 交互入口层 (GUI Surfaces)"]
        AGY_APP["Antigravity App (主 Agent 原生 GUI)"]
        T3["T3 Code (统一多 Agent 控制面板)"]
        CDX_APP["Codex Desktop (执行 Agent 原生 GUI)"]
    end

    subgraph L2["L2 · 编排与运行时层 (Orchestration & Runtime)"]
        AGY_RT["Antigravity / agy — 主 Agent (规划 · 讨论 · 文档 · 派单 · 验收)"]
        CDX_RT["Codex CLI / Runtime — 执行 Agent (编码 · 重构 · 调试 · 测试)"]
    end

    subgraph L3["L3 · 独立上下文压缩插件层 (独立安装与接入，不经 Magpie)"]
        BC["Billion Context (上行边界：会话历史分层折叠与可逆解压)"]
        RTK["RTK (下行边界：终端输出去噪与失败保留)"]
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
        HOST_CFG["独立配置同步 (Codex 配置 · RTK 配置 · 压缩插件接入)"]
    end

    User --> AGY_APP
    User --> T3
    User --> CDX_APP

    AGY_APP --> AGY_RT
    T3 -- "接入 agy" --> AGY_RT
    T3 -- "接入 codex" --> CDX_RT
    CDX_APP --> CDX_RT

    AGY_RT -- "codex-worker / codex exec (隔离执行)" --> CDX_RT

    AGY_RT -. "独立接入 (按运行时适配)" .-> BC
    CDX_RT -. "独立接入 (按运行时适配)" .-> BC
    BC --> GEMINI
    BC --> GPT

    AGY_RT -. "独立接入 (按运行时适配)" .-> RTK
    CDX_RT -. "独立接入 (按运行时适配)" .-> RTK
    RTK --> WS

    REPO -- "规则 / 自研技能 / 行为基线" --> MAGPIE
    EXT_GH -- "GitHub 链接导入 + auto-update" --> MAGPIE
    MAGPIE -. "分发通用能力 (antigravity / agy)" .-> AGY_RT
    MAGPIE -. "分发通用能力 (codex)" .-> CDX_RT

    REPO --> HOST_CFG
    HOST_CFG -. "同步桌面与子代理开关" .-> CDX_APP
    HOST_CFG -. "同步过滤与保留规则" .-> RTK
    HOST_CFG -. "维护独立接入方案" .-> BC
```

## 层次职责说明

### L1 · 交互入口层（薄壳视图）

三款 GUI 软件仅承担人机交互、并行会话视图与 diff 审阅职责，行为一致性由底层 Runtime 与控制面保证：

- **Antigravity App**：Gemini 主 Agent 的原生桌面端，用于需求分析、方案讨论、文档撰写与编排调度。
- **Codex Desktop**：GPT 执行 Agent 的原生桌面端，用于直接委派原子编码任务与审查工作区改动。
- **T3 Code**：统一多 Agent 控制面板，同时挂载 `antigravity cli`（`agy`）与 `codex cli`（`codex`），提供统一的多线程工作台、Git worktree 隔离与跨 Agent 切换视图。

### L2 · 编排与运行时层（主/执分离）

- **主 Agent（Antigravity / `agy`，Gemini 订阅）**：负责理解问题、规划设计、撰写自包含的执行 Prompt、调用执行 Agent 并在完成后独立检查 `git status`、`git diff` 与验证输出。
- **执行 Agent（Codex CLI / Runtime，GPT 订阅）**：负责具体实现、多文件重构、测试执行、调试与独立代码审查。在 [configs/codex/config.toml](../configs/codex/config.toml) 中关闭嵌套子代理（`agents.enabled = false`、`features.multi_agent_v2 = false`），保持执行链路扁平可控。
- **跨层编排桥**：主 Agent 通过 [skills/codex-worker/SKILL.md](../skills/codex-worker/SKILL.md) 以非交互方式调用 `codex exec`，显式指定 `--sandbox` 权限级别，并通过 stdin 传参、`-o` 输出摘要文件以隔离上下文；并行写入任务需划分互不重叠的文件边界或启用 `--worktree`。

### L3 · 独立上下文压缩插件层（脱离 Magpie 单独管理）

RTK 与 Billion Context 分别把守不同方向的数据流，且由于 Magpie 对两者的封装难以精确接入目标 Agent，本架构明确将它们排除在 Magpie 管理之外，按各 Agent 单独安装、配置与演进：

- **RTK（下行工具出口）**：位于 Agent Runtime 与本地 Shell 之间，通过 Hook 拦截 `git`、测试框架、包管理器、构建工具等高频命令输出，在结果进入上下文之前做确定性去噪与分组压缩，并通过 `[retriever]` 留存失败命令的原始日志。过滤与保留策略由 [configs/rtk/config.toml](../configs/rtk/config.toml) 维护。
- **Billion Context（上行会话出口）**：位于 Agent Runtime 与上游模型之间，通过本地代理与上下文工具（`compress`、`decompress`、`search_context`、`status`）对长会话历史做分层折叠与按需回溯，同时维持高前缀缓存命中率。

### L4 · 模型订阅与执行环境层

- **模型订阅后端**：直接复用个人 Gemini 与 GPT 官方订阅认证。
- **本地工作区**：承载代码仓库、Git Worktrees、本地终端工具链以及按需启用的 MCP Servers。

### 控制面（`harness-sync` + Magpie + 独立宿主配置）

- **`harness-sync`（明文 Git 单一事实源）**：版本化存储架构文档、部署指南、全局规则源码（[rules/AGENTS.md](../rules/AGENTS.md)）、自研技能源码（[skills/](../skills/)）、外部技能链接清单（[skills/list.md](../skills/list.md)）、Magpie 通用能力声明清单（[configs/magpie/manifest.toml](../configs/magpie/manifest.toml)）、宿主配置模板（[configs/codex/config.toml](../configs/codex/config.toml)、[configs/rtk/config.toml](../configs/rtk/config.toml)）与跨平台同步脚本（[scripts/](../scripts/)）。
- **Magpie（通用 Agent 能力中枢）**：负责统一接收与分发通用能力——全局指令（`instructions`）、本地与 GitHub 外部技能（`skill`，并原生追踪 GitHub 更新，无需 Git submodule）、MCP Servers（含 `mcp router`）与 Hooks/Plugins，最终通过 `magpie library sync` 写入 `antigravity`、`agy` 与 `codex`。跨机全量状态与密钥同步可叠加使用 `magpie github`（私有加密库）或 `magpie backup/restore`。
- **独立宿主配置同步**：承接 Magpie 覆盖不到的宿主细项设置（如 Codex Desktop 外观、禁用嵌套子代理与 goal 模式；RTK 的过滤排除规则），通过幂等增量合并脚本同步，保留每台机器独有的本地项。

## 核心架构边界与约束

1. **Magpie 职责边界**：Magpie 仅管理通用 Agent 能力（Rules、Skills、MCP、Hooks/Plugins）与跨机同步，不通过 Magpie 启用或代理 RTK 与 Billion Context。
2. **外部技能去 submodule 化**：上游外部技能仅在 [skills/list.md](../skills/list.md) 与 [configs/magpie/manifest.toml](../configs/magpie/manifest.toml) 中记录 GitHub URL，由 Magpie 直接导入并开启 `skill auto-update` 追踪上游变更。
3. **资产角色定向分发**：全局规则 [rules/AGENTS.md](../rules/AGENTS.md) 同时分发给 `antigravity`、`agy` 与 `codex`；`codex-worker` 仅分发给主 Agent（`antigravity`、`agy`，禁止在 `codex` 侧启用）；`git-commit` 面向执行 Agent（`codex`）。
4. **密钥与本机状态隔离**：本仓库仅保存可公开评审的声明式配置与源码；API Key、OAuth 凭据、本机绝对路径与运行时日志一律留在本机或交由 Magpie 加密同步保管。
5. **上下文压缩冲突控制**：在 Codex 路径接入 Billion Context 时，留意与 [configs/codex/config.toml](../configs/codex/config.toml) 中 `features.context_management = true` 的叠加效果，按实际体验决定保留其一。
6. **验证与验收归主 Agent 负责**：执行 Agent 产出改动后，由主 Agent 通过 `git diff` 与真实命令输出独立验收，单任务自动重试上限为 2 次，失败后由用户介入决策。
