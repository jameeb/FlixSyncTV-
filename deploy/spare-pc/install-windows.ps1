# FlixSyncTV + CreatorOne Studios on a spare Windows PC, one site, CPU only.
# Run in PowerShell as Administrator:
#   irm https://raw.githubusercontent.com/jameeb/FlixSyncTV-/ecosystem-arch-dec21/deploy/spare-pc/install-windows.ps1 | iex
# Safe to run again: it updates the code and restarts the site, and keeps your data and secrets.
$ErrorActionPreference = "Stop"
$Repo   = "https://github.com/jameeb/FlixSyncTV-.git"
$Branch = "ecosystem-arch-dec21"
$Dir    = "C:\FlixSyncTV"
$Port   = 8080
$Compose = "deploy/flixsynctv/docker-compose.ecosystem.yml"
function Say($m){ Write-Host ""; Write-Host "== $m" -ForegroundColor Cyan }

Say "1/5 Docker Desktop and Git"
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
  winget install -e --id Git.Git --accept-source-agreements --accept-package-agreements
  $env:Path += ";C:\Program Files\Git\cmd" }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  winget install -e --id Docker.DockerDesktop --accept-source-agreements --accept-package-agreements
  Write-Host "Docker Desktop was installed. Restart the PC, open Docker Desktop once, then run this again." -ForegroundColor Yellow
  exit 0 }
$tries = 0
while ($true) { docker info *> $null; if ($LASTEXITCODE -eq 0) { break }
  if ($tries -eq 0) { Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe" -ErrorAction SilentlyContinue }
  $tries++; if ($tries -gt 60) { throw "Docker Desktop did not start. Open it once, then run this again." }; Start-Sleep 5 }

Say "2/5 Code from GitHub ($Branch)"
if (Test-Path "$Dir\.git") { git -C $Dir fetch -q origin $Branch; git -C $Dir checkout -q -B $Branch "origin/$Branch" }
else { git clone -q --depth 1 -b $Branch $Repo $Dir }
Set-Location $Dir

Say "3/5 Secrets (made once, kept in $Dir\.env.site)"
function Hex($n){ -join ((1..$n) | ForEach-Object { '{0:x2}' -f (Get-Random -Max 256) }) }
if (-not (Test-Path ".env.site")) {
  @("JWT_SECRET=$(Hex 32)","ECOSYSTEM_PUBLISH_SECRET=$(Hex 32)","STUDIO_WORKER_TOKEN=$(Hex 24)","SITE_ORIGIN=*") |
    Set-Content -Encoding ascii .env.site }

Say "4/5 Build and start the site (first time takes a while)"
docker compose --env-file .env.site -p flixsynctv -f $Compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "docker compose failed" }

Say "5/5 Check"
$ok = $false
for ($i = 0; $i -lt 90; $i++) {
  try { $r = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$Port/api/subscription-plans/" -TimeoutSec 5; if ($r.StatusCode -eq 200) { $ok = $true; break } } catch {}
  Start-Sleep 4 }
if ($ok) { Write-Host "FlixSyncTV is running: http://localhost:$Port" -ForegroundColor Green }
else { Write-Host "Site did not answer yet. Logs: docker compose -p flixsynctv logs --tail 50" -ForegroundColor Yellow; exit 1 }
