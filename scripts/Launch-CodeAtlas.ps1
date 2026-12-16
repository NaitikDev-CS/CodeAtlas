[CmdletBinding()]
param(
    [switch]$NoBrowser,
    [switch]$NoFrontend
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$RuntimeDir = Join-Path $Root ".runtime"
$LogDir = Join-Path $RuntimeDir "logs"
$BackendPidFile = Join-Path $RuntimeDir "backend.pid"
$FrontendPidFile = Join-Path $RuntimeDir "frontend.pid"
$BackendUrl = "http://127.0.0.1:8000/api/health"
$FrontendUrl = "http://127.0.0.1:5173/"

if (-not (Test-Path (Join-Path $Root ".venv\Scripts\python.exe")) -or
    -not (Test-Path (Join-Path $Root "node_modules\.bin\vite.cmd"))) {
    throw "CodeAtlas is not installed yet. Run .\scripts\Install-CodeAtlas.ps1 from the project folder first."
}

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

function Test-Endpoint([string]$Url) {
    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
        return $response.StatusCode -ge 200 -and $response.StatusCode -lt 500
    } catch {
        return $false
    }
}

function Start-LoggedProcess([string]$FilePath, [string[]]$ArgumentList, [string]$LogName) {
    $stdout = Join-Path $LogDir "$LogName.out.log"
    $stderr = Join-Path $LogDir "$LogName.err.log"
    $process = Start-Process -FilePath $FilePath -ArgumentList $ArgumentList `
        -WorkingDirectory $Root -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    return $process
}

if (-not (Test-Endpoint $BackendUrl)) {
    $python = Join-Path $Root ".venv\Scripts\python.exe"
    $backend = Start-LoggedProcess $python @("-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000") "backend"
    Set-Content -LiteralPath $BackendPidFile -Value $backend.Id -NoNewline
}

if (-not $NoFrontend -and -not (Test-Endpoint $FrontendUrl)) {
    $npm = (Get-Command npm.cmd -ErrorAction Stop).Source
    $frontend = Start-LoggedProcess $npm @("run", "dev", "--", "--host", "127.0.0.1", "--port", "5173") "frontend"
    Set-Content -LiteralPath $FrontendPidFile -Value $frontend.Id -NoNewline
}

$deadline = (Get-Date).AddSeconds(45)
while ((Get-Date) -lt $deadline) {
    $backendReady = Test-Endpoint $BackendUrl
    $frontendReady = $NoFrontend -or (Test-Endpoint $FrontendUrl)
    if ($backendReady -and $frontendReady) {
        if (-not $NoBrowser) {
            Start-Process $FrontendUrl
        }
        Write-Host "CodeAtlas is ready at $FrontendUrl" -ForegroundColor Green
        Write-Host "Logs: $LogDir" -ForegroundColor DarkGray
        exit 0
    }
    Start-Sleep -Milliseconds 500
}

Write-Error "CodeAtlas did not become ready. Inspect $LogDir for startup errors."
exit 1
