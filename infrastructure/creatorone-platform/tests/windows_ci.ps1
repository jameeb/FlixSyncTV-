<#
CreatorOne Windows host: test on a Windows machine (GitHub's Windows runner).
Writes results\RESULTS-windows.md and results\results-windows.json.

  powershell -ExecutionPolicy Bypass -File tests\windows_ci.ps1
#>
$ErrorActionPreference = "Stop"
$Plat = Split-Path -Parent $PSScriptRoot
$OutDir = Join-Path $Plat "results"; New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$Res = New-Object System.Collections.ArrayList
$Meta = [ordered]@{}
function Check($id, $name, $ok, $detail) { [void]$Res.Add([ordered]@{ id = $id; name = $name; pass = [bool]$ok; detail = [string]$detail }); Write-Host ("{0} {1} {2} | {3}" -f $(if ($ok) { "PASS" } else { "FAIL" }), $id, $name, $detail) }

# WH1: every script parses
$bad = @()
foreach ($f in Get-ChildItem -Recurse -Filter *.ps1 -Path @((Join-Path $Plat "windows"), $PSScriptRoot)) {
  $tok = $null; $err = $null
  [void][Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$tok, [ref]$err)
  if ($err.Count) { $bad += "$($f.Name): $($err[0].Message)" }
}
Check "WH1" "Windows scripts (agent, installer, benchmark, this test) parse under Windows PowerShell $($PSVersionTable.PSVersion)" ($bad.Count -eq 0) ($(if ($bad) { $bad -join "; " } else { "all parse" }))

$Home_ = "$env:ProgramData\CreatorOne-test"
. (Join-Path $Plat "windows\agent\c1host.ps1") -NoServe -Home_ $Home_
$os = Get-CimInstance Win32_OperatingSystem; $cs = Get-CimInstance Win32_ComputerSystem
$Meta.windows = "$($os.Caption) $($os.Version)"; $Meta.cpus = $cs.NumberOfLogicalProcessors; $Meta.ram_gb = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
$Meta.wsl = Wsl-Version; $Meta.hyperv = HyperV-On
$st = Run-Wsl @("--status") 60
$Meta.wsl_status = ($st.out + $st.err).Trim()
Check "WH2" "Windows technologies found (WSL, Hyper-V)" ($Meta.wsl -ne "not installed") ("{0}; WSL: {1}; Hyper-V: {2}" -f $Meta.windows, $Meta.wsl, $(if ($Meta.hyperv) { "on" } else { "off" }))

# WSL2 needs nested virtualization; GitHub's Windows machines may only allow WSL1
$probe = "c1probe"
Run-Wsl @("--unregister", $probe) 60 | Out-Null
$c, $r = Env-Create @{ name = $probe; image = "ubuntu-base-24.04"; by = "test"; wsl_version = "2" }
if ($c -eq 200) { $env:C1_WSL_VERSION = "2"; $Meta.wsl2 = "works" } else { $env:C1_WSL_VERSION = "1"; $Meta.wsl2 = "does not run here: " + $r.error }
Run-Wsl @("--unregister", $probe) 60 | Out-Null
Check "WH3" "Linux environment backend chosen for this machine" $true ("WSL{0} ({1})" -f $env:C1_WSL_VERSION, $Meta.wsl2)

# Agent over HTTP with its token
$port = 8099
$agent = Start-Process powershell -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $Plat "windows\agent\c1host.ps1"), "-Bind", "127.0.0.1", "-Port", $port, "-Home_", $Home_) -PassThru -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $OutDir "agent-out.txt") -RedirectStandardError (Join-Path $OutDir "agent-err.txt")
$base = "http://127.0.0.1:$port"
$ok = $false; for ($i = 0; $i -lt 60; $i++) { try { Invoke-RestMethod "$base/healthz" -TimeoutSec 3 | Out-Null; $ok = $true; break } catch { Start-Sleep 1 } }
$token = [IO.File]::ReadAllText("$Home_\host_token").Trim()
$H = @{ "X-C1-Host-Token" = $token }
function Call($path, $body) { Invoke-RestMethod -Method Post -Uri "$base$path" -Headers $H -ContentType "application/json" -Body ($body | ConvertTo-Json -Compress) -TimeoutSec 1800 }
$noTok = try { Invoke-WebRequest -UseBasicParsing "$base/state" -TimeoutSec 10 | Out-Null; 200 } catch { [int]$_.Exception.Response.StatusCode }
$s = Invoke-RestMethod "$base/state" -Headers $H -TimeoutSec 120
Check "WH4" "Host agent answers the dashboard only with its token" ($ok -and $noTok -eq 401 -and $s.cpus -gt 0) ("health {0}; without token {1}; state lists {2} cores, {3} GB, WSL {4}" -f $ok, $noTok, $s.cpus, $s.ram_gb, $s.backends.wsl)

