# 核心概念

## 1. 参数系统（HasCoupledL2Parameters）

`HasCoupledL2Parameters` trait（定义在 `CoupledL2.scala`）是所有 L2 模块的**参数入口**：

```scala
trait HasCoupledL2Parameters {
  val p: Parameters
  def cacheParams: L2Param = p(L2ParamKey)  // L2 主配置
  def enableCHI: Boolean = p(EnableCHI)     // CHI 模式开关
  def enableMatrix: Boolean = p(EnableMatrix) // 矩阵模式开关
  // ... 大量派生参数 (wayBits, setBits, offsetBits, blockBytes 等)
}
```

所有模块通过混入此 trait 获取参数。常见派生参数：
- `wayBits` / `setBits` / `offsetBits`：地址解析
- `beatBytes` / `beatSize`：总线宽度相关
- `mshrsAll` / `idsAll` / `mshrBits`：MSHR 相关

## 2. L2Param 配置类

定义在 `src/main/scala/coupledL2/L2Param.scala`：

```scala
case class L2Param(
  name: String = "L2",
  ways: Int = 8,
  sets: Int = 128,
  blockBytes: Int = 64,
  mshrs: Int = 16,
  channelBytes: MemorySize = MemorySize(32),
  prefetch: Seq[PrefetcherParams] = Nil,
  enableTagECC: Boolean = false,
  enableDataECC: Boolean = false,
  enableCHILog: Boolean = true,
  elaboratedTopDown: Boolean = true,
  enableMCP2: Boolean = true,
  replacement: String = "plru",
  // ...
)
```

## 3. Diplomacy 架构

L2 使用 Rocket Chip 的 **LazyModule / LazyModuleImp** 模式：

- **`CoupledL2Base`**（LazyModule）：定义 Diplomacy 节点（`node: TLAdapterNode`），连接 L1（inner）和 L3/内存（outer）
- **`BaseCoupledL2Imp`**（LazyModuleImp）：实际硬件实现，创建 slices、prefetcher、TopDown monitor 等

## 4. Slice 架构

L2 按地址的低 `bankBits` 位分成 `banks` 个 Slice，每个 Slice 独立包含：
- **Directory**：Tag 查询
- **DataStorage**：Data SRAM 读写
- **MSHRBuffer**：用来保存 MSHR 请求处理流程过程中的数据。每个 MSHR 有一个 ReleaseBuf 和一个 RefillBuf。
- **MainPipe**：主流水线（s1~s5 五级流水）
- **RequestArb**：请求仲裁

每个 Slice 内部流水线阶段：
```
s1: 目录读（Directory read）
s2: 读取 releaseBuf 和 refillBuf
s3: 得到读目录结果，更新目录，进行数据读写（Data SRAM），进行 MSHR 分配
s4: （空级）
s5: 得到读数据；s3~s5 均可以向通道控制器（TileLink / CHI）发请求
```
