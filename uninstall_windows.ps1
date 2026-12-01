$ErrorActionPreference = "Stop"

$AppName = "CampusProcure"
$InstallDir = Join-Path $env:LOCALAPPDATA $AppName
$Desktop = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $Desktop "$AppName.lnk"

if (Test-Path $ShortcutPath) { Remove-Item -Force $ShortcutPath }
if (Test-Path $InstallDir) { Remove-Item -Recurse -Force $InstallDir }

Write-Host "Removed $AppName install and desktop shortcut."
Write-Host "If you want to keep data, back up $InstallDir before uninstalling next time."