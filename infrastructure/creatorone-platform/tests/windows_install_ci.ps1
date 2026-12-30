<#
Whole CreatorOne platform installed on Windows with the one installer, then used in a web browser.
Runs on GitHub's Windows machines; nothing is deployed, the machine is thrown away after.
Checks: WI1 install, WI2 dashboard name added to this PC, WI3 sign-in password shown once,
WI4 dashboard in the browser, WI5 sign-in, WI6 Git in the browser, WI7 Windows host tab sees
this PC, WI8 everything back after Linux restarts.
#>
$ErrorActionPreference = "Continue"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Platform = Split-Path -Parent $Here
$Res = Join-Path $Platform "results"; New-Item -ItemType Directory -Force -Path $Res | Out-Null
$Domain = "c1.lan"
$Rows = @()
function Check($id, $name, $ok, $detail) {
  $script:Rows += [pscustomobject]@{ id = $id; name = $name; ok = [bool]$ok; detail = "$detail" }
  Write-Host ("{0} {1} {2} | {3}" -f $(if ($ok) { "PASS" } else { "FAIL" }), $id, $name, $detail)
}
function Web([string[]]$a) { $o = & curl.exe -s -k --ssl-no-revoke --max-time 30 @a 2>&1; return ($o -join "`n") }
function Code($url) { return (Web @("-o", "NUL", "-w", "%{http_code}", $url)).Trim() }

