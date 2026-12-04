"""Copy an audited, editable preview bundle; never overwrite an existing delivery."""
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
TARGET = ROOT.parent.parent / "outputs" / "WhaleGirl3D"
if TARGET.exists() and any(TARGET.iterdir()):
    raise SystemExit("Refusing to overwrite an existing delivery: " + str(TARGET))

audit = json.loads((ART/"model-audit.json").read_text(encoding="utf-8"))
native = json.loads((ART/"native-smoke.json").read_text(encoding="utf-8"))
guard = json.loads((ART/"focus-guard.json").read_text(encoding="utf-8"))
runtime = json.loads((ART/"runtime-4.7.2-proof.json").read_text(encoding="utf-8"))
assert runtime["official_checksum_match"]
assert guard["launcher_exited_cleanly"] and guard["foreground_external_after_ready"]
assert native["model_loaded"] and native["keyboard_hook"]
assert all(v for k,v in native["native_checks"].items() if k != "startup_did_not_take_focus")

TARGET.mkdir(parents=True, exist_ok=True)
for name in ["LICENSE","README.md","阶段验收清单.md","project.godot","main.tscn","launch.cmd"]:
    shutil.copy2(ROOT/name, TARGET/name)
for name in ["assets","scripts","bridge","tests","docs","tools"]:
    shutil.copytree(ROOT/name, TARGET/name, ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
(TARGET/"bin").mkdir()
for name in ["InputBridge.exe","WhaleGirl3D.exe"]:
    shutil.copy2(ROOT/"bin"/name, TARGET/"bin"/name)
(TARGET/"runtime").mkdir()
for name in ["Godot_v4.7.2-stable_win64.exe","Godot_v4.7.2-stable_win64_console.exe",
             "_sc_","GODOT-LICENSE.txt","GODOT-THIRD-PARTY.json"]:
    shutil.copy2(ROOT/"runtime"/name, TARGET/"runtime"/name)

# Runtime loads the GLB through Godot's native imported-scene cache. Preserve only
# the model's portable res:// cache, excluding machine/editor/shader data.
cache = TARGET/".godot"/"imported"
cache.mkdir(parents=True)
for path in (ROOT/".godot"/"imported").glob("whale*"):
    shutil.copy2(path, cache/path.name)
uid = ROOT/".godot"/"uid_cache.bin"
if uid.exists():
    shutil.copy2(uid, TARGET/".godot"/uid.name)

fixtures = TARGET/"artifacts"
fixtures.mkdir()
(fixtures/".gdignore").touch()
shutil.copy2(ART/"model-audit.json", fixtures/"model-audit.json")

reports = TARGET/"reports"
reports.mkdir()
for name in ["model-audit.json","native-smoke.json","focus-guard.json",
             "runtime-4.7.2-proof.json","focus-isolation.json",
             "window-side.json","window-back.json"]:
    shutil.copy2(ART/name, reports/name)
for name in ["front.png","side.png","back.png"]:
    shutil.copy2(ART/name, reports/name)

images = [Image.open(ART/name).convert("RGBA") for name in ["front.png","side.png","back.png"]]
preview = Image.new("RGB", (1320, 574), "#e5ebf3")
draw = ImageDraw.Draw(preview)
try:
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
except OSError:
    font = ImageFont.load_default()
for index, (image, title) in enumerate(zip(images, ["FRONT","SIDE","BACK"])):
    left = index*440
    for y in range(34,574,24):
        for x in range(left,left+440,24):
            if ((x-left)//24+(y-34)//24)%2:
                draw.rectangle((x,y,min(x+23,left+439),min(y+23,573)),fill="#f1f4f8")
    draw.text((left+16,8), title, font=font, fill="#24364e")
    preview.paste(image,(left,34),image)
preview.save(reports/"preview.png")

commit = subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
verification = {
    "created_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
    "source_commit": commit,
    "status": "independent_prototype_for_visual_acceptance",
    "production_migration_approved": False,
    "runtime_version": "4.7.2-stable",
    "model_triangles": audit["output"]["triangles"],
    "model_vertices": audit["output"]["vertices"],
    "model_bytes": audit["output"]["bytes"],
    "rigs": audit["source"]["armatures"],
    "actions": audit["source"]["actions"],
    "verified_units": ["GLB geometry/material budget","input validation/pause/timeout",
                       "bridge argument/payload bounds","normal-mode bounded diagnostic sampling"],
    "native_input_checks": native["native_checks"],
    "launcher_focus_guard": {k:v for k,v in guard.items() if k!="native_game_report"},
    "frame_ms_mean_30s_direct_run": native["frame_ms_mean"],
    "engine_static_memory_mb": native["process_static_memory_mb"],
    "known_limits": [
        "Direct engine startup activates a blank Engine window on this machine in both tested versions/backends.",
        "Default launch.cmd uses the tested focus-restoring launcher; sampling is not proof of mathematically zero activation.",
        "No rig, skin weights, arm motion or facial animation is present.",
        "Original appearance and long-term desktop use still require user acceptance."
    ],
    "original_checkout": "D:/WhaleGirl",
    "original_checkout_modified_by_this_work": False
}
(reports/"verification.json").write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding="utf-8")
decision = """# 本轮接续记录

读取的旧会话工作目录为 C:/Users/cds/Documents/Codex/2026-11-29/https-github-com-huse-b-git。
最后的有效要求是按阶段继续，先完成无需用户审批的工作。后续几次请求因连接错误中断。

本轮完成模型检查与减面、独立实时 3D 运行端、键盘与托盘桥接、自动验证和可启动目录。
原 D:/WhaleGirl 的未提交工作保持原样；未进行合并、替换或仓库推送。

## 本轮实现判断与代价

- 采用独立工程验证，避免把新渲染器试验写入原有脏工作区；代价是后续仍需一次明确的集成迁移。
- 用 Windows 原生命中返回值与图像透明像素验证穿透/透明，不套用另一种窗口实现的样式位；实际桌面使用仍需验收。
- 将普通运行中无限积累的诊断帧数组视为长期使用问题并修复；诊断模式仍保留限定时长的采样。
- 保留严格启动零激活检查的失败记录，并增加默认启动保护；本机保护测试通过，不把这写成所有机器上严格零激活的保证。

## 独立复核与修补

独立只读复核发现暂停期间新按住的键会在恢复时被当作新输入。
在桥接层恢复监听前重新设置抑制状态，实际测试先复现失败，再验证修补通过。
新增了普通模式不保留诊断帧采样的回归检查。

骨骼动画、原图一致性、全天性能、安装器以及原工程合并和推送，均未由这次代码检查代为验收。
详细结果见 verification.json、native-smoke.json 和 focus-guard.json。
"""
(reports/"接续记录.md").write_text(decision,encoding="utf-8")

manifest = {}
for path in sorted(TARGET.rglob("*")):
    if path.is_file():
        digest=hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda:handle.read(1024*1024),b""):
                digest.update(block)
        manifest[path.relative_to(TARGET).as_posix()] = {"bytes":path.stat().st_size,"sha256":digest.hexdigest()}
(TARGET/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"delivery":str(TARGET),"files":len(manifest)+1,
                  "bytes":sum(v["bytes"] for v in manifest.values()),"commit":commit},ensure_ascii=False))
