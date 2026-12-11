# -*- coding: utf-8 -*-
"""统一命名规则验证（v2.7.0 命名补充）。

规则：
  下载分集文件夹 = 剧名原样（无 slug / 前缀 / 后缀）
  合成成片文件   = 剧场名-剧名.mp4（无额外前缀 / 后缀）

全部使用本地生成的小分集，不依赖外网 / Narto 限流。
"""
import os, sys, time, shutil, threading, subprocess, re

sys.path.insert(0, r"C:\Users\白俊华\Desktop\yc_drama_tool")
os.chdir(r"C:\Users\白俊华\Desktop\yc_drama_tool")
import yc_tool_server as S

S.PORT = 8781
S.webbrowser.open = lambda *a, **k: None
ROOT = r"C:\Users\白俊华\Desktop\yc_drama_tool\_test_naming"
shutil.rmtree(ROOT, ignore_errors=True)
os.makedirs(ROOT, exist_ok=True)

import imageio_ffmpeg
F = imageio_ffmpeg.get_ffmpeg_exe()

results = []
def ok(name, cond, ev):
    results.append((name, bool(cond), ev))
    print(f"[{'PASS' if cond else 'FAIL'}] {name} | {ev}", flush=True)

# ---------- 1. 用户给出的具体样例 ----------
TITLE = "Divorced in the Morning, Billionaire's Wife by Night"
folder = S.ep_folder_name({"title": TITLE})
full = S.full_filename({"title": TITLE, "platform": "yc", "platform_name": "YourChannel"})
ok("1a.下载文件夹=剧名原样", folder == TITLE, f"得到='{folder}' 期望='{TITLE}'")
ok("1b.成片名=剧场名-剧名.mp4", full == "YourChannel-" + TITLE + ".mp4", f"得到='{full}'")
ok("1c.逗号/撇号/大小写/空格完整保留",
   "," in folder and "'" in folder and "Morning" in folder and "  " not in folder,
   f"'{folder}' 逗号={',' in folder} 撇号={chr(39) in folder}")

# ---------- 2. 各剧场来源 + 兜底 ----------
cases = [
    ({"title": "Hidden Queen", "platform": "yc", "platform_name": "YourChannel"}, "YourChannel-Hidden Queen.mp4"),
    ({"title": "USA Approach", "platform": "netshort", "platform_name": "NetShort"}, "NetShort-USA Approach.mp4"),
    ({"title": "Divorced at 55", "platform": "narto", "platform_name": "Narto Drama"}, "Narto Drama-Divorced at 55.mp4"),
    ({"title": "X", "platform_name": "BibiShort"}, "BibiShort-X.mp4"),
    ({"title": "X", "platform": "yc"}, "YourChannel-X.mp4"),
    ({"title": "X"}, "YourChannel-X.mp4"),
]
all_src, evs = True, []
for d, exp in cases:
    got = S.full_filename(d); good = got == exp; all_src &= good
    evs.append(got if good else f"{got}(!={exp})")
ok("2.剧场名来源与兜底", all_src, " | ".join(evs))

# ---------- 3. 非法字符清理 + 无额外前后缀 ----------
dirty = '  A:B*C?D"E<F>G|H\\I  .  '
clean = S.ep_folder_name({"title": dirty})
ok("3a.非法字符被清理", not re.search(r'[<>:"/\\|?*]', clean), f"'{dirty}' -> '{clean}'")
ok("3b.无额外前后缀/多余空白",
   not clean.startswith("-") and not clean.endswith("-") and "  " not in clean,
   f"'{clean}'")
ok("3c.下载文件夹名不含剧场名前缀",
   S.ep_folder_name({"title": TITLE}) == TITLE and "YourChannel" not in folder,
   f"'{folder}'")

# ---------- 4. 端到端：下载目录名 + 合成成片名（真实合成）----------
def gen(path, w, h, secs=8):
    cmd = [F, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "lavfi", "-i", f"testsrc2=size={w}x{h}:rate=24:duration={secs}",
           "-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}",
           "-c:v", "libx264", "-b:v", "1200k", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", path]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and os.path.exists(path), r.stderr[-300:]

SRC = os.path.join(ROOT, "_src")
os.makedirs(SRC, exist_ok=True)
for i in (1, 2):
    gen(os.path.join(SRC, f"ep0{i}.mp4"), 720, 1280)

# 用 monkeypatch 让下载直接拷分集，验证下载目录名=剧名
_real_dl = S.TOOL.download_eps
def fake_dl(eps, out_dir, progress_fn=None, workers=4):
    for no in sorted(eps):
        shutil.copy(os.path.join(SRC, f"ep0{min(no, 2)}.mp4"),
                    os.path.join(out_dir, f"ep{no:02d}.mp4"))
        if progress_fn:
            progress_fn(no, "ok", len(eps), len(eps))
    return []

threading.Thread(target=S.main, daemon=True).start()
time.sleep(1.5)

S.TOOL.download_eps = fake_dl
drama = {"platform": "yc", "platform_name": "YourChannel", "title": TITLE,
         "official_eps": 2, "eps": {1: {}, 2: {}}}
t = S.Task(drama=drama, mode="full", out_root=ROOT)   # out_dir 留空 → 走 _pipeline 命名
S.TMGR.add(t)
# 等下载完成
end = time.time() + 60
while time.time() < end and t.status not in ("done", "failed", "canceled"):
    time.sleep(0.3)
S.TOOL.download_eps = _real_dl

expect_dir = os.path.join(ROOT, TITLE)
ok("4a.端到端下载目录=剧名",
   t.status == "done" and os.path.normcase(t.out_dir) == os.path.normcase(expect_dir)
   and os.path.isdir(expect_dir),
   f"status={t.status} 实际='{os.path.basename(t.out_dir)}' 期望='{TITLE}'")

# 从该目录合成，验证成片名=剧场名-剧名.mp4（真实 ffmpeg 合成）
r = S.job_merge({"folder": expect_dir})
t_merge = None
end = time.time() + 20
while time.time() < end:
    cands = [x for x in S.TMGR.tasks.values()
             if x.mode == "merge" and os.path.normcase(x.out_dir) == os.path.normcase(expect_dir)]
    if cands:
        t_merge = cands[-1]; break
    time.sleep(0.3)
if t_merge:
    end = time.time() + 300
    while time.time() < end and t_merge.status in ("queued", "resolving", "merging", "downloading", "verifying"):
        time.sleep(0.3)
final = t_merge.full if t_merge else ""
expect_full = os.path.join(expect_dir, "YourChannel-" + TITLE + ".mp4")
ok("4b.端到端成片名=剧场名-剧名.mp4",
   bool(final) and os.path.normcase(final) == os.path.normcase(expect_full)
   and os.path.exists(expect_full) and os.path.getsize(expect_full) > 100_000,
   f"r={r.get('ok')} 实际='{os.path.basename(final)}' 存在={os.path.exists(expect_full)}")

print("\n=== SUMMARY:", sum(1 for _, c, _ in results if c), "/", len(results), "PASS ===", flush=True)
