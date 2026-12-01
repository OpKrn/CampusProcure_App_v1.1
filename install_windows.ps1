$ErrorActionPreference = "Stop"

$AppName = "CampusProcure"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$InstallDir = Join-Path $env:LOCALAPPDATA $AppName
$AppDir = Join-Path $InstallDir "app"
$VenvDir = Join-Path $InstallDir "venv"
$DataDir = Join-Path $env:LOCALAPPDATA $AppName
$Desktop = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $Desktop "$AppName.lnk"

Write-Host "Installing $AppName to $InstallDir"

New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
if (Test-Path $AppDir) { Remove-Item -Recurse -Force $AppDir }
New-Item -ItemType Directory -Force -Path $AppDir | Out-Null

$exclude = @('.venv', '__pycache__', 'procurement.db', 'secret.key', 'logs', '.git')
Get-ChildItem -Path $Root -Force | Where-Object { $exclude -notcontains $_.Name } | ForEach-Object {
  Copy-Item -Recurse -Force -Path $_.FullName -Destination (Join-Path $AppDir $_.Name)
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw "Python 3.10+ is required and must be on PATH as 'python'." }

if (-not (Test-Path $VenvDir)) {
  & $python.Source -m venv $VenvDir
}

$venvPython = Join-Path $VenvDir "Scripts\python.exe"
$venvPythonw = Join-Path $VenvDir "Scripts\pythonw.exe"
if (-not (Test-Path $venvPythonw)) { $venvPythonw = $venvPython }

& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $AppDir "requirements.txt")

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $venvPythonw
$Shortcut.Arguments = '"' + (Join-Path $AppDir "desktop.py") + '"'
$Shortcut.WorkingDirectory = $AppDir
$Shortcut.IconLocation = Join-Path $AppDir "static\icons\icon.ico"
$Shortcut.Description = "CampusProcure standalone desktop app"
$Shortcut.Save()

Write-Host "Installed. Desktop shortcut created: $ShortcutPath"
Write-Host "Data directory: $DataDir"