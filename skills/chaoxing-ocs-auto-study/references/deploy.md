# 部署流程（云电脑 Chrome + ScriptCat + OCS 网课助手）

> 全程用 `scripts/cdp_helper.py`（`page_targets / browser_ws / connect_target / call / ev / shot / click / type_text`）+ Bash 操作。
> 记 `WORK` = 项目工作目录，例如 `/home/user/Doubao/chats/<chat_id>/OCS网课助手`。`/home/user` 在云电脑回收后保留；`/tmp`、`/runtime`、`/var/run` 会被清空。

## 0. 前置检查

```bash
curl -s http://127.0.0.1:9222/json/version | head -5      # Chrome 调试端口在不在
pgrep -af "/opt/browser/chrome" | head -3                  # 主进程 cmdline 里 --user-data-dir=/runtime/aio/app-data/browser
sudo -n cat /var/run/gem/browser-supervisor.json | head -40  # supervisor 配置（Chrome 的启动 args）
```

- Chrome 由 supervisor 拉起，`--load-extension` 只能通过改 supervisor 配置生效（云电脑回收后该文件复位，要重加）。
- `python3 -c "import websocket"` 要能导入（`websocket-client`，云电脑自带）。

## 1. 准备文件与扩展目录

```bash
WORK=/home/user/Doubao/chats/<chat_id>/OCS网课助手
mkdir -p "$WORK"
# OCS 用户脚本（约 1 MB）：本地已有副本就 cp，否则从官方 CDN 下载
[ -f <skill目录>/assets/ocs.user.js ] && cp <skill目录>/assets/ocs.user.js "$WORK/ocs.user.js" || curl -fsSL https://cdn.ocsjs.com/ocs.user.js -o "$WORK/ocs.user.js"
head -4 "$WORK/ocs.user.js"    # 应看到 // ==UserScript== 和 @version 5.11.0
ls "/home/user/.config/OCS Desktop/downloads/extensions/scriptcat/manifest.json"   # ScriptCat 扩展目录（1.5.1，MV3）
```

ScriptCat 目录不存在时的两条来源（任选）：
1. 装 OCS 桌面端：下载 `https://github.com/ocsjs/ocs-desktop/releases/latest` 里的 `ocs-*-setup-linux-amd64.deb`（约 107MB），`sudo -n dpkg -i`（或 `apt install ./xxx.deb` 补依赖），在 `DISPLAY=:99` 下启动一次 OCS 桌面端，它会自动把 ScriptCat 下载到 `~/.config/OCS Desktop/downloads/extensions/scriptcat`。
2. 从 `https://github.com/scriptscat/scriptcat/releases` 下载扩展 zip 解压到 `$WORK/scriptcat/`（必须有 `manifest.json` 在根）。

## 2. Chrome 加 `--load-extension` 并重启它

```bash
python3 - <<'EOF'
import json, subprocess
p = "/var/run/gem/browser-supervisor.json"
cur = subprocess.run(["sudo","-n","cat",p], capture_output=True, text=True).stdout
open("/home/user/Doubao/chats/<chat_id>/OCS网课助手/browser-supervisor.backup.json","w").write(cur)  # 备份
d = json.loads(cur)
ext = "/home/user/.config/OCS Desktop/downloads/extensions/scriptcat"
arg = "--load-extension=" + ext
if not any(a.startswith("--load-extension") for a in d["browser"]["args"]):
    d["browser"]["args"].append(arg)
open("/tmp/sup_new.json","w",encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2))
subprocess.run(["sudo","-n","cp","/tmp/sup_new.json",p], check=True)
print("ok", arg)
EOF
# 找 Chrome 主进程（cmdline 含 --user-data-dir=/runtime/aio/app-data/browser 的那个），kill 掉，几秒后 supervisor 会重新拉起
pgrep -f "/opt/browser/chrome .*--user-data-dir=/runtime/aio/app-data/browser" | head -1
sudo -n kill -TERM <pid>; sleep 3
curl -s http://127.0.0.1:9222/json/version | head -3     # 应重新返回
```

