# CHI 状态：I / UC / UD / SC

L2 下游是 CHI 协议时，缓存的缓存行状态遵循 CHI 的 Cache State Model（类 MESI 协议）。当前版本只支持 4 种状态。

## 状态对照

| CHI 状态 | 全称 | 含义 | TileLink 对应关系 |
|----------|------|------|-------------------|
| **I** | Invalid | 无权限，数据无效 | N (None) |
| **UC** | Unique Clean | 独占且干净（唯一副本，未修改） | TT/T + not dirty |
| **UD** | Unique Dirty | 独占且脏（唯一副本，已修改） | TT/T + dirty |
| **SC** | Shared Clean | 共享且干净（可能有其他副本） | B (Branch) |

## 关键规则

- TileLink 的 T 状态需要结合 dirty 位拆解为 UC 或 UD
- UC/UD 对应"独占"(Unique)，表示当前 L2 是该缓存行的唯一修改/负责者
- SC 对应"共享"(Shared)，表示可能有其他 peer-cache 也有该数据
- 状态转换由 L2 的目录状态机和 CHI 协议交互共同驱动
