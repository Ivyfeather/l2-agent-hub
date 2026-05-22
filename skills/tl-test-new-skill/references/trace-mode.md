# TL-Test-New Trace 模式参考

此文件是 `tl-test-new-skill` 的 trace 使用参考，包含 trace 配置、文件格式、运行与排错要点。

## 1. Trace 模式概述

Trace 模式用于按固定序列驱动 CAgent、ULAgent、MAgent，适合复现、回归验证和最小化调试。

当前实现要点：

- 仅支持 `TRACE_WITH_FENCE`
- 支持操作：`LD`, `IF`, `MR`, `CR`, `ST`, `MW`, `EV`, `FE`
- trace 里的 `agentId` 不是 deviceId，而是按 agent 类型分段后的编号；同一类型的 agent 在 trace 中使用连续的编号区间
- `core.tl_c`、`core.tl_ul`、`core.tl_m` 决定每一类 agent 的数量，`TLSequencer` / `TraceDispatcher` 会按类型把编号分段后再映射到具体实例

## 2. Opcode 约定

- `LD`：load
- `ST`：store
- `IF`：instruction fetch
- `MR`：A/B Matrix Read
- `MW`：Matrix Write
- `CR`：C Matrix Read
- `EV`：Evict
- `FE`：fence

Opcode 和 agent 类型的对应关系如下：

- `LD`、`ST`、`EV` 只能由 `CAgent` 发出
- `IF` 只能由 `ULAgent` 发出
- `MR`、`CR`、`MW` 只能由 `MAgent` 发出
- `FE` 不对应具体请求，主要用于在 trace 中人为插入屏障，等待此前请求全部收到响应后再继续后续请求

写 trace 时要确保 opcode 和 agentId 类型一致，也就是：

- `CAgent` 的 trace 条目只能写 `LD` / `ST` / `EV`
- `ULAgent` 的 trace 条目只能写 `IF`
- `MAgent` 的 trace 条目只能写 `MR` / `CR` / `MW`

如果把 opcode 写到了错误类型的 agentId 上，`TraceDispatcher` 会按对应实现跳过、拒绝或报错，具体表现取决于当前 agent 的接口支持情况。

## 3. 关键配置

Trace 相关配置位于 `tltest.ini` 中：

- `[tltest.sequence]`
  - `mode.N = TRACE_WITH_FENCE`
- `[tltest.fuzzer]`
  - `trace.enable = 1`
  - `trace.filepath = <path_to_trace_file>`

## 4. Trace 文件格式

每行一个操作，格式为：

```
OP ADDR_HEX AGENT_ID
```

- `OP`：`LD` / `IF` / `MR` / `CR` / `ST` / `MW` / `EV` / `FE`
- `ADDR_HEX`：16 进制地址，例如 `0x00000100`
- `AGENT_ID`：逻辑 agent 编号

trace 的 `agentId` 规则按类型分段：

- `0 ... core.tl_c - 1`：CAgent
- `core.tl_c ... core.tl_c + core.tl_ul - 1`：ULAgent
- `core.tl_c + core.tl_ul ... core.tl_c + core.tl_ul + core.tl_m - 1`：MAgent

也就是说：

- 对 CoupledL2 的常见配置，trace 里通常先写 `CAgent`，再写 `ULAgent`
- 对 openLLC 的 matrix 配置，trace 里会在 `CAgent` 和 `ULAgent` 之后继续使用 `MAgent`
- 这里的编号和 `TLSequencer` 初始化时打印的 `deviceId` 不是一回事，trace 只关心类型分桶后的 `agentId`

建议：

- 地址按 64B 对齐
- 使用 `FE` 将阶段性请求切分，等待前序请求收敛

## 5. 常用 trace 文件

当前仓库中的 trace 文件位于 `traces/`：

- `traces/coupledL2-test-trace.ops`
- `traces/coupledL2-test-trace-regress.ops`
- `traces/openLLC-test-trace.ops`
- `traces/openLLC-test-trace-regress.ops`

对应配置文件在 `configs/` 下，`trace.filepath` 已同步为 `../traces/*.ops`。

## 6. 运行与排错

Trace 运行时关键检查点：

- `trace.enable = 1`
- `trace.filepath` 指向有效的 `traces/*.ops`
- `mode.N` 为 `TRACE_WITH_FENCE`
- `run/tltest_v3lt.log` 中包含 `TraceDispatcher` 加载条目
- 结束时输出 summary，例如 `sent{R/W/E}=... recv{R/W/E}=... pending_entries=0`

常见问题：

- 没有 summary：可能是 trace 未消费完、路径不对或 trace 没生效
- `EV` 未真正发出：ULAgent/MAgent 的 `EV` 只会被跳过并打印提示，这是设计行为
