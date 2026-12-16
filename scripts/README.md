# CodeAtlas Windows setup

Install Python 3.11+ and Node.js 20.19+ (or 22.12+), extract the project, and
run this from its folder in PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Install-CodeAtlas.ps1
```

The installer creates a Python virtual environment, installs the application
and frontend dependencies, then creates desktop and Start Menu shortcuts. The
shortcut starts the backend and website, waits for both health checks, and
opens the application in the default browser. Keep the project folder in place
after installation.

Use `Launch-CodeAtlas.ps1` to launch without a shortcut, or
`Stop-CodeAtlas.ps1` to stop the tracked services. Startup logs are written to
`.runtime\logs`. Use `Setup-CodeAtlas.ps1` only if you want to recreate shortcuts
without reinstalling dependencies.