# WI1 one installer, code move left to its timer so the job fits on one machine
$t0 = Get-Date
& powershell -ExecutionPolicy Bypass -File (Join-Path $Platform "windows\install.ps1") -SkipMove *>&1 | Tee-Object -FilePath (Join-Path $Res "windows-install-log.txt") | Out-Null
$rc = $LASTEXITCODE
$mins = [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
$log = Get-Content (Join-Path $Res "windows-install-log.txt") -Raw
Check "WI1" "One installer puts the whole platform on this Windows machine" ($rc -eq 0) ("exit {0} in {1} min" -f $rc, $mins)
if ($rc -ne 0) {
  # show what stopped it, without the download progress lines
  ($log -replace "\x1b\[[0-9;?]*[a-zA-Z]", "") -split "`r?`n" | Where-Object { $_ -notmatch "pulling|verifying sha256|writing manifest|Deprecation| Container |^\s*success\s*$" -and $_.Trim() } | Select-Object -Last 60 | ForEach-Object { Write-Host "  | $_" }
}

# WI2 hosts entry
$hosts = Get-Content "$env:SystemRoot\System32\drivers\etc\hosts" -Raw
Check "WI2" "The dashboard and Git names are added to this PC, so the browser finds them" ($hosts -match "control\.$([regex]::Escape($Domain))" -and $hosts -match "git\.$([regex]::Escape($Domain))") "hosts has control.$Domain and git.$Domain"

# WI3 password shown at the end; it is the real one
$m = [regex]::Match($log, "Sign in as jamee with this password \(it stays only on this PC\): (\S+)")
$pw = if ($m.Success) { $m.Groups[1].Value } else { "" }
if ($pw) { $log -replace [regex]::Escape($pw), "********" | Set-Content (Join-Path $Res "windows-install-log.txt") }
# (Join-Path $Res "windows-install-log.txt")
Check "WI3" "The installer ends by showing the dashboard address and the sign-in password" ($m.Success -and $log -match "Dashboard: https://control\.$([regex]::Escape($Domain))") ("password shown: {0}" -f $m.Success)

# WI4 dashboard page in the browser (Edge, headless)
$up = $false; for ($i = 0; $i -lt 60; $i++) { if ((Code "https://control.$Domain/") -eq "200") { $up = $true; break }; Start-Sleep 5 }
$edge = @("$env:ProgramFiles (x86)\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
$shot = Join-Path $Res "windows-dashboard.png"
if ($edge) {
  & $edge --headless=new --disable-gpu --ignore-certificate-errors --window-size=1280,900 "--screenshot=$shot" "https://control.$Domain/" 2>$null | Out-Null
  Start-Sleep 3
}
$shotKB = if (Test-Path $shot) { [math]::Round((Get-Item $shot).Length / 1KB) } else { 0 }
$page = Web @("https://control.$Domain/")
Check "WI4" "The dashboard opens in the browser at https://control.$Domain" ($up -and $page -match "CreatorOne" -and $shotKB -gt 5) ("page 200 {0}; Edge picture {1} KB" -f $up, $shotKB)

# WI5 sign in with that password
$jar = Join-Path $env:TEMP "c1jar.txt"; Remove-Item $jar -ErrorAction SilentlyContinue
$body = Join-Path $env:TEMP "c1login.json"
[IO.File]::WriteAllText($body, (@{ user = "jamee"; password = $pw } | ConvertTo-Json -Compress))
$lr = Web @("-c", $jar, "-H", "Content-Type: application/json", "--data-binary", "@$body", "https://control.$Domain/api/login")
Remove-Item $body -ErrorAction SilentlyContinue
$role = try { ($lr | ConvertFrom-Json).role } catch { "" }
Check "WI5" "Sign-in to the dashboard with that password works" ($role -eq "owner") "role $role"

# WI6 Git web in the browser
# Git's home page sends a visitor who isn't signed in on to the explore page (303), which is how Gitea works
$g = Web @("-L", "-o", "NUL", "-w", "%{http_code}", "https://git.$Domain/")
$hc = Web @("-o", "NUL", "-w", "%{http_code}", "https://git.$Domain/api/healthz")
$gb = Web @("https://git.$Domain/api/healthz")
Check "WI6" "Git opens in the browser at https://git.$Domain" ($g.Trim() -eq "200" -and $hc.Trim() -eq "200") ("page {0} (after its redirect); health {1} {2}" -f $g.Trim(), $hc.Trim(), (($gb -replace "\s+", " ").Substring(0, [math]::Min(60, $gb.Length))))

# WI7 the dashboard sees this Windows PC (Windows host tab)
$wh = Web @("-b", $jar, "https://control.$Domain/api/winhost")
$whok = $wh -match "environments" -or $wh -match "cores"
Check "WI7" "The dashboard's Windows host tab reaches this PC's host agent" $whok ($wh.Substring(0, [math]::Min(160, $wh.Length)) -replace "`r?`n", " ")

# WI8 Linux restarts: everything comes back by itself
& wsl.exe --shutdown; Start-Sleep 5
Start-ScheduledTask -TaskName "CreatorOne Linux engine" -ErrorAction SilentlyContinue
$t1 = Get-Date; $back = $false
for ($i = 0; $i -lt 120; $i++) { if ((Code "https://control.$Domain/") -eq "200" -and (Code "https://git.$Domain/api/healthz") -eq "200") { $back = $true; break }; Start-Sleep 5 }
Check "WI8" "After Linux shuts down, the engine starts again and the dashboard and Git come back by themselves" $back ("back after {0} s" -f [math]::Round(((Get-Date) - $t1).TotalSeconds))

$pass = @($Rows | Where-Object { $_.ok }).Count
$md = @("# CreatorOne platform on Windows: whole install, used in the browser", "", "$pass of $($Rows.Count) checks passed.", "",
  "Machine: $((Get-CimInstance Win32_OperatingSystem).Caption) $((Get-CimInstance Win32_OperatingSystem).Version), $((Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors) cores, $([math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)) GB", "",
  "| ID | Check | Result | Detail |", "| --- | --- | --- | --- |")
$md += $Rows | ForEach-Object { "| $($_.id) | $($_.name) | $(if ($_.ok) { 'pass' } else { 'FAIL' }) | $($_.detail -replace '\|', '/') |" }
$md | Set-Content (Join-Path $Res "RESULTS-windows-install.md")
Write-Host "$pass of $($Rows.Count) checks pass."
if ($pass -ne $Rows.Count) { exit 1 }
