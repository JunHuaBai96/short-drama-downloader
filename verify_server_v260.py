# -*- coding: utf-8 -*-
"""v2.6.0 端到端验证：合成根因修复（视频/音频参数混装）+ 九项回归。
复用 v2.5.0 脚本结构，替换：实时检索剧目、任务 A、混装子集改用样例剧
《The Bride Who Became Their Home》（4 种分辨率 + HE-AAC/HE-AACv2 混装）。
"""
import os, sys, json, time, threading, urllib.request, shutil, re, subprocess

sys.path.insert(0, r"C:\Users\白俊华\Desktop\yc_drama_tool")
os.chdir(r"C:\Users\白俊华\Desktop\yc_drama_tool")
import yc_tool_server as S

S.PORT = 8776
S.webbrowser.open = lambda *a, **k: None
ROOT = r"C:\Users\白俊华\Desktop\yc_drama_tool\_test_srv26"
SAMPLE = r"C:\Users\白俊华\Desktop\the-bride-who-became-their-home"
shutil.rmtree(ROOT, ignore_errors=True)
os.makedirs(ROOT, exist_ok=True)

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

def wait_task(tid, status, timeout=1200):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = task_by(tid)
        if last and (last["status"] == status or
                     last["status"] in ("done", "failed", "canceled")):
            return last
        time.sleep(1.5)
    raise TimeoutError(f"任务#{tid} 等待 {status} 超时，最后状态={last}")

th = threading.Thread(target=S.main, daemon=True)
th.start()
time.sleep(1.5)

import imageio_ffmpeg
F = imageio_ffmpeg.get_ffmpeg_exe()

# ---------- 1 播放：边缘流 ffmpeg 实拉 ----------
sess = S.narto_session()
u = S.narto_play_url("the-hidden-queen-my-husband-s-mistress-ruined-my-empire", 1, sess)
probe = S.narto_probe(u, sess)
_ff = subprocess.run([F, "-y", "-hide_banner", "-loglevel", "error",
    "-headers", f"Referer: {S.NARTO_MAIN}/\r\nUser-Agent: Mozilla/5.0\r\n",
    "-i", u, "-t", "6", "-c", "copy", "-bsf:a", "aac_adtstoasc",
    "-movflags", "+faststart", os.path.join(ROOT, "play.mp4")],
    capture_output=True, text=True, timeout=240)
_play_ok = _ff.returncode == 0 and os.path.exists(
    os.path.join(ROOT, "play.mp4")) and os.path.getsize(
    os.path.join(ROOT, "play.mp4")) > 300_000
ok("1.播放", probe and _play_ok,
   f"边缘流探测={probe} ffmpeg实拉6秒={os.path.getsize(os.path.join(ROOT,'play.mp4'))//1024 if _play_ok else 0}KB")

# ---------- 2 任务检索（北斗池回归） ----------
cands = S.TOOL.search_global("After the Sacrifice")
dw = [c for c in cands if c["app"] == "dramawave"]
ok("2.任务检索", len(cands) > 0 and len(dw) > 0,
   f"北斗池命中{len(cands)}条 dramawave池{len(dw)}条")

# ---------- 3 实时检索 ----------
api("/api/search", {"text": "99 Divorces"})
end = time.time() + 120
st = {}
while time.time() < end:
    st = json.loads(urllib.request.urlopen(
        f"http://127.0.0.1:{S.PORT}/api/status", timeout=10).read())
    if not st["legacy_busy"]:
        break
    time.sleep(1)
nc = [c for c in ((st.get("result") or {}).get("candidates") or [])
      if c.get("app") == "narto"]
ok("3.实时检索", any("Divorces" in c["title"] or "divorces" in (c.get("watch_url") or "") for c in nc),
   f"narto命中{len(nc)}条，含目标剧="
   f"{any('Divorces' in c['title'] or 'divorces' in (c.get('watch_url') or '') for c in nc)}")

# ---------- 5 任务池刷新 ----------
api("/api/refresh")
end = time.time() + 120
while time.time() < end:
    st = json.loads(urllib.request.urlopen(
        f"http://127.0.0.1:{S.PORT}/api/status", timeout=10).read())
    if not st["legacy_busy"]:
        break
    time.sleep(1)
ok("5.任务池刷新", "已刷新" in st["status"] and len(S.TOOL.cache) == 8,
   st["status"] + f" 平台数={len(S.TOOL.cache)} 合计={sum(len(v) for v in S.TOOL.cache.values())}条")

# ---------- 6 任务池清除 ----------
api("/api/clear_pool")
time.sleep(2)
ok("6.任务池清除", "已清除" in S.STATE.status_msg and not os.path.exists(S.CACHE_FILE),
   S.STATE.status_msg + f" cache文件存在={os.path.exists(S.CACHE_FILE)}")

# ---------- 7 下载：多任务并行/排队/失败隔离/去重 ----------
ids0 = {t["id"] for t in get_tasks()}
def new_task_id():
    time.sleep(1.5)
    return max(t["id"] for t in get_tasks() if t["id"] not in ids0)

