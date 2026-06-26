[CmdletBinding()]
param(
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$FrontendRoot = Join-Path $ProjectRoot "fe"
$LogRoot = Join-Path $ProjectRoot "logs"
$BackendPort = 8000
$FrontendPort = 5173
$LauncherMutex = [System.Threading.Mutex]::new($false, "Local\GameAssetsToolsLauncher")

function Write-LauncherLog {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Message
    )

    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$timestamp] $Message"
    Write-Host $line
    Add-Content -Path (Join-Path $LogRoot "launcher.log") -Value $line -Encoding UTF8
}

function Test-PortListening {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Port
    )

    $client = [System.Net.Sockets.TcpClient]::new()
    try {
        $connect = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        if (-not $connect.AsyncWaitHandle.WaitOne(300)) {
            return $false
        }

        $client.EndConnect($connect)
        return $true
    }
    catch {
        return $false
    }
    finally {
        $client.Dispose()
    }
}

function Wait-ForPort {
    param(
        [Parameter(Mandatory = $true)]
        [int]$Port,

        [Parameter(Mandatory = $true)]
        [int]$TimeoutSeconds
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-PortListening -Port $Port) {
            return $true
        }

        Start-Sleep -Milliseconds 500
    }

    return $false
}

function Resolve-PythonCommand {
    if ($env:GAME_ASSETS_TOOLS_PYTHON) {
        if (-not (Test-Path -LiteralPath $env:GAME_ASSETS_TOOLS_PYTHON)) {
            throw "GAME_ASSETS_TOOLS_PYTHON points to a missing file: $env:GAME_ASSETS_TOOLS_PYTHON"
        }

        return @{
            FilePath = $env:GAME_ASSETS_TOOLS_PYTHON
            PrefixArguments = @()
        }
    }

    $python = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if ($python) {
        return @{
            FilePath = $python.Source
            PrefixArguments = @()
        }
    }

    $pyLauncher = Get-Command "py.exe" -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        return @{
            FilePath = $pyLauncher.Source
            PrefixArguments = @("-3")
        }
    }

    throw "Python was not found. Install Python or set GAME_ASSETS_TOOLS_PYTHON to python.exe."
}

function Resolve-NpmCommand {
    $npm = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
    if ($npm) {
        return $npm.Source
    }

    $npmFromNodeInstall = Join-Path $env:ProgramFiles "nodejs\npm.cmd"
    if (Test-Path -LiteralPath $npmFromNodeInstall) {
        return $npmFromNodeInstall
    }

    throw "npm.cmd was not found. Install Node.js before starting the frontend."
}

New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null

$hasMutex = $false
try {
    $hasMutex = $LauncherMutex.WaitOne([TimeSpan]::FromSeconds(10))
    if (-not $hasMutex) {
        throw "Another GameAssetsTools launcher is still running."
    }

    if (Test-PortListening -Port $BackendPort) {
        Write-LauncherLog "Backend already listens on http://127.0.0.1:$BackendPort."
    }
    else {
        $pythonCommand = Resolve-PythonCommand
        $pythonArguments = @($pythonCommand.PrefixArguments) + @(
            "-c",
            "import fastapi, uvicorn, pydantic, pydantic_settings, sqlalchemy, pymysql, multipart, jinja2"
        )
        & $pythonCommand.FilePath @pythonArguments | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Backend dependencies are missing. Run: python -m pip install -r requirements.txt"
        }

        $runId = Get-Date -Format "yyyyMMdd-HHmmss"
        $backendArguments = @($pythonCommand.PrefixArguments) + @(
            "-m", "uvicorn",
            "run_backend:app",
            "--host", "127.0.0.1",
            "--port", "$BackendPort"
        )
        $backendProcess = Start-Process `
            -FilePath $pythonCommand.FilePath `
            -ArgumentList $backendArguments `
            -WorkingDirectory $ProjectRoot `
            -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $LogRoot "backend-$runId.out.log") `
            -RedirectStandardError (Join-Path $LogRoot "backend-$runId.err.log") `
            -PassThru

        Write-LauncherLog "Started backend process $($backendProcess.Id)."
        if (-not (Wait-ForPort -Port $BackendPort -TimeoutSeconds 20)) {
            throw "Backend did not listen on port $BackendPort. Check logs\backend-$runId.err.log."
        }
    }

    if (Test-PortListening -Port $FrontendPort) {
        Write-LauncherLog "Frontend already listens on http://127.0.0.1:$FrontendPort."
    }
    else {
        if (-not (Test-Path -LiteralPath (Join-Path $FrontendRoot "node_modules"))) {
            throw "Frontend dependencies are missing. Run: cd fe; npm install"
        }

        $npmCommand = Resolve-NpmCommand
        $runId = Get-Date -Format "yyyyMMdd-HHmmss"
        $frontendProcess = Start-Process `
            -FilePath $npmCommand `
            -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1") `
            -WorkingDirectory $FrontendRoot `
            -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $LogRoot "frontend-$runId.out.log") `
            -RedirectStandardError (Join-Path $LogRoot "frontend-$runId.err.log") `
            -PassThru

        Write-LauncherLog "Started frontend process $($frontendProcess.Id)."
        if (-not (Wait-ForPort -Port $FrontendPort -TimeoutSeconds 30)) {
            throw "Frontend did not listen on port $FrontendPort. Check logs\frontend-$runId.err.log."
        }
    }

    Write-LauncherLog "GameAssetsTools is ready: http://127.0.0.1:$FrontendPort"
    if ($OpenBrowser) {
        Start-Process "http://127.0.0.1:$FrontendPort"
    }
}
catch {
    Write-LauncherLog "Startup failed: $($_.Exception.Message)"
    exit 1
}
finally {
    if ($hasMutex) {
        $LauncherMutex.ReleaseMutex()
    }

    $LauncherMutex.Dispose()
}
