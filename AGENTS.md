# AGENTS.md

This repository is an **AI agent skill** (`chaoxing-ocs-auto-study`) that automates Chaoxing / 学习通 online courses using OCS 网课助手 (v5.11.0 userscript) inside a Chrome browser that exposes a DevTools (CDP) endpoint.

## How to use this repo (read order)

1. **`skills/chaoxing-ocs-auto-study/SKILL.md`** — the operating manual: quick status check → deploy → watch/keep-alive loop → report format → completion check → OCS panel cheat-sheet.
2. **`skills/chaoxing-ocs-auto-study/references/deploy.md`** — full command-level setup (load ScriptCat extension, enable userScripts, install `ocs.user.js`, log in to Chaoxing, configure the 言溪 question-bank in OCS, open the course page, start the 15-min monitor + hourly cron).
3. **`skills/chaoxing-ocs-auto-study/references/troubleshoot.md`** — error handling: 403 IP ban, cloud VM recycle, frozen page JS, “确认提交？” modal, “全部任务点已完成！” shadow-DOM modal, reading task points, paused video, expired login.
4. **`skills/chaoxing-ocs-auto-study/scripts/`** — helper scripts (Python 3 + `websocket-client`):
   - `cdp_helper.py` — connect/evaluate/screenshot/real-click + `DOM.getDocument(pierce)` walker.
   - `video_status.py` — one-shot video status for the Chaoxing tab (`state`, chapter, `m:ss/dur`, paused, visibility).
   - `progress_monitor.py` — appends one progress line every 15 min to a log file.

Install as a skill by copying the folder into the agent's skill directory (Doubao: `<workspace>/.user_skills/`; also works with `.claude/skills/`, `.agents/skills/`, or any `SKILL.md` convention):

```bash
cp -r skills/chaoxing-ocs-auto-study <your-skills-dir>/
```

## Hard rules

- **Never print, log, or persist** the user's phone number, password, question-bank token, or cookies.
- Credentials are supplied by the user at runtime (or the user scans a QR code). They are NOT in this repo.
- The skill drives the **main Chrome** of a Doubao cloud computer via CDP on `http://127.0.0.1:9222`. Do not substitute another browser/profile (e.g. a GUI-automation sandbox browser).
- Do not close Chrome. Do not change OCS settings once the question bank is configured.
- If a captcha/slider appears or the login page loops, stop and tell the user (show a screenshot) instead of guessing.
- Platform cron jobs have a minimum interval of 1 hour; the 15-minute granularity comes from `scripts/progress_monitor.py` running locally.

## Environment assumed

- Doubao cloud computer (Linux `vm`) with Chrome debug port `http://127.0.0.1:9222`, supervised via `/var/run/gem/browser-supervisor.json`.
- ScriptCat extension unpacked at `~/.config/OCS Desktop/downloads/extensions/scriptcat` (or a self-downloaded ScriptCat release).
- `python3` + `websocket-client` available.
- On another Linux box: any Chrome started with `--remote-debugging-port=9222` works — replace the supervisor edit in `deploy.md` step 2 with your own Chrome launch flag.
