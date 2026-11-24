# Crea (o actualiza) el acceso directo "Estudio Enfocado" en el Escritorio.
# Uso: clic derecho > "Ejecutar con PowerShell", o en una terminal:
#   powershell -ExecutionPolicy Bypass -File .\crear_acceso_directo.ps1

$ErrorActionPreference = "Stop"
$proyecto = $PSScriptRoot

$pythonw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $pythonw) {
    # Sin tildes a proposito: PowerShell 5.1 lee los .ps1 sin BOM como ANSI.
    Write-Host "No se encontro pythonw.exe. Instala Python y agregalo al PATH." -ForegroundColor Red
    exit 1
}

$escritorio = [Environment]::GetFolderPath("Desktop")
$ruta = Join-Path $escritorio "Estudio Enfocado.lnk"

$shell = New-Object -ComObject WScript.Shell
$acceso = $shell.CreateShortcut($ruta)
$acceso.TargetPath = $pythonw
$acceso.Arguments = "`"$(Join-Path $proyecto 'app.py')`""
$acceso.WorkingDirectory = $proyecto
$acceso.IconLocation = Join-Path $proyecto "estudio\assets\icono.ico"
$acceso.Description = "Estudio Enfocado: arranca a estudiar y mide tu progreso"
$acceso.Save()

Write-Host "Acceso directo creado en: $ruta" -ForegroundColor Green