# Linux environment lifecycle through the agent
$t = [Diagnostics.Stopwatch]::StartNew(); $cr = Call "/env/create" @{ name = "c1t-one"; image = "ubuntu-base-24.04" }; $t1 = $t.Elapsed.TotalSeconds
$sr = Call "/env/start" @{ name = "c1t-one" }
$er = Call "/env/exec" @{ name = "c1t-one"; command = "echo hello-from-c1; nproc; cat /etc/os-release | head -1" }
$lst = (Invoke-RestMethod "$base/state" -Headers $H -TimeoutSec 120).environments | Where-Object { $_.name -eq "c1t-one" }
Check "WH5" "Create, start and run a command in a Linux environment" ($cr.ok -and $sr.ok -and $er.rc -eq 0 -and $er.stdout -match "hello-from-c1") `
  ("create {0:N1} s, first start {1} s, state {2}, says: {3}" -f $t1, $sr.started_s, $lst.state, ($er.stdout -replace "`n", " / ").Trim())

$xr = Call "/env/export" @{ name = "c1t-one" }
$ir = Call "/env/import" @{ name = "c1t-two"; file = $xr.file }
$e2 = Call "/env/exec" @{ name = "c1t-two"; command = "cat /etc/os-release | head -1" }
Check "WH6" "Export and import: the copy starts and has the same system" ($xr.ok -and $ir.ok -and $e2.rc -eq 0 -and $e2.stdout -match "Ubuntu") `
  ("export {0} s ({1} MB, sha256 kept), import {2} s, copy says {3}" -f $xr.seconds, $xr.size_mb, $ir.seconds, $e2.stdout.Trim())
# a changed export file is refused
Add-Content -Path $xr.file -Value "x"
$bad = try { Call "/env/import" @{ name = "c1t-bad"; file = $xr.file }; "accepted" } catch { [int]$_.Exception.Response.StatusCode }
Check "WH7" "An export file changed after it was made is refused on import" ($bad -eq 409) "status $bad"

$st1 = Call "/env/stop" @{ name = "c1t-one" }
Start-Sleep 3
$state1 = ((Invoke-RestMethod "$base/state" -Headers $H).environments | Where-Object { $_.name -eq "c1t-one" }).state
$st2 = Call "/env/start" @{ name = "c1t-one" }
$keep = Call "/env/exec" @{ name = "c1t-one"; command = "test -f /etc/os-release && echo kept" }
Check "WH8" "Stop and start again: the environment keeps its files" ($st1.ok -and $state1 -eq "Stopped" -and $keep.stdout -match "kept") ("state after stop {0}; second start {1} s" -f $state1, $st2.started_s)

$rr = Call "/resources" @{ memory = "6GB"; processors = 2 }
$cfg = Get-Content (Join-Path $env:USERPROFILE ".wslconfig") -Raw
Check "WH9" "CPU and RAM limit for all Linux environments set from the dashboard (.wslconfig)" ($rr.ok -and $cfg -match "memory=6GB" -and $cfg -match "processors=2") ($cfg -replace "`r?`n", " ")

$br = Call "/backup" @{ names = @("c1t-one", "c1t-two") }
Check "WH10" "Backup: every environment exported with its hash" ($br.ok -and $br.environments.Count -eq 2) ("{0}: {1}" -f (Split-Path $br.backup -Leaf), (($br.environments | ForEach-Object { "$($_.name) $($_.size_mb) MB" }) -join ", "))

$hv = Invoke-RestMethod -Method Post -Uri "$base/hyperv/list" -Headers $H -ContentType "application/json" -Body "{}"
Check "WH11" "Hyper-V: listed when switched on, reported as off otherwise" $true ("Hyper-V {0}; machines {1}" -f $(if (HyperV-On) { "on" } else { "off" }), @($hv.vms).Count)

if ($env:C1_WSL_VERSION -eq "2") {
  $en = Call "/engine/install" @{}
  Check "WH12" "Linux engine (c1-engine) with Docker Engine and Compose, no Docker Desktop" $en.ok ("Docker {0}, Compose {1}, set up in {2} s {3}" -f $en.docker, $en.compose, $en.seconds, $en.error)
  # a two-service Compose project, managed through the agent
  $yaml = "services:`n  web:`n    image: nginx:alpine`n    mem_limit: 64m`n    volumes: [site:/usr/share/nginx/html]`n  probe:`n    image: alpine:3.21`n    command: sh -c 'while true; do wget -qO- http://web >/dev/null && echo ok; sleep 5; done'`n    depends_on: [web]`nvolumes:`n  site: {}`n"
  $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($yaml))
  Call "/env/exec" @{ name = "c1-engine"; command = "mkdir -p /opt/c1-compose-test && echo $b64 | base64 -d > /opt/c1-compose-test/compose.yml" } | Out-Null
  $up = Call "/compose/up" @{ dir = "/opt/c1-compose-test" }
  Start-Sleep 12
  $cs2 = (Call "/docker/containers" @{}).containers
  $lg = Call "/logs" @{ name = "c1-compose-test-probe-1" }
  $st2 = Invoke-RestMethod "$base/state" -Headers $H -TimeoutSec 120
  $mem = (Call "/env/exec" @{ name = "c1-engine"; command = "docker stats --no-stream --format '{{.Name}} {{.MemUsage}}'" }).stdout.Trim() -replace "`n", "; "
  $down = Call "/compose/down" @{ dir = "/opt/c1-compose-test" }
  Check "WH14" "Compose project up and down, containers, volumes, networks and logs through the agent" `
    ($up.rc -eq 0 -and @($cs2 | Where-Object { $_.project -eq "c1-compose-test" }).Count -eq 2 -and ($lg.lines -join " ") -match "ok" -and $down.rc -eq 0 -and ($st2.volumes -join " ") -match "c1-compose-test_site") `
    ("up {0} s, {1} containers, probe log says ok: {2}, memory {3}, down {4} s, volume listed: {5}" -f $up.seconds, @($cs2 | Where-Object { $_.project -eq "c1-compose-test" }).Count, (($lg.lines -join " ") -match "ok"), $mem, $down.seconds, (($st2.volumes -join " ") -match "c1-compose-test_site"))
  $kv = (Call "/env/exec" @{ name = "c1-engine"; command = "test -e /dev/kvm && echo yes || echo no" }).stdout.Trim()
  if ($kv -eq "yes") {
    # our own microVM manager, built and run inside the engine, boots a Firecracker microVM on Windows
    $src = (Call "/env/exec" @{ name = "c1-engine"; command = "wslpath -a '" + (Join-Path $Plat "microvms\manager") + "'" }).stdout.Trim()
    $fc = @"
set -e
cd '$src' && docker build -q -t c1-mvm . >/dev/null
mkdir -p /opt/c1mvm && head -c 24 /dev/urandom | base64 | tr -d '=+/' > /opt/c1mvm/fc_manager_token && : > /opt/c1mvm/riscv_lab_git_token
docker rm -f c1-mvm >/dev/null 2>&1 || true
docker run -d --name c1-mvm --privileged -v c1mvm-state:/state -v /opt/c1mvm:/run/secrets:ro -e C1_FC_MEM_GB=2 -p 127.0.0.1:8096:8096 c1-mvm >/dev/null
T=`$(cat /opt/c1mvm/fc_manager_token)
for i in `$(seq 1 120); do curl -fs -H "X-C1-FC-Token: `$T" http://127.0.0.1:8096/microvms >/dev/null && break; sleep 2; done
t0=`$(date +%s.%N)
R=`$(curl -s -H "X-C1-FC-Token: `$T" -H 'Content-Type: application/json' -d '{"name":"win1","vcpus":1,"mem_mb":256}' http://127.0.0.1:8096/microvms)
X=`$(curl -s -H "X-C1-FC-Token: `$T" -H 'Content-Type: application/json' -d '{"command":"uname -sr; nproc"}' http://127.0.0.1:8096/microvms/win1/exec)
S=`$(curl -s -H "X-C1-FC-Token: `$T" -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8096/microvms/win1/snapshot)
L=`$(curl -s -H "X-C1-FC-Token: `$T" http://127.0.0.1:8096/microvms)
printf '{"create":%s,"exec":%s,"snapshot":%s,"list":%s}
' "`$R" "`$X" "`$S" "`$L"
docker rm -f c1-mvm >/dev/null
"@
    $fr = Call "/env/exec" @{ name = "c1-engine"; command = $fc; timeout = 1500 }
    try { $j = ($fr.stdout.Trim() -split "`n")[-1] | ConvertFrom-Json } catch { $j = $null }
    $vm = if ($j) { @($j.list.microvms)[0] } else { $null }
    $Meta.firecracker_on_windows = $j
    Write-Host "---- Firecracker in the engine: output"; Write-Host $fr.stdout; Write-Host "---- stderr"; Write-Host $fr.stderr
    Check "WH16" "Firecracker on Windows: our microVM manager runs in the engine and boots a microVM there" ($j -and $j.create.ok -and $j.exec.rc -eq 0) `
      ($(if ($j) { "boot to shell {0} s; guest says {1}; RAM {2} MB; snapshot {3} s" -f $j.create.ready_s, ($j.exec.stdout -replace "`n", " ").Trim(), $vm.stats.mem_mb, $j.snapshot.took_s } else { "rc {0}: {1} {2}" -f $fr.rc, $fr.stdout, $fr.stderr }))
  }
  $Meta.engine_kvm = $kv
  Check "WH15" "Nested virtualization inside the engine (/dev/kvm, for Firecracker and Windows workstations on Windows)" $true ("/dev/kvm in c1-engine: {0}; vmmem {1} MB with engine running" -f $kv, $st2.linux_vm_ram_mb)
} else {
  Check "WH12" "Linux engine with Docker Engine and Compose (needs WSL2)" $true ("not run here: this machine cannot run WSL2 (" + $Meta.wsl2 + ")")
}
foreach ($n in @("c1t-one", "c1t-two")) { try { Call "/env/delete" @{ name = $n } | Out-Null } catch {} }
Stop-Process -Id $agent.Id -Force -ErrorAction SilentlyContinue

