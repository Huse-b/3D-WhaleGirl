# AGENTS.md：小鲸实时 3D 原型协作规则

适用于所有在本仓库工作的智能体（Claude、Codex、CodeBuddy）。人类用户的指令优先于本文件。

## 项目概况

- Godot 4.7.2 工程（runtime/ 内置，无需安装），透明置顶桌面窗口显示实时 3D 小鲸模型。
- 入口：`launch.cmd`、`main.tscn`、`scripts/main.gd`、`scripts/input_state.gd`。
- 输入助手：`bridge/*.cs`（C#，.NET Framework 编译，输出 `bin/InputBridge.exe`），通过本机回环 UDP + 随机令牌通信，只传分区计数与控制命令，不记录文字或原始键值。
- 模型：`assets/whale.glb`（由 `tools/prepare_model.py` 从 `source-assets/` 生成）。当前无骨骼、无动画。
- 测试：`tests/state_tests.gd`、`tests/metrics_tests.gd`、`tests/test_asset.py`、`tests/BridgeTests.cs`、`tests/native_smoke.py`、`tests/focus_guard_test.py`。

## 角色分工

| 角色 | 职责 | 可写范围 |
|---|---|---|
| Claude（主导） | 方案制定与修改、任务拆分、优化决策、验收汇总、维护本文件和 `docs/plan/` | `AGENTS.md`、`docs/`、`README.md`、`阶段验收清单.md` |
| Codex | 核心实现、缺陷诊断与修复、测试、代码审查 | `scripts/`、`bridge/`、`bin/`、`tests/`、`main.tscn`、`project.godot`、`launch.cmd`、`tools/package_release.py` |
| CodeBuddy | 建模与辅助：网格清理与切分、骨骼与权重、动画数据、贴图、资源脚本、辅助文档草稿 | `assets/`、`modeling/`、`tools/prepare_model.py`、`tools/model_*`、`reports/model/` |

- 不得写入其他角色的可写范围。需要跨范围修改时，在 `docs/plan/handoff.md` 提出请求，由 Claude 分派。
- 只读区域（任何角色都不得修改）：`source-assets/`、`legacy/`、`docs/history/`、`reports/previous-preview/`、`runtime/`。

## 工作流程

1. Claude 在 `docs/plan/plan.md` 中写明任务、验收条件和责任角色。
2. 执行者按任务工作，先写失败的测试或可复现的证据，再修改，再验证通过。
3. 完成后在 `docs/plan/handoff.md` 追加一条记录：改动文件、运行过的命令、结果、遗留问题。
4. Codex 审查 CodeBuddy 的产物（GLB 能否被 Godot 加载、测试是否通过、性能指标）；CodeBuddy 不审查自己的产物。
5. Claude 汇总审查意见，决定是否接受、返工或调整方案。

## 硬性规则

- 不得执行 `git commit`、`git push`、`git reset --hard`、`git clean`、强制推送，除非用户明确要求。
- 不得删除或覆盖原始资源（`source-assets/original/`）。生成物写到新文件，旧文件先备份。
- 不得引入网络依赖、遥测、键盘文字或原始键值的记录与日志。
- 输入桥接必须保持：仅回环地址、随机令牌、负载大小受限、退出时卸载钩子。
- 窗口必须保持不抢焦点（no-focus / `WS_EX_NOACTIVATE`）；改动窗口或启动代码后必须运行 `tests/focus_guard_test.py` 与 `tests/native_smoke.py`。
- 常规运行模式下不得无界累积数据（帧采样只在 `--report` 诊断模式开启）。
- 保持现有代码风格（GDScript 使用 Tab 缩进，类型标注沿用现有写法）。不做未经计划的重构。
- 修复缺陷先找到根因并记录证据，不靠猜测改动。
- 不得把"测试没运行"写成"测试通过"。失败要原样报告输出。

## 验证命令（在项目根目录）

- 状态与指标：`runtime\Godot*_console.exe --headless --path . --script res://tests/state_tests.gd`，`metrics_tests.gd` 同理（以 `runtime/` 中实际文件名为准）。
- 模型：`python -I tests/test_asset.py`
- 桥接：编译并运行 `tests/BridgeTests.cs`（沿用 `tests/` 或 `tools/` 中已有的编译方式）。
- 原生窗口：`python -I tests/native_smoke.py`、`python -I tests/focus_guard_test.py`
- 手动验收项（外观、日常使用、长时间占用）无法自动化，必须留给用户确认，不得声称已通过。

## 沟通与记录

- 使用中文，简洁直接，写清命令、结果和数字。
- 每个智能体只把结论和证据写进 `docs/plan/handoff.md`，不要在多处重复。
- 发现与任务无关的问题，只记录，不顺手修复。
