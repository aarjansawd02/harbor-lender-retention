param([string]$Python, [string]$Runtime = (Join-Path (Split-Path -Parent $PSScriptRoot) '.runtime'))
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
if (!$Python) {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        $Python = & py.exe -3.12 -c 'import sys; print(sys.executable)'
    } else {
        $Python = (Get-Command python.exe).Source
    }
}
$venv = Join-Path $Runtime 'venv'
New-Item -ItemType Directory -Path $Runtime -Force | Out-Null
& $Python -m venv --without-pip $venv
if ($LASTEXITCODE) { throw 'A working Python 3.12 installation is required.' }
& $Python -m pip --python "$venv\Scripts\python.exe" install --no-compile --only-binary=:all: -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
Write-Output 'Environment ready. Run .\scripts\run-local.ps1 start to launch.'
