# Isolated Docker Compose + Playwright QA runner (Windows PowerShell)
param(
    [int]$WaitSeconds = 120
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$QaDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ProjectName = "tirokors-qa-" + ([Guid]::NewGuid().ToString("N").Substring(0, 8))
$EnvFile = Join-Path $QaDir ".env.qa.$ProjectName"

$Rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$Bytes1 = New-Object byte[] 24
$Bytes2 = New-Object byte[] 24
$Rng.GetBytes($Bytes1)
$Rng.GetBytes($Bytes2)
$PgPass = [Convert]::ToBase64String($Bytes1) -replace "[^a-zA-Z0-9]", "a"
$OwnerToken = [Convert]::ToBase64String($Bytes2) -replace "[^a-zA-Z0-9]", "b"

@"
POSTGRES_DB=tirokors_qa
POSTGRES_USER=tirokors_qa
POSTGRES_PASSWORD=$PgPass
DATABASE_URL=postgresql+psycopg://tirokors_qa:$PgPass@db:5432/tirokors_qa
OWNER_TOKEN=$OwnerToken
AUTO_DISCOVERY=0
"@ | Set-Content -Path $EnvFile -Encoding ASCII

try {
    Push-Location $RepoRoot
    docker compose -p $ProjectName --env-file $EnvFile up -d --build --wait --wait-timeout $WaitSeconds
    if ($LASTEXITCODE -ne 0) { throw "docker compose up failed" }
    Pop-Location

    Push-Location $QaDir
    $env:QA_OWNER_TOKEN = $OwnerToken
    $env:QA_COMPOSE_PROJECT = $ProjectName
    $env:QA_BASE_URL = "http://127.0.0.1:8080"
    npx playwright test
    if ($LASTEXITCODE -ne 0) { throw "Playwright QA suite failed" }
}
finally {
    Pop-Location -ErrorAction SilentlyContinue
    Remove-Item Env:QA_OWNER_TOKEN -ErrorAction SilentlyContinue
    Remove-Item Env:QA_COMPOSE_PROJECT -ErrorAction SilentlyContinue
    Push-Location $RepoRoot
    docker compose -p $ProjectName --env-file $EnvFile down -v 2>$null
    Pop-Location
    Remove-Item $EnvFile -ErrorAction SilentlyContinue
}
