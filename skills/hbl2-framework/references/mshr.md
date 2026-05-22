# MSHR 分配与状态寄存器

MSHR 总数为 16 项，分配策略如下：

| 类别 | 数量 | 用途 |
|------|------|------|
| **共用 MSHR** | 15 项 | TL-A 通道（Acquire/Prefetch）和 TL-B 通道（Probe）/CHI-RXSNP 通道（Snoop）共用 |
| **SNP 专用 MSHR** | 1 项 | TL-B 通道 / CHI-RXSNP 通道**专用** |

## 设计意图

- 预留 1 项专用 MSHR 给 Snoop 请求，确保任何时候来自下游的 Snoop 都不会因为 MSHR 耗尽而被阻塞
- Snoop 请求如果被阻塞可能导致死锁（下游在等待 Snoop 响应，而 L2 没有 MSHR 来处理这个 Snoop）

## MSHR 状态寄存器 (s_* / w_*)

MSHR（定义在 `Common.scala` 中的 `FSMState` 类）使用一组**低有效**状态寄存器来控制子请求的调度与响应等待。

### 调度寄存器 (s_*)

表示 MSHR **需要发起**的子请求（默认 `true`，设为 `false` 时需要执行）：

#### 通用（TL→TL 和 TL→CHI 共用）

| 寄存器 | 说明 |
|--------|------|
| `s_acquire` | 需要向下游（L3/CMN）发起 Acquire 请求，获取数据或权限 |
| `s_pprobe` | 需要向上游（L1）发起 Probe 请求，由 Snoop 请求引起 |
| `s_rprobe` | 需要向上游（L1）发起 Probe 请求，由替换引起 |
| `s_release` | 需要向下游（L3/CMN）发起 Release 请求，写回数据块 |
| `s_probeack` | 需要向下游发出 ProbeAck 响应，响应 L3 来的 Snoop |
| `s_refill` | 需要向上游发出 Grant 响应，完成数据重填并返回给 L1 |
| `s_retry` | 访问目录冲突，需要 MSHR 重新发起请求 |

#### TL→CHI 专用

| 寄存器 | 说明 |
|--------|------|
| `s_cmoresp` | CMO 事务完成时向上游返回响应 |
| `s_cmometaw` | CMO 的 meta 写补偿任务；读 ReleaseBuf 数据后更新目录 |
| `s_rcompack` | 发送读事务的 CompAck；用于读/无数据事务完成后的回复 |
| `s_wcompack` | 发送写事务的 CompAck；用于写回类事务完成后的回复 |
| `s_cbwrdata` | 发送 CBWrData（CHI CopyBack Write Data，将替换/写回数据写回下游） |
| `s_reissue` | 收到 RetryAck + PCrdGrant 后，重新发起同一 CHI 请求 |
| `s_dct` | DCT（Data）：读取 ReleaseBuf 数据并通过 TXDAT 发送 CompData，用于转发 pProbe 获取的 L1 数据 |

这些位主要在 CHI 分支的 MSHR 分配阶段按请求类型初始化，并在对应任务握手完成后复位。

### 等待寄存器 (w_*)

表示 MSHR **需要等待**的响应（默认 `true`，设为 `false` 时需要等待）：

| 寄存器 | 说明 |
|--------|------|
| `w_rprobeackfirst` | 等待替换引起的 ProbeAck 第一个 beat 数据 |
| `w_rprobeacklast` | 等待替换引起的 ProbeAck 最后一个 beat 数据 |
| `w_pprobeackfirst` | 等待 Snoop 引起的 ProbeAck 第一个 beat 数据 |
| `w_pprobeacklast` | 等待 Snoop 引起的 ProbeAck 最后一个 beat 数据 |
| `w_pprobeack` | 等待 Snoop 引起的 ProbeAck 响应 |
| `w_grantfirst` | 等待 Grant 响应的第一个 beat 数据 |
| `w_grantlast` | 等待 Grant 响应的最后一个 beat 数据 |
| `w_grant` | 等待 Grant 响应 |
| `w_releaseack` | 等待 ReleaseAck 响应 |
| `w_replResp` | MSHR 请求在 MainPipe 读目录结果为 miss 时，等待选择替换路的结果 |

### 行为

- MSHR 被分配后，根据请求类型和目录结果设置初始的 s_*/w_* 状态
- 子请求发送完成（握手成功）后，对应的 s_* 复位回 `true`
- 响应收到后，对应的 w_* 复位回 `true`
- 所有 s_* 和 w_* 均为 `true`（即没有需要做的和等的事）时，MSHR 释放
- `will_free` 会在 MSHR 释放的前一拍拉高，释放后 `io_status.valid = false`
