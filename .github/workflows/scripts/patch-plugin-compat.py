#!/usr/bin/env python3
"""兼容上游 API / 行为漂移的插件补丁 (2026-12-17)。

背景
----
新固件 (Z-ImmWrt-20261216) 里两个插件报错, 但版本号和 192.168.32.1 上完全一样,
原因是"版本号没变、内容变了":

1) wechatpush: 上游 luci-base 从 26.322 升到 26.349, 把 hosts 从"普通对象"
   换成了 Hosts 实例 (network.js 里 getMACHints/getIPHints 成了实例方法)。
   插件却把 luci-rpc getHostHints 返回的普通对象直接丢给 luci 自己的
   tools/firewall.js, 而新版 firewall.js 调的是 hosts.getMACHints() /
   hosts.getIPHints()  ->  "hosts.getMACHints is not a function"。
   修法: 给插件的 hosts 对象补一层**非枚举**的兼容方法
   (普通字段原样保留, 所以旧 LuCI 的 for..in 遍历不受影响)。

2) lucky: 上游 luci-app-lucky 2026-12-12 换了新的 base 配置读取逻辑, 要求配置文件
   "root 拥有且组/其他不可读"(实际就是 0600), 但 Lucky 核心 3.5.0 固定把配置写成
   0666 (实测: umask 077 下依然写 0666) -> 新 UI 永远读不到 base 配置 ->
   "Cannot safely read base configuration; check its size and permissions, then refresh"。
   上游改了代码却没升 PKG_RELEASE, 所以版本号看起来一样, 行为却变了。
   修法: 放宽 root_managed (仍然要求 root 拥有 + 单硬链接), 不再强制 0600。

3) 两个插件的 PKG_RELEASE 各 +1: 让版本号能区分新旧, 也避免命中旧包缓存。
"""
import os
import re
import sys

# wechatpush 有普通版和 pro 版两个包, 代码模式一样(都用 luci-rpc getHostHints
# 的普通对象喂给新版 luci 的 tools/firewall.js), 所以两个都打补丁, 哪个被选中都能用。
WECHAT_JS_LIST = [
    ("feeds/zuoxm/luci-app-wechatpush-pro/htdocs/luci-static/resources/"
     "view/wechatpush-pro/config.js", "luci-app-wechatpush-pro"),
    ("feeds/zuoxm/luci-app-wechatpush/htdocs/luci-static/resources/"
     "view/wechatpush/config.js", "luci-app-wechatpush"),
]
LUCKY_LUA = ("feeds/zuoxm/lucky/luci-app-lucky/root/usr/lib/lua/luci/"
             "lucky_core.lua")
WECHAT_MK_LIST = [
    ("feeds/zuoxm/luci-app-wechatpush-pro/Makefile", "luci-app-wechatpush-pro"),
    ("feeds/zuoxm/luci-app-wechatpush/Makefile", "luci-app-wechatpush"),
]
LUCKY_MK = "feeds/zuoxm/lucky/luci-app-lucky/Makefile"

SHIM = (
    "function __wcpHostHints(raw){"
    "if(!raw||typeof raw!=='object'||typeof raw.getMACHints==='function')return raw;"
    "var macs=Object.keys(raw);"
    "function firstAddr(e){if(!e)return '';if(e.name)return e.name;"
    "var ks=['ipaddrs','ipv4','ip6addrs','ipv6'];"
    "for(var i=0;i<ks.length;i++){var v=e[ks[i]];if(v){"
    "if(Array.isArray(v)){if(v.length)return v[0];}else return v;}}return '';}"
    "function def(n,f){try{Object.defineProperty(raw,n,"
    "{value:f,enumerable:false,configurable:true,writable:true});}catch(e){}}"
    "def('getMACHints',function(){return macs.map(function(m){"
    "return [m,firstAddr(raw[m])];})"
    ".sort(function(a,b){return a[0]<b[0]?-1:(a[0]>b[0]?1:0);});});"
    "def('getIPHints',function(family){var rv=[];"
    "[['ipv4',['ipaddrs','ipv4']],['ipv6',['ip6addrs','ipv6']]]"
    ".forEach(function(p){if(family&&family!=p[0])return;var hints={};"
    "macs.forEach(function(m){var e=raw[m]||{};p[1].forEach(function(k){"
    "var v=e[k];if(!v)return;if(!Array.isArray(v))v=[v];"
    "v.forEach(function(ip){hints[ip]=e.name||m;});});});"
    "Object.keys(hints).sort().forEach(function(ip){rv.push([ip,hints[ip]]);});});"
    "return rv;});"
    "return raw;}"
)

LUCKY_OLD = (
    'local function root_managed(st)\n'
    ' return st and st.uid == 0 and st.modestr:sub(5, 5) == "-" '
    'and st.modestr:sub(8, 8) == "-"\n'
    'end'
)
LUCKY_NEW = (
    'local function root_managed(st, lax)\n'
    ' -- Lucky 3.5.0 核心固定把配置写成 0666(实测 umask 077 下也是 0666),\n'
    ' -- 上游 2026-12-12 的新 UI 却要求组/其他不可读(0600)才肯读 base 配置,\n'
    ' -- 结果是"永远读不到 base 配置"。这里放宽成"root 拥有 + 单硬链接"。\n'
    ' if not st or st.uid ~= 0 then return false end\n'
    ' if lax then return st.nlink == 1 end\n'
    ' return st.modestr:sub(5, 5) == "-" and st.modestr:sub(8, 8) == "-"\n'
    'end'
)


