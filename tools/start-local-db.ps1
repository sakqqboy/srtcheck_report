param([string]$PgBin = 'C:/Program Files/PostgreSQL/17/bin')

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$dataDir = Join-Path $projectRoot '.local/pgdata'
$logPath = Join-Path $projectRoot '.local/postgres.log'
New-Item -ItemType Directory -Path (Join-Path $projectRoot '.local') -Force | Out-Null

if (-not (Test-Path (Join-Path $dataDir 'PG_VERSION'))) {
    & (Join-Path $PgBin 'initdb.exe') -D $dataDir -A trust -U srtcheck_dev --encoding=UTF8 --no-instructions
    if ($LASTEXITCODE -ne 0) { throw 'initdb failed' }
}
& (Join-Path $PgBin 'pg_ctl.exe') -D $dataDir status *> $null
if ($LASTEXITCODE -ne 0) {
    & (Join-Path $PgBin 'pg_ctl.exe') -D $dataDir -l $logPath -o '-h 127.0.0.1 -p 55432' start
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL start failed' }
}
$exists = & (Join-Path $PgBin 'psql.exe') -w -h 127.0.0.1 -p 55432 -U srtcheck_dev -d postgres -Atqc "SELECT 1 FROM pg_database WHERE datname = 'srtcheck_report_dev'"
if ($LASTEXITCODE -ne 0) { throw 'Database connection failed' }
if ($exists -ne '1') {
    & (Join-Path $PgBin 'createdb.exe') -h 127.0.0.1 -p 55432 -U srtcheck_dev srtcheck_report_dev
    if ($LASTEXITCODE -ne 0) { throw 'Database creation failed' }
}
Write-Output 'Local PostgreSQL ready at 127.0.0.1:55432 (development only).'
