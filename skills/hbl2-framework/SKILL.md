---
name: hbl2-framework
description: "HBL2 项目框架知识：Chisel 开发的 L2 Cache，支持 TileLink→TileLink / TileLink→CHI 双后端协议。用于理解项目结构、构建流程、核心类关系、参数配置、添加新功能。使用场景：编写/修改 L2 Cache 代码、添加新的预取器、理解缓存流水线、配置 L2 参数、调试 TileLink/CHI 协议问题。关键词：CoupledL2, L2 Cache, TileLink, CHI, Chisel, XiangShan, 预取, prefetch, ECC, MSHR, Directory, 切片 slice, Diplomacy, mill, Scala, HBL2, huancun, rocket-chip, MESI, Inclusive, UC, UD, SC, s_acquire, s_refill, s_release, s_reissue, s_rcompack, s_wcompack, s_cbwrdata, s_cmoresp, s_cmometaw, s_dct, w_grant, CompAck, CBWrData, CMO, DCT"
argument-hint: "HBL2 框架相关问题"
---

# HBL2 (High-Bandwidth L2) 项目框架指南

## 重要约束

- **禁止**修改 `rocket-chip/` 仓库（任何文件）
- 如无必要，**不要**修改 `HuanCun/` 仓库（避免不必要的子模块变更）

核心特性：
- **双后端协议**：支持 TileLink→TileLink（tl2tl）与 TileLink→AMBA CHI（tl2chi）两种输出协议
  - tl2chi 需要额外的 CHI 链路层处理（Flit 打包/解包、Credit 管理），State 机更复杂（需处理 CHI 的 CompAck→Comp 等消息对）
  - CHI 缓存行状态参见 [CHI 状态 I/UC/UD/SC](./references/chi-states.md)
- **基于切片（Slice）的并行架构**：L2 按地址低位分 bank，每个 bank 独立流水线
- **可配置预取器**：支持 BOP、Receiver、TP 等预取策略
- **ECC 保护**：Tag 和 Data SRAM 可选 ECC
- **硬件性能监控**：TopDown 分析和 Perf Counter
- L2 Cache 采用**严格包含策略**：DCache 中存在的所有数据块都必须在 L2 Cache 中有一份副本。
## 项目结构

```
HBL2/
├── build.sc                     # Mill 构建定义
├── common.sc                    # 公共构建配置
├── Makefile                     # 便捷构建命令
├── src/main/scala/
│   ├── coupledL2/               # L2 Cache 核心代码
│   │   ├── CoupledL2.scala      # 顶层：CoupledL2Base & HasCoupledL2Parameters
│   │   ├── L2Param.scala        # L2 硬件参数配置 (L2Param case class)
│   │   ├── Common.scala         # 流水线通用数据包 (TaskBundle 等)
│   │   ├── BaseSlice.scala      # Slice 基类，定义内部 IO 接口
│   │   ├── Directory.scala      # Tag 目录查询与状态维护
│   │   ├── DataStorage.scala    # Data SRAM 读写
│   │   ├── MSHRBuffer.scala     # MSHR（Miss Status Holding Register）
│   │   ├── RequestArb.scala     # 请求仲裁器（sinkA/B/C/MSHR 仲裁入流水线）
│   │   ├── SinkMX.scala         # 多路 sink Mux（矩阵模式）
│   │   ├── Prefetcher.scala     # 预取器顶层模块
│   │   ├── prefetch/            # 各种预取策略实现
│   │   ├── tl2tl/               # TL→TL 后端
│   │   │   ├── TL2TLCoupledL2.scala  # TL2TL LazyModule
│   │   │   ├── Slice.scala           # TL2TL Slice 实现
│   │   │   ├── MainPipe.scala        # TL2TL 主流水线
│   │   │   └── ...                   # 其他辅助模块（GrantBuf等）
│   │   ├── tl2chi/              # TL→CHI 后端
│   │   │   ├── TL2CHICoupledL2.scala # TL2CHI LazyModule
│   │   │   ├── Slice.scala           # TL2CHI Slice 实现
│   │   │   ├── MainPipe.scala        # TL2CHI 主流水线
│   │   │   ├── chi/                  # CHI 链路层（REQ/RSP/DAT/SNP）
│   │   │   └── ...                   # 其他辅助模块（GrantBuf等）
│   │   └── utils/               # 工具类（SplittedSRAM, Pipeline 等）
│   └── ...
├── src/test/scala/              # 测试代码（只需关注 TestTop.scala）
│   ├── TestTop.scala            # 主要测试顶层生成器
│   └── chi/
│       └── TestTop.scala        # CHI 模式测试顶层
├── rocket-chip/                 # Rocket Chip 子模块（TileLink, Diplomacy）
├── HuanCun/                     # Huancun 子模块（L3 缓存参考）
├── utility/                     # 通用工具库
└── .github/
    ├── skills/                  # 技能文件（本文件所在目录）
    └── copilot-instructions.md  # Agent 指令
```

