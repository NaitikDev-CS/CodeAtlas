# CodeAtlas Windows launcher

Run `Setup-CodeAtlas.ps1` once from PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\Setup-CodeAtlas.ps1
```

This creates a **CodeAtlas** desktop shortcut and Start Menu shortcut. The shortcut
starts the FastAPI backend and Vite frontend, waits for both health checks, and
opens the application in the default browser.

Use `Launch-CodeAtlas.ps1` directly to launch without creating shortcuts, or
`Stop-CodeAtlas.ps1` to stop the tracked services. Startup logs are written to
`.runtime\logs`.
