# luci-app-abslot 1.2.0-r1

ARM64 软件包位于 dist，x86-64 软件包位于 dist/x86_64。构建后者使用 `ABSLOT_ARCH=x86_64 bash luci-app-abslot/build.sh`。

适配 shared-v2 布局。读取 /etc/imt-profile 选择系统盘和已注册应用。旧 R2S 在没有该文件时沿用原有配置。精简版仅管理 htop 和 jq，只有 htop 可停用，不接管 Nikki。入口为「系统 → A/B 分区与应用」。首次安装后若还看到旧菜单，请重新登录 LuCI 并强制刷新。

## 系统与共享区

* A、B 各自拥有 LuCI、软件包数据库和本包。旧备用槽不会在安装时被改写。新镜像内置签名 APK、公钥和 99-zz-abslot，首次启动在该槽离线安装。公钥只用于本次 apk 命令。失败时保留脚本，下次启动重试。不会转换分区。
* 共享区 /data 保存应用版本和部分配置。页面显示配置实际路径。系统升级复制 /etc/config 下除 fstab 外的配置及 Dropbear 等。Nikki 的 mixin.yaml 属于当前槽，需单独备份。切槽不回退共享应用、配置和数据。
* 普通 APK 安装到当前系统。LuCI 对受保护组件做直接参数和模拟依赖计划检查，禁止强制覆盖。共享应用只接受 appctl 支持的签名包，暂存到 /data/update/apps/应用名 后刷新页面。切换常驻程序后需重启对应服务。完整版只有 7z、htop 和 btop 可停用。
* abctl 与 appctl 写操作先取得更新锁，再尝试取得 APK 数据库锁。试启动排队或当前槽未确认时暂停应用写入和常规 APK 提交。系统更新还会检查共享挂载、链接和接入脚本。SSH 直接调用 apk 不经过 LuCI 的包名保护，提交后仅记录异常。请勿通过原生 apk 覆盖受管文件。
* 系统包继续使用上级目录的 stage.ps1 写入备用槽。页面手动切槽会立即确认目标槽并重启。试启动排队时按正常流程重启，不要点手动切换。

## 检查和维护

在路由器执行 `ubus call abslot status`、`abctl health` 和 `/usr/libexec/abslot-check paths`。最后一个命令正常时没有输出。日志可用 `logread -e abslot`。上游 LuCI 或 APK 管理器升级可能替换接入文件。核对版本和原文件后可执行 `/usr/libexec/abslot-hooks install` 重新接入。上游若改变结构需更新适配脚本。

安装程序在 /usr/share/abslot/original 保留原文件。正常卸载使用 `apk del luci-app-abslot`，卸载脚本恢复仍带标记的文件和旧菜单。安装前请独立备份受影响的文件。不要在试启动或正在更新时卸载。

在 WSL Ubuntu 的仓库根目录下运行以下命令。仅在修改包源码时需重新打包。发布不同版本时同步更改 build.sh 两处版本号，dist 中只保留一个待嵌入的 APK。私钥 keys/abslot-signing.pem 留在构建机。

```bash
bash luci-app-abslot/test.sh
bash luci-app-abslot/build.sh
bash rebuild.sh next --factory
```

rebuild.sh 和 snapshot.sh 使用 dist 内已签名包，校验 SHA256SUMS 和签名。固件的签名与共享应用仍由原项目密钥负责。更新到新的上游 snapshot 后需再次检查六个页面、package-manager-call 和两个控制脚本的兼容性。
