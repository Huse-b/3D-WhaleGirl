# 修复与优化方案（Claude 制定，2026-12-04）

## 现状判断

- 窗口、输入桥接、启动保护已有原生测试覆盖，基础稳定。
- 已登记未处理缺陷：点击穿透后模型"卡死"。迁移时按当时要求搁置，现在纳入修复。
- `scripts/main.gd` 中有可疑点（待 Codex 用证据确认，不是结论）：
  1. 穿透开启时窗口收不到鼠标释放事件，`drag_window` / `rotate_model` 保持为 true，恢复可点击后窗口或模型被"粘住"，表现为卡死。
  2. 穿透由按钮触发，若穿透期间输入助手断连，`_process` 会强制关闭穿透，但没有重置拖拽状态。
  3. 暂停与穿透仅靠托盘和热键恢复，需确认热键冲突时的提示路径。
- 模型无骨骼、无动画，两个连通部分，无法做敲击动作。这是项目最大缺口。
- 开发环境没有 Blender（`tools/prepare_model.py` 依赖 `bpy`），Python 有 numpy 和 Pillow，无 trimesh、pygltflib。

## 任务

### T1 点击穿透卡死（Codex，高优先级）
- 先复现并取证：用 `--report` 诊断或原生脚本在穿透开关前后抓取 `drag_window`、`rotate_model`、窗口位置、帧计数。
- 找到根因后写失败测试，再修复，再验证。
- 验收：穿透开→关、托盘恢复、热键恢复、助手断连四种路径后，窗口不再被粘住，模型可旋转，帧仍在更新。`focus_guard_test.py` 与 `native_smoke.py` 通过。

### T2 代码审查与加固（Codex）
- 审查 `scripts/`、`bridge/`：输入状态机边界、UDP 报文校验、钩子卸载、进程退出清理、托盘与热键失败路径。
- 只修复有证据的缺陷，每项附复现或测试。无证据的怀疑写入 handoff，不改代码。
- 验收：全部现有测试通过，无新增无界内存增长。

### T3 模型审计与切分（CodeBuddy）
- 找 Blender（常见安装路径、PATH、Steam）。找到则用 Blender 后台脚本；找不到则用 Python + numpy 直接处理 GLB，不要擅自安装大型软件，需要时在 handoff 提出。
- 审计 `assets/whale.glb`：连通部分、顶点分组、手臂与键盘的几何位置，输出 `reports/model/audit.md`。
- 产出 `modeling/` 下的可复现脚本，把键盘、左臂、右臂、头发、躯干切分为独立网格节点，输出 `assets/whale_rig_stage1.glb`，不覆盖 `assets/whale.glb`。
- 验收：新 GLB 可被 Godot 4.7.2 加载，三角面数不超过 130,000，贴图完整，节点命名固定（见下）。

### T4 骨骼与动画数据（CodeBuddy，依赖 T3）
- 先做简化骨骼：根、脊柱、头、左右上臂、前臂、手。手指权重作为第二阶段。
- 动画：`idle`、`tap_left`、`tap_right`、`tap_both`、`blink`（若无面部形变则只记录不做）。动画不得用整体平移代替手臂运动。
- 产出 `assets/whale_rig_stage2.glb` 和 `reports/model/rig.md`。
- 验收：Godot 中 `AnimationPlayer` 能列出以上动画名；弯曲时无明显网格拉伸（附正面与侧面预览截图）。

### T5 接入动画（Codex，依赖 T4）
- `main.gd` 加载新 GLB，输入灯触发 `tap_left` / `tap_right`，空闲回 `idle`，暂停时回 `idle`。
- 保留旧模型作为回退，开关用 `--legacy-model` 参数。
- 验收：现有测试通过，新增状态到动画映射的单元测试。

### T6 审查与收尾（Codex 审查，Claude 汇总）
- Codex 审查 T3、T4 的产物与 T5 的改动。
- Claude 更新 `README.md`、`阶段验收清单.md`，列出需要用户亲自确认的项目。

## 节点命名约定（T3 到 T5 共用）
`Armature`、`Skeleton3D`、网格节点：`Body`、`Hair`、`Keyboard`、`ArmL`、`ArmR`。骨骼：`root`、`spine`、`head`、`upper_arm.L/.R`、`forearm.L/.R`、`hand.L/.R`。

## 执行顺序
T1、T2（Codex）与 T3（CodeBuddy）并行，可写范围互不重叠。T4 等 T3，T5 等 T4，T6 最后。
