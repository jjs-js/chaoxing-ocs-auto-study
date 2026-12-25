---
name: chaoxing-ocs-auto-study
display_name: "超星网课自动刷课"
description: 用豆包云电脑（Linux vm）主 Chrome + ScriptCat 扩展 + OCS 网课助手 v5.11.0 用户脚本，自动刷超星学习通（mooc1.chaoxing.com / mooc2-ans.chaoxing.com）网课：从零部署（挂扩展、装脚本、登录、配言溪题库）、启动自动学习、15 分钟进度日志、每小时汇报、整夜值守保活，以及 403 封 IP / 云电脑被回收 / 页面卡死 / 弹窗 / 阅读任务点等异常恢复。用户提到“超星/学习通刷网课、挂课、看网课进度、OCS 网课助手、网课题库、值守刷课”，或要在另一台云电脑/另一个豆包账号上复现同一套刷课流程时使用。
---

# 超星网课自动刷课

## 总览与边界

- 运行环境：豆包云电脑 `vm`（Linux）。主 Chrome 开 CDP 调试端口 `http://127.0.0.1:9222`（`curl -s http://127.0.0.1:9222/json/list` 看标签）。**不要用 omni_device_use / gcu 的内置浏览器**——那个 profile 独立，没扩展没登录态。
- 组成：`ScriptCat` 扩展 → 载入 OCS 网课助手用户脚本 `ocs.user.js`（v5.11.0；`assets/` 有副本就用，没有就从 `https://cdn.ocsjs.com/ocs.user.js` 下）→ 在超星课程页自动播视频、自动做章节测验（靠言溪题库搜答案）、自动跳下一节。
- 安全：账号手机号、密码、题库 token 只用于操作，**不出现在回复、日志、文件里**。
- 纪律：不要关 Chrome；不要改 OCS 设置；卡住且自动处理不了（验证码、滑块）就截图提醒用户。
- 脚本（都在 `scripts/`）：`cdp_helper.py`（CDP 连接/求值/截图/真实点击/DOM 穿透）、`video_status.py`（一次读数：章节+视频秒数+是否暂停）、`progress_monitor.py`（每 15 分钟写日志）。

## 第 0 步：现状速查（每轮值守都先做）

```bash
date '+%F %T'; uptime -s                       # 云电脑是否被回收（开机时间变了=被回收过）
tail -5 <WORK>/进度日志.txt                     # 15 分钟日志最近几条（WORK=项目目录，如 ~/Doubao/chats/<id>/OCS网课助手）
python3 <skill>/scripts/video_status.py        # 活查：当前章节 / 视频 m:ss/dur / 播放中|已暂停 / 是否可见
```

`video_status.py` 的 state：`video` 正常；`novideo` 在课程页但没视频（阅读/测验/完成）；`login` 登录态失效；`nopage` 没课程标签；`down` 端口连不上。加 `--log <日志>` 会顺带打印日志尾部。

- 若 `uptime -s` 变了 / `/tmp` 里东西没了 / Chrome 只剩 `about:blank` → 云电脑被回收过 → 去 `references/deploy.md` 从「第 2 步」重做。
- 若 state=login → `references/deploy.md` 第 5 步重新登录。
- 若 state=video 但 paused=true 或 vis≠visible → 按 `references/troubleshoot.md` §7 重启 OCS。

## 第 1 步：首次部署 / 重新部署

**完整步骤（含命令）见 `references/deploy.md`**，按顺序共 8 步：

1. 准备 `$WORK/ocs.user.js`（`assets/ocs.user.js` 存在就 cp，否则 `curl -fsSL https://cdn.ocsjs.com/ocs.user.js -o "$WORK/ocs.user.js"`）+ 确认 ScriptCat 扩展目录 `~/.config/OCS Desktop/downloads/extensions/scriptcat` 存在（没有就装 OCS 桌面端启动一次，或从 ScriptCat release 解压）。
2. 改 `/var/run/gem/browser-supervisor.json`，给 `browser.args` 追加 `--load-extension=<scriptcat目录>`，`sudo -n kill -TERM <Chrome 主进程>`，等 2~3 秒 supervisor 自动拉起新 Chrome。
3. 打开 `chrome://extensions`，页内 JS：`chrome.developerPrivate.updateProfileConfiguration({inDeveloperMode:true})` + `updateExtensionConfiguration({extensionId: <ScriptCat 的 id>, userScriptsAccess:true})`。
4. `$WORK` 下 `python3 -m http.server 8765 --bind 127.0.0.1`，新标签打开 `http://127.0.0.1:8765/ocs.user.js` → 安装页点「安装」。
5. 登录学习通（手机号/密码用 `Input.insertText` 填；登录按钮必须 `Input.dispatchMouseEvent` 真实点击）。
6. OCS 面板（**closed shadow DOM，只能走 CDP `DOM.getDocument(pierce)` 找节点再 `.click()`**）→ 通用 → 全局设置 → 点击进入配置 → 填言溪题库 JSON → 保存，看到「言溪题库 连接成功(200)」。
7. 打开课程 `studentstudy` 链接，确认面板「超星学习通-课程学习」在跑；用 `Target.activateTarget` 让课程 tab 保持可见。
8. 起 15 分钟巡检 + 建每小时定时汇报（平台 cron 最小 1 小时；用前重读 `doubao-cron-scheduler` skill）。

