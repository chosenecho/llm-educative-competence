param(
    [Parameter(Mandatory)][string]$Runtime,
    [Parameter(Mandatory)][ValidateSet("off","on")][string]$Mode,
    [Parameter(Mandatory)][string]$Run,
    [string]$Node = (Get-Command node.exe).Source,
    [switch]$Flash
)
$ErrorActionPreference = 'Stop'
$root = (Get-Item -LiteralPath $Runtime).FullName
$tempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
if (!$root.StartsWith($tempRoot,[StringComparison]::OrdinalIgnoreCase) -or $Run -notmatch '^[a-zA-Z0-9_-]+$') {
    throw 'Use a temporary runtime and a fresh run name'
}
$bin = Join-Path $root 'node_modules/@deepseek-ai/dsh/lib/bin.js'
$homeDir = Join-Path $root "$Run-$Mode"
$profile = Join-Path $homeDir '.dsh/profiles/web'
$port = if ($Mode -eq 'on') {18944} else {18943}
if (Test-Path -LiteralPath $homeDir) { throw 'Choose a new run name' }
if (!(Test-Path -LiteralPath $bin)) { throw 'Missing DSH CLI' }
New-Item -ItemType Directory -Path $profile | Out-Null
$bundles = @('@deepseek-ai/dsh-base','@deepseek-ai/dsh-web-app')
$manifest = @{ name='eh-local-profile'; private=$true; dsh=@{profile=@{bundles=$bundles}} }
if ($Mode -eq 'on') {
    $deps = @{}
    $plugin = Join-Path $PSScriptRoot '../../plugins/deepseek-harness'
    if (Test-Path -LiteralPath "$plugin/package.json") {
        $dest = Join-Path $profile 'node_modules/dsh-collab-local'
        New-Item -ItemType Directory -Path $dest | Out-Null
        $pkg = Get-Content -LiteralPath "$plugin/package.json" -Raw | ConvertFrom-Json
        if ($pkg.version -ne '0.2.0') { throw 'Expected plugin 0.2.0' }
        foreach ($file in @('package.json') + $pkg.files) {
            Copy-Item -LiteralPath "$plugin/$file" -Destination $dest
        }
        $manifest.dsh.profile.bundles += 'dsh-collab-local'
        $deps['dsh-collab-local'] = '0.2.0'
    }
    $mvp = Join-Path $PSScriptRoot '../../plugins/mvp0-probe'
    if (!(Test-Path -LiteralPath "$mvp/package.json")) { throw 'Missing plugins/mvp0-probe' }
    $mvpDest = Join-Path $profile 'node_modules/dsh-mvp0-probe'
    New-Item -ItemType Directory -Path $mvpDest | Out-Null
    $mvpPkg = Get-Content -LiteralPath "$mvp/package.json" -Raw | ConvertFrom-Json
    if ($mvpPkg.name -ne 'dsh-mvp0-probe') { throw 'Expected dsh-mvp0-probe package' }
    foreach ($file in @('package.json') + $mvpPkg.files) {
        Copy-Item -LiteralPath "$mvp/$file" -Destination $mvpDest
    }
    $manifest.dsh.profile.bundles += 'dsh-mvp0-probe'
    $deps['dsh-mvp0-probe'] = $mvpPkg.version
    $manifest.dependencies = $deps
}
$manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath "$profile/package.json" -Encoding utf8NoBOM
$patch = Get-Content -LiteralPath "$PSScriptRoot/local.yml" -Raw
if ($Flash) { $patch = $patch.Replace('eh-local','auto/deepseek-v4.1-flash') }
$patch | Set-Content -LiteralPath "$profile/cordis.patch.yml" -Encoding utf8NoBOM
Copy-Item -LiteralPath "$PSScriptRoot/loopback.cjs" -Destination "$homeDir/loopback.cjs"
$workspace = Join-Path $homeDir 'work'
New-Item -ItemType Directory -Path $workspace | Out-Null
# Clear inherited provider settings before starting DSH. Invoke in a fresh pwsh.
foreach ($key in [Environment]::GetEnvironmentVariables().Keys) {
    if ($key -notin @('SystemRoot','WINDIR','PATH','PATHEXT','ComSpec','ProgramFiles','ProgramFiles(x86)','SystemDrive','OS','PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS')) {
        [Environment]::SetEnvironmentVariable($key,$null,'Process')
    }
}
$env:HOME = $env:USERPROFILE = $env:APPDATA = $env:LOCALAPPDATA = $env:TEMP = $env:TMP = $homeDir
$env:DSH_HOME = Join-Path $homeDir '.dsh'
$env:EH_TEST_LOCAL_KEY = if ($Flash) { 'local-test' } else { 'local-only' }
$env:DSH_TELEMETRY_MODE = 'DISABLED'
$argsList = @('--require','"../loopback.cjs"', ('"'+ $bin +'"'), 'web','--no-open','--host','127.0.0.1','--port',"$port")
$proc = Start-Process -FilePath $node -ArgumentList $argsList -WorkingDirectory $workspace -WindowStyle Hidden -PassThru -RedirectStandardOutput "$homeDir/out.log" -RedirectStandardError "$homeDir/err.log"
$proc.Id | Set-Content -LiteralPath "$homeDir/node.pid"
Write-Output "$Mode PID $($proc.Id) Web http://127.0.0.1:$port"
