# Harness 架构设计方案

本文档定义个人 AI Agent 运行架构、层次边界与配置控制面模型，作为 `harness-sync` 仓库的顶层设计依据。

## 设计目标

1. **单主力原生桌面端直连**：以 Antigravity App 作为唯一日常交互与执行入口，直接复用 Gemini 订阅完成规划、编码、调试、文档与验收，不维护多宿主编排或常驻代理守护进程。
2. **保留 `agy` CLI 服务监控与校验**：`agy` CLI 不作为日常交互入口，仅保留供 Magpie 的 `antigravity-bridge` 插件监控 Antigravity 额度以及 `agy-fast doctor` 执行 `agy validate` 严格校验。
3. **控制面职责单一**：Magpie 专职管理与分发**通用 Agent 能力**（Rules、Skills、MCP、Hooks/Plugins）及额度监控插件（`antigravity-bridge`），并自动追踪外部 GitHub 技能更新；RTK 与 Antigravity 专属的 `agy-fast` 插件均独立安装与接入，避免与 Magpie 耦合。
4. **工具层提效与终端去噪**：通过 `agy-fast` 批量本地操作减少工作区往返，通过 RTK 在原生命令输出进入上下文前剥离噪声并保留失败日志。

## 分层架构图

系统按**运行数据面（L1–L4）**与**两条独立控制链（Magpie 通用能力控制面 + RTK 独立配置链）**划分：

```mermaid
flowchart TD
    User(["用户"])

    subgraph L1["L1 · 交互入口层 (Native Desktop App)"]
        AGY_APP["Antigravity App (原生 GUI · 直连)"]
    end

    subgraph L2["L2 · 运行时与本地工具层 (Runtime & Extensions)"]
        AGY_RT["Antigravity Runtime (规划 · 编码 · 调试 · 文档 · 验收)"]
        AGY_FAST["agy-fast · 本地 MCP 工具与 SessionStart 钩子"]
        AGY_CLI["agy CLI (供 Magpie antigravity-bridge 监控额度与 agy-fast 校验)"]
    end

    subgraph L3["L3 · 独立终端去噪层 (独立安装与接入，不经 Magpie)"]
        RTK["RTK (Antigravity 插件 Hook：终端输出去噪与失败保留)"]
    end

    subgraph L4["L4 · 模型订阅与执行环境层 (Model & Workspace)"]
        GEMINI["Gemini 订阅"]
        WS["本地工作区 (Git · Shell · MCP Servers)"]
    end

    subgraph CP["控制面 · 资产同步与配置管理 (Control Plane)"]
        REPO["harness-sync (明文 Git 单一事实源)"]
        MAGPIE["Magpie Library & Plugins (通用能力中枢 · antigravity-bridge)"]
        EXT_GH["外部 GitHub 技能源 (Magpie 直接导入并追踪更新)"]
        RTK_CFG["独立配置同步 (RTK 过滤与保留规则)"]
    end

    User --> AGY_APP
    AGY_APP --> AGY_RT

    AGY_RT -- "原生直连" --> GEMINI

    AGY_RT --> AGY_FAST
    AGY_FAST -- "搜索、读取、编辑、检查" --> WS

    AGY_RT -- "Antigravity rtk 插件" --> RTK
    RTK --> WS

    REPO -- "规则 / 行为基线" --> MAGPIE
    EXT_GH -- "GitHub 链接导入 + auto-update" --> MAGPIE
    MAGPIE -. "分发通用能力 (antigravity / agy)" .-> AGY_RT
    MAGPIE -. "antigravity-bridge 额度监控" .-> AGY_CLI

    REPO --> RTK_CFG
    RTK_CFG -. "增量同步" .-> RTK
```

## 层次职责说明

### L1 · 交互入口层

- **Antigravity App**：原生桌面端，默认直连运行，承接日常讨论、规划、代码实现、diff 审阅与验收。

### L2 · 运行时与本地工具层

