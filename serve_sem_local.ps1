param(
    [int]$Port = 8000
)

Set-Location (Join-Path $PSScriptRoot "sem_simulator_local")
python -m http.server $Port
