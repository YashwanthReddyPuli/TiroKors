#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('Start','Stop','Status','CopyToken','Prepare','Check','Backup')]
    [string]$Action = 'Start',
    [string]$BackupRoot = (Join-Path $HOME 'TiroKorsBackups'),
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
function New-LocalSecret {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}
function Invoke-LocalCompose {
    & docker compose -p $project --env-file .env -f compose.yaml @args
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed. Preserve .env and the database volume.' }
}
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $path = Join-Path (Get-Location) '.env'
    $identity = Join-Path (Get-Location) '.tirokors-project'
    if (-not (Test-Path -LiteralPath $path)) {
        if (Test-Path -LiteralPath $identity) {
            throw 'Missing .env for a known installation. Restore the original private configuration before starting.'
        }
        if ($Action -notin 'Start','Prepare') { throw 'No installation here. Check your folder.' }
        $password = New-LocalSecret
        $sessionSecret = New-LocalSecret
        $bootstrap = New-LocalSecret
        $id = (New-LocalSecret).Substring(0,12)
        $template = Get-Content .env.example -Raw
        $config = $template.Replace('REPLACE_WITH_UNIQUE_PASSWORD', $password).Replace('SESSION_SECRET=', "SESSION_SECRET=$sessionSecret").Replace('BOOTSTRAP_SECRET=', "BOOTSTRAP_SECRET=$bootstrap")
        $config += "`nCOMPOSE_PROJECT_NAME=tirokors-$id`n"
        $bytes = [Text.Encoding]::ASCII.GetBytes($config)
        $file = [IO.File]::Open($path, 'CreateNew', 'Write', 'None')
        try { $file.Write($bytes,0,$bytes.Length) } finally { $file.Dispose() }
        Write-Host 'Created a private local configuration. Keep .env with this checkout.'
    }
    $lines = Get-Content -LiteralPath $path
    $projectLine = @($lines | Where-Object { $_ -match '^COMPOSE_PROJECT_NAME=tirokors-[a-f0-9]{12}$' })
    $secretLine = @($lines | Where-Object { $_ -match '^BOOTSTRAP_SECRET=.+$' })
    $legacy = @($lines | Where-Object { $_ -match '^OWNER_TOKEN=.+$' })
    $signing = @($lines | Where-Object { $_ -match '^SESSION_SECRET=.+$' })
    if (!$secretLine.Count) { $secretLine = $legacy }
    if (!$signing.Count) { $signing = $legacy }
    if ($projectLine.Count -ne 1 -or $signing.Count -ne 1 -or
        ($signing[0] -split '=', 2)[1].Trim().Length -lt 32 -or $secretLine.Count -gt 1) {
        throw 'Unrecognized .env. No changes made to it. Use a fresh checkout or the original deployment procedure.'
    }
    $project = $projectLine[0].Split('=')[1]
    if (Test-Path -LiteralPath $identity) {
        if ([IO.File]::ReadAllText($identity).Trim() -cne $project) {
            throw 'Project name differs from this installation. Check the original .env and backup before continuing.'
        }
    } elseif ($Action -in 'Start','Prepare') {
        [IO.File]::WriteAllText($identity, $project)
    }
    Write-Host "Compose project $project"
    if ($Action -eq 'Prepare') { return }
    if ($Action -eq 'CopyToken') {
        if (!$secretLine.Count) { throw 'No setup secret. Use password login for an initialized account.' }
        $token = ($secretLine[0] -split '=', 2)[1].Trim()
        Set-Clipboard -Value $token
        Write-Host 'Paste into the setup secret field, then clear the clipboard.'
        return
    }
    foreach ($line in @($lines) + @(Get-Content .env.example)) {
        if ($line -match '^([A-Z_0-9]+)=') {
            $name = $Matches[1]
            if (Test-Path "Env:$name") { throw "Shell overrides $name. Use a clean terminal." }
        }
    }
    if (!(Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install and start Docker Desktop with Linux containers.' }
    $engine = docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -ne 0 -or $engine -ne 'linux') { throw 'Start Docker Desktop in Linux container mode.' }
    Invoke-LocalCompose config --quiet
    if ($Action -eq 'Stop') { Invoke-LocalCompose stop; return }
    if ($Action -eq 'Backup') {
        if ($PSVersionTable.PSVersion -lt [version]'7.4') { throw 'Run Backup with PowerShell 7.4 or newer (pwsh).' }
        $dest = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($BackupRoot)
        $repo = (Get-Location).Path
        if ($dest -eq $repo -or $dest.StartsWith($repo + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Choose a private backup directory outside the repository.'
        }
        & ./ops/recovery/backup.ps1 -ComposeProject $project -OutputRoot $dest -EnvFile $path
        return
    }
    if ($Action -eq 'Start') {
        Invoke-LocalCompose up -d --build --wait --wait-timeout 300
    }
    Invoke-LocalCompose ps -a
    if ($Action -eq 'Status') { return }
    $healthy = @(Invoke-LocalCompose ps --status running --services)
    foreach ($service in 'db','backend','frontend','worker') {
        if ($healthy -notcontains $service) { throw "Service $service is not running. Run scripts/local.ps1 -Action Start." }
        $container = Invoke-LocalCompose ps -q $service
        $state = docker inspect --format '{{.State.Health.Status}}' $container
        if ($LASTEXITCODE -ne 0 -or $state -ne 'healthy') { throw "Service $service is not healthy. Check docker compose ps -a." }
    }
    $binding = Invoke-LocalCompose port frontend 8080
    if ($binding -ne '127.0.0.1:8080') { throw 'Unexpected dashboard binding. Login cancelled.' }
    $base = 'http://127.0.0.1:8080'
    $api = "$base/api/v1"
    $ready = $false
    for ($i=0; $i -lt 20; $i++) {
        try {
            $health = Invoke-RestMethod "$api/health" -TimeoutSec 5
            $db = Invoke-RestMethod "$api/ready" -TimeoutSec 5
            if ($health.status -eq 'ok' -and $db.database -eq 'reachable' -and $db.status -eq 'ready') {
                $ready = $true
                break
            }
        } catch {}
        Start-Sleep -Seconds 2
    }
    if (-not $ready) { throw 'Health or database readiness failed.' }
    $session = Invoke-RestMethod "$api/auth/session"
    if ($null -eq $session.authenticated) { throw 'Session endpoint check failed.' }
    if ($session.setup_required) {
        if (!$secretLine.Count -or ($secretLine[0] -split '=', 2)[1].Trim().Length -lt 16) {
            throw 'Setup requires a valid BOOTSTRAP_SECRET or the original legacy OWNER_TOKEN.'
        }
        Write-Host 'First login: run .\scripts\local.ps1 -Action CopyToken, paste into setup, choose a password and save the recovery codes.'
    } else { Write-Host 'Use your owner password to sign in.' }
    Write-Host 'Database, worker, dashboard and authentication checks passed.'
    Write-Host "Ready at $base."
    if ($Action -eq 'Start' -and -not $NoBrowser) { Start-Process $base }
} finally { Pop-Location }