- **Antigravity Runtime（Gemini 订阅）**：直接完成理解需求、检索代码、编辑实现与命令验证。
- **`agy-fast` 插件**：由上游安装器独立部署到 `~/.gemini/config/plugins/agy-fast`（不经 Magpie 分发），提供 `batch_search`、`quick_outline`、`read_slices`、`apply_edits`、`run_checks` 五个批量本地工具与 `SessionStart` 快照钩子。其 `run_checks` 与 `apply_edits(verify)` 在插件内部直接执行并自带精简与溢写机制，不经过 RTK；RTK 仍负责 Antigravity 原生 `run_command` 的输出去噪。部署步骤见[新机部署指南](deployment.md#agy-fast)。
- **辅助 CLI（`agy`）**：不作为日常交互入口，保留用于 Magpie 的 `antigravity-bridge` 插件读取本机登录态并监控 Antigravity 额度，同时供 `agy-fast doctor` 执行 `agy validate` 严格校验；Magpie 分发目标保留 `agy` 以维持配置一致。

### L3 · 独立终端去噪层（脱离 Magpie 单独管理）

- **RTK（下行工具出口）**：位于 Antigravity Runtime 与本地 Shell 之间，通过 Hook 在终端输出进入上下文前剥离噪声，并通过 `[retriever]` 保留失败日志。
  - 通过 `rtk init -g --agent antigravity` 在 `~/.gemini/config/plugins/rtk/` 安装独立插件，与 Magpie 维护的 `GEMINI.md` 零冲突，覆盖 Antigravity App（及共用配置目录的 `agy`）。
  - 过滤与保留策略由 [configs/rtk/config.toml](../configs/rtk/config.toml) 维护。

### L4 · 模型订阅与执行环境层

- **模型订阅后端**：直接复用个人 Gemini 官方订阅认证。
- **本地工作区**：承载代码仓库、本地终端工具链以及按需启用的 MCP Servers。

### 控制面（`harness-sync` + Magpie + 独立配置同步）

- **`harness-sync`（明文 Git 单一事实源）**：版本化存储架构文档、部署指南、全局规则源码（[rules/AGENTS.md](../rules/AGENTS.md)）、外部技能链接清单（[skills/list.md](../skills/list.md)）、Magpie 通用能力声明清单（[configs/magpie/manifest.toml](../configs/magpie/manifest.toml)）、RTK 配置模板（[configs/rtk/config.toml](../configs/rtk/config.toml)）与同步验收脚本（[scripts/](../scripts/)）。
- **Magpie（通用 Agent 能力中枢）**：负责统一接收与分发通用能力——全局指令（`instructions`）、GitHub 外部技能（`skill`，原生追踪更新，无需 Git submodule）、MCP Servers（含 `mcp router`）与 Hooks/Plugins，经 `magpie library sync` 写入 `antigravity` 与 `agy`；同时承载 `antigravity-bridge` 插件监控 Antigravity 额度。跨机全量状态与密钥同步可叠加使用 `magpie github`（私有加密库）或 `magpie backup/restore`。
- **独立配置同步**：承接 Magpie 覆盖不到的 RTK 过滤与失败保留配置，通过幂等增量合并脚本同步，保留每台机器独有的本地项。

## 核心架构边界与约束

1. **Magpie 职责边界**：Magpie 仅管理通用 Agent 能力（Rules、Skills、MCP、Hooks/Plugins，含 `antigravity-bridge` 额度监控）与跨机同步，不通过 Magpie 启用或代理 RTK 与 Antigravity 专属的 `agy-fast` 插件。
2. **外部技能去 submodule 化**：上游外部技能仅在 [skills/list.md](../skills/list.md) 与 [configs/magpie/manifest.toml](../configs/magpie/manifest.toml) 中记录 GitHub URL，由 Magpie 直接导入并开启 `skill auto-update` 追踪上游变更。
3. **资产分发目标一致**：全局规则 [rules/AGENTS.md](../rules/AGENTS.md)、Skills 与 MCP 在 Magpie 中同步绑定 `antigravity` 与 `agy`。
4. **密钥与本机状态隔离**：本仓库仅保存可公开评审的声明式配置与源码；API Key、OAuth 凭据、本机绝对路径与运行时日志一律留在本机或交由 Magpie 加密同步保管。
