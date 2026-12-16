[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$RuntimeDir = Join-Path $Root ".runtime"

function Stop-PidFile([string]$Path) {
    if (-not (Test-Path $Path)) { return }
    $pidValue = (Get-Content -LiteralPath $Path -Raw).Trim()
    if (-not [int]::TryParse($pidValue, [ref]$null)) {
        Remove-Item -LiteralPath $Path -Force
        return
    }
    $processId = [int]$pidValue
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $processId" -ErrorAction SilentlyContinue
    foreach ($child in $children) {
        Stop-Process -Id $child.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $Path -Force
}

Stop-PidFile (Join-Path $RuntimeDir "frontend.pid")
Stop-PidFile (Join-Path $RuntimeDir "backend.pid")
Write-Host "CodeAtlas services stopped." -ForegroundColor Green
