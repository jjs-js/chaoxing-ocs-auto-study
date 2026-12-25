#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""极简 Chrome DevTools Protocol 助手（云电脑主 Chrome：http://127.0.0.1:9222）。

注意：Chrome 会校验 WebSocket Origin，连接时必须带 origin="http://127.0.0.1"，
否则握手会被拒（403 / "Rejected an incoming WebSocket connection"）。

常用：
    from cdp_helper import page_targets, connect_target, call, ev, shot, click
    ts = page_targets()                    # 所有 page 类型标签
    ws = connect_target(ts[0]["webSocketDebuggerUrl"])
    ev(ws, "document.title")               # Runtime.evaluate，返回 JS 值
    shot(ws, "/tmp/a.jpg")                 # Page.captureScreenshot
    click(ws, 354, 447)                    # 真实鼠标点击（Input.dispatchMouseEvent）
"""
import base64
import json
import time
import urllib.request

import websocket

CDP = "http://127.0.0.1:9222"
_next_id = 0


def page_targets():
    """当前所有 type=page 的标签：{id,title,url,webSocketDebuggerUrl}"""
    data = json.loads(urllib.request.urlopen(CDP + "/json/list", timeout=5).read())
    return [t for t in data if t.get("type") == "page"]


def browser_ws():
    """连到 browser 级 target（Target.createTarget / closeTarget / activateTarget 用）。"""
    v = json.loads(urllib.request.urlopen(CDP + "/json/version", timeout=5).read())
    return connect_target(v["webSocketDebuggerUrl"])


def connect_target(ws_url):
    return websocket.create_connection(ws_url, timeout=60, origin="http://127.0.0.1")


def call(ws, method, params=None, timeout=60):
    """发一条 CDP 命令并等它的响应（忽略事件消息）。"""
    global _next_id
    _next_id += 1
    mid = _next_id
    ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
    deadline = time.time() + timeout
    while time.time() < deadline:
        msg = json.loads(ws.recv())
        if msg.get("id") == mid:
            if "error" in msg:
                raise RuntimeError("%s -> %s" % (method, msg["error"]))
            return msg.get("result", {})
    raise TimeoutError(method)


def ev(ws, expression, await_promise=True):
    """Runtime.evaluate，按值返回。expression 可以是 IIFE 字符串。"""
    r = call(ws, "Runtime.evaluate", {
        "expression": expression,
        "returnByValue": True,
        "awaitPromise": await_promise,
    })
    if "exceptionDetails" in r:
        raise RuntimeError(json.dumps(r["exceptionDetails"], ensure_ascii=False)[:500])
    return r.get("result", {}).get("value")


def shot(ws, path, fmt="jpeg", quality=80):
    """截图存到 path（.jpg 用 jpeg 省体积）。"""
    params = {"format": fmt}
    if fmt == "jpeg":
        params["quality"] = quality
    r = call(ws, "Page.captureScreenshot", params)
    with open(path, "wb") as f:
        f.write(base64.b64decode(r["data"]))
    return path


def click(ws, x, y, button="left"):
    """真实鼠标点击：JS 的 element.click() 对很多登录按钮无效，必须走 Input 事件。"""
    for t in ("mousePressed", "mouseReleased"):
        call(ws, "Input.dispatchMouseEvent", {
            "type": t, "x": x, "y": y, "button": button, "clickCount": 1,
        })
        time.sleep(0.05)


def type_text(ws, text):
    """向当前焦点输入框插入文本（先点一下输入框或用 DOM.focus 聚焦）。"""
    call(ws, "Input.insertText", {"text": text})


def center_of(ws, selector):
    """返回选择器命中的第一个元素中心点 (x, y)（页面视口坐标）。"""
    js = """(() => {
      const el = document.querySelector(%s);
      if (!el) return null;
      const r = el.getBoundingClientRect();
      return [Math.round(r.left + r.width/2), Math.round(r.top + r.height/2)];
    })()""" % json.dumps(selector)
    return ev(ws, js)


# ---------- OCS 面板（closed shadow DOM）相关 ----------

def dom_walk_find(ws, needles):
    """在 CDP 完整 DOM 树（pierce=true，可穿透 shadow DOM）里找含 needles 的文本/属性节点。

    返回 [nodeId, ...]，拿到 nodeId 后可：
        r = call(ws, "DOM.resolveNode", {"nodeId": node_id})
        call(ws, "Runtime.callFunctionOn", {
            "objectId": r["object"]["objectId"],
            "functionDeclaration": "function(){ this.click(); }",
        })
    """
    doc = call(ws, "DOM.getDocument", {"depth": -1, "pierce": True})["root"]
    hits = []

    def walk(n):
        val = n.get("nodeValue") or n.get("nodeName") or ""
        for attr in (n.get("attributes") or [])[1::2]:
            val += " " + attr
        for kw in needles:
            if kw in val:
                hits.append(n.get("nodeId"))
                break
        for key in ("children", "shadowRoots"):
            for c in n.get(key) or []:
                walk(c)

    walk(doc)
    return [h for h in hits if h]