param(
    [Parameter(Mandatory)][string]$Runtime,
    [Parameter(Mandatory)][string]$Run
)
$ErrorActionPreference = 'Stop'
$root = (Get-Item -LiteralPath $Runtime).FullName
if (!$root.StartsWith([IO.Path]::GetTempPath(),[StringComparison]::OrdinalIgnoreCase) -or $Run -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Invalid temporary runtime' }
foreach ($mode in 'off','on') {
    $pidPath = Join-Path $root "$Run-$mode/node.pid"
    if (!(Test-Path -LiteralPath $pidPath)) { continue }
    $id = [int](Get-Content -LiteralPath $pidPath)
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $id"
    if (!$proc) { continue }
    $port = if ($mode -eq 'on') {18944} else {18943}
    $bin = Join-Path $root 'node_modules/@deepseek-ai/dsh/lib/bin.js'
    if ($proc.Name -ne 'node.exe' -or !$proc.CommandLine.Contains($bin) -or
        !$proc.CommandLine.Contains('loopback.cjs') -or !$proc.CommandLine.EndsWith("--port $port")) {
        throw "Unexpected process for $mode PID $id"
    }
    Stop-Process -Id $id
    Write-Output "Stopped $mode PID $id"
}
