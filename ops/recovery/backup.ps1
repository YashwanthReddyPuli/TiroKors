#Requires -Version 7.4
# Safe PostgreSQL & document backup script for an explicit Docker Compose project.
param(
    [Parameter(Mandatory = $true)][string]$ComposeProject,
    [Parameter(Mandatory = $true)][string]$OutputRoot,
    [string]$EnvFile = "",
    [string]$DocumentsDir = "",
    [string]$DbUser = "tirokors",
    [string]$DbName = "tirokors",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$BackupDir = Join-Path $OutputRoot "tirokors-backup-$ComposeProject-$Stamp"
$DumpName = "postgres.dump"
$DumpPath = Join-Path $BackupDir $DumpName

Write-Host "Target Compose project: $ComposeProject (DB: $DbName)"
Write-Host "Backup directory: $BackupDir"

if ($DryRun) {
    Write-Host "[DRY-RUN] Would create $BackupDir and run pg_dump (custom format) without .env or secrets."
    exit 0
}

New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null

$ComposeArgs = @("compose", "-p", $ComposeProject)
if ($EnvFile) { $ComposeArgs += @("--env-file", $EnvFile) }

# Capture Alembic head revision
$AlembicRev = (& docker @ComposeArgs exec -T db psql -U $DbUser -d $DbName -tAc "SELECT version_num FROM alembic_version LIMIT 1").Trim()
if (-not $AlembicRev) { $AlembicRev = "unknown" }

# Logical PostgreSQL backup (never prints password)
& docker @ComposeArgs exec -T db pg_dump -U $DbUser -d $DbName --exclude-table-data=owner_sessions --exclude-table-data=mail_connection --format=custom --no-owner --no-acl > $DumpPath
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed with exit code $LASTEXITCODE" }

$DocsArchive = $null
if ($DocumentsDir -and (Test-Path $DocumentsDir)) {
    $DocsArchive = "documents.zip"
    $DocsZipPath = Join-Path $BackupDir $DocsArchive
    $TempStage = Join-Path $BackupDir "_stage_docs"
    New-Item -ItemType Directory -Path $TempStage -Force | Out-Null
    Get-ChildItem -Path $DocumentsDir -File | Where-Object { $_.Name -notmatch "(?i)(\.env|token|secret|key)" } | Copy-Item -Destination $TempStage
    Compress-Archive -Path "$TempStage\*" -DestinationPath $DocsZipPath -Force
    Remove-Item -Path $TempStage -Recurse -Force
}

$PyScript = @"
from pathlib import Path
import json
from verify_manifest import build_manifest
m = build_manifest(
    backup_dir=Path(r'$BackupDir'),
    project_name='$ComposeProject',
    alembic_revision='$AlembicRev',
    db_dump_file='$DumpName',
    docs_archive_file=$(if ($DocsArchive) { "'$DocsArchive'" } else { "None" }),
)
Path(r'$BackupDir\manifest.json').write_text(json.dumps(m, indent=2), encoding='utf-8')
"@

Push-Location $PSScriptRoot
python -c $PyScript
Pop-Location
if ($LASTEXITCODE -ne 0) { throw "Failed to write manifest.json" }

Write-Host "Backup completed and verified at $BackupDir"
