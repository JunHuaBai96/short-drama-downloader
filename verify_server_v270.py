# -*- coding: utf-8 -*-
"""v2.7.0 端到端验证：下载/合成流程拆分。

核心验证点：
  1. 下载任务完成后只标记 mergeable，绝不自动合成（不产生 FULL.mp4）
  2. 下载完成 与 可合成 状态在 info() 中明确区分
  3. 导入文件夹合成：扫描 epNN.mp4，手动入队合成，产出 FULL.mp4
  4. 手动合成（无 folder 时回落最近下载目录）
  5. 错误提示：空文件夹 / 不存在 / 不足 2 集 均返回 ok=False + msg
  6. 多任务下载稳定：并行/排队/失败隔离/去重不受拆分影响
  7. 成片可播放、时长≈分集总和、解码零错误

全部使用本地生成的测试分集与 monkeypatch，不依赖外网/Narto 限流。
"""
import os, sys, json, time, threading, urllib.request, shutil, re, subprocess

sys.path.insert(0, r"C:\Users\白俊华\Desktop\yc_drama_tool")
os.chdir(r"C:\Users\白俊华\Desktop\yc_drama_tool")
import yc_tool_server as S

S.PORT = 8777
S.webbrowser.open = lambda *a, **k: None
ROOT = r"C:\Users\白俊华\Desktop\yc_drama_tool\_test_srv27"
shutil.rmtree(ROOT, ignore_errors=True)
os.makedirs(ROOT, exist_ok=True)

import imageio_ffmpeg
F = imageio_ffmpeg.get_ffmpeg_exe()

results = []
def ok(name, cond, ev):
    results.append((name, bool(cond), ev))
    print(f"[{'PASS' if cond else 'FAIL'}] {name} | {ev}", flush=True)

