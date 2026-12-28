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
$remote = ssh.exe $Router 'grep -qs "^/dev/mmcblk0p4 /data " /proc/mounts && mktemp -d /data/imt-app.XXXXXX'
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
