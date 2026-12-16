[CmdletBinding()]
param(
    [switch]$SkipDesktop,
    [switch]$SkipStartMenu
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $Root
$pythonCandidates = @()
$pythonLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
if ($pythonLauncher) {
    $pythonCandidates += [PSCustomObject]@{
        Executable = $pythonLauncher.Source
        Arguments = @("-3")
    }
}
$pythonExecutable = Get-Command python.exe -ErrorAction SilentlyContinue
if ($pythonExecutable) {
    $pythonCandidates += [PSCustomObject]@{
        Executable = $pythonExecutable.Source
        Arguments = @()
    }
}

$NodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
$NpmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $NodeCommand -or -not $NpmCommand) {
    throw "Node.js 20.19+ or 22.12+ is required. Install Node.js from https://nodejs.org/ and run this installer again."
}

$PythonCommand = $null
$PythonArguments = @()
$pythonVersionText = ""
foreach ($candidate in $pythonCandidates) {
    $candidateArguments = $candidate.Arguments
    $candidateVersionText = & $candidate.Executable @candidateArguments -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')"
    if ($LASTEXITCODE -ne 0) { continue }
    $candidateVersion = $null
    if (
        [version]::TryParse($candidateVersionText, [ref]$candidateVersion) -and
        $candidateVersion -ge [version]"3.11"
    ) {
        $PythonCommand = $candidate.Executable
        $PythonArguments = $candidateArguments
        $pythonVersionText = $candidateVersionText
        break
    }
}
if (-not $PythonCommand) {
    throw "Python 3.11 or newer is required. Install Python from https://www.python.org/downloads/ and run this installer again."
}

$nodeVersionText = (& $NodeCommand.Source --version).Trim().TrimStart("v")
if ($LASTEXITCODE -ne 0) {
    throw "Could not read the Node.js version. Check the Node.js installation and try again."
}
$nodeVersion = [version]$nodeVersionText
$supportedNode = $nodeVersion -ge [version]"22.12" -or (
    $nodeVersion.Major -eq 20 -and $nodeVersion -ge [version]"20.19"
)
if (-not $supportedNode) {
    throw "Node.js 20.19+ or 22.12+ is required; found Node.js $nodeVersionText. Install a supported version and run this installer again."
}

function Invoke-CheckedCommand([string]$FilePath, [string[]]$Arguments, [string]$Description) {
    Write-Host $Description -ForegroundColor Cyan
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Description failed with exit code $LASTEXITCODE."
    }
}

$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    $venvDirectory = Join-Path $Root ".venv"
    Invoke-CheckedCommand $PythonCommand ($PythonArguments + @("-m", "venv", $venvDirectory)) "Creating the CodeAtlas Python environment..."
}
Invoke-CheckedCommand $venvPython @("-m", "pip", "install", "-e", ".") "Installing CodeAtlas and its Python packages..."
Invoke-CheckedCommand $NpmCommand.Source @("ci", "--prefix", $Root) "Installing the website packages..."

$shortcutArguments = @()
if ($SkipDesktop) { $shortcutArguments += "-SkipDesktop" }
if ($SkipStartMenu) { $shortcutArguments += "-SkipStartMenu" }
& (Join-Path $PSScriptRoot "Setup-CodeAtlas.ps1") @shortcutArguments

Write-Host ""
Write-Host "Installation complete. Launch CodeAtlas from your desktop or Start Menu." -ForegroundColor Green