SLUG_A = "99-divorces-then-my-husband-died-for-me"
URL_A = f"https://narto-drama.com/detail/watch/{SLUG_A}?lang=zh-TW"
api("/api/task_add", {"text": URL_A, "out": ROOT})
tidA = new_task_id()
api("/api/task_add", {"text": "https://narto-drama.com/detail/watch/love-games-with-my-dragon-boss?lang=zh-TW",
                      "out": ROOT})
tidE = new_task_id()
r2 = api("/api/task_add", {"text": URL_A, "out": ROOT})
api("/api/task_add", {"text": "https://inbeidou.cn/task-detail?task_id=1062568559&app_id=dramawave",
                      "out": ROOT})
tidQ = new_task_id()

ts = get_tasks()
q_now = task_by(tidQ)
ok("7a.排队（第4任务等待空位）", q_now and q_now["status"] == "queued"
   and sum(1 for t in ts if t["status"] in ("downloading", "resolving",
                                            "verifying", "merging")) <= 2,
   f"Q#{tidQ}状态={q_now['status'] if q_now else '?'}，活跃任务="
   f"{[t['status'] for t in ts if t['status'] not in ('queued','done','failed','canceled')]}")

r_q = api("/api/task_cancel", {"id": tidQ})
q_after = wait_task(tidQ, "canceled", 60)
ok("7e.排队任务取消", r_q.get("ok") and q_after["status"] == "canceled",
   f"Q#{tidQ} cancel返回={r_q.get('ok')}，终态={q_after['status']}")

saw_both = False
end = time.time() + 300
while time.time() < end:
    a, e = task_by(tidA), task_by(tidE)
    if a and e and a["status"] == "downloading" and e["status"] == "downloading":
        saw_both = True
        break
    if a and e and (a["status"] in ("done", "failed") or e["status"] in ("done", "failed")):
        break
    time.sleep(1.5)
ok("7b.并行下载（A+E 同时进行）", saw_both,
   f"观测到 A 与 E 同时 downloading（并行上限 {S.TMGR.MAX_PARALLEL}）")

r_e = api("/api/task_cancel", {"id": tidE})
tE_end = wait_task(tidE, "canceled", 600)
ok("7h.下载中取消（阶段边界生效）", r_e.get("ok") and tE_end["status"] == "canceled",
   f"E#{tidE} cancel={r_e.get('ok')}，终态={tE_end['status']}，已下载 {tE_end['done']}/{tE_end['total']} 集")

api("/api/task_add", {"text": "https://narto-drama.com/detail/watch/not-a-real-drama-xyz?lang=zh-TW",
                      "out": ROOT})
tidC = new_task_id()
tC_end = wait_task(tidC, "failed", 420)
a_now = task_by(tidA) or {}
ok("7c.失败隔离", tC_end["status"] == "failed" and bool(tC_end["error"])
   and a_now.get("status") in ("downloading", "verifying", "merging", "done"),
   f"假链接#{tidC} failed（{tC_end['error'][:50]}），A状态={a_now.get('status')}")

same_cnt = sum(1 for t in get_tasks() if "Divorces" in t["title"])
ok("7d.去重", (not r2.get("ok", True)) or len(r2.get("skipped", [])) > 0
   or same_cnt == 1,
   f"重复提交 skipped={r2.get('skipped', [])}，同名任务数={same_cnt}")

tA_end = wait_task(tidA, "done", 1800)
ok("7f.任务A全流程", tA_end["status"] == "done"
   and not tA_end["fails"] and not tA_end["bad"],
   f"任务#{tidA}《{tA_end['title']}》{tA_end['total']}集 "
   f"fails={tA_end['fails']} bad={tA_end['bad']} -> {tA_end['out']}")
fullA = os.path.join(tA_end["out"], "FULL.mp4")
szA = os.path.getsize(fullA) // 1048576 if os.path.exists(fullA) else 0
_r = subprocess.run([F, "-hide_banner", "-i", fullA], capture_output=True,
                    text=True, timeout=120) if szA else None
_dur = re.search(r"Duration: (\S+)", _r.stderr).group(1) if _r else "?"
_res = re.search(r"(\d{3,4})x(\d{3,4})", _r.stderr) if _r else None
ok("7g.任务A成片", szA > 100,
   f"FULL.mp4={szA}MB 时长={_dur} 分辨率={_res.group(0) if _res else '?'}")

# ---------- 4 任务链接定位 ----------
d4 = S.DramaTool().resolve_task("1062568559", "dramawave")
ok("4.任务链接定位", d4["title"] == "Love Games with My Dragon Boss"
   and d4["official_eps"] == 51,
   f"task 1062568559 → 《{d4['title']}》{d4['official_eps']}集")

