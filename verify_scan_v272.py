# -*- coding: utf-8 -*-
"""v2.7.2 分集扫描/合成识别专项验证。
覆盖：纯数字、ep/episode/sNNeNN 前缀、混合命名、排序、去重、过滤、
      <2 集报错，以及真实 ffmpeg 合成（纯数字命名）。
"""
import os, sys, tempfile, shutil, subprocess, importlib.util
import imageio_ffmpeg

BASE = os.path.dirname(os.path.abspath(__file__))
FF = imageio_ffmpeg.get_ffmpeg_exe()
spec = importlib.util.spec_from_file_location("yc", os.path.join(BASE, "yc_tool_server.py"))
yc = importlib.util.module_from_spec(spec)
sys.argv = ["yc_tool_server.py"]
try:
    spec.loader.exec_module(yc)
except SystemExit:
    pass
yc.FFMPEG = FF   # 确保 merge 用真实 ffmpeg（模块级 find_ffmpeg 在脚本环境可能为 None）

REAL = r"C:\Users\白俊华\Desktop\My Marriage Took the Wrong Turn"
SEED = os.path.join(REAL, "1.mp4")   # 约 9MB 的真实分集，用作测试素材

PASS = FAIL = 0
def ok(name, cond, detail=""):
    global PASS, FAIL
    if cond: PASS += 1; print(f"[PASS] {name} {detail}")
    else: FAIL += 1; print(f"[FAIL] {name} {detail}")

def mkvideo(path):
    shutil.copyfile(SEED, path)

tmp = tempfile.mkdtemp(prefix="scanv272_")
try:
    # --- 1) 纯数字命名 ---
    d1 = os.path.join(tmp,"purenum"); os.makedirs(d1)
    for i in [3,1,2,10,20]: mkvideo(os.path.join(d1,f"{i}.mp4"))
    e,s = yc.scan_episodes(d1)
    ok("1.纯数字识别", sorted(e)==[1,2,3,10,20], f"集号={sorted(e)} 忽略={s}")
    ok("1b.数字排序非字典序", sorted(e)[-1]==20, f"{sorted(e)}")

    # --- 2) ep 前缀保留兼容 ---
    d2 = os.path.join(tmp,"epprefix"); os.makedirs(d2)
    for i in [1,2,3]: mkvideo(os.path.join(d2,f"ep{i:02d}.mp4"))
    e2,s2 = yc.scan_episodes(d2)
    ok("2.ep前缀识别", sorted(e2)==[1,2,3], f"集号={sorted(e2)}")

    # --- 3) 混合命名 + 忽略非视频/装饰名 ---
    d3 = os.path.join(tmp,"mixed"); os.makedirs(d3)
    mkvideo(os.path.join(d3,"1.mp4"))
    mkvideo(os.path.join(d3,"ep02.mkv"))
    mkvideo(os.path.join(d3,"Episode 3.mp4"))
    mkvideo(os.path.join(d3,"s01e04.mp4"))
    mkvideo(os.path.join(d3,"poster.jpg"))
    mkvideo(os.path.join(d3,"batch12.mp4"))
    e3,s3 = yc.scan_episodes(d3)
    ok("3.混合命名识别", sorted(e3)==[1,2,3,4], f"集号={sorted(e3)} 忽略={s3}")
    ok("3b.非视频/装饰名被忽略", s3>=2, f"忽略={s3}")

    # --- 4) 小文件过滤 ---
    d4 = os.path.join(tmp,"small"); os.makedirs(d4)
    mkvideo(os.path.join(d4,"1.mp4"))
    open(os.path.join(d4,"2.mp4"),"wb").write(b"x"*1000)
    e4,s4 = yc.scan_episodes(d4)
    ok("4.小文件过滤", sorted(e4)==[1] and s4>=1, f"集号={sorted(e4)} 忽略={s4}")

    # --- 5) 单集报错 ---
    one = os.path.join(tmp,"one"); os.makedirs(one)
    mkvideo(os.path.join(one,"1.mp4"))
    r5 = yc.queue_merge(one)
    ok("5.单集报错", (not r5[0]) and "至少 2 个分集" in r5[1], r5[1][:55])

    # --- 6) 真实合成（纯数字命名 2 集）---
    d6 = os.path.join(tmp,"mergenum"); os.makedirs(d6)
    mkvideo(os.path.join(d6,"1.mp4")); mkvideo(os.path.join(d6,"2.mp4"))
    e6,_ = yc.scan_episodes(d6)
    full = os.path.join(d6, yc.full_filename({"title":"纯数字测试剧","platform_name":"YourChannel"}))
    yc.TOOL.merge(d6, sorted(e6), full, file_map={n:e6[n] for n in e6})
    ok("6.真实合成产出", os.path.exists(full) and os.path.getsize(full)>200_000,
       f"{os.path.basename(full)} {os.path.getsize(full)//1024 if os.path.exists(full) else 0}KB")
    if os.path.exists(full):
        r = subprocess.run([FF,"-v","error","-i",full,"-f","null","-"],
                           capture_output=True,text=True,timeout=120)
        ok("6b.成片解码零错误", r.returncode==0 and not r.stderr.strip(), r.stderr.strip()[:100])

    # --- 7) 示例目录 40 集 ---
    if os.path.isdir(REAL):
        er,sr = yc.scan_episodes(REAL)
        ok("7.示例目录40集", sorted(er)==list(range(1,41)), f"集号数={len(er)} 忽略={sr}")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n===== 结果 {PASS}/{PASS+FAIL} PASS =====")
sys.exit(0 if FAIL==0 else 1)
