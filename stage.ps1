param([Parameter(Mandatory)][string]$Bundle, [string]$Router = 'imt')
$ErrorActionPreference = 'Stop'
$Bundle = (Resolve-Path -LiteralPath $Bundle).Path
$info = ssh.exe $Router '/sbin/abctl status'
if ($LASTEXITCODE -ne 0) { throw 'IMT Shared v2 is required.' }
$state = $info | ConvertFrom-Json
if ($state.layout -ne 'shared-v2') { throw 'Requires the Shared v2 factory image.' }
if ($state.standby -notin @('A','B') -or $state.active -ne $state.confirmed -or $state.queued -ne 'NONE') {
    throw 'No idle standby slot available.'
}
$remote = ssh.exe $Router 'grep -qs "^/dev/mmcblk0p4 /data " /proc/mounts && mktemp -d /data/imt-update.XXXXXX'
if ($LASTEXITCODE -ne 0 -or $remote -notmatch '^/data/imt-update\.[A-Za-z0-9]{6}$') { throw 'Cannot stage on /data.' }
$payload = "root-$($state.standby).ext4.gz"
try {
    foreach ($name in @('manifest','manifest.sig',$payload)) {
        scp.exe -O (Join-Path $Bundle $name) "${Router}:$remote/$name"
        if ($LASTEXITCODE -ne 0) { throw "Transfer failed for $name" }
    }
    ssh.exe $Router "/sbin/abctl install $remote"
    if ($LASTEXITCODE -ne 0) { throw 'Installation failed. Check abctl status before reboot.' }
} finally {
    ssh.exe $Router "rm -f $remote/manifest $remote/manifest.sig $remote/$payload && rmdir $remote"
}
