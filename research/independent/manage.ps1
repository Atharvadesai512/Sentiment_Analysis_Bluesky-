param(
    [Parameter(Mandatory=$true)][ValidateSet('login','check','deploy','status','export','start')][string]$Stage,
    [switch]$Device
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$env:WRANGLER_SEND_METRICS='false'
$env:WRANGLER_HIDE_BANNER='true'
$tools='.cache/bluesky-cf'
$wr=Join-Path $tools 'node_modules/.bin/wrangler.cmd'
if (!(Test-Path -LiteralPath $wr) -or !(Test-Path -LiteralPath (Join-Path $tools "node_modules/@napi-rs/keyring/index.js"))) {
    npm install --prefix $tools --no-fund --no-audit --save-exact wrangler@4.176.0 '@napi-rs/keyring@1.3.0'
    if ($LASTEXITCODE) {throw "Install failed"}
}
$env:WRANGLER_LOG_PATH=(Resolve-Path -LiteralPath $tools).Path
$env:npm_config_prefix=(Resolve-Path -LiteralPath $tools).Path
if ($Stage -in 'login','start') {
    $loginOptions=@()
    if ($Device) { $loginOptions=@('--device','--browser=false') }
    & $wr login --scopes account:read user:read workers_scripts:write d1:write --use-keyring @loginOptions
    if ($LASTEXITCODE -or $Stage -eq 'login') {exit $LASTEXITCODE}
    $Stage='deploy'
}
$database='sentiment-72h-107eae7e'
$dest='research/data/processed/private/cloud'
$config=Join-Path $dest 'wrangler.json'

$digest=(Get-FileHash research/protocol_config.yaml).Hash.ToLowerInvariant()
if ($digest -ne '107eae7edb9e27caf4eabe1461f49b3bfba22f6084ebb5fc1de8ccde24b93726') {throw 'Study settings changed'}
$revision=git rev-parse HEAD
if ($LASTEXITCODE -or $revision -notmatch '^[a-f0-9]{40}$') {throw 'Git provenance unavailable'}
$pub=((Get-Content -LiteralPath (Join-Path $dest 'public.pem')) | Where-Object { $_ -notmatch '^-----' }) -join ''
if ($pub.Length -lt 500 -or !(Test-Path -LiteralPath (Join-Path $dest 'recipient.pem'))) {throw 'Missing original local keys'}
function Invoke-StudyWrangler {
    & $wr @args
    if ($LASTEXITCODE) {throw 'Cloudflare command failed'}
}
function Write-StudyConfig([string]$id,[string]$file) {
    $settings=[ordered]@{
        name=$database
        main='../../../../independent/entry.mjs'
        compatibility_date='2026-06-01'
        workers_dev=$false
        preview_urls=$false
        triggers=@{crons=@('*/2 * 18-20 12 *','*/2 0-11 21 12 *')}
        d1_databases=@(@{binding='DB';database_name=$database;database_id=$id})
        vars=@{RECIPIENT=$pub;DIGEST=$digest;REVISION=$revision}
    }
    $settings | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $file -Encoding utf8NoBOM
}
if ($Stage -eq 'check') {
    $mock=Join-Path $dest 'dry-run.json'
    Write-StudyConfig '00000000-0000-4000-8000-000000000000' $mock
    Invoke-StudyWrangler deploy --dry-run --config $mock --outdir (Join-Path (Resolve-Path $tools).Path 'build')
    exit 0
}
if ($Stage -eq 'deploy') {
    if ([datetime]::UtcNow -ge [datetime]::Parse('2026-12-21T12:00:00Z').ToUniversalTime()) {throw 'Study recovery period closed'}
    $dirty=git status --porcelain -- research/independent
    if ($dirty) {throw 'Commit collector code first'}
    $dbs=Invoke-StudyWrangler d1 list --json | Out-String | ConvertFrom-Json
    $item=$dbs | Where-Object name -EQ $database
    if (!$item) {
        Invoke-StudyWrangler d1 create $database
        $dbs=Invoke-StudyWrangler d1 list --json | Out-String | ConvertFrom-Json
        $item=$dbs | Where-Object name -EQ $database
    } elseif (!(Test-Path -LiteralPath $config)) {throw 'Database already exists and is not linked locally'}
    if (!$item.uuid -or $item.uuid -notmatch '^[a-f0-9-]{36}$') {throw 'Database identifier unavailable'}
    if ((Test-Path -LiteralPath $config) -and ((Get-Content $config -Raw | ConvertFrom-Json).d1_databases[0].database_id -ne $item.uuid)) {throw 'Database mismatch'}
    Write-StudyConfig $item.uuid $config
    Invoke-StudyWrangler d1 execute $database --remote --config $config --file research/independent/schema.sql --yes
    Invoke-StudyWrangler deploy --config $config
    exit 0
}
if (!(Test-Path -LiteralPath $config)) {throw 'Deploy the collector before checking remote data'}
if ($Stage -eq 'status') {
    Invoke-StudyWrangler d1 execute $database --remote --config $config --command "SELECT COUNT(*) AS saved, SUM(post_count) AS returned, SUM(partial) AS partial, SUM(backfilled) AS delayed, MAX(fetched) AS latest_utc, (SELECT COUNT(*) FROM retries) AS pending FROM snapshots"
    exit 0
}
if ($Stage -eq 'export') {
    $prefix=Join-Path $dest ("independent-"+[datetime]::UtcNow.ToString('yyyyMMddTHHmmss'))
    $zipPath=$prefix+"-0.zip"
    $zip=[IO.Compression.ZipFile]::Open($zipPath,[IO.Compression.ZipArchiveMode]::Create)
    $count=0
    try {
        foreach ($table in @('snapshots','incidents')) {
            $start=0
            do {
                $payload=Invoke-StudyWrangler d1 execute $database --config $config --remote --json --command "SELECT run,encrypted FROM $table ORDER BY run LIMIT 25 OFFSET $start" | Out-String | ConvertFrom-Json
                $rows=@($payload.results | Where-Object { $_.run })
                foreach ($row in $rows) {
                    if ($row.run -notmatch '^[0-9]+-[0-9]+$') {throw 'Invalid batch ID'}
                    if ($count -gt 0 -and $count % 200 -eq 0) {
                        $zip.Dispose()
                        $zipPath=$prefix+"-"+($count/200)+".zip"
                        $zip=[IO.Compression.ZipFile]::Open($zipPath,[IO.Compression.ZipArchiveMode]::Create)
                    }
                    $entry=$zip.CreateEntry($row.run+'.bin',[IO.Compression.CompressionLevel]::NoCompression)
                    $stream=$entry.Open()
                    try { $bytes=[Convert]::FromBase64String($row.encrypted); $stream.Write($bytes,0,$bytes.Length) }
                    finally { $stream.Dispose() }
                    $count++
                }
                $start+=$rows.Count
            } while ($rows.Count -eq 25)
        }
    } finally { $zip.Dispose() }
    Write-Output "Encrypted records exported $count into $prefix-*.zip"
}
