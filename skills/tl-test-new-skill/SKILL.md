---
name: tl-test-new-skill
user-invocable: true
description: "用于构建、运行和调试本仓库 TL-Test-New 实验。覆盖 CoupledL2/OpenLLC 测试框架构建、配置生成、运行、结果分析、错误调试。"
applyTo:
  - "**/Makefile"
  - "**/README.md"
  - "**/docs/**"
  - "**/configs/**"
  - "**/main/**"
---

# TL-Test-New 运行与调试技能

该技能用于快速理解 TL-Test-New 仓库中的实验流程。

> 详细的 OpenLLC 构建注意事项见 `openllc-build-notes.md`

## 项目结构简介

- `Makefile`：仓库主入口，控制 DUT 编译、配置生成和运行目标。
- `configs/`：场景配置文件目录，包含 `.tltest.ini` 文件。
- `docs/`：文档目录。
- `scripts/`：运行脚本目录。
- `main/`：TL-Test-New 主体实现代码，包括 Fuzzer、Sequencer、TLAgent、PortGen 等。

## 适用场景

- 需要确认 CoupledL2 或 OpenLLC 的正确构建/运行目标
- 需要理解 `tltest.ini` 如何生成及哪个配置文件决定实验行为
- 需要为新功能或硬件变更设计对应的测试用例
- 需要运行测试
- 需要分析测试结果或调试失败的测试用例
- 需要理清仓库的运行流程与产物

## 知识点

- `Makefile` 包含三类关键阶段：
  - `prepare`：通过 cmake 配置 `BUILD_DPI`、`BUILD_V3` 和 DUT 路径
  - `tltest-config-*`：将 `configs/*` 与 `configs/user.tltest.ini` 组合成 `tltest.ini`
  - `run_*`：复制构建产物到运行目录并执行 `scripts/run_v3lt.sh`
- `run` 目标本身只是轻量封装，最终执行的是 `run/tltest_v3lt`
- 设置 `SUFFIX=<name>` 可将 `main/build`、`verilated`、`run` 等输出目录分别隔离为 `main/build_<name>`、`verilated_<name>`、`run_<name>`，实现 OpenLLC 与 CoupledL2 流程并行执行
- 当需要同时跑多个彼此独立的测试时，每个测试必须使用不同的 `SUFFIX`，避免共享 `main/build`、`verilated` 和 `run` 产物互相覆盖


## 完整开发流程

从 HBL2 硬件代码修改到测试运行的端到端流程：

```
  [修改HBL2代码] → [代码审查] → [HBL2编译(mill)] → [生成Verilog] → [Verilator编译] → [框架编译(cmake)] → [配置生成] → [运行测试] → [结果分析] → [修复(若失败)]
```

每个阶段的关键命令见下节。

## 常用命令

### 环境初始化（首次使用）
```bash
# 初始化子模块
make init
```

### HBL2 端（硬件编译，在仓库根目录执行）
```bash
# 编译 HBL2 Scala 代码（Mill）
make coupledL2-compile
# 或直接在 dut/CoupledL2 下执行
# cd dut/CoupledL2 && make compile

# 生成 Verilog 测试顶层（以 L2L3 和 L2L3L2 为例）
make coupledL2-verilog-test-top-l2l3
make coupledL2-verilog-test-top-l2l3l2

# 清理 HBL2 构建产物
make coupledL2-verilog-clean
```

### TL-Test-New 框架端（在仓库根目录执行）
```bash
# 编译测试框架 + 生成 portgen（CoupledL2 目标）
make tltest-build-all-coupledL2
# 编译测试框架（DPI 模式）
make tltest-build-dpi-coupledL2
# 编译测试框架（V3 模式，仅 Verilator）
make tltest-build-v3-coupledL2

# 生成测试配置（CoupledL2 L2L3 场景）
make tltest-config-coupledL2-test-l2l3
# 生成测试配置（CoupledL2 L2L3L2 场景）
make tltest-config-coupledL2-test-l2l3l2
# 生成测试配置（CoupledL2 Matrix Trace 场景）
make tltest-config-coupledL2-test-matrix-trace
```

### 一键构建目标（HBL2 + Verilog + Verilator + 框架 + 配置）
```bash
# CoupledL2 L2L3 完整构建（含 verilate）
make coupledL2-test-l2l3
# CoupledL2 L2L3L2 完整构建
make coupledL2-test-l2l3l2
# CoupledL2 Matrix Trace 完整构建
make coupledL2-test-matrix-trace
# OpenLLC 构建（对应目标）
make openLLC-test-l2l3
make openLLC-test-l2l3l2
```

