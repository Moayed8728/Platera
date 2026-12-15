$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$path = Join-Path $root '.env'

function New-LocalSecret {
    $bytes = [byte[]]::new(32)
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($bytes) } finally { $random.Dispose() }
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}

$contents = @(
    'POSTGRES_DB=platera'
    'POSTGRES_USER=platera'
    "POSTGRES_PASSWORD=$(New-LocalSecret)"
    "COGNITIVE_SERVICE_TOKEN=$(New-LocalSecret)"
    "PLATERA_JWT_SECRET=$(New-LocalSecret)"
    'BACKEND_PORT=8080'
) -join [Environment]::NewLine

$stream = [IO.File]::Open($path, [IO.FileMode]::CreateNew)
try {
    $writer = [IO.StreamWriter]::new($stream)
    try { $writer.WriteLine($contents) } finally { $writer.Dispose() }
} finally {
    $stream.Dispose()
}
Write-Host 'Created a local .env file.'
