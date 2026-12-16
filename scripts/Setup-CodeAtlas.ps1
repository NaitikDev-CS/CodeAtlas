[CmdletBinding()]
param(
    [switch]$SkipDesktop,
    [switch]$SkipStartMenu
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Launcher = Join-Path $Root "scripts\Launch-CodeAtlas.ps1"
$Icon = Join-Path $Root "scripts\CodeAtlas.ico"

if (-not (Test-Path $Launcher)) {
    throw "Launcher not found: $Launcher"
}

$python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    $python = (Get-Command python -ErrorAction Stop).Source
}

$iconGenerator = Join-Path $Root "scripts\create_icon.py"
& $python $iconGenerator $Icon
if ($LASTEXITCODE -ne 0) {
    throw "Could not generate the CodeAtlas shortcut icon."
}

function New-CodeAtlasShortcut([string]$Destination) {
    New-Item -ItemType Directory -Path (Split-Path $Destination) -Force | Out-Null
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($Destination)
    $shortcut.TargetPath = "powershell.exe"
    $shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$Launcher`""
    $shortcut.WorkingDirectory = $Root
    $shortcut.IconLocation = "$Icon,0"
    $shortcut.Description = "Launch CodeAtlas"
    $shortcut.Save()
}

if (-not $SkipDesktop) {
    New-CodeAtlasShortcut (Join-Path ([Environment]::GetFolderPath("Desktop")) "CodeAtlas.lnk")
}
if (-not $SkipStartMenu) {
    $startMenu = Join-Path ([Environment]::GetFolderPath("StartMenu")) "Programs\CodeAtlas.lnk"
    New-CodeAtlasShortcut $startMenu
}

Write-Host "CodeAtlas shortcuts were created." -ForegroundColor Green
Write-Host "Launcher: $Launcher"
