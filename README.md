# IMT A/B · Rockchip 与 x86-64 软路由

为 ImmortalWrt 的 Rockchip ARM64 和 x86-64 UEFI ext4 镜像增加双系统、失败回退、共享应用分区与 LuCI 协调层。参考版本为 r43295，布局标识为 `shared-v2`。本项目依赖对应的 U-Boot 或 GRUB、分区几何和软件路径。

| 构建配置 | 适用设备 | 共享应用 | 验证范围 |
| --- | --- | --- | --- |
| `r2s`（默认） | NanoPi R2S，mmcblk0 | 原有 10 个 | 保留旧签名清单格式，更新包离线回归 |
| `r2s-lite` | NanoPi R2S，mmcblk0 | htop、jq | 启动逻辑与配置模拟 |
| `r4s` | NanoPi R4S 标准版，mmcblk1 | htop、jq | r43295 整卡构建、分区读回与启动模拟，待真机验证 |
| `x86-64` | UEFI / GPT | htop、jq | QEMU 下 VirtIO、SATA、NVMe 启动与自动回退 |

详见 [x86-64 构建与测试](docs/x86.md)。R4S 不复用 R2S 的复位键 GPIO。R4SE、R4S Enterprise、其他 SoC 及传统 BIOS 尚未适配。详见[设备移植说明](docs/boards.md)。

> 首次部署需要写入整张备用盘。写卡会覆盖目标盘。请保留原卡，并独立备份配置和共享数据。请勿把本仓库的 APK 单独安装到原版 OpenWrt 或 ImmortalWrt。

| 分区 | 容量 | 用途 |
| --- | ---: | --- |
| 分区 1 | 16 MiB | U-Boot 脚本或 EFI 引导程序 |
| 分区 2 | 4 GiB | A 槽内核、根文件系统、APK 数据库 |
| 分区 3 | 4 GiB | B 槽内核、根文件系统、APK 数据库 |
| 分区 4 | 20.94 GiB | 两槽共用的 /data，保存应用版本、部分配置和缓存 |

## 从哪里开始

- [构建与部署](docs/build.md) 说明基础镜像要求、签名密钥和更新过程。
- [升级与恢复](docs/operations.md) 说明试启动、健康检查和回滚边界。
- [LuCI 协调层](luci-app-abslot/README.md) 说明系统菜单、事务保护和卸载行为。
- [签名 APK 与公钥](luci-app-abslot/dist/) 供已有 shared-v2 系统使用。普通 APK 仍按系统槽安装。

## 离线测试

在 Linux 或 WSL Ubuntu 的仓库根目录运行 `bash scripts/check.sh`。此命令校验分发文件、检查脚本语法，并在临时目录模拟启动状态和软件包事务。完整构建还会验证签名、镜像和共享应用。模拟测试不能替代真机上电、断电和回滚测试。

## 公开范围

仓库使用 Git SHA-256 对象格式。请使用支持该格式的 Git 客户端。仓库只提供构建工具、参考包清单和 LuCI 插件。精简配置无需私人程序和订阅，完整配置仍需自备对应输入。构建产物可能包含登录信息、订阅和设备身份，请勿公开发布。
