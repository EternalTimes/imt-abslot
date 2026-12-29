param(
    [Parameter(Mandatory)][string]$Bundle,
    [Parameter(Mandatory)]
    [ValidateSet('mihomo','cloudflared','yq','nexusd','mantle','openclash','7z','btop','htop','jq')]
    [string]$Name,
    [ValidatePattern('^[A-Za-z0-9_][A-Za-z0-9_.@-]*$')][string]$Router = 'imt'
)
$ErrorActionPreference = 'Stop'
$Name = $Name.ToLowerInvariant()
$package = (Resolve-Path -LiteralPath (Join-Path $Bundle "apps/$Name")).Path
$files = 'manifest','manifest.sig','payload.tgz'
foreach ($file in $files) {
    if (!(Test-Path -LiteralPath (Join-Path $package $file) -PathType Leaf)) { throw "Missing $file" }
}
$info = ssh.exe $Router '/sbin/abctl status'
if ($LASTEXITCODE -ne 0) { throw 'Requires IMT Shared v2.' }
$state = $info | ConvertFrom-Json
if ($state.layout -ne 'shared-v2' -or $state.active -ne $state.confirmed -or $state.queued -ne 'NONE') {
    throw 'An idle Shared v2 system is required.'
}
$kind = if (!$state.profile -or $state.profile -eq 'imt-r2s-shared-v2') { 'imt-app-v2' } else {
    $state.profile.Replace('imt-', 'imt-app-').Replace('-shared-v2', '-v2')
}
if (!(Get-Content -Raw -LiteralPath (Join-Path $package 'manifest')).StartsWith("$kind $Name ")) {
    throw 'Shared application does not match the router profile.'
}
$disk = if ($state.disk) { $state.disk } else { 'mmcblk0' }
if ($disk -cnotmatch '^(mmcblk[0-9]+|[sv]d[a-z]|nvme[0-9]+n[0-9]+)$') { throw 'Unsupported system device' }
$partition = if ($disk -match '[0-9]$') { "$($disk)p" } else { $disk }
$remote = ssh.exe $Router ("grep -qs '^/dev/{0}4 /data ext4 rw,' /proc/mounts && mktemp -d /data/imt-app.XXXXXX" -f $partition)
if ($LASTEXITCODE -ne 0 -or $remote -cnotmatch '^/data/imt-app\.[A-Za-z0-9]{6}$') { throw 'Cannot stage on /data.' }
try {
    foreach ($file in $files) {
        scp.exe -O (Join-Path $package $file) "${Router}:$remote/$file"
        if ($LASTEXITCODE -ne 0) { throw "Transfer failed for $file" }
    }
    ssh.exe $Router "/sbin/appctl upgrade $Name $remote && /sbin/appctl verify $Name"
    if ($LASTEXITCODE -ne 0) { throw 'Check appctl list and appctl verify before restarting the service.' }
} finally {
    ssh.exe $Router "rm -f $remote/manifest $remote/manifest.sig $remote/payload.tgz && rmdir $remote"
}
