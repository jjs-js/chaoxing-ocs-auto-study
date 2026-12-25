# 异常处理手册（刷课值守）

按“症状 → 判断 → 处理”查。所有 CDP 操作都用 `scripts/cdp_helper.py`。

## 1. 403 / 出口 IP 被超星封

- 症状：页面文本 `很抱歉，您没有权限访问这个页面！`（或 `请检查网络连接是否正常`），`curl -s -o /dev/null -w '%{http_code}' https://mooc1.chaoxing.com/...` 返回 403；`curl -s ifconfig.me` 是同一 IP。
- 原因：短时间大量请求导致出口 IP 进超星 WAF 黑名单。
- 处理：**停手，等约 20 分钟**让云电脑被平台回收（回收后会换出口 IP），或请用户在豆包云电脑页面点「重启」（更快）。恢复后先 `curl -s ifconfig.me` 确认 IP 变了、课程页 200，再按 `deploy.md` 第 2~8 步重做。
- 不要：反复刷新硬刷，会让 IP 继续被封。

## 2. 云电脑被平台回收（重启）

- 症状：`uptime -s` 变新；`/tmp` 下脚本全没了；`page_targets()` 只剩 `about:blank`；`/var/run/gem/browser-supervisor.json` 里没有 `--load-extension`；进度巡检进程没了。
- 处理：`deploy.md` 第 2 步起重做。`/home/user` 下的东西（`$WORK/ocs.user.js`、`~/.config/OCS Desktop/.../scriptcat`、进度日志）都还在。
- 另外：云电脑里 `sudo -n reboot` 无 systemd 不起作用，`reboot -f` 是 EPERM，sysrq 被拦 → 只能靠平台回收或用户手动点重启。

## 3. 页面 JS 卡死 / 无响应

- 症状：`Runtime.evaluate` 超时；`Page.captureScreenshot` 返回 `Internal error`；`Page.handleJavaScriptDialog` 说没有对话框；renderer CPU 很低。
- 处理：对课程 tab `call(ws, "Page.reload")` → 等 10 秒 → 再 evaluate 验证。进度不会丢（OCS 重新接管、接着来）。实测在章节测验弹窗阶段重载也能自动接着答题。

## 4. 「提示 确认提交？」弹窗

- 症状：页面文本里出现 `提示 确认提交？ 提交 取消`。
- 判断：多数是 OCS 答题后的过渡态，几秒到 1~2 分钟会自己提交并跳下一节（曾观察到随后截图显示 100 分）。
- 处理：先等；1~2 分钟仍不动 → 找到弹窗里的「提交」按钮点一下（JS 或真实鼠标均可），或 `Page.reload`。

## 5. 「全部任务点已完成！」弹窗（OCS 自绘，shadow DOM）

- 症状：OCS 面板里弹出自绘 modal，文字 `全部任务点已完成！`；`document.querySelector` 找不到（closed shadow root）。
- 处理（CDP DOM 树找文本节点 → resolve → 从 getRootNode() 里找按钮点）：
  ```python
  doc = call(ws, "DOM.getDocument", {"depth": -1, "pierce": True})["root"]
  # 遍历 children + shadowRoots，找 nodeType==3 且 nodeValue 含「全部任务点已完成」的节点 nodeId
  r = call(ws, "DOM.resolveNode", {"nodeId": text_node_id})
  call(ws, "Runtime.callFunctionOn", {
      "objectId": r["object"]["objectId"],
      "functionDeclaration": "function(){ const b=this.getRootNode().querySelector('button.modal-confirm-button'); if(b){b.click(); return true;} return false; }",
      "returnByValue": True,
  })
  ```
- 关掉后去课程列表页确认任务点 100%。

## 6. 阅读任务点（OCS 不自动处理）

- 症状：所有视频都播完，目录里 `6.1 阅读` 之类的章节仍是未完成图标；OCS 提示视频任务点已完成。
- 处理：进入该章节页 → 递归 iframe 找含「去阅读」的可点元素（如 SPAN）`click()`：
  ```js
  (() => { function find(doc){ for (const el of doc.querySelectorAll('span,a,div')) if ((el.innerText||'').trim()==='去阅读') return el;
    for (const f of doc.querySelectorAll('iframe')) { try { const r = find(f.contentDocument); if (r) return r; } catch(e){} } return null; }
    const r = find(document); if (r) { r.click(); return 'clicked'; } return 'not found'; })()
  ```
  → 会新开一个标签 `mooc-ans/ztnodedetailcontroller/visitnodedetail?...`（电子书阅读页）→ 停 5~10 秒 → `Target.closeTarget({"targetId": 新标签的id})` → `Target.activateTarget({"targetId": 课程tab id})` 切回课程 tab（不切回的话课程 tab 变 hidden，OCS 弹黄条警告）。
- 完成后回目录确认该章节 `icon_Completed` 出现。

## 7. 视频暂停 / 不动 / OCS 停了

1. `video_status.py --json` 看 `paused`、`vis`、`t` 是否在涨。
2. `vis != visible` → `Target.activateTarget` 把课程 tab 切回前台。
3. 点 OCS 面板的「课程学习」重新启动自动学习（面板是 closed shadow DOM，用 `DOM.getDocument(pierce)` 找文本节点 → `.click()`；或 `Input.dispatchMouseEvent` 真实点击面板上的坐标）。
4. 还不行 → `Page.reload` 课程 tab，等 10 秒，再看 `video_status.py`。
5. 如果日志出现 `没找到视频（…）` 且停在测验/阅读：等 1~2 分钟让 OCS 处理。

## 8. 「今日视频任务点完成数已达上限…」

- 页面 HTML 模板里自带的隐藏提示文字，不代表出错；以目录 ✓ 和任务点进度为准。若真到上限（进度不涨），让用户次日再刷。

## 9. 登录态失效 / 验证码

- 症状：`video_status.py` 报 `state=login` 或日志 `学习通登录态失效（停在登录页）`；页面是登录表单或二维码。
- 处理：按 `deploy.md` 第 5 步重新登录（手机号+密码，或截图二维码让用户扫）。不能用脚本过验证码/滑块 → 截图发用户。
- 登录后 `Target.activateTarget` 回课程 tab，`video_status.py` 确认在播。

## 10. 查进度 / 判断是否收工

- 课程列表页：`Target.createTarget` 打开 `https://mooc2-ans.chaoxing.com/mooc2-ans/visit/interaction`（新标签，别动课程 tab），读文本里每门课的 `任务点进度: x/y p%`，读完关掉这个临时标签。
- 目录：课程页 top document 里 `document.querySelectorAll('.posCatalog_select')`，每项是否有 `.icon_Completed`；`.posCatalog_yi` 里 `span.orangeNew` 的数字是任务点数（`0` 表示无任务点，不用做）。
- 结果示例：`任务点进度: 122/122 100% 影响力从语言开始 上海戏剧学院 王苏等` → 收工，截图发给用户，然后可以停掉巡检脚本/定时任务（先问用户）。