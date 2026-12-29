# 升级与恢复

检查目标 SSH 别名，示例中的 imt 不一定是待更新设备。正式写入前确认构建配置与现机相同。旧版 R2S 未提供 profile 时按 r2s 完整版处理。不同配置之间请用备用卡重新部署。

在已部署 shared-v2 的设备上检查状态。以下示例使用本机自定义的 SSH 别名 imt，发布脚本可通过 -Router 指定其他目标。需要 PowerShell、OpenSSH 和管理权限。

```powershell
ssh imt 'abctl status; abctl health && echo OK; df -h / /data; appctl list'
ssh imt 'ubus call abslot status; /usr/libexec/abslot-check paths'
```

## 系统更新

确认当前槽已确认、queued 为 NONE，共享区可写且没有路径告警。备份当前配置和 /data 后运行以下命令。

```powershell
./stage.ps1 -Bundle ./out/update -Router imt
ssh imt 'abctl status'
```

abctl 校验签名、目标设备、挂载状态和镜像摘要，标记备用槽为未就绪，写入后读回校验，再复制部分配置并安排试启动。写入失败时不要强制切换。检查 queued 后在维护窗口正常重启。

启动脚本为新槽安排三次试启动。守护程序每轮等待 10 秒，连续 18 次通过健康检查后确认。48 轮未确认则请求重启。耗尽试启动次数后下次启动回到原槽。若内核卡死，可能需要手动断电重启。健康检查覆盖基本网络、SSH、LuCI 和已启用的 Nikki 等，无法保证每个业务都正常。

手动回滚使用「系统 → A/B 分区与应用 → 升级与回滚」或 `ssh imt abctl rollback`。该操作会直接确认目标槽并立即重启。没有可启动备用槽时请使用已验证的原卡恢复。

## 共享应用

```powershell
./stage-app.ps1 -Bundle ./out/update -Name htop -Router imt
ssh imt 'appctl verify htop'
```

共享程序通过 /data/apps 下的版本链接切换。需要恢复时使用 `appctl rollback htop`。切换常驻程序后请重启相应服务。槽位回滚不会恢复共享应用、共享配置和数据库，升级前需检查旧程序能否读取新数据。