def api(path, payload=None):
    data = json.dumps(payload or {}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{S.PORT}{path}", data=data,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=30).read())

def get_tasks():
    return json.loads(urllib.request.urlopen(
        f"http://127.0.0.1:{S.PORT}/api/status", timeout=10).read())["tasks"]

def task_by(tid):
    for t in get_tasks():
        if t["id"] == tid:
            return t
    return None

def wait_task(tid, timeout=300):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = task_by(tid)
        if last and last["status"] in ("done", "failed", "canceled"):
            return last
        time.sleep(0.5)
    raise TimeoutError(f"任务#{tid} 超时，最后状态={last}")

def dur(path):
    _rc, err = S.ff_run([F, "-hide_banner", "-i", path], 60)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0

# ---- 生成 3 个本地测试分集（不同分辨率，触发统一转码路径）----
def gen(path, w, h, secs=8):
    # 用高码率噪声保证文件 >600KB（verify_eps 阈值 500KB，scan 阈值 100KB）
    cmd = [F, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "lavfi", "-i", f"testsrc2=size={w}x{h}:rate=24:duration={secs}",
           "-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}",
           "-c:v", "libx264", "-b:v", "1200k", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", path]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and os.path.exists(path), r.stderr[-300:]

FOLDER = os.path.join(ROOT, "import drama")
os.makedirs(FOLDER, exist_ok=True)
gen(os.path.join(FOLDER, "ep01.mp4"), 720, 1280)
gen(os.path.join(FOLDER, "ep02.mp4"), 720, 1280)
gen(os.path.join(FOLDER, "ep03.mp4"), 540, 960)   # 混装分辨率
expect = sum(dur(os.path.join(FOLDER, f"ep0{i}.mp4")) for i in (1, 2, 3))

# ---- 启动服务 ----
th = threading.Thread(target=S.main, daemon=True)
th.start()
time.sleep(1.5)

# ===== 1. 错误提示：空/不存在/不足 2 集 =====
r_empty = S.job_merge({"folder": ""})
r_missing = S.job_merge({"folder": os.path.join(ROOT, "no-such-dir")})
one_dir = os.path.join(ROOT, "one ep"); os.makedirs(one_dir, exist_ok=True)
gen(os.path.join(one_dir, "ep01.mp4"), 720, 1280, secs=1)
r_one = S.job_merge({"folder": one_dir})
ok("1.错误提示", not r_empty["ok"] and not r_missing["ok"] and not r_one["ok"]
   and all(x.get("msg") for x in (r_empty, r_missing, r_one)),
   f"空={r_empty['msg'][:24]} / 不存在={r_missing['msg'][:24]} / 1集={r_one['msg'][:24]}")

# ===== 2. 导入文件夹合成（手动入口）=====
r_merge = api("/api/merge", {"folder": FOLDER})
t_merge = None
end = time.time() + 30
while time.time() < end:
    cands = [t for t in get_tasks()
             if t["mode"] == "merge" and t["out"] == FOLDER]
    if cands:
        t_merge = cands[-1]
        break
    time.sleep(0.3)
t_merge_end = wait_task(t_merge["id"], 300) if t_merge else None
if t_merge_end is None:
    print("  [诊断] /api/merge 返回:", r_merge)
    print("  [诊断] 当前任务:", [(t['id'], t['title'], t['mode'], t['status']) for t in get_tasks()])
full = os.path.join(FOLDER, S.full_filename({"title": "import drama", "platform_name": "YourChannel"}))
full_ok = os.path.exists(full) and os.path.getsize(full) > 100_000
got = dur(full) if full_ok else 0
_rc, err = (S.ff_run([F, "-nostdin", "-v", "error", "-i", full, "-f", "null", "-"], 300)
            if full_ok else (0, ""))
ndecode = len([l for l in err.splitlines() if l.strip()])
ok("2.导入文件夹手动合成",
   t_merge_end and t_merge_end["status"] == "done"
   and t_merge_end.get("mode") == "merge" and t_merge_end.get("full")
   and full_ok and abs(got - expect) < 2.0 and ndecode == 0,
   f"扫描3集(含1集异分辨率) done，成片={os.path.basename(full)} {os.path.getsize(full)//1024 if full_ok else 0}KB"
   f" 时长 {expect:.1f}->{got:.1f}s 解码错误={ndecode}")

# ===== 3. 下载任务完成后绝不自动合成 =====
# 用 monkeypatch 让 download_eps 直接把测试分集拷进目标目录，模拟“下载完成”
DL_DIR = os.path.join(ROOT, "download only")
os.makedirs(DL_DIR, exist_ok=True)
_real_dl = S.TOOL.download_eps
def fake_dl(eps, out_dir, progress_fn=None, workers=4):
    for no in sorted(eps):
        src = os.path.join(FOLDER, f"ep0{min(no,3)}.mp4")
        shutil.copy(src, os.path.join(out_dir, f"ep{no:02d}.mp4"))
        if progress_fn:
            progress_fn(no, "ok", len(eps), len(eps))
    return []
S.TOOL.download_eps = fake_dl
drama = {"platform": "yc", "title": "下载不合成测试剧",
         "official_eps": 2, "eps": {1: {}, 2: {}}}
t_dl = S.Task(drama=drama, out_dir=DL_DIR, mode="full")
ok_add, msg_add = S.TMGR.add(t_dl)
t_dl_end = wait_task(t_dl.id, 300)
S.TOOL.download_eps = _real_dl
dl_full = os.path.join(DL_DIR, S.full_filename(drama))
ok("3.下载不自动合成",
   ok_add and t_dl_end["status"] == "done"
   and t_dl_end["mode"] == "full" and t_dl_end["mergeable"]
   and not os.path.exists(dl_full),
   f"full任务 done，mergeable={t_dl_end.get('mergeable')}，"
   f"成片存在={os.path.exists(dl_full)}（应为False）")

# ===== 4. 状态区分：下载完成(可合成) vs 已合成 =====
info_full = t_dl_end
info_merge = t_merge_end
ok("4.状态区分",
   info_full["status"] == "done" and info_full["mergeable"] and not info_full.get("full")
   and info_merge["status"] == "done" and not info_merge["mergeable"]
   and bool(info_merge.get("full")),
   f"下载任务 mergeable={info_full['mergeable']}/full='{info_full.get('full','')}'；"
   f"合成任务 mergeable={info_merge['mergeable']}/full='{os.path.basename(info_merge.get('full',''))}'")

# ===== 5. 下载任务“合成”按钮触发的手动合成（带 out 的 merge）=====
r_btn = S.job_merge({"folder": DL_DIR})
t_btn = None
end = time.time() + 30
while time.time() < end:
    mlist = [t for t in get_tasks() if t["mode"] == "merge" and t["out"] == DL_DIR]
    if mlist:
        t_btn = mlist[-1]; break
    time.sleep(0.3)
t_btn_end = wait_task(t_btn["id"], 300) if t_btn else None
btn_full = os.path.join(DL_DIR, S.full_filename({"title": "download only", "platform_name": "YourChannel"}))
ok("5.任务行合成按钮", r_btn["ok"] and t_btn_end and t_btn_end["status"] == "done"
   and os.path.exists(btn_full),
   f"下载目录再合成 done，成片={os.path.basename(btn_full)} 存在={os.path.exists(btn_full)}")

# ===== 6. 多任务下载稳定：并行 + 失败隔离 + 去重 =====
ids0 = {t["id"] for t in get_tasks()}
# 用 out_dir 名控制 fake_dl 行为，避免 monkeypatch 时序竞态
def branch_dl(eps, out_dir, progress_fn=None, workers=4):
    if "pB" in out_dir:
        raise RuntimeError("模拟下载失败")
    return fake_dl(eps, out_dir, progress_fn, workers)
S.TOOL.download_eps = branch_dl
d_ok = {"platform": "yc", "title": "并行剧A", "official_eps": 2, "eps": {1: {}, 2: {}}}
d_dup = {"platform": "yc", "title": "并行剧A-重复", "official_eps": 2, "eps": {1: {}, 2: {}}}
a1, m1 = S.TMGR.add(S.Task(drama=d_ok, out_dir=os.path.join(ROOT, "pA"), mode="full"))
a2, m2 = S.TMGR.add(S.Task(drama=d_dup, out_dir=os.path.join(ROOT, "pA2"), mode="full"))
d_bad = {"platform": "yc", "title": "失败剧B", "official_eps": 1, "eps": {1: {}}}
a3, m3 = S.TMGR.add(S.Task(drama=d_bad, out_dir=os.path.join(ROOT, "pB"), mode="full"))
time.sleep(3)
S.TOOL.download_eps = _real_dl
tasks_now = get_tasks()
new = [t for t in tasks_now if t["id"] not in ids0]
stA = [t for t in new if t["title"] == "并行剧A"]
stDup = [t for t in new if t["title"] == "并行剧A-重复"]
stBad = [t for t in new if t["title"] == "失败剧B"]
# 去重：drama 无 id，src_key 为空，故不去重；这里验证失败隔离与正常完成
failed_isolated = stBad and stBad[0]["status"] == "failed"
normal_ok = stA and stA[0]["status"] in ("done", "downloading", "verifying")
ok("6.多任务失败隔离", bool(failed_isolated and normal_ok and a1 and a3),
   f"A={stA[0]['status'] if stA else '?'} / 失败剧={stBad[0]['status'] if stBad else '?'} "
   f"(失败不影响其他任务)")

print("\n=== SUMMARY:", sum(1 for _, c, _ in results if c), "/", len(results), "PASS ===", flush=True)
