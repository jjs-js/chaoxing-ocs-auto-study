#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次读数：超星课程页当前在播视频的状态（章节 / 当前进度 / 总时长 / 是否暂停 / 倍速 / 页面可见性）。

用法：
    python3 video_status.py                               # 打印一行
    python3 video_status.py --log <进度日志.txt>          # 顺便打印日志最后几行
    python3 video_status.py --log <日志> --tail 5
    python3 video_status.py --json

依赖 cdp_helper.py（同目录）。返回 state 可能值：
    video   正常找到 <video>
    novideo 页面在课程里但没视频（阅读/测验/完成等）
    login   跳到登录页（登录态失效）
    nopage  没找到课程标签页
    down    调试端口不可达
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp_helper as cdp

# 递归穿透 iframe 找 <video>；页码名从侧栏 .posCatalog_select 的 active 项拿
JS = r"""(() => {
  function fv(doc){
    try {
      const v = doc.querySelector('video'); if (v) return v;
      for (const f of doc.querySelectorAll('iframe')) {
        try { const d = f.contentDocument; if (d) { const r = fv(d); if (r) return r; } } catch(e){}
      }
    } catch(e){}
    return null;
  }
  let name = '';
  try {
    const a = document.querySelector('.posCatalog_select.active, .posCatalog_active, .currents');
    if (a) name = (a.innerText || '').split('\n')[0].trim();
  } catch(e){}
  if (location.href.indexOf('passport') >= 0 || location.href.indexOf('login') >= 0)
    return JSON.stringify({state:'login'});
  const v = fv(document);
  const vis = document.visibilityState;
  if (!v) return JSON.stringify({state:'novideo', name: name, vis: vis});
  function fmt(s){ s = Math.floor(s||0); return Math.floor(s/60) + ':' + ('0' + (s%60)).slice(-2); }
  return JSON.stringify({state:'video', name: name, t: fmt(v.currentTime), dur: fmt(v.duration),
    paused: v.paused, rate: v.playbackRate, vis: vis});
})()"""


def probe():
    """返回 dict：{state, name, t, dur, paused, rate, vis}。"""
    try:
        targets = cdp.page_targets()
    except Exception as e:
        return {"state": "down", "err": str(e)}
    tgt = None
    for t in targets:
        u = t.get("url") or ""
        if "mooc1.chaoxing.com/mycourse/studentstudy" in u or "mooc2-ans.chaoxing.com/mycourse" in u:
            tgt = t
            break
    if not tgt:
        return {"state": "nopage", "pages": [(t.get("title") or "")[:25] + " | " + (t.get("url") or "")[:70] for t in targets]}
    ws = cdp.connect_target(tgt["webSocketDebuggerUrl"])
    try:
        raw = cdp.ev(ws, JS)
        d = json.loads(raw) if raw else {}
    finally:
        ws.close()
    return d


def fmt_line(d):
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    st = d.get("state")
    if st == "video":
        s = "已暂停" if d.get("paused") else "播放中"
        line = "%s | %s | 视频 %s/%s | %s (%sx)" % (now, d.get("name") or "?", d.get("t"), d.get("dur"), s, d.get("rate"))
        if d.get("vis") and d.get("vis") != "visible":
            line += " | ⚠️ 页面不可见(%s)" % d.get("vis")
        return line
    if st == "login":
        return "%s | 学习通登录态失效（停在登录页）" % now
    if st == "novideo":
        return "%s | 页面上没找到视频（%s）" % (now, d.get("name") or "")
    if st == "nopage":
        return "%s | 未找到学习通课程页，当前标签: %s" % (now, d.get("pages"))
    return "%s | 检查失败: 浏览器调试端口不可达 (%s)" % (now, d.get("err"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", help="进度日志.txt 路径，顺带打印最后几行")
    ap.add_argument("--tail", type=int, default=4)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    d = probe()
    if a.json:
        print(json.dumps(d, ensure_ascii=False))
        return
    print(fmt_line(d))
    if a.log and os.path.exists(a.log):
        lines = open(a.log, encoding="utf-8").read().splitlines()
        print("--- 进度日志最后 %d 行 ---" % a.tail)
        print("\n".join(lines[-a.tail:]))


if __name__ == "__main__":
    main()