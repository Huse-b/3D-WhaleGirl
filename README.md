# 小鲸实时 3D 原型

项目已迁移到 D:/3D-WhaleGirl，后续开发和启动以此目录为准。双击根目录 launch.cmd 启动。

- 根目录：当前 3D 项目源码、Git 历史、模型、运行工具及测试。
- source-assets/original/：原始 FBX、GIF 和 MP4。
- source-assets/imported/：包含原始贴图的 Blender 场景。
- legacy/WhaleGirl/：旧版 2D 工程及原有未提交修改、Git 历史和资源的完整副本。
- docs/history/、reports/：旧会话设计、验收、三视角预览和迁移校验记录。
- dist/WhaleGirl3D/：运行 tools/package_release.py 时使用的默认打包位置。

本项目的工作目录为 D:/3D-WhaleGirl。原 C 盘工程、旧预览目录及 D:/WhaleGirl 在远端推送和迁移副本核验后清理。
用户反馈的“点击穿透后模型卡死”已登记，本次仅迁移，按最新要求暂不诊断或修复该问题。

这是接续旧会话的阶段验证版本。双击 launch.cmd 启动，无需安装 Godot、Python 或管理员权限。整个目录需要一起保留。

## 从 GitHub 恢复

本仓库使用 Git LFS 保存模型、大文件与便携运行工具。首次获取请依次执行：

```powershell
git lfs install
git clone https://github.com/Huse-b/3D-WhaleGirl.git
cd 3D-WhaleGirl
git lfs pull
.\setup.cmd
.\launch.cmd
```

setup.cmd 只导入模型并生成本机缓存，不修改运行逻辑。后续启动直接运行 launch.cmd。
当前可运行的 4.7.2 工具、已编译输入助手和启动器随仓库保存；完整旧版工程归档在 source-assets/archives。
调试日志、着色器缓存、旧版运行工具对照文件和本机临时文件保留在 D 盘，不纳入源码仓库。

## 启动保护

请通过 launch.cmd 启动。同一登录会话只运行一个原型。该启动器会在引擎启动过程中自动切回最近使用的原软件；直接打开 runtime 里的 Godot 程序不受此保护。本机保护复测通过，但不把采样结果视为所有系统上严格零激活的保证。

## 操作

- 左键拖动模型区域：移动窗口；右键拖动：旋转真实 3D 模型；滚轮：缩放。
- 底部按钮：左侧、正面、右侧、暂停输入反馈、鼠标穿透。
- 托盘图标：双击恢复可点击窗口；右键打开暂停、穿透、恢复、退出菜单。
- Ctrl+Alt+P 暂停/恢复，Ctrl+Alt+C 穿透开关，Ctrl+Alt+R 恢复窗口，Ctrl+Alt+Q 退出。
- 快捷键若已被其他程序占用，辅助程序会提示；仍可从托盘恢复。
- 暂停的是键盘反馈，模型仍然显示。左右色灯用于核对真实键盘输入分区；当前没有手臂骨骼动画。

## 本轮范围

FBX 已转换为含内嵌贴图的减面 GLB，并由 Godot 实时绘制。模型可自由旋转查看；它不是图片帧播放。原 FBX、旧 Blender 场景和 D:/WhaleGirl 的现有未提交工作保持原样。这里是独立验证工程，未替换原桌宠。

当前模型没有骨骼、动作或面部形变。两个连通部分并不表示手臂和键盘已经分离；仍需制作适合运动的网格、骨骼和权重，再制作敲击、待机、眨眼等动作。外观是否符合原图，由你看实际正侧背效果后确认。

## 文件

- project.godot、scripts/、main.tscn：可编辑的 Godot 工程。
- assets/whale.glb：优化后的真实模型与内嵌材质。
- bridge/：复用旧版键盘规则的 C# 辅助程序源码；bin/InputBridge.exe 为可运行版本。
- reports/：模型检查、自动验证记录与正侧背预览。
- 阶段验收清单.md：已做、待确认及下一阶段顺序。
- runtime/：本机已有 Godot 4.7.2 运行工具及许可证。

输入助手只传输分区计数、按住状态和控制命令，使用本机回环地址、临时端口及每次启动随机令牌；没有文字或原始键值日志。退出主窗口后，助手会自动卸载输入钩子并退出。开发诊断文件只在带 --report 的测试启动中生成。

## 开发验证

开发检查需要本机 Godot、Windows .NET Framework C# 编译器和 Python；native_smoke.py 的透明像素检查还使用 Pillow。发布目录内包含已经编译的助手和运行工具，正常启动无需这些开发依赖。

运行 tests/state_tests.gd 检查状态逻辑，tests/test_asset.py 检查 GLB，tests/BridgeTests.cs 检查桥接负载，tests/native_smoke.py 检查真实窗口和受保护的自建键盘输入接收器。正式回接旧工程和推送仓库仍需实际验收。
