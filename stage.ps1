param([Parameter(Mandatory)][string]$Bundle, [ValidatePattern('^[A-Za-z0-9_][A-Za-z0-9_.@-]*$')][string]$Router = 'imt')
$ErrorActionPreference = 'Stop'
$Bundle = (Resolve-Path -LiteralPath $Bundle).Path
$info = ssh.exe $Router '/sbin/abctl status'
if ($LASTEXITCODE -ne 0) { throw 'IMT Shared v2 is required.' }
$state = $info | ConvertFrom-Json
if ($state.layout -ne 'shared-v2') { throw 'Requires the Shared v2 factory image.' }
if ($state.standby -notin @('A','B') -or $state.active -ne $state.confirmed -or $state.queued -ne 'NONE') {
    throw 'No idle standby slot available.'
}
$profileId = if ($state.profile) { $state.profile } else { 'imt-r2s-shared-v2' }
$expected = "$profileId $($state.standby) "
$match = @(Get-Content -LiteralPath (Join-Path $Bundle 'manifest') | Where-Object { $_.StartsWith($expected) })
if ($match.Count -ne 1) { throw 'Bundle profile does not match the router.' }
$disk = if ($state.disk) { $state.disk } else { 'mmcblk0' }
if ($disk -cnotmatch '^(mmcblk[0-9]+|[sv]d[a-z]|nvme[0-9]+n[0-9]+)$') { throw 'Unsupported system device' }
$partition = if ($disk -match '[0-9]$') { "$($disk)p" } else { $disk }
$remote = ssh.exe $Router ("grep -qs '^/dev/{0}4 /data ext4 rw,' /proc/mounts && mktemp -d /data/imt-update.XXXXXX" -f $partition)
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
