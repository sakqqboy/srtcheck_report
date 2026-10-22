param([Parameter(Mandatory = $true)][string]$ChromePath)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $ChromePath)) {
    throw 'Google Chrome executable was not found.'
}
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline) {
    try {
        $response = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health/ready' -TimeoutSec 2
        if ($response.status -eq 'ready') {
            Start-Process -FilePath $ChromePath -ArgumentList @('--new-window', 'http://localhost:8000/') | Out-Null
            exit 0
        }
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
throw 'Local website did not become ready within 60 seconds; Google Chrome was not opened.'
