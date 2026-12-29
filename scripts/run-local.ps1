param(
    [ValidateSet("start","test","test-llm","prepare","stop","backup","restore","publish")]
    [string]$Mode = "start",
    [string]$Runtime = (Join-Path (Split-Path -Parent $PSScriptRoot) '.runtime'),
    [string]$BackupPath
)
$ErrorActionPreference = 'Stop'
Import-Module "$PSHOME\Modules\Microsoft.PowerShell.Security\Microsoft.PowerShell.Security.psd1"
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$python = Join-Path $Runtime 'venv\Scripts\python.exe'
$bin = Join-Path $Runtime 'venv\Lib\site-packages\pgserver\pginstall\bin'
$data = Join-Path $Runtime 'pgdata'
$secret = Join-Path $Runtime 'db-password.dpapi'
if (!(Test-Path -LiteralPath $python)) { throw 'Run .\scripts\setup-local.ps1 first.' }
if ($Mode -eq 'restore' -and (!$BackupPath -or !(Test-Path -LiteralPath $BackupPath -PathType Leaf))) {
    throw 'Specify a valid PostgreSQL dump with -BackupPath.'
}
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
$env:OMP_NUM_THREADS = '2'
$dashboard = Join-Path (Split-Path -Parent $PSScriptRoot) "dashboard.py"
if ($Mode -eq 'stop') {
    $listener = Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        $server = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
        if ($server.CommandLine.Contains($dashboard) -and $server.CommandLine.Contains('streamlit run')) {
            Stop-Process -Id $server.ProcessId
        }
    }
    if (Test-Path -LiteralPath "$data\postmaster.pid") {
        & "$bin\pg_ctl.exe" -D $data stop -m fast
        if ($LASTEXITCODE) { throw 'Could not stop PostgreSQL' }
    }
    return
}
if (!(Test-Path -LiteralPath $secret)) {
    if (Test-Path -LiteralPath "$data\PG_VERSION") { throw 'Database password missing.' }
    $password = ConvertTo-SecureString ([guid]::NewGuid().ToString('N')) -AsPlainText -Force
    ConvertFrom-SecureString $password | Set-Content -LiteralPath $secret
}
$credential = [pscredential]::new('retention', (Get-Content -LiteralPath $secret | ConvertTo-SecureString))
if (!(Test-Path -LiteralPath "$data\PG_VERSION")) {
    $pwFile = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($pwFile, $credential.GetNetworkCredential().Password)
        & "$bin\initdb.exe" -D $data -U retention --auth=scram-sha-256 "--pwfile=$pwFile" --encoding=UTF8 --locale=C
        if ($LASTEXITCODE) { throw 'PostgreSQL initialization failed' }
    } finally {
        Remove-Item -LiteralPath $pwFile
    }
}
& "$bin\pg_ctl.exe" -D $data status
if ($LASTEXITCODE) {
    & "$bin\pg_ctl.exe" -D $data -l "$Runtime\postgres.log" -o "-h 127.0.0.1 -p 15439" -w start
    if ($LASTEXITCODE) { throw 'PostgreSQL start failed' }
}
$env:PGPASSWORD = $credential.GetNetworkCredential().Password
$env:DATABASE_URL = "postgresql://retention@127.0.0.1:15439/postgres"
if ($Mode -eq 'backup') {
    $folder = Join-Path $Runtime 'backups'
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    $file = Join-Path $folder ("retention-{0}.dump" -f (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
    & "$bin\pg_dump.exe" -h 127.0.0.1 -p 15439 -U retention -Fc -f $file postgres
    if ($LASTEXITCODE) { throw 'Backup failed' }
    Write-Output $file
    return
}
if ($Mode -eq 'restore') {
    & "$bin\pg_restore.exe" --single-transaction --exit-on-error -h 127.0.0.1 -p 15439 -U retention -d postgres $BackupPath
    if ($LASTEXITCODE) { throw 'Restore failed. Restore only into an empty database.' }
}
& $python -m retention.pipeline
if ($LASTEXITCODE) { throw 'Pipeline failed' }
if ($Mode -eq 'test') {
    & $python -m pytest -q -p no:cacheprovider
    exit $LASTEXITCODE
}
if ($Mode -eq 'test-llm') {
    & $python -m retention.check_llm
    exit $LASTEXITCODE
}
if ($Mode -eq 'publish') {
    & $python -m retention.publish
    exit $LASTEXITCODE
}
if ($Mode -eq 'start') {
    if (!$env:OLLAMA_MODEL -and (Test-Path '.runtime\models\qwen2.5-0.5b-instruct-q4_k_m.gguf') -and (Get-Command docker -ErrorAction SilentlyContinue)) {
        docker compose up -d --no-build llm
        if ($LASTEXITCODE) { Write-Warning 'Model startup failed. Template summaries are still available.' }
    }
    & $python -m streamlit run $dashboard --server.headless=true --server.address=127.0.0.1 --server.port=8501 --server.fileWatcherType=poll
}
