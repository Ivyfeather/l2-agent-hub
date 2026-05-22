# L2 Agent Hub

`l2-agent-hub` 是一个面向 L2/HBL2 开发场景的 agent 技能仓库，公开地址是：

`https://github.com/Ivyfeather/l2-agent-hub`

仓库内容分为三类：

- `agents/`: agent 定义文件
- `prompts/`: 可复用 prompt
- `skills/`: 可安装的技能目录

## Quick Start

默认安装所有技能到 `~/.codex/skills`：

```bash
curl -fsSL https://raw.githubusercontent.com/Ivyfeather/l2-agent-hub/main/install.sh | bash
```

如需查看技能列表、安装指定技能或更改目标目录，可传递对应参数（更多选项见下文 [Install Script](#install-script)）：

```bash
# 例子：只查看列表
curl -fsSL https://raw.githubusercontent.com/Ivyfeather/l2-agent-hub/main/install.sh | bash -s -- --list

# 例子：只安装特定技能到指定客户端
curl -fsSL https://raw.githubusercontent.com/Ivyfeather/l2-agent-hub/main/install.sh | bash -s -- --agent agents --skill autodebug
```

## Install Script

仓库根目录的 [install.sh](/nfs/home/chenxi/Matrix/l2-agent-hub/install.sh) 提供一个零依赖的安装器，支持远程拉取并安装技能，使用纯 `bash + git` 实现。

支持能力：

- 从 `Ivyfeather/l2-agent-hub` 拉取技能并安装
- `--list` 列出可安装技能
- `--skill <name>` 只安装部分技能
- `--agent codex|agents|all` 安装到常见 agent 目录
- `--dir <path>` 安装到自定义目录
- `--source <path>` 从本地 checkout 安装，方便开发调试

如果目标目录里已存在同名技能，安装脚本会先备份为 `*.bak.<timestamp>`，再写入新版本。

## Local Development

从当前仓库直接安装，不经过 GitHub：

```bash
./install.sh --source . --list
./install.sh --source . --skill autodebug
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

# HBL2 Matrix Trace 设计闭环介绍

本文用于对外介绍当前仓库中的 HBL2 Matrix Trace 设计闭环：它解决什么问题、按什么流程运行、由哪些工具和 agent 共同完成，以及使用者如何发起一次闭环。

![HBL2 Matrix Trace 设计闭环](assets/hbl2-matrix-trace-design-loop.svg)

## 1. 目的

HBL2 Matrix Trace 设计闭环的目标，是把一个 HBL2 设计需求从语义描述推进到可验证的实现，并用 TL-Test-New 证明该设计在两个 HBL2 变体上都成立。

这里的“闭环”不是单纯跑一次测试，而是一个受控的迭代过程：

1. 明确 Matrix Access 语义和目标 trace。
2. 先在 HBL2 TL Version 上实现并验证。
3. TL 侧通过后，再把同一语义带到 HBL2 CHI Version。
4. 两个变体都通过 Matrix Scenario 的 Trace Mode 后，才认为设计被接受。
5. 如果失败，则按证据归因、限定修改 owner、review、重建、重跑，直到通过或进入人工决策。

这个流程的核心价值有三点：

- **语义稳定**：Acceptance Trace 一旦确认，不允许为了让失败设计通过而随意修改。
- **责任清晰**：每轮修复只归属于 HBL2 Design、TL-Test-New support、Integration、Environment 或 Human Review 中的一类。
- **验证完整**：TL 侧通过只是进入 CHI Follow-Up 的门槛，最终仍要求 TL 和 CHI 两侧都得到 TL-Test-New Pass。

## 2. 总体结构

当前 `.github` 目录中主要包含：

- **设计闭环层**：由 prompt、agent、skill 和上下文文档组成，用于本地或 agent 环境中的设计实现、评审、运行、失败分析和修复。
- **记录层**：保存设计决策、问答、修复尝试和流程说明。

各层结构如下：

| 层级 | 目标 | 主要文件 |
| --- | --- | --- |
| 设计闭环层 | 处理一个 HBL2 Design Request，完成实现、验证、失败分析和修复 | `.github/prompts/run-design-loop.prompt.md`、`.github/agents/*.agent.md`、`.github/skills/*`、`CONTEXT.md` |
| 记录层 | 保存设计决策、问答、修复尝试和流程说明 | `docs/adr/`、`docs/qna-log.md`、`docs/repair-log.md`、`docs/github-flow.md` |

## 3. 设计闭环流程

一次设计闭环从用户的 Design Request 开始，例如：“支持某类 Matrix Get/Put 行为，并用某个 trace 验证”。主入口是 `.github/prompts/run-design-loop.prompt.md`，默认由 `matrix-design-coordinator` 调度。

### 3.1 Design：确认语义和验收输入

这一阶段会先读取 `CONTEXT.md`，统一术语和边界，然后确认：

- Matrix Access 的目标语义是什么。
- 是否已有目标 trace。
- 是否允许修改 TL-Test-New support。
- 当前设计应先走默认的 TL-First Implementation，还是用户明确指定 CHI-first。

如果没有现成 trace，会使用 `trace-design` skill 生成 Minimal Positive Trace Proposal。该 proposal 只是候选输入，必须经过人工确认后才会成为 Acceptance Trace。

### 3.2 Implement：单 owner 最小修改

每轮修复只选择一个 owner：

- **HBL2 Design**：硬件行为、Matrix Flag 传播、Matrix Request 语义、TL/CHI 协议路径。
- **TL-Test-New support**：trace、config、PortGen、脚本、框架 glue、OpenLLC TestTop 验证适配。
- **Integration**：接口契约不匹配，且无法只在一侧干净修复。
- **Environment**：工具链、构建环境或基础设施问题。
- **Human Review**：证据不足、OpenLLC implementation 可能涉及协议修改、或连续修复仍失败。

默认修复归属是 HBL2 Design。只有出现明确 Framework Evidence，或用户显式允许，才修改 TL-Test-New support。

### 3.3 Review：构建前审查

每次代码变更后先 review，再 build：

- HBL2 代码变更由 `hbl2-matrix-reviewer` 检查 Matrix Access 语义、Matrix Flag 传播、TL/CHI 语义一致性和协议风险。
- TL-Test-New support 变更由 `tltest-support-reviewer` 检查 trace/config 是否稳定、是否削弱验证、PortGen/TestTop 是否只做验证适配。

CRITICAL 级别问题会阻塞后续构建。

### 3.4 Build：从合适阶段重建

HBL2 变更通常从硬件编译开始，并重新生成 test top、Verilator 产物和 TL-Test-New 构建产物。Matrix Trace 的标准构建命令是：

```bash
make coupledL2-test-matrix-trace
make openLLC-test-matrix-trace
```

默认先构建并验证 CoupledL2，也就是 HBL2 TL Version。OpenLLC，也就是 HBL2 CHI Version，在 TL 侧通过后进入 CHI Follow-Up。

### 3.5 Run：运行 active variant 和最终回归

标准运行命令是：

```bash
make run_coupledL2-test-matrix-trace
make run_openLLC-test-matrix-trace
```

阶段性规则：

- TL-First Implementation：先跑 CoupledL2 Matrix Trace。
- CHI Follow-Up：TL 侧通过后再跑 OpenLLC Matrix Trace。
- 最终验收：两侧都必须通过，形成 Minimum Matrix Regression。

并行运行多个独立目标时必须使用不同 `SUFFIX`，避免 `main/build`、`verilated`、`run` 等目录互相覆盖：

```bash
make coupledL2-test-matrix-trace SUFFIX=tl_anchor
make openLLC-test-matrix-trace SUFFIX=chi_followup
make run_coupledL2-test-matrix-trace SUFFIX=tl_anchor
make run_openLLC-test-matrix-trace SUFFIX=chi_followup
```

### 3.6 Analyze：失败归因

失败由 `matrix-failure-analyst` 分类，结论必须是以下之一：

- `HBL2_HARDWARE`
- `TLTEST_FRAMEWORK`
- `INTEGRATION`
- `ENVIRONMENT`
- `NEED_MORE_EVIDENCE`
- `HUMAN_REVIEW`

常见分流规则：

- timeout、response leak、data mismatch、missing response 默认归 HBL2 Design，除非日志或波形证明 TL-Test-New 没有发出预期请求。
- trace 加载、opcode/agentId 映射、配置生成、PortGen 映射、TestTop 适配问题属于 Framework Evidence。
- TL 侧通过后 CHI 侧失败，默认按 CHI-Side Failure 分析。
- 两侧都失败，先查共享 Matrix Access 语义，不急着进入协议特定路径。
- `tltest_v3lt` SIGSEGV/SIGABRT 等程序崩溃，先按软件或集成问题分析，而不是直接归为硬件协议问题。

### 3.7 Waveform Escalation：证据不足时升级

编译、配置、trace 加载和 PortGen 失败通常不需要波形。运行失败时，以下情况需要升级到波形：

- 日志无法定位第一个分歧点。
- 已经修复一次但同一类失败再次出现。

在波形升级后，修改 HBL2 前必须满足 Waveform Evidence Gate：

1. TL-Test-New 发出了预期 Matrix Request。
2. HBL2 收到了请求，并保持 Matrix Flag / Matrix Access 语义。
3. HBL2 产生了缺失、错误或不完整响应。

如果这三点不能成立，应继续收集证据，而不是猜测式改硬件。

### 3.8 Repair and Regress：修复后回归

修复后按 owner 和 active stage 重新构建、运行和归因。

HBL2 TL Version 通过后，如果本轮改动属于 HBL2，需要只 staging 当前修复涉及的 HBL2 文件：

```bash
git -C dut/HBL2 add <paths>
```

随后进入 CHI Follow-Up。最终状态只有两类：

- **PASS**：TL 和 CHI 两个 HBL2 变体都通过 Acceptance Trace。
- **HUMAN_REVIEW**：证据无法归因、OpenLLC implementation 可能需要协议决策、同一根因重试超过限制、或环境无法继续验证。

## 4. Agent 分工

| Agent | 职责 | 可修改范围 |
| --- | --- | --- |
| `matrix-design-coordinator` | 总调度，负责策略、顺序、owner 选择、review 调用、重试和人工决策 | 可协调所有阶段 |
| `hbl2-matrix-implementer` | 实现 HBL2 Matrix Access 行为修复 | HBL2 硬件代码和 HBL2 本地 test top 生成逻辑 |
| `hbl2-matrix-reviewer` | 审查 HBL2 变更的语义、协议和 TL/CHI 对称性 | 只读审查 |
| `tltest-matrix-support` | 修复 trace、config、脚本、PortGen、框架 glue 或 OpenLLC TestTop 适配 | TL-Test-New support 范围 |
| `tltest-support-reviewer` | 审查 support 变更是否削弱验证或破坏 Acceptance Trace | 只读审查 |
| `matrix-failure-analyst` | 根据日志、配置、trace 和波形摘要做失败归因 | 只读分析 |

设计上故意把实现、review、失败分析拆开，避免一个修复轮次同时混入硬件修改、测试绕过和归因猜测。

## 5. 用到的技能和工具

### 5.1 `trace-design`

用于生成和审查 Matrix Trace Mode 输入。它约束 trace 格式、opcode 和 agentId 的合法映射、同地址跨 agent fence 规则，以及 Matrix 地址的读写语义。

校验命令：

```bash
python .github/skills/trace-design/scripts/validate_trace.py <trace> --config <config>
```

trace 基本格式：

```text
OP ADDR_HEX AGENT_ID
```

常用 opcode：

| Opcode | Agent 类型 | 含义 |
| --- | --- | --- |
| `LD` / `ST` / `EV` | `CAgent` | 普通 load/store/evict |
| `IF` | `ULAgent` | instruction fetch |
| `MR` / `CR` / `MW` | `MAgent` | Matrix read / read with modify / write |
| `FE` | 任意 agent | fence，等待前序请求收敛 |

### 5.2 `tl-test-new-skill`

用于理解和执行 TL-Test-New 的构建、配置、运行和排错流程。它覆盖：

- `Makefile` 中的 DUT 编译、verilate、配置生成和 run 目标。
- `configs/*.tltest.ini` 与 `configs/user.tltest.ini` 的组合方式。
- `SUFFIX` 隔离规则。
- `run/tltest_v3lt.log`、`tltest_sqlite3.db`、波形文件等运行产物。

## 6. 使用方法

### 6.1 发起一次设计闭环

向 agent 提供一个 Design Request，至少包含：

- Matrix Access 语义。
- 目标 trace，或足够生成 Trace Proposal 的信息。
- 是否允许修改 TL-Test-New support。

推荐描述模板：

```text
请运行 HBL2 Matrix Trace 设计闭环。

设计语义：
<描述 Matrix Get/Put/Flag/响应语义>

目标 trace：
<已有 trace 路径，或说明需要先生成 Trace Proposal>

修改权限：
默认只允许修改 HBL2 Design；如需要修改 trace/config/PortGen/TestTop，请先给出 Framework Evidence 并请求确认。

验收标准：
coupledL2-test-matrix-trace 和 openLLC-test-matrix-trace 都通过。
```

### 6.2 没有 trace 时的流程

如果没有目标 trace：

1. 使用 `trace-design` 生成 Minimal Positive Trace Proposal。
2. 人工确认 proposal 是否表达了目标语义。
3. 确认后写入 `traces/`。
4. 连接到对应 `configs/*-matrix-trace.tltest.ini`。
5. 用 `validate_trace.py` 校验合法性。
6. 进入 TL-First Implementation。

### 6.3 手动运行 Matrix Trace

完整构建：

```bash
make coupledL2-test-matrix-trace
make openLLC-test-matrix-trace
```

运行：

```bash
make run_coupledL2-test-matrix-trace
make run_openLLC-test-matrix-trace
```

检查日志：

```bash
tail -30 run/tltest_v3lt.log
grep -i "error\|fatal\|assert\|fail" run/tltest_v3lt.log
grep -i "TraceDispatcher\|Trace summary\|scoreboard\|sent\|recv\|pending" run/tltest_v3lt.log
```

### 6.4 查看和维护记录

- `CONTEXT.md`：术语、责任边界和验收规则。
- `docs/github-flow.md`：现有流程简述。
- `docs/qna-log.md`：历史问题和解决方案。
- `docs/repair-log.md`：修复尝试、假设和结果。
- `docs/adr/`：关键架构决策。

建议每次重要修复后记录：

- 修复 owner。
- 当前假设。
- 修改文件。
- 验证命令。
- TL/CHI 结果。
- 新证据和下一步。

## 7. 展示时的一句话总结

这套闭环把“提出 HBL2 Matrix 设计”变成了一个可追踪、可归因、可复验的流程：先用 TL 侧快速证明语义，再把同一语义推进到 CHI 侧，最后用 TL-Test-New 的 Matrix Trace 在两个变体上完成最小回归验收。
