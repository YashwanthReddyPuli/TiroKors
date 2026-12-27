# Safe PostgreSQL & document restore script with checksum check and explicit confirmation.
param(
    [Parameter(Mandatory = $true)][string]$BackupDir,
    [Parameter(Mandatory = $true)][string]$TargetComposeProject,
    [string]$EnvFile = "",
    [string]$DbUser = "tirokors",
    [string]$DbName = "tirokors",
    [string]$ExpectedAlembic = "",
    [switch]$AllowOverwrite,
    [string]$ConfirmToken = "",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$ManifestPath = Join-Path $BackupDir "manifest.json"

Push-Location $PSScriptRoot
$VerifyArgs = @("verify_manifest.py", $ManifestPath)
if ($ExpectedAlembic) { $VerifyArgs += @("--expected-alembic", $ExpectedAlembic) }
python @VerifyArgs
$VerifyExit = $LASTEXITCODE
Pop-Location
if ($VerifyExit -ne 0) { throw "Backup integrity or version verification failed." }

$RequiredToken = "RESTORE-$TargetComposeProject"
$ComposeArgs = @("compose", "-p", $TargetComposeProject)
if ($EnvFile) { $ComposeArgs += @("--env-file", $EnvFile) }

if ($DryRun) {
    Write-Host "[DRY-RUN] Manifest verified. Would restore postgres.dump into $TargetComposeProject ($DbName)."
    exit 0
}

# Refuse to overwrite non-empty database unless explicitly authorized
$ExistingCount = (& docker @ComposeArgs exec -T db psql -U $DbUser -d $DbName -tAc "SELECT COALESCE((SELECT count(*) FROM opportunities), 0) + COALESCE((SELECT count(*) FROM applications), 0)").Trim()
if ([int]$ExistingCount -gt 0 -and -not $AllowOverwrite) {
    throw "Target database '$DbName' in project '$TargetComposeProject' is non-empty ($ExistingCount records). Pass -AllowOverwrite and -ConfirmToken '$RequiredToken' to proceed."
}
if ($AllowOverwrite -and $ConfirmToken -ne $RequiredToken) {
    throw "Destructive restore requires -ConfirmToken '$RequiredToken'."
}

$DumpPath = Join-Path $BackupDir "postgres.dump"
Get-Content -Path $DumpPath -AsByteStream | & docker @ComposeArgs exec -i db pg_restore -U $DbUser -d $DbName --clean --if-exists --no-owner --no-acl
if ($LASTEXITCODE -ne 0) { throw "pg_restore failed with exit code $LASTEXITCODE" }

Write-Host "Post-restore verification counts:"
& docker @ComposeArgs exec -T db psql -U $DbUser -d $DbName -c "SELECT 'opportunities' AS tbl, count(*) FROM opportunities UNION ALL SELECT 'resumes', count(*) FROM resumes UNION ALL SELECT 'applications', count(*) FROM applications;"
