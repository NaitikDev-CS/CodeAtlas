[CmdletBinding()]
param()

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$paths = @(
    (Join-Path ([Environment]::GetFolderPath("Desktop")) "CodeAtlas.lnk"),
    (Join-Path ([Environment]::GetFolderPath("StartMenu")) "Programs\CodeAtlas.lnk")
)
$shell = New-Object -ComObject WScript.Shell
foreach ($path in $paths) {
    if (-not (Test-Path $path)) {
        Write-Warning "Missing shortcut: $path"
        continue
    }
    $shortcut = $shell.CreateShortcut($path)
    $expected = Join-Path $root "scripts\Launch-CodeAtlas.ps1"
    if ($shortcut.Arguments -notlike "*$expected*") {
        throw "Shortcut target mismatch: $path"
    }
    if ($shortcut.WorkingDirectory -ne $root) {
        throw "Shortcut working directory mismatch: $path"
    }
    Write-Host "Validated $path" -ForegroundColor Green
}
