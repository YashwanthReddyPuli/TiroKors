#Requires -Version 7.4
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

$VerifyArgs = @((Join-Path $PSScriptRoot "verify_manifest.py"), $ManifestPath)
if ($ExpectedAlembic) { $VerifyArgs += @("--expected-alembic", $ExpectedAlembic) }
python @VerifyArgs
$VerifyExit = $LASTEXITCODE
if ($VerifyExit -ne 0) { throw "Backup integrity or version verification failed." }

$RequiredToken = "RESTORE-$TargetComposeProject"
$ComposeArgs = @("compose", "-p", $TargetComposeProject)
if ($EnvFile) { $ComposeArgs += @("--env-file", $EnvFile) }

if ($DryRun) {
    Write-Host "[DRY-RUN] Manifest verified. Would restore postgres.dump into $TargetComposeProject ($DbName)."
    exit 0
}

# Refuse to overwrite non-empty database unless explicitly authorized
$ExistingCount = (& docker @ComposeArgs exec -T db psql -U $DbUser -d $DbName -tAc "SELECT count(*) FROM pg_tables WHERE schemaname='public'").Trim()
if ($LASTEXITCODE -ne 0 -or !$ExistingCount) { throw "Target check failed" }
if ([int]$ExistingCount -gt 0 -and -not $AllowOverwrite) {
    throw "Target database '$DbName' in project '$TargetComposeProject' is non-empty ($ExistingCount records). Pass -AllowOverwrite and -ConfirmToken '$RequiredToken' to proceed."
}
if ($AllowOverwrite -and $ConfirmToken -ne $RequiredToken) {
    throw "Destructive restore requires -ConfirmToken '$RequiredToken'."
}

$DumpPath = Join-Path $BackupDir "postgres.dump"
& docker @ComposeArgs cp $DumpPath db:/tmp/tirokors-restore.dump
if ($LASTEXITCODE -ne 0) { throw "Cannot stage dump" }
try {
& docker @ComposeArgs exec -T db pg_restore -U $DbUser -d $DbName --single-transaction --clean --if-exists --no-owner --no-acl /tmp/tirokors-restore.dump
if ($LASTEXITCODE -ne 0) { throw "pg_restore failed with exit code $LASTEXITCODE" }

} finally {
    & docker @ComposeArgs exec -T db rm -f /tmp/tirokors-restore.dump
}
Write-Host "Post-restore verification counts:"
& docker @ComposeArgs exec -T db psql -U $DbUser -d $DbName -c "SELECT 'opportunities' AS tbl, count(*) FROM opportunities UNION ALL SELECT 'resumes', count(*) FROM resumes UNION ALL SELECT 'applications', count(*) FROM applications;"
if ($LASTEXITCODE -ne 0) { throw "Post-restore verification failed" }
