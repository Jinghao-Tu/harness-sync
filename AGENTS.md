1. 本仓库是个人所用的 Harness 工具合集、架构方案与跨平台环境复现同步仓库。
2. AGENTS.md 是本仓库的索引与维护规范。
3. `docs/` 保存顶层架构设计与新机复现文档。
   - [docs/architecture.md](docs/architecture.md) 定义分层架构图、Antigravity App 单主力运行形态、Magpie 通用能力控制面（含复用本机 `agy` CLI 的 `antigravity-bridge` 额度监控插件）与独立终端去噪层（RTK）。
   - [docs/deployment.md](docs/deployment.md) 提供 Windows / macOS / Linux 新机安装 AI 软件后的完整复现步骤与验收清单。
   - Antigravity 专用的 `agy-fast` 通过上游安装器部署到 `~/.gemini/config/plugins/agy-fast`，五个工具的安装、更新、卸载与验收见[部署指南](docs/deployment.md#agy-fast)。
4. [rules/AGENTS.md](rules/AGENTS.md) 是全局规则源码，经 Magpie 同步至 Antigravity 全局规则目录（`~/.gemini/config/GEMINI.md`）。
5. `configs/` 保存控制面声明清单与宿主配置模板，不含密钥或本机私密状态。
   - [configs/magpie/manifest.toml](configs/magpie/manifest.toml) 声明 Magpie Library 管理的通用 Agent 能力（Rules、GitHub 外部 Skills、MCP 与 Hooks）及其目标绑定与行为基线（不包含 RTK 与 `agy-fast`）；运行 `uv run scripts/sync_magpie.py` 将规则与通用行为基线推送至 Magpie（支持 `--dry-run`）。
   - [configs/rtk/config.toml](configs/rtk/config.toml) 是 RTK 的跨平台过滤与失败保留配置（独立管理，不经 Magpie）；运行 `uv run scripts/sync_rtk_config.py` 增量同步到各平台默认配置路径。
6. `scripts/` 保存跨平台同步与只读验收脚本（通过 `uv run` 执行），包含 `sync_magpie.py`、`sync_rtk_config.py` 与 `check_env.py`（`--strict` 模式要求全部就绪）。
7. `skills/` 保存外部技能链接清单 [skills/list.md](skills/list.md)；外部技能不使用 Git submodule，直接由 Magpie 通过 GitHub 链接导入并监控更新。
8. 技能的 `short_description` 使用中文，`description`、`default_prompt` 和正文使用英文。
9. `AGENTS.md` 与 `skills/list.md` 保持逐项编号、条目下附简短备注的紧凑风格，不增加分类小标题或表格；`docs/` 下的架构与部署文档可使用标题、Mermaid 图表与代码块，保持精炼、不重复已有说明。
10. 修改功能、目录或文件名时，同步维护相关 Markdown 内容与链接，确保与实际状态一致；保留原有文档定位和命名，除非用户明确要求调整。
