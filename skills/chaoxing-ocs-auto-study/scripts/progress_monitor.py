#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每 15 分钟把超星课程页的视频进度追加一行到「进度日志.txt」。

后台启动：
    cd <技能目录>/scripts && setsid nohup python3 progress_monitor.py \
        --log <项目目录>/进度日志.txt > /tmp/progress_monitor.out 2>&1 < /dev/null &

日志行格式：
    2026-12-25 03:36:01 | 3.5.5 贯口练习——报书目 | 视频 3:28/19:48 | 播放中 (1x)
    2026-12-25 11:51:01 | 页面上没找到视频（6.1 阅读）
页面被切到后台（visibilityState != visible）时行尾会带 ⚠️，说明可能被 OCS 判为未聚焦而暂停。
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import video_status as vs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=os.path.join(os.getcwd(), "进度日志.txt"))
    ap.add_argument("--interval", type=int, default=900, help="秒，默认 900 = 15 分钟")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.log)), exist_ok=True)
    while True:
        try:
            line = vs.fmt_line(vs.probe())
        except Exception as e:  # 巡检脚本自己不能死
            line = "%s | 检查失败: %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), e)
        with open(a.log, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        time.sleep(a.interval)


if __name__ == "__main__":
    main()