## 第 2 步：值守（整夜保活）

云电脑**闲置约 20 分钟会被平台回收重启**（`/tmp`、`/runtime`、`/var/run` 清空，`/home/user` 保留，Chrome 回默认 profile）。所以值守 = 不断循环：

```python
# 每轮：先 Wait(240~290 秒)，再用 Bash 做一次「① date+uptime -s ② tail 日志 ③ video_status.py」
```

- 正常：什么也不用做，等下一轮（可静默）。
- 暂停/卡住：`references/troubleshoot.md` §7。
- 403：`troubleshoot.md` §1（等 20 分钟平台回收换 IP，或请用户手动重启）。
- 回收了：`deploy.md` 第 2~8 步重做一遍（约 5–10 分钟），接着守。
- 每轮顺便扫一眼有没有异常弹窗：`确认提交？`、`全部任务点已完成！` → `troubleshoot.md` §4、§5。

## 第 3 步：汇报格式

2~3 句话：**学到哪一节 + 视频看到几分几秒/总时长 + 是否在播放**（附上最近 2~3 条 15 分钟日志时间点）。全部完成时报「任务点 x/x 100%」。

## 第 4 步：完成判定（收工）

- 课程列表页 `https://mooc2-ans.chaoxing.com/mooc2-ans/visit/interaction` 文本里出现 `任务点进度: x/x 100%`；
- 且目录里带任务点的章节都是 `.icon_Completed`（`document.querySelectorAll('.posCatalog_select')` 配 `.icon_Completed` 数）；0 任务点的「问卷调查」不算。
- OCS 会弹「全部任务点已完成！」（shadow DOM 弹窗）→ 按 `troubleshoot.md` §5 关掉。
- 「阅读」类任务点 OCS 不自动做 → `troubleshoot.md` §6 手动点「去阅读」。

## OCS 面板操作速记（closed shadow DOM）

`document.querySelectorAll` 看不到面板内容。唯一可靠路径：

```python
from cdp_helper import call, connect_target
ws = connect_target(<课程 tab 的 webSocketDebuggerUrl>)
doc = call(ws, "DOM.getDocument", {"depth": -1, "pierce": True})["root"]
# 遍历 node["children"] + node["shadowRoots"] 找 nodeValue / attributes 含关键词的 nodeId
r = call(ws, "DOM.resolveNode", {"nodeId": node_id})
call(ws, "Runtime.callFunctionOn", {"objectId": r["object"]["objectId"],
                                    "functionDeclaration": "function(){ this.click(); }"})
```

- 按钮文字可能是 `value` 属性（如 `<input type=button value="点击进入配置">`），检查时别只看 innerText。
- 弹窗里的 textarea 用 `Input.insertText` 填（先点一下或 `DOM.focus`）。
- OCS 自绘弹窗的按钮选择器：`button.modal-confirm-button`（要从文本节点 `this.getRootNode()` 里找，不要从 document 找）。

## 资源索引

- `references/deploy.md`：从零/回收后完整部署步骤（命令级）。
- `references/troubleshoot.md`：异常处理手册（403、回收、卡死、弹窗、阅读任务点、暂停、登录失效）。
- `assets/ocs.user.js`：OCS 网课助手 5.11.0 用户脚本（约 1 MB，仓库不内置大文件；从 `https://cdn.ocsjs.com/ocs.user.js` 下载，本地已有副本就直接用）。
- `scripts/cdp_helper.py`、`scripts/video_status.py`、`scripts/progress_monitor.py`。