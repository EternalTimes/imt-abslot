# IMT A/B · NanoPi R2S

为 ImmortalWrt 的 NanoPi R2S ext4 镜像增加双系统、失败回退、共享应用分区与 LuCI 协调层。参考版本为 r43295，布局标识为 `shared-v2`。本项目依赖特定的 U-Boot、分区几何和软件路径。

> 首次部署需要写入整张备用卡。写卡会覆盖目标盘。请保留原卡，并独立备份配置和共享数据。请勿把本仓库的 APK 单独安装到原版 OpenWrt 或 ImmortalWrt。

| 分区 | 容量 | 用途 |
| --- | ---: | --- |
| mmcblk0p1 | 16 MiB | U-Boot 启动脚本 |
| mmcblk0p2 | 4 GiB | A 槽内核、根文件系统、APK 数据库 |
| mmcblk0p3 | 4 GiB | B 槽内核、根文件系统、APK 数据库 |
| mmcblk0p4 | 20.94 GiB | 两槽共用的 /data，保存应用版本、部分配置和缓存 |

## 从哪里开始

- [构建与部署](docs/build.md) 说明基础镜像要求、签名密钥和更新过程。
- [升级与恢复](docs/operations.md) 说明试启动、健康检查和回滚边界。
- [LuCI 协调层](luci-app-abslot/README.md) 说明系统菜单、事务保护和卸载行为。
- [签名 APK 与公钥](luci-app-abslot/dist/) 供已有 shared-v2 系统使用。普通 APK 仍按系统槽安装。

## 离线测试

在 Linux 或 WSL Ubuntu 的仓库根目录运行 `bash scripts/check.sh`。此命令校验分发文件、检查脚本语法，并在临时目录模拟启动状态和软件包事务。完整构建还会验证签名、镜像和共享应用。模拟测试不能替代真机上电、断电和回滚测试。

## 公开范围

仓库使用 Git SHA-256 对象格式。请使用支持该格式的 Git 客户端。仓库只提供构建工具、参考包清单和 LuCI 插件。使用者需自行提供基础固件、第三方程序与配置。构建产物可能包含登录信息、订阅和设备身份，请勿公开发布。