def read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


# 打过补丁后的包版本下限。与 zxm_immortalwrt_packages 里
# scripts/local_patches/* 的规则保持一致: 上游没升过就抬到下限, 上游自己升得更高
# 就跟随上游(不会每次同步都无脑 +1 造成版本号乱涨)。
PKG_RELEASE_MIN = {
    "luci-app-wechatpush-pro": 3,
    "luci-app-wechatpush": 1,
    "luci-app-lucky": 32,
}


def bump_release(path, label):
    if not os.path.isfile(path):
        print("!! %s: %s 不存在, 跳过" % (label, path))
        return False
    text = read(path)
    m = re.search(r"^PKG_RELEASE:=(.*)$", text, re.M)
    if not m:
        print("!! %s: 没找到 PKG_RELEASE" % label)
        return False
    cur = m.group(1).strip()
    floor = PKG_RELEASE_MIN.get(label, 1)
    if cur.isdigit() and int(cur) >= floor:
        print("✅ %s: PKG_RELEASE 已是 %s (下限 %d), 不动" % (label, cur, floor))
        return True
    text = text[:m.start(1)] + str(floor) + text[m.end(1):]
    write(path, text)
    print("✅ %s: PKG_RELEASE %r -> %d" % (label, cur, floor))
    return True


def main():
    ok = True

    # ---- wechatpush(-pro): hosts 兼容垫片 ----
    for path, label in WECHAT_JS_LIST:
        if not os.path.isfile(path):
            print(".. %s: %s 不存在, 跳过" % (label, path))
            continue
        text = read(path)
        if "__wcpHostHints" in text:
            print("✅ %s: 已打过垫片, 跳过" % label)
            continue
        # 新版(压缩过)是 "var hosts=data[0],", 旧版(未压缩)是 "var hosts = data[0],",
        # 用正则兼容两种写法。
        m = re.search(r"var hosts(\s*)=(\s*)data\[0\]", text)
        if not m:
            print("!! %s: 找不到 'var hosts = data[0]' 锚点, 跳过" % label)
            ok = False
            continue
        # 先替换 hosts 引用(用原始偏移), 再插入垫片, 否则插入会挪动偏移量
        text = (text[:m.start()] + "var hosts" + m.group(1) + "="
                + m.group(2) + "__wcpHostHints(data[0])"
                + text[m.end():])
        # 把 shim 插到 require 段(最后一个 'require xxx' / 'tools.xxx' 行)之后:
        # 插到 'use strict'; 同行会让 LuCI 的 require 扫描器提前 break,
        # 导致 rpc/fs 等模块未加载 (即 "ReferenceError: rpc is not defined").
        lines = text.split('\n')
        req_end = None
        for i, l in enumerate(lines):
            if l.startswith("'require ") or l.startswith("'tools."):
                req_end = i
        if req_end is not None:
            lines.insert(req_end + 1, SHIM)
            text = '\n'.join(lines)
        else:
            anchor = "'use strict';"
            if anchor in text:
                text = text.replace(anchor, anchor + "\n" + SHIM, 1)
            else:
                alt = "return view.extend("
                if alt not in text:
                    print("!! %s: 找不到 require 段 / 'use strict;' 锚点, 跳过" % label)
                    ok = False
                    continue
                text = text.replace(alt, SHIM + alt, 1)
        write(path, text)
        print("✅ %s: hosts 兼容垫片已注入 (%s)" % (label, path))

    # ---- lucky: 放宽 base 配置权限检查 ----
    if not os.path.isfile(LUCKY_LUA):
        print("!! lucky: %s 不存在, 跳过" % LUCKY_LUA)
        ok = False
    else:
        text = read(LUCKY_LUA)
        if "root_managed(st, lax)" in text:
            print("✅ lucky: 已打过补丁, 跳过")
        elif LUCKY_OLD not in text:
            print("!! lucky: root_managed 锚点未命中(上游又改了?), 跳过")
            ok = False
        else:
            text = text.replace(LUCKY_OLD, LUCKY_NEW, 1)
            text = text.replace("not root_managed(file)",
                                "not root_managed(file, true)", 1)
            write(LUCKY_LUA, text)
            print("✅ lucky: base 配置权限检查已放宽 (%s)" % LUCKY_LUA)

    # ---- 版本号 +1, 让"同版本不同内容"不再发生 ----
    for path, label in WECHAT_MK_LIST:
        if os.path.isfile(path):
            bump_release(path, label)
    bump_release(LUCKY_MK, "luci-app-lucky")

    return 0 if ok else 0  # 不阻断编译, 只告警


if __name__ == "__main__":
    sys.exit(main())
