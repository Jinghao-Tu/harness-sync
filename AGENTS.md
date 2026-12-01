1. 本仓库是个人所用的 Harness 工具合集、架构方案与跨平台环境复现同步仓库。
2. AGENTS.md 是本仓库的索引与维护规范。
3. `docs/` 保存顶层架构设计与新机复现文档。
   - [docs/architecture.md](docs/architecture.md) 定义分层架构图、主/执双模型分工（Gemini 规划编排、GPT 代码执行）、Magpie 通用能力控制面边界与独立上下文压缩层（RTK 全入口覆盖、Billion Context 专供 T3 Code 与 CLI）。
   - [docs/deployment.md](docs/deployment.md) 提供 Windows / macOS / Linux 新机安装 AI 软件后的完整复现步骤与验收清单。
   - Antigravity 专用的 agy-fast 通过上游安装器部署到 App、CLI 和 T3 隔离 profile，五个工具的安装、更新、卸载与验收见[部署指南](docs/deployment.md#agy-fast)。
4. [rules/AGENTS.md](rules/AGENTS.md) 是全体 Agent 共用的全局规则，经 Magpie 同步至各工具全局规则目录（如 `~/.gemini/config/GEMINI.md`、`~/.codex/AGENTS.md`）。
5. `configs/` 保存控制面声明清单与宿主配置模板，不含密钥或本机私密状态。
   - [configs/magpie/manifest.toml](configs/magpie/manifest.toml) 声明 Magpie Library 管理的通用 Agent 能力（Rules、本地与 GitHub 外部 Skills、MCP 与 Hooks）及其角色目标绑定与行为基线（不包含 RTK、Billion Context 与 Antigravity 专属插件）；运行 `uv run scripts/sync_magpie.py` 将规则与通用行为基线推送至 Magpie（支持 `--dry-run`）。
   - [configs/antigravity/plugins/codex-delegation/](configs/antigravity/plugins/codex-delegation/) 是 Antigravity 专属规则插件（不经 Magpie、不分发至 Codex），用于明确主 Agent 委派 Codex 的硬边界及对 `agy-fast` / 原生子代理的优先级；运行 `uv run scripts/sync_antigravity_plugins.py` 幂等同步至 `~/.gemini/config/plugins` 与已有 T3 Code 隔离 Antigravity profile（支持 `--dry-run`、`--no-t3` 与自定义目标目录）。
   - [configs/codex/config.toml](configs/codex/config.toml) 是 Codex CLI / Desktop 的全局配置，主要包含关闭嵌套子代理、关闭记忆、开启 goal 模式与 desktop 配置；运行 `uv run scripts/sync_codex_config.py` 增量同步到 `~/.codex/config.toml`（支持 `--dry-run` 与自定义目标路径，缺失项添加，冲突值以仓库为准，表递归合并，数组整体更新，保留目标独有项）。
   - [configs/rtk/config.toml](configs/rtk/config.toml) 是 RTK 的跨平台过滤与失败保留配置（独立管理，不经 Magpie）；运行 `uv run scripts/sync_rtk_config.py` 增量同步到各平台默认配置路径。
6. `bin/` 保存供终端 CLI 与 T3 Code 调用的跨平台 Billion Context 启动包装脚本（无需修改用户 `PATH`）：T3 Code 的 Codex 与 Antigravity Provider 由 `scripts/sync_t3_config.py` 按本仓库实际克隆位置自动写入 `bin/bili-codex` 与 `bin/t3/agy` 显式路径（`bin/t3/agy` 满足 `agy` basename 校验，且禁止将 `bin/t3/` 加入 `PATH` 以免递归）；终端 CLI 按需直接按路径运行 `bin/bili-codex` / `bin/bili-agy`；均支持通过 `BILI_UPSTREAM_PROXY` 可选串联上游代理。
7. `scripts/` 保存跨平台同步与只读验收脚本（通过 `uv run` 执行），包含 `sync_magpie.py`、`sync_codex_config.py`、`sync_rtk_config.py`、`sync_t3_config.py`、`sync_antigravity_plugins.py` 与 `check_env.py`（`--strict` 模式要求全部就绪）。
8. `skills/` 保存个人自研技能与外部技能链接清单，完整清单见 [skills/list.md](skills/list.md)；外部技能不使用 Git submodule，直接由 Magpie 通过 GitHub 链接导入并监控更新。
   - [skills/codex-worker/](skills/codex-worker/) 保存主 Agent 编排 Codex/GPT 执行子任务的技能（优先调用宿主原生跨模型委派工具，如 T3 Code 的 `delegate_work` / `delegate_task`，无原生工具时回退 Codex CLI `codex exec`），经 Magpie 定向分发至 `antigravity` / `agy`（禁止在 Codex 侧启用）。
   - [skills/git-commit/](skills/git-commit/) 保存按需创建原子提交的技能，经 Magpie 定向分发至 `codex`。
9. 技能的 `short_description` 使用中文，`description`、`default_prompt` 和正文使用英文。
10. `AGENTS.md` 与 `skills/list.md` 保持逐项编号、条目下附简短备注的紧凑风格，不增加分类小标题或表格；`docs/` 下的架构与部署文档可使用标题、Mermaid 图表与代码块，保持精炼、不重复已有说明。
11. 修改功能、目录或文件名时，同步维护相关 Markdown 内容与链接，确保与实际状态一致；保留原有文档定位和命名，除非用户明确要求调整。
