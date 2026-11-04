<#
Survey Assistant - Windows start/stop script

Usage (run from the project root):
  powershell -ExecutionPolicy Bypass -File .\start_win.ps1 start
  powershell -ExecutionPolicy Bypass -File .\start_win.ps1 stop
  powershell -ExecutionPolicy Bypass -File .\start_win.ps1 restart
  powershell -ExecutionPolicy Bypass -File .\start_win.ps1 status

Start order: Vite dev server (5173) -> Electron (--dev), the Python backend
(7898) is spawned automatically by the Electron main process.
#>

param(
    [Parameter(Position = 0)]
    [ValidateSet('start', 'stop', 'restart', 'status')]
    [string]$Action = 'start'
)

$ErrorActionPreference = 'Stop'

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RunDir = Join-Path $RootDir '.run'
$LogDir = Join-Path $RootDir 'log'
$ElectronDir = Join-Path $RootDir 'electron'
$ViteDir = Join-Path $ElectronDir 'vue-frontend'
$ElectronExe = Join-Path $ElectronDir 'node_modules\electron\dist\electron.exe'

$BackendPort = 7898
$VitePort = 5173

$ElectronPidFile = Join-Path $RunDir 'electron.pid'
$VitePidFile = Join-Path $RunDir 'vite.pid'
$ElectronOut = Join-Path $LogDir 'electron-win.out.log'
$ElectronErr = Join-Path $LogDir 'electron-win.err.log'
$ViteOut = Join-Path $LogDir 'vite-win.out.log'
$ViteErr = Join-Path $LogDir 'vite-win.err.log'

function Write-Info {
    param([string]$Message)
    Write-Host "[INFO] $Message" -ForegroundColor Green
}

function Write-Err {
    param([string]$Message)
    Write-Host "[ERROR] $Message" -ForegroundColor Red
}

function Get-SavedPid {
    param([string]$Path)
    if (Test-Path $Path) {
        $raw = (Get-Content -Path $Path -Raw).Trim()
        if ($raw) { return [int]$raw }
    }
    return 0
}

function Test-ProcessAlive {
    param([int]$ProcessId)
    if (-not $ProcessId) { return $false }
    return [bool](Get-Process -Id $ProcessId -ErrorAction SilentlyContinue)
}

function Get-PortOwner {
    param([int]$Port)
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($conn) { return [int]$conn.OwningProcess }
    return 0
}

function Stop-Port {
    param([int]$Port)
    $owners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
    foreach ($owner in $owners) {
        Write-Info "Releasing port $Port (PID $owner)"
        Stop-Process -Id $owner -Force -ErrorAction SilentlyContinue
    }
}

function Wait-Http {
    param([int]$Port, [int]$TimeoutSec)
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            Invoke-WebRequest -Uri "http://127.0.0.1:$Port/" -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop | Out-Null
            return $true
        }
        catch {
            Start-Sleep -Seconds 1
        }
    }
    return $false
}

function Save-Pid {
    param([string]$Path, [int]$ProcessId)
    Set-Content -Path $Path -Value $ProcessId -Encoding ASCII
}

function Invoke-CheckEnv {
    if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        Write-Err 'npm not found. Please install Node.js 18+.'
        exit 1
    }

    # Prefer the project virtual environment for the Python backend
    $venvPython = Join-Path $RootDir '.venv\Scripts\python.exe'
    if (Test-Path $venvPython) {
        $env:PATH = (Split-Path -Parent $venvPython) + ';' + $env:PATH
    }
    elseif (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        Write-Err 'python not found. Please install Python 3.11+ or create .venv.'
        exit 1
    }

    if (-not (Test-Path $ElectronExe)) {
        Write-Info 'Installing Electron dependencies...'
        Push-Location $ElectronDir
        try { & npm.cmd install } finally { Pop-Location }
    }

    if (-not (Test-Path (Join-Path $ViteDir 'node_modules\.bin\vite.cmd'))) {
        Write-Info 'Installing frontend dependencies...'
        Push-Location $ViteDir
        try { & npm.cmd install } finally { Pop-Location }
    }

    New-Item -ItemType Directory -Force -Path $RunDir, $LogDir | Out-Null
}

