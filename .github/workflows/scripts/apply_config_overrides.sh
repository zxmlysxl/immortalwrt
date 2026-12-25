#!/bin/sh
# CI 配置覆盖: 必须在每次 `make defconfig` 之后执行。
# defconfig 会把 .config 重置成默认值, 所以这里改的东西要反复应用。
#
# 背景 (2026-12-25): 上游 packages feed 的 zstd 1.6.0 改成 meson 构建,
# 在本仓库的构建环境里秒失败, 把 full/mini 两轮固件全部拖死
# (feeds/packages/utils/zstd failed to build)。
# zstd 是被 packages feed 里 squashfs-tools 的 "ZSTD support" 选项默认拉进来的
# (SQUASHFS_TOOLS_ZSTD_SUPPORT -> select PACKAGE_libzstd),
# 而固件根文件系统实际用的是 gzip/xz 压缩 (include/image.mk: SQUASHFSCOMP),
# 目标端并不需要 libzstd。所以直接关掉这个选项, 固件不再编译 zstd。
#
# 用法: sh apply_config_overrides.sh <.config 路径>
CFG="${1:-.config}"
[ -f "$CFG" ] || { echo "config not found: $CFG"; exit 1; }

# 1) 关掉 squashfs-tools 的 ZSTD 支持 (它会 select libzstd -> 拉进 zstd 包)
sed -i '/^CONFIG_SQUASHFS_TOOLS_ZSTD_SUPPORT=/d' "$CFG"
echo "# CONFIG_SQUASHFS_TOOLS_ZSTD_SUPPORT is not set" >> "$CFG"

# 2) 兜底: 明确不装 zstd / libzstd
sed -i '/^CONFIG_PACKAGE_libzstd=/d' "$CFG"
sed -i '/^CONFIG_PACKAGE_zstd=/d' "$CFG"
echo "# CONFIG_PACKAGE_libzstd is not set" >> "$CFG"
echo "# CONFIG_PACKAGE_zstd is not set" >> "$CFG"

echo "config overrides applied to $CFG:"
grep -E 'SQUASHFS_TOOLS_ZSTD_SUPPORT|PACKAGE_libzstd|PACKAGE_zstd' "$CFG" | tail -5
