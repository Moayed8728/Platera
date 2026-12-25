# Opt in with a running local development stack. The SQL is never loaded by Flyway.
$ErrorActionPreference = 'Stop'
$profile = docker compose exec -T backend printenv SPRING_PROFILES_ACTIVE
if ($LASTEXITCODE -ne 0 -or $profile.Trim() -cne 'dev') {
    throw 'Start the local Compose development backend before seeding.'
}
$sql = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'marketplace-demo.sql')
$sql | docker compose exec -T database sh -ec 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
if ($LASTEXITCODE -ne 0) { throw 'Marketplace demo seed failed.' }
