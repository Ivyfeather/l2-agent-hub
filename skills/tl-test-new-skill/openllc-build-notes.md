# OpenLLC Build Notes

## 关键原则
- **永远不要修改 `build/` 目录中的生成文件**（如 chisel_db.cpp），这些是 Chisel 生成的产物
- 所有问题应在 Chisel 源码层面修复，然后重新生成 Verilog
- **编译出过错误后，必须 clean 再重新 make**（`make openLLC-verilog-clean`）

## 已修复问题 (2026-05-13)

### 1. L2Prefetch DPI 缺失导致链接失败
- **现象**: OpenLLC Verilog 包含 27 个 `L2Prefetch*_rolling_0_write` DPI 调用，但 `chisel_db.cpp` 中没有实现，链接失败
- **根因**: `L2ParamKey.enableRollingDB` 在 `TestTopMatrix.scala` config 中设为 `enableChiselDB_`（默认 false），但 L2Prefetch 的 RollingDB 不受此开关控制，仍会生成 DPI
- **修复**: 将 `L2ParamKey.enableRollingDB` 硬编码为 `false`（`TestTopMatrix.scala:402`）
- **验证**: clean + 重新生成 Verilog 后，build 目录中不再有 `L2Prefetch*.v` 文件

### 2. portgen AmeIndex 不匹配
- **现象**: `portgen_static.cpp:164` 引用已废弃的 `a_bits_user_AmeIndex`，Verilog 中信号已重命名为 `user_matrix`
- **修复**: 在 `main/PortGen/portgen_static.cpp` 中移除旧行

### 3. portgen_static.cpp 需要同步更新
- 注意 `main/PortGen/portgen_static.cpp` 中若有字段重命名，需同步修改，否则 portgen 编译失败

## 测试结果
- OpenLLC matrix-trace 测试: 运行到 ~40298 cycle 触发 `ResponseBuf Leak(id: 0)` 断言
- 来源: `ResponseUnit.scala:360`，`bufferTimer_0 > 16'h4E1F`（buffer 停留超过 20000 cycle）
- 分类: **HBL2_HARDWARE** — OpenLLC 硬件 response buffer 泄漏问题

## 完整构建流程（OpenLLC matrix-trace）
```bash
# 1. Clean（如有编译错误）
make openLLC-verilog-clean

# 2. 编译 Scala
make openLLC-compile

# 3. 生成 Verilog
make openLLC-verilog-test-top-matrix

# 4. Verilator 编译
make openLLC-verilate

# 5. 框架编译
make tltest-build-all-openLLC

# 6. 运行测试
make run_openLLC-test-matrix-trace
```