## 3. 给 ScriptCat 开「允许用户脚本」权限

1. 用 browser ws 开 chrome://extensions 标签：
   ```python
   bw = browser_ws()
   t = call(bw, "Target.createTarget", {"url": "chrome://extensions"})["targetId"]
   # 等 1 秒，从 page_targets() 找到 url 是 chrome://extensions 的 target，connect_target 它的 webSocketDebuggerUrl
   ```
2. 在该 tab 里 `ev(ws, "...")` 执行（`chrome.developerPrivate` 只在 chrome://extensions 页面可用）：
   ```javascript
   (async () => {
     await chrome.developerPrivate.updateProfileConfiguration({inDeveloperMode: true});
     const infos = await chrome.developerPrivate.getExtensionsInfo();
     const sc = infos.find(e => /scriptcat|脚本猫/i.test(e.name || '')
                           || e.id === 'bfiojccklbchfiihbdbghdnmceiapeif');
     if (!sc) return JSON.stringify({ok:false, names: infos.map(e=>e.name)});
     await chrome.developerPrivate.updateExtensionConfiguration({extensionId: sc.id, userScriptsAccess: true});
     return JSON.stringify({ok:true, id: sc.id, name: sc.name});
   })()
   ```
   **扩展 id 以这里返回的 `sc.id` 为准**（unpacked 扩展 id 取决于加载路径，不要写死）。
   实测（2026-12-26）中文界面下 `getExtensionsInfo()` 的 `name` 是 **「脚本猫」**（不是 scriptcat），所以匹配条件必须带 `脚本猫`；匹配不到就先打印 `infos.map(e=>[e.id,e.name])` 人工挑。

## 4. 装 OCS 用户脚本

```bash
cd "$WORK" && (setsid nohup python3 -m http.server 8765 --bind 127.0.0.1 > /tmp/ocs_http.log 2>&1 < /dev/null &)
curl -sI http://127.0.0.1:8765/ocs.user.js | head -2   # 200
```
- 用 browser ws `Target.createTarget({"url":"http://127.0.0.1:8765/ocs.user.js"})`；ScriptCat 会接管并新开安装页（title 里含 ScriptCat，url `chrome-extension://<id>/src/install.html`）。
- 在安装页 `ev`: `[...document.querySelectorAll('button')].map(b=>b.innerText)` 找文案含「安装」的按钮，`b.click()`（或 `Input.dispatchMouseEvent` 真实点）。
- 装好后 ScriptCat 管理页能看到「OCS 网课助手 v5.11.0」。

## 5. 登录学习通

- 新标签打开 `https://mooc1.chaoxing.com/mycourse/studentstudy?...`（未登录会跳登录页）或直接 `https://passport2.chaoxing.com/login`；用页面里的手机号+密码表单（input placeholder 可能是「手机号」「密码」，也可能是手机号/学号切换，按实际 DOM 找）。
- 填法：先 `click` 进输入框 → `type_text(ws, 账号)` → 同理密码 → 用 `center_of(ws, '<登录按钮选择器>')` 取中心点 → `click(ws, x, y)`。
  - **登录按钮必须 `Input.dispatchMouseEvent` 真实点击**，JS 的 `.click()` 可能不触发提交。
  - 例：某个学校门户登录页按钮是 `.btn-container`，1920×1080 视口下中心约 (959, 608)，尺寸 360×48。
  - 密码框若是 `type=password`，也可用 `ev` 直接赋值 + 派发 input 事件，但通常 `Input.insertText` 最稳。
- 出现验证码/滑块/人脸 → 截图发给用户，让他处理（或发二维码登录图让他扫）。
- 登录成功后 `page_targets()` 里应能看到学习通各页；把课程标签 `Target.activateTarget`。

## 6. 配言溪题库（OCS 面板是 closed shadow DOM）