# ---------- 8 无损合成（任务 A 自动合成产物，不再重复 50 集转码） ----------
fullM = fullA
szM = szA
ok("8.无损合成", tA_end["status"] == "done" and szM > 100,
   f"任务A自动合成 FULL.mp4={szM}MB，时长={_dur}，分辨率={_res.group(0) if _res else '?'}")

_rc8, err8 = S.ff_run([F, "-nostdin", "-v", "error", "-i", fullM, "-f", "null", "-"], 900)
_nerr8 = len([l for l in err8.splitlines() if l.strip()])
_r8 = subprocess.run([F, "-hide_banner", "-i", fullM], capture_output=True,
                     text=True, timeout=120)
_vlines = [l for l in _r8.stderr.splitlines() if ": Video:" in l]
_alines = [l for l in _r8.stderr.splitlines() if ": Audio:" in l]
_res8 = re.search(r"(\d{3,4})x(\d{3,4})", _vlines[0]) if _vlines else None
for _tt in ("10", "300", "1000"):
    subprocess.run([F, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", _tt, "-i", fullM, "-frames:v", "1",
        os.path.join(tA_end["out"], f"check_{_tt}s.png")],
        capture_output=True, timeout=120)
_frames = [f"check_{_tt}s.png" for _tt in ("10", "300", "1000")
           if os.path.exists(os.path.join(tA_end["out"], f"check_{_tt}s.png"))]
ok("8a.成片核验", _nerr8 == 0 and len(_vlines) == 1 and _res8 and len(_frames) == 3,
   f"全量解码错误={_nerr8}，视频轨={len(_vlines)}条({_res8.group(0) if _res8 else '?'}"
   f")，抽帧留档={_frames}")

# 8b 样例剧混装子集：1/2/7/27/32 集（4 种分辨率 + HE-AAC/HE-AACv2）
MIX = os.path.join(ROOT, "v26_mixed")
os.makedirs(MIX, exist_ok=True)
mixeps = [1, 2, 7, 27, 32]
for _no in mixeps:
    shutil.copy(os.path.join(SAMPLE, f"ep{_no:02d}.mp4"),
                os.path.join(MIX, f"ep{_no:02d}.mp4"))
tB = S.Task(drama={"id": "mix-test-v26", "title": "混装合成测试v26",
                   "platform": "local", "eps": {n: {} for n in mixeps}},
            out_dir=MIX, mode="merge")
okb, msgb = S.TMGR.add(tB)
tB_end = wait_task(tB.id, "done", 900)
fullB = os.path.join(tB_end["out"], "FULL.mp4")
_rb = subprocess.run([F, "-hide_banner", "-i", fullB], capture_output=True,
                     text=True, timeout=120) if os.path.exists(fullB) else None
_vb = [l for l in (_rb.stderr.splitlines() if _rb else []) if ": Video:" in l]
_ab = [l for l in (_rb.stderr.splitlines() if _rb else []) if ": Audio:" in l]
_rcb, errb = S.ff_run([F, "-nostdin", "-v", "error", "-i", fullB,
                       "-f", "null", "-"], 900)
_nb = len([l for l in errb.splitlines() if l.strip()])
# 期望时长 = 5 集之和
expect = 0.0
for _no in mixeps:
    rr = subprocess.run([F, "-hide_banner", "-i", os.path.join(MIX, f"ep{_no:02d}.mp4")],
                        capture_output=True, text=True, timeout=120)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", rr.stderr)
    if m:
        expect += int(m.group(1))*3600 + int(m.group(2))*60 + float(m.group(3))
mg = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", _rb.stderr) if _rb else None
got = int(mg.group(1))*3600 + int(mg.group(2))*60 + float(mg.group(3)) if mg else 0
for _tt in ("20", "120"):
    subprocess.run([F, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", _tt, "-i", fullB, "-frames:v", "1",
        os.path.join(MIX, f"mix_{_tt}s.png")], capture_output=True, timeout=120)
ok("8b.混装剧合成（视频+音频统一）", okb and tB_end["status"] == "done"
   and len(_vb) == 1 and "h264" in _vb[0] and _nb == 0
   and abs(got-expect) < 2.0,
   f"5集混装(4分辨率+HE-AAC/v2) done，轨={'h264' if _vb and 'h264' in _vb[0] else '?'}"
   f"/{'aac(L)' if _ab and 'LC' in _ab[0] else '?'}，解码错误={_nb}，"
   f"时长 {expect:.1f}s->{got:.1f}s")

# ---------- 9 任务管理 ----------
n_clear = api("/api/clear_finished", {}).get("removed", 0)
final_tasks = get_tasks()
ok("9.任务管理", tE_end["status"] == "canceled"
   and all(t["id"] not in (tidC, tidQ, tB.id) for t in final_tasks),
   f"E#{tidE} 取消于阶段边界，清除已完成任务 {n_clear} 个，剩余={len(final_tasks)}")

print("\n=== SUMMARY:", sum(1 for _, c, _ in results if c), "/", len(results), "PASS ===", flush=True)
