#!/usr/bin/env python3
"""
修正内核 Kconfig 里的 TCP 拥塞控制默认值, 让内核 config 生成不再产生
"Default TCP congestion control" 这个 choice 提问。

背景
----
内核 net/ipv4/Kconfig 里有一个 choice:

    choice
        prompt "Default TCP congestion control"
        default DEFAULT_CUBIC
        config DEFAULT_CUBIC
            bool "Cubic" if TCP_CONG_CUBIC=y
        config DEFAULT_BBR
            bool "BBR" if TCP_CONG_BBR=y

CONFIG_DEFAULT_BBR 只在 CONFIG_TCP_CONG_BBR=y 时才可见。上游
target/linux/generic/config-6.18 里 TCP_CONG_BBR 是关的, 所以上游的
config 文件里根本没有 DEFAULT_BBR 这一行。

我们的 workflow 为了开 BBR 会把 TCP_CONG_BBR 打开, 于是内核 Kconfig
里的 choice 突然多出一个可见成员 DEFAULT_BBR, 而 config 文件里既没有
DEFAULT_BBR=y 也没有把 DEFAULT_CUBIC 关掉 -- 此时 syncconfig 认为
"Default TCP congestion control" 是个新增项, 会停下来提问:

    Default TCP congestion control
    > 1. Cubic (DEFAULT_CUBIC)
      2. BBR (DEFAULT_BBR) (NEW)
      3. Reno (DEFAULT_RENO)
    choice[1-3?]:

GitHub Actions 里没有交互终端, syncconfig 直接以 Error 1 退出:

    make[7]: *** [scripts/kconfig/Makefile:85: syncconfig] Error 1
    ERROR: target/linux failed to build.

这就是 2026-12-22 连续三次编译失败(run 51054397335 / 51064001756 /
51073302166)的真正原因, 和 737-08 那个 dt-bindings 补丁无关。

为什么仓库里已有的修复不生效
--------------------------
本地提交 357917d9fd 确实在 target/linux/generic/config-6.18 里写了
CONFIG_DEFAULT_BBR=y 并关掉了 DEFAULT_CUBIC, 但 workflow 的上游同步是
"git merge upstream/master --allow-unrelated-histories", 我们的仓库和
上游历史不相关, 几乎所有文件都是 add/add 冲突, 冲突解决时对
target/linux/generic/config-6.18 走的是默认分支 (拿上游版本), 我们的
修改每次同步都会被覆盖掉。

所以修复必须放在"上游同步之后"执行的步骤里, 而不是只依赖仓库里的
配置文件。本脚本就是为此: 幂等地把 choice 的取值改正确。

用法: python3 scripts/fix_kernel_bbr.py [repo_root]
"""

import os
import re
import sys


# x86_64 的内核 config 以 generic/config-6.18 为基底
# (LINUX_KCONFIG_LIST, 见 include/target.mk), 所以只需要改这一个文件。
CONFIG_FILES = (
    "target/linux/generic/config-6.18",
)


def set_symbol(lines, name, value):
    """把 CONFIG_<name> 设成 value (=y / =m / 字符串), 返回 (新行, 是否改动)。"""
    pattern = re.compile(r"^(?:#\s*)?CONFIG_%s(?:=|\s)" % re.escape(name))
    new_line = "CONFIG_%s=%s" % (name, value)
    changed = False
    out = []
    seen = False
    for line in lines:
        if not seen and pattern.match(line):
            seen = True
            if line.strip() != new_line:
                changed = True
            out.append(new_line)
        else:
            out.append(line)
    if not seen:
        out.append(new_line)
        changed = True
    return out, changed


def unset_symbol(lines, name):
    pattern = re.compile(r"^CONFIG_%s=" % re.escape(name))
    out = []
    changed = False
    for line in lines:
        if pattern.match(line):
            out.append("# CONFIG_%s is not set" % name)
            changed = True
        else:
            out.append(line)
    return out, changed


def fix_config(path):
    with open(path) as fh:
        lines = fh.read().splitlines()
    original = list(lines)

    lines, _ = set_symbol(lines, "TCP_CONG_BBR", "y")
    lines, _ = set_symbol(lines, "DEFAULT_BBR", "y")
    lines, _ = unset_symbol(lines, "DEFAULT_CUBIC")
    lines, _ = set_symbol(lines, "DEFAULT_TCP_CONG", '"bbr"')
    lines, _ = set_symbol(lines, "NET_SCH_FQ", "y")

    if lines != original:
        with open(path, "w") as fh:
            fh.write("\n".join(lines) + "\n")
        return True
    return False


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    touched = []
    for rel in CONFIG_FILES:
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            continue
        if fix_config(path):
            touched.append(rel)

    for rel in touched:
        print("  fixed: %s" % rel)
    if not touched:
        print("  kernel BBR choice already consistent (no change)")

    for rel in CONFIG_FILES:
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            continue
        text = open(path).read()
        if "CONFIG_TCP_CONG_BBR=y" in text:
            if "CONFIG_DEFAULT_BBR=y" not in text:
                print("::error::%s: TCP_CONG_BBR=y but CONFIG_DEFAULT_BBR=y missing" % rel)
                return 1
            if "CONFIG_DEFAULT_CUBIC=y" in text:
                print("::error::%s: DEFAULT_CUBIC conflicts with DEFAULT_BBR" % rel)
                return 1
    print("kernel BBR choice consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