用 CDP 完整 DOM 树（`DOM.getDocument(depth=-1, pierce=True)`）遍历 `children`+`shadowRoots`，按文字或 `value`/`placeholder` 属性找节点 → `DOM.resolveNode` → `Runtime.callFunctionOn` → `this.click()`。
**注意**：「点击进入配置」是 `<input type=button value="点击进入配置">`，innerText 为空，必须读 attributes 的 value。

顺序（以 1920×1080 实测为准，文字优先）：
1. 面板 hover/点击「通用」（tab）
2. 「全局设置」
3. 「点击进入配置」→ 弹出含 textarea 的弹窗
4. 聚焦 textarea（`ev` 里 `document.activeElement` 或先点坐标），`Input.insertText` 填入下面 JSON（把 `<TOKEN>` 换成用户提供的言溪 token）
5. 点「保存配置」→ 看到 `言溪题库 连接成功(200)`（延迟不确定，几百毫秒）

```json
[{"name":"言溪题库","homepage":"https://tk.enncy.cn/","url":"https://tk.enncy.cn/query","method":"post","type":"GM_xmlhttpRequest","contentType":"json","headers":{"Content-Type":"application/json"},"data":{"token":"<TOKEN>","title":"${title}","options":"${options}","type":"${type}","images":{"handler":"return (env) => env.images"},"v":"2","suggestion_title":"${suggestion_title}","suggestion_options":"${suggestion_options}"},"handler":"return (res)=>res.code === 0 ? [res.data.answer, undefined, { tags: res.data.tags }] : [res.data.question, res.data.answer, { ai: res.data.ai, tags: res.data.tags }]"}]
```

> 做题前要确认「通用」里已有言溪这一项；表单里 「题库配置」保存后立即生效（每道题用同一 token 调 tk.enncy.cn/query）。

## 7. 打开课程页 & 开始自动学习

- 用 `Target.createTarget`（或复用已有课程 tab）打开 `https://mooc1.chaoxing.com/mycourse/studentstudy?chapterId=<id>&courseId=<...>&clazzid=<...>&cpi=<...>&enc=<...>&mooc2=1&hidetype=0&fanyaVersion=0&openc=<...>`。
- 页面加载后 OCS 面板出现（右下角悬浮球/面板），脚本匹配成功后自动开始；若没有，找到面板里的「课程学习」入口点击重启。
- `Target.activateTarget({"targetId": 课程tab的id})` 保证它是当前活跃 tab（`document.visibilityState == 'visible'`；OCS 发现页面隐藏会弹黄条并可能暂停）。
- 检查：`python3 <skill>/scripts/video_status.py` → 应返回 `state=video ... 播放中 (1x)`。

## 8. 起 15 分钟巡检 + 每小时定时汇报

```bash
cd <skill>/scripts && (setsid nohup python3 progress_monitor.py --log "$WORK/进度日志.txt" > /tmp/progress_monitor.out 2>&1 < /dev/null &)
# 10 秒后 tail -3 "$WORK/进度日志.txt" 确认第一行已写入
```

- 每小时定时汇报：用平台定时任务工具（最短 1 小时）创建；query 写明：读 `进度日志.txt` 最后 4~6 行 + `video_status.py` 活查 → 汇报章节/视频进度/是否在播；暂停就点 OCS 面板「课程学习」；登录失效/验证码就提醒；不输出账号密码 token。创建前先重读 `doubao-cron-scheduler` SKILL.md 获取当前 schema。

## 9. 值守保活（避免云电脑被回收）

- 云电脑闲置约 20 分钟被平台回收（开机时间 `uptime -s` 变化、`/tmp` 清空、Chrome 回默认 profile）。
- 保活：循环执行 `Wait(240~290)` → Bash 跑第 0 步的速查三件套。永不结束，直到用户说停或课程刷完。
- 回收后：从上面第 2 步重做（`~/.config/.../scriptcat` 还在，`$WORK/ocs.user.js` 还在，/tmp 的清掉了要重建 `http.server` / `tiku_config.json` → 重新登录 → 重新配题库 → 重新打开课程页 → 重启巡检）。