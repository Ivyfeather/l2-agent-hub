---
name: conventional-commit
description: '根据 git staged 的代码变更，自动生成符合 Conventional Commits 规范的英文 commit message 并提交。适用于已完成 git add 后的提交流程。Use when: commit, 提交, conventional commit, git commit, staged changes.'
---

# 约定式提交技能

根据已暂存（`git add`）的代码变更，自动生成符合 [Conventional Commits v1.0.0](https://www.conventionalcommits.org/zh-hans/v1.0.0/) 规范的英文 commit message 并执行 `git commit`。

## 前置条件

- 用户已经完成了 `git add`，暂存区中有待提交的变更
- 工作目录位于 git 仓库中

## 流程

### 1. 获取暂存区变更

运行以下命令获取暂存区的 diff：

```bash
git diff --cached --stat      # 查看变更概览（文件列表和增删行数）
git diff --cached             # 查看详细变更内容
```

如果 `git diff --cached` 为空，说明暂存区没有变更，提示用户先执行 `git add`。

### 2. 分析变更内容

根据 diff 内容判断：

1. **检测独立功能点数量** —— 仔细阅读 diff，判断暂存的变更是否包含**两个及以上互不相关的独立功能点**（例如：同时修改了 fuzzer 逻辑和修复了 config 解析 bug，或者同时添加了新特性 A 和新特性 B）。独立功能点的判断依据：
   - 变更涉及不同的模块/目录，且逻辑上无依赖关系
   - 变更的目的明显不同（一个新增功能，另一个修复 bug）
   - 变更可以各自独立编译和测试

   **如果检测到两个及以上的独立功能点**，使用 `vscode_askQuestions` 工具弹出询问窗口，告知用户检测到多个独立变更，并提供以下选项：
   - **拆分提交（推荐）**：逐个功能点分别生成 commit message 并依次提交
   - **合并提交**：将所有变更合并为一个 commit message 一次性提交

   等待用户选择后再继续后续流程。

2. **变更类型（type）**—— 从以下类型中选择最匹配的一个：

   | 类型 | 说明 |
   |------|------|
   | `feat` | 新功能 |
   | `fix` | 修复 bug |
   | `docs` | 仅文档变更 |
   | `style` | 代码格式调整（不影响逻辑），如空格、缩进、空行等 |
   | `refactor` | 重构代码（既不修复 bug 也不添加功能） |
   | `perf` | 性能优化 |
   | `test` | 添加或修改测试 |
   | `build` | 构建系统或外部依赖变更 |
   | `ci` | CI 配置文件和脚本变更 |
   | `chore` | 其他不修改 src 或 test 文件的杂项变更 |
   | `revert` | 回滚之前的提交 |

3. **范围（scope）**（可选）—— 根据变更涉及的模块/目录确定，如 `fuzzer`, `config`, `trace`, `dut`, `build` 等。用简短名词表示。

4. **是否破坏性变更（breaking change）**—— 如果删除了公共 API、改变了接口签名、修改了配置格式等，在 type 后加 `!` 并在 footer 中添加 `BREAKING CHANGE:` 说明。

5. **描述（description）**—— 用英文写一句简洁的总结，祈使句，首字母小写，不加句号。**用词尽量精简但准确**：避免冗余修饰词（如 `add support for` → `add`，`fix the issue of` → `fix`），用最少的词表达变更意图。如果能用一个词说清就不要用两个词。

6. **正文（body）**（可选）—— 如果变更较复杂，在空行后补充说明动机、对比之前的行为等。**同样遵循精简原则**：只写必要信息，删除不影响理解的修饰语。

7. **脚注（footer）**（可选）—— 如关联 issue 编号、破坏性变更说明等。

### 3. 组装 Commit Message

按以下格式组装：

```
<type>[optional scope][!]: <description>

[optional body]

[optional footer(s)]
```

**格式要求：**
- 标题行（第一行）不超过 72 个字符
- 正文每行不超过 100 个字符
- 标题与正文之间空一行
- type 全小写
- description 首字母小写，结尾不加标点
- 英文撰写
- 用词精简、准确


### 4. 执行提交

使用 `mcp_gitkraken_git_add_or_commit` 工具或在终端中执行：

```bash
git commit -m "<title line>" -m "<body>" -m "<footer>"
```

如果 message 只有标题行（无 body/footer），则：

```bash
git commit -m "<title line>"
```

### 5. 确认结果

运行 `git log -1 --oneline` 确认提交成功，并将结果展示给用户。

## 注意事项

- **用词精简但准确**：commit message 的每一行都应以最少的词传达完整信息。避免 `the`、`a`、`of`、`that` 等虚词堆砌，避免 `add support for`、`fix the issue of`、`implement the functionality of` 等冗余表达。直接说 `add X`、`fix Y`、`implement Z`。但精简不等于含糊——如果省略某个词会导致歧义，必须保留。
- **一个提交只做一件事**：如果 staged 的变更包含多个不相关的修改，必须使用 `vscode_askQuestions` 工具弹出询问窗口，告知用户检测到的独立功能点，并让用户决定是否拆分提交。**不要自行决定合并提交**。
- **不要猜测**：如果无法从 diff 中明确判断变更类型，向用户确认。
- **尊重用户意图**：如果用户已经给出了 commit message 的草稿或关键词，在此基础上规范化，而不是完全重写。
- **拆分提交时**：逐个功能点执行 `git reset HEAD` 取消暂存其余文件，仅保留当前功能点的文件后提交，然后再暂存下一个功能点的文件继续提交。
