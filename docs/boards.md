# Rockchip 设备移植

x86-64 设备见 [UEFI 移植说明](x86.md)。本页支持范围为使用 MBR、512 字节逻辑扇区、MMC、U-Boot、FIT 内核和 ext4 根分区的指定 NanoPi 设备。Linux 的 mmcblk 编号取自对应内核设备树。U-Boot 继续使用启动介质的 devnum，二者编号不必一致。

## NanoPi R4S 标准版

对照 r43295 ImageBuilder 的设备树，SD 控制器对应 mmc1，串口为 ttyS2，earlycon 使用 0xff1a0000。仅匹配 friendlyarm,nanopi-r4s。未验证复位按键接线，因此保留原系统按键脚本，不使用 R2S 的上电按键切槽功能。

上电测试应使用备用卡和串口。确认 /tmp/sysinfo/board_name、根设备、/data 和 abctl status 一致，检查 LAN、SSH、LuCI 和 DNS。初次登录后设置管理密码。确认可以恢复原卡后再试写备用槽。整卡镜像固定为 29 GiB，更大的介质会保留末尾空间。不要直接改变分区大小。

## 添加新设备

1. 对照厂商设备树、ImageBuilder 配置和原卡，核对 supported_devices、target、FIT 路径、串口、Linux 设备名以及 U-Boot 命令。确认扇区 49152、49160、49168、49176、49184 可用于启动状态。仅检查全零内容不足以证明没有其他固件使用它们。
2. 在 src/boards.py 注册独立名称。保持默认不启用未知 GPIO。若串口、控制器、分区尺寸或引导机制不同，同步改造 boot.py、build.py、abctl、发布脚本和 LuCI。不要通过取消板型检查强制兼容。
3. 完整版的共享链接依赖专用文件。精简版仅迁移 htop 与 jq。新增共享程序时同步调整 shared.py、IMT_REQUIRED、appctl、LuCI 的路径与保护清单以及 stage-app.ps1。
4. 扩展 scripts/test-profiles.sh，再运行 scripts/check.sh 和 --factory 构建。检查引导、两槽、共享区和签名清单，最后在目标硬件上验证试启动失败回退与恢复。

每种配置有独立的系统和应用清单类型。R2S 完整版保留原有 imt-r2s-shared-v2 和 imt-app-v2。设备端在写入前验证签名与清单。建议不同部署使用各自的签名密钥。
