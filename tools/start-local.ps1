param([string]$PgBin = 'C:/Program Files/PostgreSQL/17/bin')
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$pythonExecutable = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonExecutable)) {
    throw 'Create .venv and install requirements.lock before starting the website.'
}
Set-Location -LiteralPath $projectRoot
$envFile = Join-Path $projectRoot '.env'
if (Test-Path -LiteralPath $envFile) {
    foreach ($line in Get-Content -LiteralPath $envFile) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith('#')) { continue }
        if ($trimmed -match '^(?<name>[A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?<value>.*)$') {
            $name = $matches['name']
            $value = $matches['value'].Trim()
            if ($value.Length -ge 2 -and (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'")))) {
                $value = $value.Substring(1, $value.Length - 2)
            }
            [Environment]::SetEnvironmentVariable($name, $value, 'Process')
        }
    }
}
& (Join-Path $PSScriptRoot 'start-local-db.ps1') -PgBin $PgBin
if ($LASTEXITCODE -ne 0) { throw 'Local database startup failed' }
& $pythonExecutable manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed' }
$chromeCandidates = @()
foreach ($installRoot in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA)) {
    if ($installRoot) { $chromeCandidates += Join-Path $installRoot 'Google/Chrome/Application/chrome.exe' }
}
$chromePath = $chromeCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if (-not $chromePath) {
    foreach ($registryPath in @('HKCU:\Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe', 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe')) {
        $registryEntry = Get-Item -LiteralPath $registryPath -ErrorAction SilentlyContinue
        if ($registryEntry) {
            $registeredChrome = $registryEntry.GetValue('')
            if ($registeredChrome -and (Test-Path -LiteralPath $registeredChrome)) { $chromePath = $registeredChrome; break }
        }
    }
}
if (-not $chromePath) { throw 'Google Chrome was not found. Install Chrome before starting the local website.' }
$localUrl = 'http://localhost:8000/'
try {
    $response = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health/ready' -TimeoutSec 2
    if ($response.status -eq 'ready') {
        Write-Output 'Local website is already running at http://127.0.0.1:8000/'
        Start-Process -FilePath $chromePath -ArgumentList @('--new-window', $localUrl) | Out-Null
        return
    }
} catch {
    # No local web server responded; start the development server below.
}
if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
    throw 'Port 8000 is already used by another process.'
}
$browserLauncher = Join-Path $PSScriptRoot 'open-local-browser.ps1'
$launcherArguments = "-NoProfile -ExecutionPolicy Bypass -File `"$browserLauncher`" -ChromePath `"$chromePath`""
Start-Process -FilePath 'powershell.exe' -ArgumentList $launcherArguments -WindowStyle Hidden | Out-Null
& $pythonExecutable manage.py runserver 127.0.0.1:8000
