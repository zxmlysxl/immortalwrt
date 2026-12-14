#!/usr/bin/env python3
"""
保证 rust 工具链的 CI 预编译产物仍然可下载, 否则整轮固件编译报废。

背景
----
feeds/packages/lang/rust 用 x.py 从源码构建 host rustc, 其中
--set=llvm.download-ci-llvm=true 会去 ci-artifacts.rust-lang.org 拉取
rust-dev 预编译包加速 LLVM 构建。Rust 官方只保留有限时间的 CI 产物,
上游 pinned 的版本(现在是 1.96.1)的 rust-dev 早已被清理, 于是:

    ERROR: failed to download llvm from ci
    ERROR: package/feeds/packages/rust [host] failed to build

只要缓存没命中(rust host 构建目录不在 cache 里), 编译必然在这一步死掉。

做法
----
1. 读 feeds/packages/lang/rust/Makefile 里的 PKG_VERSION;
2. 取该版本 channel manifest 里的 rustc commit hash, HEAD 探测对应的
   rust-dev 预编译包;
3. 探测不到就按候选列表(从最接近当前版本开始)找一个产物仍然在的版本;
4. 用官方 manifest 里 rustc-<ver>-src.tar.xz 的 sha256 改写 PKG_HASH,
   保证源码校验也能过。

用法: python3 scripts/fix_rust_toolchain.py [repo_root]
"""

import os
import re
import sys
import urllib.request

MANIFEST = "https://static.rust-lang.org/dist/channel-rust-%s.toml"
CI_BASE = "https://ci-artifacts.rust-lang.org/rustc-builds/%s/rust-dev-%s-x86_64-unknown-linux-gnu.tar.xz"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
CANDIDATES = ["1.97.0", "1.98.0", "1.99.0", "1.100.0", "1.100.1"]
TARGETS = [
    "feeds/packages/lang/rust/Makefile",
    "package/feeds/packages/lang/rust/Makefile",
]


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def head_ok(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def manifest_info(version):
    """返回 (rustc_commit_hash, src_tarball_sha256)"""
    try:
        text = fetch(MANIFEST % version)
    except Exception as e:
        print("  manifest 获取失败 %s: %s" % (version, e))
        return None, None
    m = re.search(r"\[pkg\.rustc\][\s\S]{0,2000}?git_commit_hash = \"([0-9a-f]{40})\"", text)
    commit = m.group(1) if m else None
    sha = None
    for mm in re.finditer(
        r'url = "([^"]*rustc-%s-src\.tar\.xz)"\nhash-sha256 = "([0-9a-f]{64})"' % re.escape(version),
        text,
    ):
        sha = mm.group(2)
    return commit, sha


def usable(version):
    commit, sha = manifest_info(version)
    if not commit or not sha:
        return False
    if not head_ok(CI_BASE % (commit, version)):
        return False
    print("  ✅ %s 的 rust-dev 预编译产物可用" % version)
    return True


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    makefiles = [os.path.join(root, t) for t in TARGETS]
    makefiles = [m for m in makefiles if os.path.isfile(m)]
    if not makefiles:
        print("ℹ️ 没找到 rust Makefile, 跳过")
        return 0

    cur = None
    for m in makefiles:
        text = open(m).read()
        mm = re.search(r"^PKG_VERSION:=\s*(\S+)", text, re.M)
        if mm:
            cur = mm.group(1)
            break
    if not cur:
        print("❌ 无法读取 rust PKG_VERSION")
        return 1
    print("当前 rust 版本: %s" % cur)

    chosen = None
    if usable(cur):
        chosen = cur
    else:
        print("⚠️ %s 的 CI 预编译产物已被清理, 寻找可用版本" % cur)
        for v in CANDIDATES:
            if usable(v):
                chosen = v
                break
        if chosen is None:
            print("❌ 找不到任何可用版本的 rust-dev 预编译产物")
            return 1

    commit, sha = manifest_info(chosen)
    for m in makefiles:
        text = open(m).read()
        new = re.sub(r"^PKG_VERSION:=\s*\S+", "PKG_VERSION:=%s" % chosen, text, flags=re.M)
        new = re.sub(r"^PKG_HASH:=\s*\S+", "PKG_HASH:=%s" % sha, new, flags=re.M)
        if new != text:
            open(m, "w").write(new)
            print("✅ 已更新 %s -> rust %s" % (m, chosen))
    print("rust 版本锁定: %s (PKG_HASH=%s)" % (chosen, sha))
    return 0


if __name__ == "__main__":
    sys.exit(main())
