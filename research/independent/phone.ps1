$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
Write-Host 'Bluesky research | Cloudflare Free setup' -ForegroundColor Cyan
Write-Host '1. Sign in at https://dash.cloudflare.com/login on your phone or in Edge.'
Write-Host '   If verification repeats, try the phone on mobile data.'
Write-Host '2. When signed in to the intended free account, press Enter here.'
Write-Host '3. Open https://dash.cloudflare.com/oauth2/device in that same browser.'
Write-Host '   Enter the code shown below and approve your own Wrangler request.'
Write-Host '   Keep the code private. Never paste it in chat.'
Write-Host 'Approval starts the dedicated encrypted D1 and Worker deployment.'
Write-Host 'No billing changes. Close this window to cancel before approval.'
[void](Read-Host 'Press Enter when signed in')
if ([datetime]::UtcNow -ge [datetime]::Parse('2026-12-21T12:00:00Z').ToUniversalTime()) {
    throw 'The study recovery period has ended.'
}
& "$PSScriptRoot/manage.ps1" start -Device
if ($LASTEXITCODE) { throw 'Setup did not finish. No deployment confirmed.' }
Write-Host 'Deployment completed. Trigger activation may take up to 15 minutes.' -ForegroundColor Green
Write-Host 'Verify the saved count increases before relying on this schedule.'
& "$PSScriptRoot/manage.ps1" status
