# Skill List

1. [Supervisor](https://github.com/HKUSTDial/Supervisor-Skills)

   - 外部技能源，在 Magpie 中通过 GitHub 链接导入并自动追踪更新。
   - 可由 Magpie 分发为全局技能，或按项目选用。

2. [Superpowers](https://github.com/obra/superpowers)

   - 外部技能源，在 Magpie 中通过 GitHub 链接导入并自动追踪更新。
   - 经 Magpie 分发至 `antigravity`、`agy` 与 `codex`。

3. [zhihu-fetcher](https://github.com/handsomestWei/zhihu-fetch-skill)

   - 外部技能源，在 Magpie 中通过 GitHub 链接导入并自动追踪更新。
   - 经 Magpie 分发至 `antigravity`、`agy` 与 `codex`。

4. [codex-ppt-skill](https://github.com/ningzimu/codex-ppt-skill)

   - 按需作为项目 skill 安装。

5. [image-to-editable-ppt-skill](https://github.com/ningzimu/image-to-editable-ppt-skill)

   - 按需作为项目 skill 安装，搭配 codex-ppt-skill 使用。
   - 需要飞桨 OCR API key。

6. [awesome-gpt-image-2](https://github.com/freestylefly/awesome-gpt-image-2)

   - 按需作为项目 skill 安装。

7. [git-commit](git-commit/SKILL.md)

   - 自研技能，按需创建符合 Conventional Commits 规范的原子提交。
   - 面向执行 Agent（`codex`），经 Magpie 分发至 `~/.codex/skills/git-commit/`。

8. [codex-worker](codex-worker/SKILL.md)

   - 自研技能，指导主 Agent 编排 Codex/GPT（`gpt-6.2-sol` / `gpt-6.2-astra`）作为隔离的执行 Agent 完成任务；在 T3 Code 等提供原生跨模型委派工具的宿主优先调用原生工具（如 `delegate_work` / `delegate_task`），在 Antigravity App / 独立 `agy` 回退至 Codex CLI（`codex exec`）。
   - 仅面向主 Agent（`antigravity`、`agy`），经 Magpie 分发至 `~/.gemini/config/skills/codex-worker/`，禁止在 Codex 侧启用。