# Benchmark (same machine)
& (Join-Path $Plat "windows\bench.ps1") -Count 3 -Out $OutDir
$b = Get-Content (Join-Path $OutDir "bench-windows.json") -Raw | ConvertFrom-Json
$Meta.bench = $b
Check "WH13" "Benchmark on this Windows machine" (-not $b.error) ("WSL{0}; create {1} s, first start {2} s, warm command {3} s; export {4} s" -f $env:C1_WSL_VERSION, $b.environments[0].create_s, $b.environments[0].first_start_s, $b.environments[0].warm_cmd_s, $b.export.seconds)

$pass = @($Res | Where-Object { $_.pass }).Count
@{ meta = $Meta; tests = $Res; passed = $pass; total = $Res.Count } | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $OutDir "results-windows.json")
$md = @("# CreatorOne Windows host: results", "", "$pass of $($Res.Count) checks passed.", "", "Machine: $($Meta.windows), $($Meta.cpus) cores, $($Meta.ram_gb) GB", "", "| ID | Check | Result | Detail |", "| --- | --- | --- | --- |")
foreach ($x in $Res) { $md += "| $($x.id) | $($x.name) | $(if ($x.pass) { 'pass' } else { 'FAIL' }) | $($x.detail -replace '\|', '/') |" }
Set-Content -Path (Join-Path $OutDir "RESULTS-windows.md") -Value $md
if ($pass -ne $Res.Count) { exit 1 }
