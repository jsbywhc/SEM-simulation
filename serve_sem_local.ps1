param(
    [int]$Port = 8000,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"

$SiteDir = Join-Path $PSScriptRoot "sem_simulator_local"
$EntryFile = "SEM_simulator.html"
$HostName = "127.0.0.1"

function Test-PortAvailable {
    param([int]$CandidatePort)

    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Parse($HostName), $CandidatePort)
        $listener.Start()
        return $true
    }
    catch {
        return $false
    }
    finally {
        if ($null -ne $listener) {
            $listener.Stop()
        }
    }
}

if (-not (Test-Path (Join-Path $SiteDir $EntryFile))) {
    throw "Cannot find $EntryFile in $SiteDir"
}

$SelectedPort = $Port
while (-not (Test-PortAvailable -CandidatePort $SelectedPort)) {
    $SelectedPort++
}

$Url = "http://${HostName}:$SelectedPort/$EntryFile"

Set-Location $SiteDir

Write-Host ""
Write-Host "SEM Simulator is starting..."
Write-Host "Local URL: $Url"
Write-Host "Press Ctrl+C in this window to stop the server."
Write-Host ""

if (-not $NoBrowser) {
    Start-Process $Url
}

python -m http.server $SelectedPort --bind $HostName
