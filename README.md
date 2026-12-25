# 超星网课自动刷课 · chaoxing-ocs-auto-study

> 一个给 **AI Agent** 用的技能仓库（Agent Skill）：在豆包云电脑的 Chrome 上，用 **ScriptCat 扩展 + OCS 网课助手 v5.11.0 + 言溪题库** 自动刷超星学习通（mooc1.chaoxing.com / mooc2-ans.chaoxing.com）网课，并附带部署指南、15 分钟进度巡检、整夜值守和异常恢复手册。

---

## 🤖 如果你是 AI Agent —— 先读这里

1. **读 [`skills/chaoxing-ocs-auto-study/SKILL.md`](skills/chaoxing-ocs-auto-study/SKILL.md)** —— 完整操作手册（流程、命令、OCS 面板操作要点）。
2. 要部署 / 云电脑被回收后重装 → 读 [`references/deploy.md`](skills/chaoxing-ocs-auto-study/references/deploy.md)（命令级 0→9 步）。
3. 遇到异常（403 封 IP、云电脑回收、页面卡死、弹窗、阅读任务点、登录失效…）→ 读 [`references/troubleshoot.md`](skills/chaoxing-ocs-auto-study/references/troubleshoot.md)。
4. 辅助脚本在 [`skills/chaoxing-ocs-auto-study/scripts/`](skills/chaoxing-ocs-auto-study/scripts/)（Python 3 + `websocket-client`）。
5. 装进技能目录即可被自动发现：把 `skills/chaoxing-ocs-auto-study/` 整个文件夹拷到你的 skills 目录（豆包：`<workspace>/.user_skills/`；也兼容 `.claude/skills/`、`.agents/skills/` 等 `SKILL.md` 约定）。
6. **运行时向用户询问**：学习通账号+密码（或让用户扫码）、言溪题库 token。**不要把手机号、密码、token、Cookie 写进任何文件、日志或回复里。**
7. 平台定时任务最短间隔 1 小时；15 分钟粒度的进度日志由 `scripts/progress_monitor.py` 在云电脑本地写。

触发示例（对 Agent 说）：

- 「用 `$chaoxing-ocs-auto-study` 在这台云电脑上部署 OCS 刷学习通网课，课程链接是 …，账号 … 密码 …，题库 token …」
- 「每小时看一眼学到哪了，卡住就重启，别让刷课停下来」
- 「云电脑重启了，帮我把刷课环境重新拉起来」

---

## 这个仓库里有什么

```text
chaoxing-ocs-auto-study/
├── README.md                       ← 你正在看的（人 + Agent 入口）
├── AGENTS.md                       ← 给 AI Agent 的精简指引（Codex/Claude 等自动读）
├── .gitignore
└── skills/
    └── chaoxing-ocs-auto-study/    ← 可直接拷进 skills 目录的完整技能
        ├── SKILL.md                主手册：现状速查 → 部署 → 值守 → 汇报 → 收工判定
        ├── agents/
        │   ├── doubao.yaml         豆包技能面板显示名配置
        │   └── openai.yaml         （同构）
        ├── references/
        │   ├── deploy.md           从零 / 回收后完整部署步骤（命令级）
        │   └── troubleshoot.md     异常处理手册（10 类）
        ├── scripts/
        │   ├── cdp_helper.py       Chrome DevTools Protocol 极简助手
        │   ├── video_status.py     一次读数：章节 + 视频 m:ss/dur + 是否暂停
        │   └── progress_monitor.py 每 15 分钟写一行进度到 进度日志.txt
        └── assets/                 （可选）放 OCS 用户脚本副本
```

> OCS 用户脚本 `ocs.user.js`（约 1 MB）**不随仓库提交**：部署时从官方 CDN 下载到 `$WORK/ocs.user.js`：
> `curl -fsSL https://cdn.ocsjs.com/ocs.user.js -o "$WORK/ocs.user.js"`（当前版本 v5.11.0）。

## 它都能干什么