### 运行测试
```bash
# 运行 CoupledL2 L2L3 测试
make run_coupledL2-test-l2l3

# 运行 CoupledL2 L2L3L2 测试
make run_coupledL2-test-l2l3l2

# 运行 CoupledL2 Matrix Trace 测试
make run_coupledL2-test-matrix-trace

# 并行运行多个独立测试（使用不同 SUFFIX 隔离产物）
make coupledL2-test-l2l3 SUFFIX=l2l3 && make coupledL2-test-l2l3l2 SUFFIX=l2l3l2
make run_coupledL2-test-l2l3 SUFFIX=l2l3 && make run_coupledL2-test-l2l3l2 SUFFIX=l2l3l2
```

### 手动运行（绕开 Makefile，直接执行）
```bash
# 手动运行 tltest_v3lt（需要先确保 build 目录下产物完整）
cd run && ./tltest_v3lt
# 或通过脚本
bash scripts/run_v3lt.sh ./run

# 指定线程数
THREADS=4 make run_coupledL2-test-l2l3
```

### 清理
```bash
# 清理 Verilator 生成产物
make coupledL2-verilate-clean

# 清理 CMake 构建产物
make tltest-clean
```

## 测试运行流程详解

### 运行阶段

1. **配置合并**：`configs/user.tltest.ini` + `configs/coupledL2-test-l2l3.tltest.ini` → `main/build/tltest.ini`
2. **产物复制**：`main/build/tltest_v3lt`、`tltest_portgen.so`、`tltest.ini` → `run/`
3. **启动测试**：执行 `scripts/run_v3lt.sh ./run`，该脚本在 `run/` 目录下运行 `./tltest_v3lt`
4. **产物输出**：
   - `run/tltest_v3lt.log` — 主运行日志
   - `run/tltest_sqlite3.db` — ChiselDB 数据库（若启用）
   - `run/*.fst` — 波形文件（若 `trace-fst` 选项启用）

### SUFFIX 隔离

设置 `SUFFIX=<name>` 可对关键目录进行隔离，避免多个测试的产物互相覆盖：
- `main/build` → `main/build_<name>`
- `verilated` → `verilated_<name>`
- `run` → `run_<name>`

典型并行用法：
```bash
# 终端 1
make coupledL2-test-l2l3 SUFFIX=test1 && make run_coupledL2-test-l2l3 SUFFIX=test1

# 终端 2
make coupledL2-test-matrix-trace SUFFIX=test2 && make run_coupledL2-test-matrix-trace SUFFIX=test2
```

## 测试结果分析

### 关键检查点

1. **编译是否通过**
   - HBL2 mill 编译：检查 `mill -i CoupledL2.compile` 退出码
   - Verilog 生成：检查 `build/TestTop.sv` 是否生成
   - Verilator 编译：检查 `--cc --build` 退出码
   - CMake 构建：检查 `make -C main/build` 退出码

2. **运行是否正常结束**
   - 检查 `run/tltest_v3lt.log` 末尾是否有正常退出信息
   - 检查进程退出码是否为 0

3. **Scoreboard 检查**（内存一致性验证）
   - 日志中查找 `scoreboard` 相关输出
   - 确认 `sent{R/W/E}` 与 `recv{R/W/E}` 计数匹配
   - 确认 `pending_entries` 最终为 0

4. **常见失败模式**

   | 症状 | 可能原因 | 归属 |
   |------|---------|------|
   | mill 编译失败（Scala 类型错误） | HBL2 代码 bug、参数类型不匹配 | HBL2 |
   | Verilog 生成失败 | TestTop 配置错误、Diplomacy 连线问题 | HBL2 或 INTEGRATION |
   | Verilator --cc 失败 | SystemVerilog 语法错误、缺失模块 | HBL2 |
   | CMake 编译失败 | 框架代码 bug、头文件缺失、ABI 不兼容 | TLTEST |
   | 运行时 SIGSEGV / SIGABRT | 空指针、数组越界、DPI 接口不匹配 | INTEGRATION |
   | Scoreboard pending_entries > 0 | L2 漏发响应、协议死锁、MSHR 泄漏 | HBL2 |
   | 测试超时（timeout） | 协议死锁、Agent 卡住、L2 不响应 | HBL2 |
   | ld/st 数据不匹配 | Cache 数据一致性错误 | HBL2 |

5. **日志分析命令**
   ```bash
   # 查看运行结果概要
   tail -30 run/tltest_v3lt.log

   # 搜索错误
   grep -i "error\|fatal\|assert\|FAIL" run/tltest_v3lt.log

   # 搜索 scoreboard 统计
   grep -i "scoreboard\|sent\|recv\|pending" run/tltest_v3lt.log
   ```

## Trace 模式
- trace 场景由 `.tltest.ini` 中的 `trace.enable = 1` 和 `trace.filepath` 控制
- Trace 模式内容已放到本技能目录下的参考文件：`.github/skills/tl-test-new-skill/references/trace-mode.md`。
- 生成或审查矩阵 trace 时使用 `.github/skills/trace-design/SKILL.md`，它定义 opcode/agentId/fence 合法性和最小正向 trace 约束。
