param([switch]$DownloadOnly)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$dir = Join-Path (Split-Path -Parent $PSScriptRoot) '.runtime\models'
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$file = 'qwen2.5-0.5b-instruct-q4_k_m.gguf'
$path = Join-Path $dir $file
$revision = '9217f5db79a29953eb74d5343926648285ec7e67'
$expected = '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'
if (!(Test-Path -LiteralPath $path)) {
    $url = "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/$revision/$file"
    & curl.exe --fail --location --silent --show-error --retry 3 --connect-timeout 20 --max-time 900 --output "$path.part" $url
    if ($LASTEXITCODE) { throw 'Could not download Qwen weights.' }
    if ((Get-FileHash -LiteralPath "$path.part").Hash -ne $expected) { throw 'Model checksum mismatch.' }
    Move-Item -LiteralPath "$path.part" -Destination $path
} elseif ((Get-FileHash -LiteralPath $path).Hash -ne $expected) {
    throw 'Model checksum mismatch. Restore the original weights before starting the service.'
}
Write-Output 'Qwen model verified.'
if (!$DownloadOnly) {
    docker compose up -d --wait --wait-timeout 150 llm
    if ($LASTEXITCODE) { throw 'Model server failed to start. Check docker compose logs llm.' }
    Write-Output 'Local model ready.'
}
