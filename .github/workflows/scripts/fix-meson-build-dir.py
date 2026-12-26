#!/usr/bin/env python3
"""Fix MESON_BUILD_DIR in feed Makefiles to follow PKG_BUILD_DIR.

2026-12-26: zstd (feeds/packages/utils/zstd) failed with
  ERROR: Neither source directory '.../build_dir/target-x86_64_musl/zstd-1.6.0/build/meson/openwrt-build'
         nor build directory ... exist.

Root cause: upstream feed Makefiles hardcode
  MESON_BUILD_DIR:=$(BUILD_DIR)/$(PKG_NAME)-$(PKG_VERSION)/build/meson/openwrt-build
but this repo's package.mk puts variant builds under
  PKG_BUILD_DIR = $(BUILD_DIR)/$(PKG_NAME)-$(BUILD_VARIANT)/$(PKG_NAME)-$(PKG_VERSION)
so the meson build dir lands outside the extracted source tree and meson
says the source dir does not exist. Using $(PKG_BUILD_DIR) fixes it for all variants.
"""
import os
import re
import sys

ROOTS = ["feeds", "package"]
PAT = re.compile(r"^(MESON_BUILD_DIR\s*:?=\s*)\$\(BUILD_DIR\)/\$\(PKG_NAME\)-\$\(PKG_VERSION\)")

changed = []
for root in ROOTS:
    if not os.path.isdir(root):
        continue
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            if fn != "Makefile":
                continue
            path = os.path.join(dirpath, fn)
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    src = f.read()
            except OSError:
                continue
            if "MESON_BUILD_DIR" not in src:
                continue
            new = PAT.sub(r"\1$(PKG_BUILD_DIR)", src)
            if new != src:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new)
                changed.append(path)

if changed:
    print("\u2705 patched MESON_BUILD_DIR -> $(PKG_BUILD_DIR) in:")
    for p in changed:
        print("   - " + p)
else:
    print("ℹ️ no MESON_BUILD_DIR patch needed (already $(PKG_BUILD_DIR) or pattern not found)")
