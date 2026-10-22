param([string]$PgBin = 'C:/Program Files/PostgreSQL/17/bin')

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$dataDir = Join-Path $projectRoot '.local/pgdata'
& (Join-Path $PgBin 'pg_ctl.exe') -D $dataDir stop
