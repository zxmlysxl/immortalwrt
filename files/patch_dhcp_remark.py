#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
给 LuCI 网络 -> DHCP/DNS -> 静态租约 增加「备注」字段（中文设备名）。

背景
----
LuCI 的 DHCP 静态租约表单只有一个 name（主机名）字段，
validateHostname() 只允许 [a-z0-9-_]，因此无法填中文。

本脚本只做「显示层」的事：
  * 新增 remark 字段，写入同一区段的独立 UCI option 'remark'
  * remark 完全不被 dnsmasq / odhcpd 读取（它们只认 name/mac/ip/duid 等），
    所以中文备注不会进 DNS，也不会触发 dnsmasq 的 "bad DHCP host name" 致命错误
  * name 字段保持原样（ASCII 主机名），DNS 解析行为零变化

用法: patch_dhcp_remark.py <dhcp.js 路径> <插入块文件路径>
找不到文件/锚点时退出 0，不阻断编译。
"""
import re
import sys

# 锚点：静态租约 GridSection 里 name 字段的完整定义块（含其 so.remove）
ANCHOR = re.compile(
    r'(\t\tso = ss\.option\(form\.Value, \'name\',\n'
    r'(?:.*\n)*?'
    r'\t\tso\.remove = function\(section\) \{\n'
    r'\t\t\tuci\.unset\(\'dhcp\', section, \'name\'\);\n'
    r'\t\t\tuci\.unset\(\'dhcp\', section, \'dns\'\);\n'
    r'\t\t\};\n)'
)

REMARK_MARK = "uci.set('dhcp', section, 'remark'"


def main():
    if len(sys.argv) < 3:
        print('usage: patch_dhcp_remark.py <dhcp.js> <block.js>')
        return 0

    path, blockpath = sys.argv[1], sys.argv[2]

    try:
        with open(path, 'r', encoding='utf-8') as f:
            src = f.read()
    except (IOError, OSError) as e:
        print('  WARN cannot read %s: %s' % (path, e))
        return 0

    if REMARK_MARK in src:
        print('  remark field already present, skip')
        return 0

    try:
        with open(blockpath, 'r', encoding='utf-8') as f:
            block = f.read()
    except (IOError, OSError) as e:
        print('  WARN cannot read %s: %s' % (blockpath, e))
        return 0

    m = ANCHOR.search(src)
    if not m:
        print('  WARN anchor not found in %s, skip (upstream layout changed)' % path)
        return 0

    out = src[:m.end(1)] + block + src[m.end(1):]

    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(out)
    except (IOError, OSError) as e:
        print('  WARN cannot write %s: %s' % (path, e))
        return 0

    print('  OK remark field added to static lease form')
    return 0


if __name__ == '__main__':
    sys.exit(main())
