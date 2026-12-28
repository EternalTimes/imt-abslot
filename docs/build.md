# 构建与部署

## 环境和输入

使用 x86-64 Linux 或 WSL Ubuntu，准备 Python 3.11+、Bash、tar、zstd、e2fsprogs、zerofree、fakeroot、binutils、OpenSSL、curl 及匹配的 ImageBuilder 依赖。临时目录使用支持稀疏文件、符号链接和 Linux 权限的文件系统。

在仓库根目录建立私有目录 input，放入以下已从可信来源核验的输入。

| 路径 | 内容 |
| --- | --- |
| input/base.img.gz | 带 fwtool 元数据的 friendlyarm,nanopi-r2s、rockchip/armv8 定制 ext4 sysupgrade 镜像 |
| input/imagebuilder.tar.zst | 对应版本的 ImmortalWrt ImageBuilder，含 usign、apk、mkimage、fwtool |
| input/SHA256SUMS | 在 input 下生成的以上两个文件的 SHA-256 清单 |

基础镜像要有从扇区 65536 开始的 16 MiB 启动分区、从扇区 131072 开始的 ext4 根分区和 FIT 内核。参考 [包清单](../src/packages.txt)。必须预先提供 [shared.py](../src/shared.py) 中 APPS 和 CONFIG 列出的程序和目录，包括自备的 nexusd、mantle 和 OpenClash 核心。自行调整清单时还要同步修改 appctl、校验脚本、LuCI 注册表、链接表与发布脚本。通用官方镜像通常不具备这些输入。

## 构建

```bash
(cd input && sha256sum base.img.gz imagebuilder.tar.zst > SHA256SUMS)
bash scripts/check.sh
bash scripts/init-keys.sh
bash rebuild.sh out/factory --factory
(cd out/factory && sha256sum -c SHA256SUMS)
```

仅首次创建新部署时运行 init-keys.sh。请安全保存 keys/secret 和 keys/public，已有设备继续使用原密钥对。固件和应用使用 usign 签名。插件使用独立的 APK 签名密钥。默认构建嵌入 dist 内的签名包，需要自行签署时先运行 `bash luci-app-abslot/build.sh`。

将 out/factory/imt-r2s-factory.img.gz 用支持 gzip 和写后校验的工具写入至少 31,138,512,896 字节的备用卡整盘。装卡后检查 LAN、SSH、DNS、LuCI 和共享区。新槽首次启动时从镜像内离线安装插件，无需在启动时重新分区。

## 更新构建

`bash rebuild.sh out/update` 仅生成系统和应用更新包。指定其他基础镜像可追加 `--image /path/to/base.img.gz`，脚本仍需校验 input/SHA256SUMS。输出目录须事先不存在。

可选的 `bash snapshot.sh out/online` 使用在线软件源，另外要求 input/settings.tar.gz 提供自备的 ImageBuilder 文件覆盖层及 etc/apk/keys/nikki.pem。在脚本指定的历史 ImageBuilder 校验值匹配时，还需要 input/compat/ 中的同 ABI 兼容 APK 和 compat.pem。将上述在线输入的相对路径及校验值记录在 input/online-inputs.sha256。滚动源可能改变内核、软件依赖和 LuCI 实现，部署前请重新验证。