| 阶段 | 内容 |
| --- | --- |
| **部署** | 改 Chrome supervisor 配置加载 ScriptCat 扩展 → 开 `userScriptsAccess` → 本地 http 服务装 `ocs.user.js` → 登录学习通（CDP `Input.insertText` + 真实鼠标点击）→ 在 OCS 面板（closed shadow DOM）配言溪题库 → 打开课程页开始自动学习 |
| **值守** | 循环 `Wait 240~290s` + 巡检：保持云电脑活跃不被回收；`video_status.py` 看是否还在播；`进度日志.txt` 每 15 分钟记一行 |
| **汇报** | 「学到哪一节 + 视频几分几秒/总时长 + 是否在播」，附最近几条 15 分钟日志 |
| **自愈** | 403 封 IP → 等 20 分钟平台回收换 IP / 手动重启；云电脑被回收 → 按 `deploy.md` 第 2 步起重做；页面 JS 卡死 → `Page.reload`；「确认提交？」弹窗 → 等它自动提交；「全部任务点已完成！」shadow DOM 弹窗 → `button.modal-confirm-button` 关掉；阅读任务点 → 递归 iframe 点「去阅读」；视频暂停 → 点 OCS 面板「课程学习」重启 |
| **收工** | 课程列表页 `任务点进度: x/x 100%` + 目录章节全 ✓（0 任务点的问卷调查不用做） |

## 环境要求

- **豆包云电脑**（Linux，`vm` 环境）：主 Chrome 带 CDP 调试端口 `http://127.0.0.1:9222`，由 `/var/run/gem/browser-supervisor.json` 拉起。**别用 omni_device_use / gcu 的内置浏览器**（独立 profile，没扩展没登录态）。
- Chrome 能开开发者模式、加载解压扩展。ScriptCat 1.5.1 扩展目录：`~/.config/OCS Desktop/downloads/extensions/scriptcat`（来自 OCS 桌面端自动下载；也可从 ScriptCat GitHub release 解压）。
- Python 3 + `websocket-client`（云电脑自带）。
- 言溪题库 token（用户自备，`https://tk.enncy.cn/`）。
- 换到别的 Linux 机器？只要 Chrome 跑着 `--remote-debugging-port=9222`，把 `deploy.md` 第 2 步（改 supervisor 配置）换成自己的 Chrome 启动参数，其余通用。

## 它到底怎么工作的（30 秒版）

1. Chrome 的 CDP 端口 9222 让你（Agent）能用 `Runtime.evaluate`、`Input.dispatchMouseEvent`、`DOM.getDocument(pierce)` 等命令读页面、点按钮、填表单——包括 **closed shadow DOM** 里的 OCS 面板。
2. **OCS 网课助手**（ScriptCat 用户脚本）挂在超星课程页上：自动播视频、视频完自动做章节测验、跳下一节。
3. 章节测验靠 **言溪题库** 搜答案（OCS 的「全局设置 → 题库配置」里填 JSON，POST `https://tk.enncy.cn/query`，token 来自用户）。
4. 云电脑**闲置约 20 分钟会被平台回收**（`/tmp`、`/runtime`、`/var/run` 清空，`/home/user` 保留）→ 值守时用 `Wait` 循环保活；被回收后按 `deploy.md` 重新挂扩展、登录、配题库即可接着刷。
5. 出口 IP 被超星 WAF 封（403「很抱歉，您没有权限访问这个页面！」）→ 停手等回收换 IP（约 20 分钟）或让用户手动重启。

## 安全与隐私

- 仓库里 **没有任何** 账号、密码、token、Cookie 或登录态。
- 题库配置 JSON 只出现在 `references/deploy.md` 里，token 位置是占位符 `<TOKEN>`，运行时由用户提供。
- 遵守所在学校/平台的规定，仅用于个人学习辅助。

## 第三方组件

- [OCS 网课助手](https://docs.ocsjs.com)（作者 enncy，MIT）——用户脚本 `https://cdn.ocsjs.com/ocs.user.js`（v5.11.0，部署时下载，不随仓库提交）。
- [ScriptCat](https://github.com/scriptscat/scriptcat) 浏览器扩展（MV3 用户脚本管理器）。
- 言溪题库 `https://tk.enncy.cn/`（第三方搜题服务）。
