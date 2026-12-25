#!/bin/sh
# CI 配置覆盖: 必须在每次 `make defconfig` 之后执行。
# defconfig 会把 .config 重置成默认值, 所以这里改的东西要反复应用。
#
# 背景 (2026-12-25/26): 上游 packages feed 的 zstd 1.6.0 改成 meson 构建,
# 在本仓库的构建环境里编译失败, 把 full/mini 两轮固件全部拖死
# (feeds/packages/utils/zstd failed to build)。
#
# 之前只关了 squashfs-tools 的 ZSTD 支持, 但漏了真正的依赖来源:
# packages feed 的 utils/tar 里
#     config PACKAGE_TAR_ZSTD (default y)
#     DEPENDS += +PACKAGE_TAR_ZSTD:libzstd
# tar 的 zstd 支持用 DEPENDS(不是 select) 强制拉入 libzstd,
# libzstd 和 zstd 是同一个 Makefile 里的两个包, 于是 feeds/packages/utils/zstd
# 一定会被编译 —— .config 里写 "# CONFIG_PACKAGE_libzstd is not set" 没用,
# 依赖照样生效(这正是 run 51807642513 full 变体失败的原因)。
#
# 固件根文件系统实际用 gzip/xz 压缩 (include/image.mk: SQUASHFSCOMP),
# 目标端不需要 zstd 库; tar 也只需要 gzip/xz/bzip2 就能完成 sysupgrade。
# 所以这里把两处 zstd 支持都关掉, 固件就不再编译 zstd。
#
# 用法: sh apply_config_overrides.sh <.config 路径>
CFG="${1:-.config}"
[ -f "$CFG" ] || { echo "config not found: $CFG"; exit 1; }

# 1) 关掉 squashfs-tools 的 ZSTD 支持 (它会 select libzstd -> 拉进 zstd 包)
sed -i '/^CONFIG_SQUASHFS_TOOLS_ZSTD_SUPPORT=/d' "$CFG"
echo "# CONFIG_SQUASHFS_TOOLS_ZSTD_SUPPORT is not set" >> "$CFG"

# 2) 关掉 tar 的 ZSTD 支持 (它用 DEPENDS +libzstd 硬拉 zstd 包, 关键修复)
sed -i '/^CONFIG_PACKAGE_TAR_ZSTD=/d' "$CFG"
echo "# CONFIG_PACKAGE_TAR_ZSTD is not set" >> "$CFG"

# 3) 兜底: 明确不装 zstd / libzstd
sed -i '/^CONFIG_PACKAGE_libzstd=/d' "$CFG"
sed -i '/^CONFIG_PACKAGE_zstd=/d' "$CFG"
echo "# CONFIG_PACKAGE_libzstd is not set" >> "$CFG"
echo "# CONFIG_PACKAGE_zstd is not set" >> "$CFG"

echo "config overrides applied to $CFG:"
grep -E 'SQUASHFS_TOOLS_ZSTD_SUPPORT|PACKAGE_TAR_ZSTD|PACKAGE_libzstd|PACKAGE_zstd' "$CFG" | tail -6