function Start-Vite {
    $saved = Get-SavedPid $VitePidFile
    if (Test-ProcessAlive $saved) {
        Write-Info "Vite already running (PID $saved)"
        return
    }

    Stop-Port $VitePort
    Write-Info "Starting Vite dev server (port $VitePort)..."
    $proc = Start-Process -FilePath (Get-Command npm.cmd).Source `
        -ArgumentList @('run', 'dev') `
        -WorkingDirectory $ViteDir `
        -RedirectStandardOutput $ViteOut `
        -RedirectStandardError $ViteErr `
        -PassThru -WindowStyle Hidden
    Save-Pid $VitePidFile $proc.Id

    if (-not (Wait-Http $VitePort 60)) {
        throw "Vite failed to start, check $ViteErr"
    }
    Write-Info "Vite ready (PID $($proc.Id))"
}

function Start-Electron {
    if (-not (Test-Path $ElectronExe)) {
        throw "Electron not found: $ElectronExe"
    }

    Stop-Port $BackendPort
    Write-Info 'Starting Electron (the Python backend is spawned automatically)...'
    $proc = Start-Process -FilePath $ElectronExe `
        -ArgumentList @('.', '--dev') `
        -WorkingDirectory $ElectronDir `
        -RedirectStandardOutput $ElectronOut `
        -RedirectStandardError $ElectronErr `
        -PassThru
    Save-Pid $ElectronPidFile $proc.Id

    if (-not (Wait-Http $BackendPort 90)) {
        throw "Backend not ready, check $ElectronErr"
    }
    Write-Info "Backend ready (Electron PID $($proc.Id))"
}

function Stop-Tracked {
    param([string]$Name, [string]$PidFile)

    $procId = Get-SavedPid $PidFile
    if (Test-ProcessAlive $procId) {
        Write-Info "Stopping $Name (PID $procId)..."
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        Wait-Process -Id $procId -Timeout 10 -ErrorAction SilentlyContinue
    }
    Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
}

function Invoke-Start {
    $electronId = Get-SavedPid $ElectronPidFile
    if (Test-ProcessAlive $electronId) {
        Write-Err "Already running (PID $electronId). Use: .\start_win.ps1 restart"
        exit 1
    }

    Invoke-CheckEnv
    Start-Vite
    Start-Electron
    Write-Info "Started. Logs: $LogDir"
}

function Invoke-Stop {
    Stop-Tracked 'Electron' $ElectronPidFile
    Stop-Tracked 'Vite' $VitePidFile
    Stop-Port $VitePort
    Stop-Port $BackendPort
    Write-Info "Stopped (ports $VitePort / $BackendPort released)"
}

function Invoke-Status {
    $electronId = Get-SavedPid $ElectronPidFile
    $viteId = Get-SavedPid $VitePidFile
    $backendId = Get-PortOwner $BackendPort

    $electronState = if (Test-ProcessAlive $electronId) { "running (PID $electronId)" } else { 'stopped' }
    $viteState = if (Test-ProcessAlive $viteId) { "running (PID $viteId)" } else { 'stopped' }
    $backendState = if ($backendId) { "listening (PID $backendId)" } else { 'not listening' }

    Write-Host ("{0,-12}{1}" -f 'Electron:', $electronState)
    Write-Host ("{0,-12}{1}" -f 'Vite:', $viteState)
    Write-Host ("{0,-12}{1}" -f 'Backend:', $backendState)
}

switch ($Action) {
    'start' { Invoke-Start }
    'stop' { Invoke-Stop }
    'restart' { Invoke-Stop; Invoke-Start }
    'status' { Invoke-Status }
}
