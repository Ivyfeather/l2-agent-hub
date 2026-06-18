# L2 Agent Hub

`l2-agent-hub` 是一个面向 L2/HBL2 开发场景的 agent 技能仓库，公开地址是：

`https://github.com/Ivyfeather/l2-agent-hub`

仓库内容分为以下几类：

- `agents/`: agent 定义文件
- `prompts/`: 可复用 prompt
- `skills/`: 可安装的技能目录
- `AGENTS.template.md`: 安装到目标仓库的 Codex 入口指令模板

## Quick Start

推荐给 Codex 使用时开启 `--codex`，它会复制 `.github` 资产、`CONTEXT.md`、
根目录 `AGENTS.md` 和根目录 `skills/` 镜像：

```bash
./install.sh install ~/Matrix/tl-test-new --codex
```

只安装通用 agent 资产到目标仓库的 `.github` 目录：

```bash
./install.sh install ~/Matrix/tl-test-new
```

从目标仓库的 `.github` 目录反向同步回当前仓库：

```bash
./install.sh pull ~/Matrix/tl-test-new
```

## Install Script

仓库根目录的 [install.sh](install.sh) 提供一个本地复制安装器，使用 `bash + rsync` 实现。

支持能力：

- `install`：复制 `agents/`、`prompts/`、`skills/` 到目标的 `.github/` 下，并复制 `CONTEXT.md` 到目标根目录
- `pull`：从目标 `.github/agents`、`.github/prompts`、`.github/skills` 和目标 `CONTEXT.md` 反向复制回当前仓库
- `--codex`：安装 Codex 入口资产，把 `AGENTS.template.md` 写为目标 `AGENTS.md`，并把 `skills/` 镜像到目标根目录
- `--list`：列出当前仓库包含的 skills 和 role agents
- `--target <path>`：显式指定目标仓库根目录或 `.github` 目录
- `--dry-run`：查看将要复制的文件
- `--delete`：删除目标中源目录不存在的文件，使两侧保持一致

默认不会删除目标中多余文件；需要严格同步时显式加 `--delete`。
如果使用 `--codex` 且目标仓库已有 `AGENTS.md`，安装脚本不会覆盖它，而是写入
`AGENTS.l2-agent-hub.md`，由使用者手动合并。
真实安装时会检查当前 `python3` 环境是否能 import `pylibfst`；如果不能，会提示是否通过 `pip install pylibfst` 安装。

## Local Development

常用命令：

```bash
./install.sh --list
./install.sh install ~/Matrix/tl-test-new --codex
./install.sh install ~/Matrix/tl-test-new
./install.sh install ~/Matrix/tl-test-new --delete
./install.sh pull ~/Matrix/tl-test-new
./install.sh pull ~/Matrix/tl-test-new/.github --dry-run
```

## Skill List

当前仓库包含以下技能：

- `autodebug`
- `fst-mcp`
- `conventional-commit`
- `hbl2-framework`
- `roll-the-dice`
- `tl-test-new-skill`
- `trace-design`

可通过 `install.sh --list` 查看带描述的完整列表。

## Codex Adaptation

这个仓库把 agentic coding 指令按层拆开：

| 层 | 文件 | 用途 |
| --- | --- | --- |
| Codex 入口 | `AGENTS.template.md` | 安装为目标仓库 `AGENTS.md`，告诉 Codex 先读什么、默认流程、禁止事项和验证命令 |
| 一次任务入口 | `prompts/run-design-loop.prompt.md` | 发起一次 HBL2 Matrix Trace 设计闭环 |
| 角色 prompt | `agents/*.agent.md` | 多 agent 场景中每个 agent 的初始 prompt，定义职责、可改范围、停止条件和输出格式 |
| 可复用技能 | `skills/*/SKILL.md` | 领域知识、命令、脚本、诊断流程和参考资料 |
| 领域上下文 | `CONTEXT.md` | 统一术语、验收规则、owner 分流和语义边界 |

推荐做法：

- `agent.md` 保持“角色契约”：身份、owner 边界、输出格式、停止条件。
- `skill` 承载可复用知识：HBL2 架构、TL-Test-New build/run/debug、trace 规则、FST/autodebug 工具。
- `AGENTS.md` 作为 Codex 根入口：把长期 repo 规则和默认 Matrix workflow 固定下来。
- 如果运行环境不支持真正的 subagent，Codex 应直接读取对应 `agents/*.agent.md`，在当前会话中模拟该角色。

## HBL2 Matrix Trace Design Loop

完整流程说明见 [docs/hbl2-matrix-design-loop.md](docs/hbl2-matrix-design-loop.md)。

快速入口：

- 任务入口 prompt：`prompts/run-design-loop.prompt.md`
- 默认 coordinator：`agents/matrix-design-coordinator.agent.md`
- Codex 安装入口：`AGENTS.template.md`
- 领域上下文：`CONTEXT.md`
