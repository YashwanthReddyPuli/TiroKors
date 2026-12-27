#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('Start','Stop','Status','CopyToken','Prepare')]
    [string]$Action = 'Start',
    [switch]$Discover,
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
    if (-not (Test-Path -LiteralPath $path)) {
        if ($Action -notin 'Start','Prepare') { throw 'No installation here. Check your folder.' }
        $password = New-LocalSecret
        $token = New-LocalSecret
        $id = (New-LocalSecret).Substring(0,12)
        $template = Get-Content .env.example -Raw
        $config = $template.Replace('REPLACE_WITH_UNIQUE_PASSWORD', $password).Replace('OWNER_TOKEN=', "OWNER_TOKEN=$token")
        $config += "`nCOMPOSE_PROJECT_NAME=tirokors-$id`n"
        $bytes = [Text.Encoding]::ASCII.GetBytes($config)
        $file = [IO.File]::Open($path, 'CreateNew', 'Write', 'None')
        try { $file.Write($bytes,0,$bytes.Length) } finally { $file.Dispose() }
        Write-Host 'Created a private local configuration. Keep .env with this checkout.'
    }
    $lines = Get-Content -LiteralPath $path
    $projectLine = @($lines | Where-Object { $_ -match '^COMPOSE_PROJECT_NAME=tirokors-[a-f0-9]{12}$' })
    $tokenLine = @($lines | Where-Object { $_ -match '^OWNER_TOKEN=[a-f0-9]{64}$' })
    if ($projectLine.Count -ne 1 -or $tokenLine.Count -ne 1) {
        throw 'Unrecognized .env. No changes made to it. Use a fresh checkout or the original deployment procedure.'
    }
    $project = $projectLine[0].Split('=')[1]
    $token = $tokenLine[0].Split('=')[1]
    Write-Host "Compose project $project"
    if ($Action -eq 'Prepare') { return }
    if ($Action -eq 'CopyToken') {
        Set-Clipboard -Value $token
        Write-Host 'Paste into Owner token, then clear the clipboard.'
        return
    }
    foreach ($line in $lines) {
        if ($line -match '^([A-Z_0-9]+)=') {
            $name = $Matches[1]
            if (Test-Path "Env:$name") { throw "Shell overrides $name. Use a clean terminal." }
        }
    }
    $engine = docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -ne 0 -or $engine -ne 'linux') { throw 'Start Docker Desktop in Linux container mode.' }
    Invoke-LocalCompose config --quiet
    if ($Action -eq 'Stop') { Invoke-LocalCompose stop; return }
    if ($Action -eq 'Start') {
        Invoke-LocalCompose up -d --build --wait --wait-timeout 300
    }
    Invoke-LocalCompose ps -a
    if ($Action -eq 'Status') { return }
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
    $headers = @{'X-TiroKors'='1'}
    $auth = @{'X-TiroKors'='1'; Authorization="Bearer $token"}
    $login = Invoke-RestMethod "$api/auth/login" -Method Post -Headers $auth -SessionVariable tk -MaximumRedirection 0
    if (-not $login.authenticated) { throw 'Login failed.' }
    try {
        $session = Invoke-RestMethod "$api/auth/session" -WebSession $tk
        $catalog = Invoke-RestMethod "$api/discovery/role-presets" -WebSession $tk
        $count = $catalog.presets.'All CS + Quant'.Count
        if (-not $session.authenticated -or $count -ne 72) { throw 'Session or role catalog verification failed.' }
        Write-Host "Health, database, owner session and $count role filters verified."
        if ($Discover) {
            $run = Invoke-RestMethod "$api/discovery/runs" -Method Post -Headers $headers -WebSession $tk
            $task = $null
            for ($i=0; $i -lt 150; $i++) {
                Start-Sleep -Seconds 2
                $task = Invoke-RestMethod "$api/tasks/$($run.task_id)" -WebSession $tk
                if ($task.status -in 'failed','completed') { break }
            }
            if ($task.status -ne 'completed') { throw 'Search failed or is still pending. Check Sources.' }
            $task.summary | Select-Object sources_checked,sources_succeeded,sources_failed,raw_fetched,internships_kept,india_eligible_kept,created_count,deduplicated_count | Format-List
        }
    } finally {
        $null = Invoke-RestMethod "$api/auth/logout" -Method Post -Headers $headers -WebSession $tk
    }
    Write-Host "Ready at $base. Use -Action CopyToken to sign in."
    if (-not $NoBrowser) { Start-Process $base }
} finally { Pop-Location }