## 核心概念

参数系统（`HasCoupledL2Parameters`）、配置类（`L2Param`）、Diplomacy 架构、Slice 架构与流水线阶段均在 [核心概念参考](./references/core-concepts.md) 中详细说明。

## 构建命令

```bash
# 使用 Makefile 快捷命令，测试编译效果
make compile

# 生成 L2+L3+L2 三层级测试顶层（最常用）
make test-top-l2l3l2
```

## 常见开发工作流

### 修改主流水线逻辑

- `tl2tl/MainPipe.scala`：修改 TL→TL 路径
- `tl2chi/MainPipe.scala`：修改 TL→CHI 路径
- 注意：两个 MainPipe 结构相似但**不完全相同**，修改时，如果没有特别指定只在一边修改，需两边同步修改

## 测试

测试生成顶层类（只关注这两个文件，其他测试文件不会用到）：

| 文件 | 说明 |
|------|------|
| `src/test/scala/TestTop.scala` | 生成不同配置的 DUT（L2-only, L2L3, CHI-L2 等） |
| `src/test/scala/chi/TestTop.scala` | CHI 模式专用测试顶层 |
| `src/test/scala/TestTopMatrix.scala` | Matrix 测试顶层（tl2tl，多核/多代理、matrix_data_out） |

## 关键文件速查

| 文件 | 作用 |
|------|------|
| `CoupledL2.scala` | 顶层抽象，`HasCoupledL2Parameters` trait，Diplomacy 节点定义 |
| `L2Param.scala` | 所有可配置参数的 case class |
| `Directory.scala` | Tag 查询、替换状态维护 |
| `DataStorage.scala` | Data SRAM 接口（含 ECC） |
| `MSHRBuffer.scala` | MSHR 管理与分配 |
| `RequestArb.scala` | 多源请求仲裁 |
| `Common.scala` | 流水线 TaskBundle 数据结构 |
| `BaseSlice.scala` | Slice 基类与 L2Module 别名 |
| `Prefetcher.scala` | 预取器顶层调度 |
| `tl2tl/MainPipe.scala` | TL→TL 五级流水线 |
| `tl2chi/MainPipe.scala` | TL→CHI 五级流水线 |

## 参考文件索引

下列文件按需加载，仅当任务涉及相关内容时由 agent 自动读取：

| 文件 | 主题 | 触发场景 |
|------|------|---------|
| `./references/core-concepts.md` | 参数系统、L2Param、Diplomacy、Slice 架构与流水线阶段 | 理解基础架构、查找参数定义、流水线阶段 |
| `./references/chi-states.md` | CHI 状态 I/UC/UD/SC 与 TileLink 对照 | 调试 CHI 协议、理解状态转换 |
| `./references/mshr.md` | MSHR 分配与状态寄存器 | 分析 MSHR 耗尽、Snoop 死锁、理解 s_*/w_* 调度 |
