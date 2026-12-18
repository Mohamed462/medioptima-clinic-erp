$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("medioptima-windows-smoke-{0}" -f [guid]::NewGuid())
New-Item -ItemType Directory -Path $tempRoot | Out-Null

$apiPort = 18080
$webPort = 13080
$urls = @(
    "http://127.0.0.1:$apiPort/healthz",
    "http://127.0.0.1:$webPort/"
)
$oldEnvironment = @{}
foreach ($name in @('MEDIOPTIMA_DB_PATH', 'MEDIOPTIMA_DEMO_MODE', 'PRODUCTION', 'API_PORT', 'WEB_PORT', 'MEDIOPTIMA_API_ORIGIN', 'BROWSER', 'MEDIOPTIMA_NO_PAUSE')) {
    $oldEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

$launcher = $null
try {
    $env:MEDIOPTIMA_DB_PATH = Join-Path $tempRoot 'clinic.db'
    $env:MEDIOPTIMA_DEMO_MODE = '1'
    $env:PRODUCTION = '0'
    $env:API_PORT = [string]$apiPort
    $env:WEB_PORT = [string]$webPort
    $env:MEDIOPTIMA_API_ORIGIN = "http://127.0.0.1:$apiPort"
    $env:BROWSER = 'none'
    $env:MEDIOPTIMA_NO_PAUSE = '1'

    Write-Host 'Starting MediOptima through run.bat with a disposable synthetic database...'
    $launcher = Start-Process -FilePath $env:ComSpec -ArgumentList @('/d', '/c', 'run.bat') -WorkingDirectory $root -PassThru -NoNewWindow
    $deadline = (Get-Date).AddMinutes(4)
    $ready = @{}
    while ((Get-Date) -lt $deadline -and $ready.Count -lt $urls.Count) {
        if ($launcher.HasExited) {
            throw "run.bat exited early with code $($launcher.ExitCode)."
        }
        foreach ($url in $urls) {
            if ($ready.ContainsKey($url)) { continue }
            try {
                $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3
                if ($response.StatusCode -eq 200) {
                    $ready[$url] = $true
                    Write-Host "HTTP 200: $url"
                }
            }
            catch {
                Start-Sleep -Milliseconds 800
            }
        }
    }
    if ($ready.Count -ne $urls.Count) {
        throw "Timed out waiting for both services. Ready: $($ready.Count)/$($urls.Count)."
    }
    Write-Host 'Windows launcher smoke check passed.'
}
finally {
    if ($launcher -and -not $launcher.HasExited) {
        & taskkill.exe /PID $launcher.Id /T /F | Out-Null
        $launcher.WaitForExit(10000) | Out-Null
    }
    foreach ($name in $oldEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $oldEnvironment[$name], 'Process')
    }
    Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
}
