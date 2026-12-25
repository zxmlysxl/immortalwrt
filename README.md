# Z-ImmWrt

**佐罗的 ImmortalWrt 定制固件** · 面向 x86_64 软路由 / 家用服务器

---

## ⚠️ Fork 声明

本仓库是 [**immortalwrt/immortalwrt**](https://github.com/immortalwrt/immortalwrt) 的**个人 fork**，不是官方仓库：

- **上游项目**：ImmortalWrt（它本身是 [OpenWrt](https://openwrt.org) 的 fork）
- **本仓库**：[zxmlysxl/immortalwrt](https://github.com/zxmlysxl/immortalwrt)
- **维护者**：zuoxm（佐罗）
- **与上游的关系**：保留上游完整 Git 历史，定期合并上游 `master`。上游代码的版权归 ImmortalWrt / OpenWrt 及其贡献者所有，继续遵循原许可证（GPL-2.0-only，见 [COPYING](COPYING)）。
- **非官方**：本仓库的修改、构建产物与发布均与 ImmortalWrt 官方无关，上游不为其提供任何支持。使用中遇到问题请反馈到**本仓库的 Issues**，不要提交给上游。

> 一句话：**上游提供底座，这里按自己的使用习惯加了料。** 感谢 ImmortalWrt 与 OpenWrt 社区。

## 这个仓库是什么

这是一套**开箱即用的 x86_64 中文固件**：上游的功能、驱动与中文界面都保留，额外补上了日常软路由真正会用到的插件、国内网络优化、以及一套能自动跑、能自检的发布流水线。

与上游相比，本仓库主要做了这些事：

| 方面 | 本仓库的定制 |
| --- | --- |
| 目标平台 | 只维护 **x86_64（generic）**，发布 EFI 镜像；同时产出标准版与 mini 版 |
| 插件 | 预装 OpenClash、PassWall2、nikki、Lucky、微信推送、AdGuard Home 等一揽子常用插件 |
| 内核 | Linux 6.18，启用 **BBR + fq**，改善代理类场景的 TCP 表现 |
| 包管理 | 使用 **apk**，并接入自建 APK 镜像源，内置签名公钥，开箱可验签升级 |
| 界面 | 中文界面、Z-ImmWrt 品牌、干支纪年 / 农历概览页、zsh + oh-my-zsh 与登录 Sysinfo |
| 构建发布 | GitHub Actions 分阶段缓存构建、失败自动重试、QEMU 引导冒烟测试、自动发布 |
| 上游同步 | 每日自动合并上游 `master` |

## 主要特点

### 1. 预装常用插件，少折腾

固件默认配置（`.config`）里已选好一套常用组合，刷完即用：

- **代理 / 网络**：PassWall2（含 SingBox、Hysteria、NaiveProxy、tuic、Shadowsocks/SSR、Simple-obfs、V2ray-Plugin、HAProxy 等组件）、nikki、OpenClash、EasyTier、Tailscale、ZeroTier、frpc
- **DNS / 去广告**：AdGuard Home
- **运维 / 工具**：Lucky、微信推送 Pro、rclone（含 WebUI）、ACME、ttyd、网络测速、AdvancedPlus、Harbor File Pro、OTA、Package Manager、bandix、znetcontrol、netwizard
- **常用小工具**：arpbind、watchdog、wolplus、poweroffdevice、statistics、Kucat 主题
- **Shell**：zsh + oh-my-zsh，登录即显示系统信息（Sysinfo）

### 2. 标准版与 mini 版

每次构建同时产出两个固件，按需选择：

- **标准版**：`Z-ImmWrt-YYYYMMDD-zuoxm-x86-64-efi.img.gz`，保留全部预装插件。
- **mini 版**：`Z-ImmWrt-YYYYMMDD-zuoxm-x86-64-efi-mini.img.gz`，去掉以下内容及其独占依赖，体积更小：
  - WireGuard（`kmod-wireguard`、`wireguard-tools`、`luci-proto-wireguard`）
  - AdvancedPlus
  - PassWall2（含 xray-core、sing-box、hysteria、naiveproxy、tuic、shadowsocks/SSR、haproxy 等组件）
  - AdGuard Home
  - nikki（含 mihomo）
  - EasyTier
  - ZeroTier
  - WOL+

  OpenClash、Tailscale、Lucky、微信推送 Pro 等仍然保留。**Tailscale 使用的是内置的用户态 WireGuard 实现，只依赖 `kmod-tun`，去掉内核 WireGuard 不影响 Tailscale。**

### 3. 针对国内网络做了默认优化

- 内核启用 **BBR 拥塞控制**与 **fq 队列**，对代理节点、跨境下载更友好。
- 固件默认主机名 `Z-ImmWrt`，登录 Banner 为定制版本。
- 中文语言包（`LUCI_LANG_zh_Hans`）已默认启用。
- 概览页收录了自制「未来概览」视图：农历 + 干支纪年、在线设备与活动连接轮询优化。

### 4. apk 包管理 + 自建源

- 固件采用 **apk**（`CONFIG_USE_APK=y`），不是老的 opkg。
- 默认软件源中的 `zuoxm` 指向本项目的 APK 镜像：
  `https://www.877955.xyz/files/snapshots/x86_64/zuoxm/packages.adb`
- 仓库的 **ECDSA 公钥**已随固件打包到 `/etc/apk/keys` 与 `/lib/apk/keys`，全新安装、还没配网络时也能验签。
- 开机脚本会修正上游没有索引的 `video` 源（注释掉，避免 `apk update` 报 404），并兜底恢复公钥。
- 每次构建产出的插件 `.apk` 会发布到 [zxm_immortalwrt_packages](https://github.com/zxmlysxl/zxm_immortalwrt_packages) 的 Releases。

常用操作：

```bash
apk update
apk add <包名>
apk upgrade
```

### 5. 自动构建与发布自检

工作流都在 `.github/workflows/`：

- **`weekly_build.yml`** —— 并行构建 **full + mini** 两个 x86_64 固件：
  - 分两阶段编译（主机工具/工具链 → 软件包/镜像），阶段间缓存，失败时自动重试（最多 3 次，复用缓存）；
  - 自动处理上游 API 漂移：OpenClash 订阅信息行、wechatpush-pro、Lucky 等插件的兼容补丁由 `.github/workflows/scripts/patch-plugin-compat.py` 注入；
  - 发布前用 **QEMU 真实引导一遍**，240 秒内没出现登录提示就不发布；
  - 发布到 GitHub Releases，并同步发布本期插件 `.apk`；
  - 固件资产命名：标准版 `Z-ImmWrt-YYYYMMDD-zuoxm-x86-64-efi.img.gz`、mini 版 `Z-ImmWrt-YYYYMMDD-zuoxm-x86-64-efi-mini.img.gz`，Release 为 `Z-ImmWrt-YYYYMMDD`。
- **`daily-sync.yml`** —— 合并上游 `master`；`feeds.conf.default` 冲突时保留本仓库 feed 配置。
- **`boot_test.yml`** —— 手动对任意 Release 固件做 QEMU 引导冒烟测试。
- 定时任务由服务器 crontab 触发 `workflow_dispatch`（GitHub 免费版 cron 延迟较大）。

> 自己的改动集中在少量提交里，可用 `git log upstream/master..HEAD` 查看。尽量以 overlay、patch 和 CI 脚本的方式维护，减少对上游源码树的侵入。

## 下载与安装

- **固件下载**：[Releases](https://github.com/zxmlysxl/immortalwrt/releases)
  - 每次发布包含**标准版**与 **mini 版**两个 **x86_64 EFI 镜像**（`.img.gz`），解压后写入硬盘/U 盘并以 UEFI 方式引导。
  - mini 版文件名带 `-mini` 后缀，精简内容见上方「标准版与 mini 版」。
  - 构建流程会计算 SHA256，可在对应的 Actions 运行摘要里查看。
- **插件包**：[zxm_immortalwrt_packages Releases](https://github.com/zxmlysxl/zxm_immortalwrt_packages/releases)

**默认信息**

- 管理地址：`http://192.168.32.10`（主机名 `Z-ImmWrt`）
- 用户名：`root`，默认密码：`passwd` —— 首次登录后请用 `passwd` 命令修改。
- SSH 默认不绑定具体接口，升级固件后也保持未绑定（由 uci-defaults 处理）。

> 刷机有风险：请先备份配置与数据，确认设备为 x86_64 且支持 UEFI 引导。

## 从源码构建

建议使用 **Debian 11/12 或 Ubuntu 22.04+**（amd64），至少 4GB 内存（建议 8GB+）、25GB 可用磁盘（带缓存建议 50GB+）。全程使用**非 root** 普通用户（装依赖时用 sudo），路径与工作目录不要包含空格或中文。

### 1. 安装编译依赖

Debian / Ubuntu 一次装全：

```bash
sudo apt update -y
sudo apt full-upgrade -y
sudo apt install -y ack antlr3 asciidoc autoconf automake autopoint binutils bison build-essential \
  bzip2 ccache clang cmake cpio curl device-tree-compiler ecj fastjar flex gawk gettext gcc-multilib \
  g++-multilib git gnutls-dev gperf haveged help2man intltool lib32gcc-s1 libc6-dev-i386 libelf-dev \
  libglib2.0-dev libgmp3-dev libltdl-dev libmpc-dev libmpfr-dev libncurses-dev libpython3-dev \
  libreadline-dev libssl-dev libtool libyaml-dev libz-dev lld llvm lrzsz genisoimage msmtp nano \
  ninja-build p7zip p7zip-full patch pkgconf python3 python3-pip python3-ply python3-docutils \
  python3-pyelftools qemu-utils re2c rsync scons squashfs-tools subversion swig texinfo uglifyjs \
  upx-ucl unzip vim wget xmlto xxd zlib1g-dev zstd \
  parted dosfstools
```

其中 `qemu-utils`、`genisoimage`、`parted`、`dosfstools` 用于生成 x86 镜像（VMDK/ISO/EFI 分区），不要漏装。

也可以使用上游的一键脚本（会安装同一套依赖）：

```bash
sudo bash -c 'bash <(curl -s https://build-scripts.immortalwrt.org/init_build_environment.sh)'
```

注意事项：

- 不要在 `root` 账号下编译，也不要给编译过程加 sudo。
- **WSL**：需要从 `PATH` 中去掉 Windows 目录，详见 [Build system setup WSL](https://openwrt.org/docs/guide-developer/build-system/wsl)。
- **macOS**：可以编译但不推荐，详见 [Build system setup macOS](https://openwrt.org/docs/guide-developer/build-system/buildroot.exigence.macosx)。
- 其他发行版的依赖包名不同，参考 [Build system setup](https://openwrt.org/docs/guide-developer/build-system/install-buildsystem)。

### 2. 获取源码并编译

```bash
git clone -b master --single-branch --filter=blob:none https://github.com/zxmlysxl/immortalwrt.git
cd immortalwrt
./scripts/feeds update -a
./scripts/feeds install -a
make defconfig
make -j$(nproc) V=s
```

说明：

- 仓库自带 `.config`（标准版）与 `.config.mini`（mini 版），以及 `files/` overlay；`make defconfig` 只会补全依赖。本地编 mini 版先执行 `cp .config.mini .config`。
- CI 每次并行构建 full 与 mini 两个变体，完成后把两个固件发布到同一条 Release。
- 但**发布版固件是在 CI 里额外打补丁后编译的**（插件兼容补丁、上游补丁清理、bpf-headers 修复等）。要完全复现发布版，请以 `.github/workflows/weekly_build.yml` 的步骤为准，脚本位于 `.github/workflows/scripts/`。
- 更通用的构建环境说明可参考上游文档：[Build system setup](https://openwrt.org/docs/guide-developer/build-system/install-buildsystem)。

## 仓库结构

```text
.config                    固件默认配置（x86_64 generic）
files/                     根文件系统 overlay：Banner、zsh/oh-my-zsh、apk 公钥、uci-defaults 等
feeds.conf.default         feed 定义（含 zuoxm 自定义 feed）
patches/                   本地维护的补丁
.github/workflows/         周构建、上游同步、QEMU 引导测试
.github/workflows/scripts/ 插件兼容与构建辅助脚本
```

## 反馈与贡献

- Bug / 建议：请到 [Issues](https://github.com/zxmlysxl/immortalwrt/issues) 提交，尽量附上固件版本（Release tag）、设备信息与相关日志。
- 欢迎 PR，但请说明改动目的；涉及上游通用功能的修改，建议先提交给上游。
- 本仓库为个人维护，不保证响应时效与兼容性承诺。

## 致谢与许可

- 感谢 [ImmortalWrt](https://github.com/immortalwrt/immortalwrt)、[OpenWrt](https://openwrt.org) 及各 feed、插件的作者与维护者。
- 本项目代码遵循 **GPL-2.0-only**，详见 [COPYING](COPYING)。上游版权与许可证声明均原样保留。

## 免责声明

本仓库与其构建产物按「现状」（AS IS）提供，不附带任何明示或暗示的担保。刷机、升级、使用第三方插件所造成的数据丢失、设备故障或网络问题，由使用者自行承担。**本仓库不是 ImmortalWrt 官方项目**，相关问题请勿反馈至上游。
