$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$python = Join-Path $backendDir ".venv\Scripts\python.exe"
$npm = (Get-Command npm.cmd -ErrorAction Stop).Source

if (-not (Test-Path $python)) {
    throw "Backend virtual environment not found at $python. Create it first with: cd backend; python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

if (-not (Test-Path (Join-Path $frontendDir "node_modules"))) {
    throw "Frontend dependencies not found. Install them first with: cd frontend; npm.cmd install"
}

function Start-LocalProcess {
    param(
        [string] $Name,
        [string] $FileName,
        [string] $Arguments,
        [string] $WorkingDirectory
    )

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $FileName
    $psi.Arguments = $Arguments
    $psi.WorkingDirectory = $WorkingDirectory
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $false

    $process = [System.Diagnostics.Process]::Start($psi)
    Write-Host "$Name started with PID $($process.Id)"
    return $process
}

Write-Host "Starting local Multi-Agent Debate app..."
Write-Host "Backend:  http://localhost:8000"
Write-Host "Frontend: http://localhost:3000"
Write-Host "Press Ctrl+C to stop both processes."

$backend = Start-LocalProcess `
    -Name "FastAPI" `
    -FileName $python `
    -Arguments "-m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000" `
    -WorkingDirectory $backendDir

$frontend = Start-LocalProcess `
    -Name "Next.js" `
    -FileName $npm `
    -Arguments "run dev -- --hostname 127.0.0.1 --port 3000" `
    -WorkingDirectory $frontendDir

try {
    while (-not $backend.HasExited -and -not $frontend.HasExited) {
        Start-Sleep -Seconds 1
        $backend.Refresh()
        $frontend.Refresh()
    }
}
finally {
    foreach ($process in @($backend, $frontend)) {
        if ($process -and -not $process.HasExited) {
            Write-Host "Stopping PID $($process.Id)..."
            $process.Kill()
        }
    }
}
