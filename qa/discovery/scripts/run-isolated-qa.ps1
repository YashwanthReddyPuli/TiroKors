# Isolated Docker Compose + Playwright QA runner (Windows PowerShell)
param(
    [int]$WaitSeconds = 300
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$QaDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ProjectName = "tirokors-qa-" + ([Guid]::NewGuid().ToString("N").Substring(0, 8))
$EnvFile = Join-Path $QaDir ".env.qa.$ProjectName"

foreach ($line in Get-Content (Join-Path $RepoRoot '.env.example')) {
    if ($line -match '^([A-Z_0-9]+)=' -and (Test-Path "Env:$($Matches[1])")) {
        throw 'Use a clean terminal without service environment overrides.'
    }
}
foreach ($name in 'QA_BASE_URL','QA_OWNER_TOKEN','QA_TEST_PASSWORD','QA_COMPOSE_PROJECT','QA_ENV_FILE') {
    if (Test-Path "Env:$name") { throw "Remove $name from this test shell before starting isolated QA." }
}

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
BOOTSTRAP_SECRET=$OwnerToken
SESSION_SECRET=$([guid]::NewGuid().ToString("N"))$([guid]::NewGuid().ToString("N"))
AUTO_DISCOVERY=0
"@ | Set-Content -Path $EnvFile -Encoding ASCII

try {
    Push-Location $RepoRoot
    docker compose -p $ProjectName --env-file $EnvFile up -d --build --wait --wait-timeout $WaitSeconds
    if ($LASTEXITCODE -ne 0) { throw "docker compose up failed" }
    Pop-Location

    Push-Location $QaDir
    $env:QA_OWNER_TOKEN = $OwnerToken
    $env:QA_ENV_FILE = $EnvFile
    $env:QA_TEST_PASSWORD = [guid]::NewGuid().ToString()
    $env:QA_COMPOSE_PROJECT = $ProjectName
    $env:QA_BASE_URL = "http://127.0.0.1:8080"
    npx playwright test
    if ($LASTEXITCODE -ne 0) { throw "Playwright QA suite failed" }
}
finally {
    Pop-Location -ErrorAction SilentlyContinue
    Remove-Item Env:QA_OWNER_TOKEN, Env:QA_BASE_URL, Env:QA_ENV_FILE, Env:QA_TEST_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:QA_COMPOSE_PROJECT -ErrorAction SilentlyContinue
    Push-Location $RepoRoot
    docker compose -p $ProjectName --env-file $EnvFile down -v 2>$null
    Pop-Location
    Remove-Item $EnvFile -ErrorAction SilentlyContinue
}
