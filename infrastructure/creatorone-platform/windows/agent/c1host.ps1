<#
CreatorOne Windows host agent: our own lightweight Linux and container manager for Windows.

What it manages, each with the Windows technology that fits:
  - Linux environments   WSL2 (WSL1 where WSL2 cannot run), created from pinned, hash-checked images
  - The Linux engine     one WSL2 environment, "c1-engine", with Docker Engine and Compose inside
                         (no Docker Desktop). The CreatorOne platform itself runs there, and
                         Firecracker microVMs too when Windows gives WSL2 nested virtualization (/dev/kvm).
  - Containers, Compose projects, volumes, networks   through Docker in c1-engine
  - Virtual machines     Hyper-V, only where Hyper-V is switched on
  - CPU and RAM          the WSL2 limit for all environments (.wslconfig), Hyper-V per VM
  - Import, export, backups   wsl --export / --import, Export-VM

It has no screen of its own: the CreatorOne dashboard ("Windows host" tab) is the one interface.
The dashboard reaches this agent over HTTP with a token; the agent listens only on the address
given at install (the WSL network side of Windows), never on all addresses.

Windows PowerShell 5.1 or PowerShell 7. Run as the user who owns the WSL environments.
  powershell -ExecutionPolicy Bypass -File c1host.ps1 [-Bind 127.0.0.1] [-Port 8098]
#>
param([string]$Bind = "127.0.0.1", [int]$Port = 8098, [string]$Home_ = "$env:ProgramData\CreatorOne", [switch]$NoServe)

$ErrorActionPreference = "Stop"
$env:WSL_UTF8 = "1"
$Root = $Home_
$EnvDir = Join-Path $Root "environments"
$ImgDir = Join-Path $Root "images"
$Backups = Join-Path $Root "backups"
$Exports = Join-Path $Root "exports"
$TokenFile = Join-Path $Root "host_token"
$LogFile = Join-Path $Root "agent-audit.jsonl"
foreach ($d in @($Root, $EnvDir, $ImgDir, $Backups, $Exports)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
if (-not (Test-Path $TokenFile)) {
  $b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
  [IO.File]::WriteAllText($TokenFile, [Convert]::ToBase64String($b).TrimEnd("=").Replace("+", "-").Replace("/", "_"))
}
$Token = [IO.File]::ReadAllText($TokenFile).Trim()
$Engine = "c1-engine"
$NameRe = '^[a-z][a-z0-9-]{1,30}$'

# Pinned Linux images (sha256 checked after download)
$Images = @{
  # small: Ubuntu Base (about 30 MB), for light environments and jobs
  "ubuntu-base-24.04" = @{ url = "https://cdimage.ubuntu.com/ubuntu-base/releases/24.04/release/ubuntu-base-24.04.5-base-amd64.tar.gz"; sha = "e77b6f10c2590cef872b33ee9f635a0e3fd1f57fb074c0e52b5c7f56147a0c86" }
  # full: Ubuntu's own WSL image, used for the Linux engine
  "ubuntu-24.04" = @{ url = "https://cloud-images.ubuntu.com/wsl/releases/24.04/20240423/ubuntu-noble-wsl-amd64-24.04lts.rootfs.tar.gz"; sha = "2a790896740b14d637dbdc583cce1ba081ac53b9e9cdb46dc09a2f73abbd9934" }
}

function Audit($by, $action, $detail) {
  $o = @{ t = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); by = $by; action = $action; detail = $detail } | ConvertTo-Json -Compress -Depth 5
  Add-Content -Path $LogFile -Value $o
}

function Run-Wsl([string[]]$a, [int]$timeoutS = 600) {
  # wsl.exe writes UTF-16 on older Windows; read raw bytes and clean them up either way
  $psi = New-Object Diagnostics.ProcessStartInfo
  $psi.FileName = "wsl.exe"; $psi.Arguments = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join " "
  $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
  $psi.StandardOutputEncoding = [Text.Encoding]::UTF8; $psi.StandardErrorEncoding = [Text.Encoding]::UTF8
  $p = [Diagnostics.Process]::Start($psi)
  $o = $p.StandardOutput.ReadToEndAsync(); $e = $p.StandardError.ReadToEndAsync()
  if (-not $p.WaitForExit($timeoutS * 1000)) { try { $p.Kill() } catch {}; return @{ rc = -1; out = ""; err = "timed out" } }
  return @{ rc = $p.ExitCode; out = ($o.Result -replace "`0", ""); err = ($e.Result -replace "`0", "") }
}

function Wsl-Version {
  $r = Run-Wsl @("--version") 20
  if ($r.rc -eq 0 -and $r.out -match 'WSL[^\d]*([\d.]+)') { return "WSL " + $Matches[1] }
  $r = Run-Wsl @("--status") 20
  if ($r.rc -eq 0) { return "WSL (inbox)" }
  # Windows Server 2022 and older Windows 10: the built-in WSL has no --version or --status
  if (Test-Path "$env:windir\System32\wsl.exe") {
    $f = Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Windows-Subsystem-Linux -ErrorAction SilentlyContinue
    if (-not $f -or $f.State -eq "Enabled") { return "WSL (built into Windows, WSL1 unless WSL2 is added)" }
  }
  return "not installed"
}

function Environments {
  $r = Run-Wsl @("--list", "--verbose") 30
  $list = @()
  if ($r.rc -ne 0) { return $list }
  foreach ($line in ($r.out -split "`r?`n" | Select-Object -Skip 1)) {
    $t = $line.Trim(); if (-not $t) { continue }
    $def = $t.StartsWith("*"); $t = $t.TrimStart("*").Trim()
    $parts = $t -split '\s+'
    if ($parts.Count -ge 3) { $list += @{ name = $parts[0]; state = $parts[1]; version = $parts[2]; default = $def } }
  }
  return $list
}

function Get-Image([string]$key) {
  $img = $Images[$key]; if (-not $img) { throw "unknown image" }
  $file = Join-Path $ImgDir ($key + ".tar.gz")
  if (Test-Path $file) { if ((Get-FileHash $file -Algorithm SHA256).Hash.ToLower() -eq $img.sha) { return $file } }
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  Invoke-WebRequest -UseBasicParsing -Uri $img.url -OutFile ($file + ".part")
  $h = (Get-FileHash ($file + ".part") -Algorithm SHA256).Hash.ToLower()
  if ($h -ne $img.sha) { Remove-Item ($file + ".part"); throw "hash mismatch for $key ($h)" }
  Move-Item -Force ($file + ".part") $file
  return $file
}

$KeepAlive = @{}
function Env-Create($b) {
  $name = [string]$b.name; if ($name -notmatch $NameRe) { return 400, @{ error = "name: lower-case letters, digits or dashes" } }
  if ((Environments | Where-Object { $_.name -eq $name })) { return 409, @{ error = "exists" } }
  $img = if ($b.image) { [string]$b.image } else { "ubuntu-base-24.04" }
  $t0 = Get-Date
  $tar = Get-Image $img
  $ver = if ($b.wsl_version) { [string]$b.wsl_version } elseif ($env:C1_WSL_VERSION) { $env:C1_WSL_VERSION } else { "2" }
  $r = Run-Wsl @("--import", $name, (Join-Path $EnvDir $name), $tar, "--version", $ver) 1800
  if ($r.rc -ne 0) { return 500, @{ error = ($r.out + $r.err).Trim() } }
  Audit $b.by "env-create" @{ name = $name; image = $img; wsl = $ver }
  return 200, @{ ok = $true; name = $name; image = $img; wsl = $ver; seconds = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2) }
}

function Env-Start($b) {
  $name = [string]$b.name
  $t0 = Get-Date
  $r = Run-Wsl @("-d", $name, "--exec", "/bin/true") 300
  if ($r.rc -ne 0) { return 500, @{ error = ($r.out + $r.err).Trim() } }
  $first = [math]::Round(((Get-Date) - $t0).TotalSeconds, 3)
  # keep it running (WSL stops an environment with nothing in it after a few seconds)
  if (-not $KeepAlive[$name] -or $KeepAlive[$name].HasExited) {
    $KeepAlive[$name] = Start-Process -FilePath "wsl.exe" -ArgumentList @("-d", $name, "--exec", "/bin/sleep", "2147483647") -WindowStyle Hidden -PassThru
  }
  Audit $b.by "env-start" @{ name = $name }
  return 200, @{ ok = $true; started_s = $first }
}

function Env-Stop($b) {
  $name = [string]$b.name
  if ($KeepAlive[$name] -and -not $KeepAlive[$name].HasExited) { try { $KeepAlive[$name].Kill() } catch {} }
  # terminate, and again until Windows reports it stopped (WSL1 can take a moment to let go)
  # anything still running in it from Windows (an exec, a keep-alive) keeps it up on WSL1, so end those too
  Get-CimInstance Win32_Process -Filter "Name='wsl.exe' OR Name='wslhost.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match ("(-d|--distribution)\s+""?" + [regex]::Escape($name) + "(""|\s|$)") } |
    ForEach-Object { try { Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop } catch {} }
  $r = $null; $state = ""
  for ($i = 0; $i -lt 20; $i++) {
    $r = Run-Wsl @("--terminate", $name) 120
    Start-Sleep -Milliseconds 700
    $state = (Environments | Where-Object { $_.name -eq $name }).state
    if ($state -ne "Running") { break }
  }
  Audit $b.by "env-stop" @{ name = $name }
  return 200, @{ ok = ($r.rc -eq 0 -and $state -ne "Running"); state = $state }
}

function Env-Delete($b) {
  $name = [string]$b.name
  if ($name -eq $Engine -and -not $b.confirm_engine) { return 409, @{ error = "this is the Linux engine; send confirm_engine to delete it" } }
  Env-Stop $b | Out-Null
  $r = Run-Wsl @("--unregister", $name) 300
  Audit $b.by "env-delete" @{ name = $name }
  return 200, @{ ok = ($r.rc -eq 0) }
}

function Env-Export($b, [string]$dir = $Exports) {
  $name = [string]$b.name
  $file = Join-Path $dir ("{0}-{1}.tar" -f $name, (Get-Date -Format "yyyyMMddTHHmmss"))
  $t0 = Get-Date
  $r = Run-Wsl @("--export", $name, $file) 3600
  if ($r.rc -ne 0) { return 500, @{ error = ($r.out + $r.err).Trim() } }
  $fi = Get-Item $file
  $h = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
  Set-Content -Path ($file + ".sha256") -Value $h
  Audit $b.by "env-export" @{ name = $name; file = $fi.Name }
  return 200, @{ ok = $true; file = $fi.FullName; size_mb = [math]::Round($fi.Length / 1MB, 1); sha256 = $h; seconds = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2) }
}

function Env-Import($b) {
  $name = [string]$b.name; $file = [string]$b.file
  if ($name -notmatch $NameRe) { return 400, @{ error = "bad name" } }
  $full = [IO.Path]::GetFullPath($file)
  if (-not ($full.StartsWith($Exports) -or $full.StartsWith($Backups)) -or -not (Test-Path $full)) { return 400, @{ error = "file must be an export or backup made by CreatorOne" } }
  if (Test-Path ($full + ".sha256")) {
    if ((Get-FileHash $full -Algorithm SHA256).Hash.ToLower() -ne (Get-Content ($full + ".sha256")).Trim()) { return 409, @{ error = "export file changed since it was made" } }
  }
  $ver = if ($b.wsl_version) { [string]$b.wsl_version } elseif ($env:C1_WSL_VERSION) { $env:C1_WSL_VERSION } else { "2" }
  $t0 = Get-Date
  $r = Run-Wsl @("--import", $name, (Join-Path $EnvDir $name), $full, "--version", $ver) 3600
  if ($r.rc -ne 0) { return 500, @{ error = ($r.out + $r.err).Trim() } }
  Audit $b.by "env-import" @{ name = $name; file = (Split-Path $full -Leaf) }
  return 200, @{ ok = $true; seconds = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2) }
}

function Env-Exec($b) {
  $r = Run-Wsl @("-d", [string]$b.name, "--exec", "/bin/sh", "-c", ([string]$b.command -replace "`r", "")) ([int]($(if ($b.timeout) { $b.timeout } else { 300 })))
  Audit $b.by "env-exec" @{ name = $b.name; rc = $r.rc }
  return 200, @{ rc = $r.rc; stdout = $r.out; stderr = $r.err }
}

function WslConfig { Join-Path $env:USERPROFILE ".wslconfig" }
function Resources-Get {
  $o = @{}
  $f = WslConfig
  if (Test-Path $f) { foreach ($l in Get-Content $f) { if ($l -match '^\s*(memory|processors|swap|nestedVirtualization|networkingMode)\s*=\s*(.+)$') { $o[$Matches[1]] = $Matches[2].Trim() } } }
  return $o
}
function Resources-Set($b) {
  $f = WslConfig
  $lines = if (Test-Path $f) { @(Get-Content $f) } else { @() }
  if (-not ($lines -match '^\s*\[wsl2\]')) { $lines += "[wsl2]" }
  $set = @{}
  if ($b.memory) { if ([string]$b.memory -notmatch '^\d+(MB|GB)$') { return 400, @{ error = "memory like 8GB" } }; $set.memory = [string]$b.memory }
  if ($b.processors) { $set.processors = [string][int]$b.processors }
  if ($b.nested) { $set.nestedVirtualization = "true" }
  $out = @(); $inWsl2 = $false
  foreach ($l in $lines) {
    if ($l -match '^\s*\[') { $inWsl2 = ($l -match '^\s*\[wsl2\]') }
    if ($inWsl2 -and $l -match '^\s*(\w+)\s*=' -and $set.ContainsKey($Matches[1])) { continue }
    $out += $l
    if ($l -match '^\s*\[wsl2\]') { foreach ($k in $set.Keys) { $out += "$k=$($set[$k])" } }
  }
  Set-Content -Path $f -Value $out
  Audit $b.by "resources" $set
  return 200, @{ ok = $true; set = $set; note = "applies the next time WSL starts (the engine restarts with wsl --shutdown)" }
}

# Windows line endings in a script break the Linux shell, so they are taken out first
function Engine-Docker([string]$cmd, [int]$t = 600) { return Run-Wsl @("-d", $Engine, "--exec", "/bin/sh", "-c", ($cmd -replace "`r", "")) $t }

function Engine-Install($b) {
  $t0 = Get-Date
  if (-not (Environments | Where-Object { $_.name -eq $Engine })) {
    $c, $r = Env-Create @{ name = $Engine; image = "ubuntu-24.04"; by = $b.by }
    if ($c -ne 200) { return $c, $r }
  }
  $script = @'
set -e
export DEBIAN_FRONTEND=noninteractive
grep -q '^systemd=true' /etc/wsl.conf 2>/dev/null || printf '[boot]\nsystemd=true\n' >> /etc/wsl.conf
command -v docker >/dev/null || { apt-get update -qq && apt-get install -y -qq docker.io docker-compose-v2 docker-buildx git python3 rsync curl >/dev/null; }
systemctl enable docker >/dev/null 2>&1 || true
echo installed
'@
  $r = Engine-Docker $script 1800
  if ($r.rc -ne 0) { return 200, @{ ok = $false; error = ($r.out + $r.err).Trim() } }
  # start the engine again so systemd (and with it Docker) runs the normal way, and keep it running
  Env-Stop @{ name = $Engine; by = $b.by } | Out-Null
  Start-Sleep 2
  Env-Start @{ name = $Engine; by = $b.by } | Out-Null
  $r = Engine-Docker "for i in `$(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 2; done; docker version --format '{{.Server.Version}}'; docker compose version --short" 300
  $v = @($r.out -split "`r?`n" | Where-Object { $_.Trim() })
  Audit $b.by "engine-install" @{ rc = $r.rc }
  return 200, @{ ok = ($r.rc -eq 0 -and $v.Count -ge 2); docker = $(if ($v.Count) { $v[0] } else { "" }); compose = $(if ($v.Count -ge 2) { $v[1] } else { "" })
                 error = ($r.err).Trim(); seconds = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1) }
}

function Docker-Json([string]$cmd) {
  $r = Engine-Docker $cmd 120
  if ($r.rc -ne 0) { return @() }
  return @($r.out -split "`r?`n" | Where-Object { $_.Trim() } | ForEach-Object { $_ | ConvertFrom-Json })
}
function Containers { Docker-Json "docker ps -a --format '{{json .}}'" | ForEach-Object { @{ name = $_.Names; image = $_.Image; state = $_.State; status = $_.Status; project = ($_.Labels -split ',' | Where-Object { $_ -like 'com.docker.compose.project=*' } | ForEach-Object { $_.Split('=')[1] }) } } }
function ComposeProjects {
  $r = Engine-Docker "docker compose ls -a --format json" 60
  if ($r.rc -ne 0 -or -not $r.out.Trim()) { return @() }
  return @(($r.out | ConvertFrom-Json) | ForEach-Object { $cf = ([string]$_.ConfigFiles).Split(",")[0]; @{ name = $_.Name; dir = $cf.Substring(0, [math]::Max(0, $cf.LastIndexOf("/"))); services = $_.Status } })
}

function Docker-Action($b) {
  $a = [string]$b.action; $n = [string]$b.name
  if ($a -notin @("start", "stop", "restart", "rm") -or $n -notmatch '^[A-Za-z0-9_.-]{1,128}$') { return 400, @{ error = "bad request" } }
  $r = Engine-Docker "docker $a $n" 300
  Audit $b.by "docker-$a" @{ name = $n }
  return 200, @{ rc = $r.rc; out = $r.out.Trim(); err = $r.err.Trim() }
}
function Compose($b, [string]$verb) {
  $dir = [string]$b.dir
  if ($dir -notmatch '^/[A-Za-z0-9_./-]{1,200}$' -or $dir.Contains("..")) { return 400, @{ error = "dir must be a Linux path in the engine" } }
  $cmd = switch ($verb) { "up" { "docker compose --project-directory '$dir' up -d" } "down" { "docker compose --project-directory '$dir' down" } default { "docker compose --project-directory '$dir' ps --format json" } }
  $t0 = Get-Date
  $r = Engine-Docker $cmd 3600
  Audit $b.by "compose-$verb" @{ dir = $dir; rc = $r.rc }
  return 200, @{ rc = $r.rc; out = $r.out.Trim(); err = $r.err.Trim(); seconds = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2) }
}
function Logs($b) {
  $n = [string]$b.name; if ($n -notmatch '^[A-Za-z0-9_.-]{1,128}$') { return 400, @{ error = "bad name" } }
  $r = Engine-Docker "docker logs --tail 200 $n 2>&1" 60
  return 200, @{ lines = @($r.out -split "`r?`n") }
}

function HyperV-On { return [bool](Get-Command Get-VM -ErrorAction SilentlyContinue) -and [bool](Get-Service vmms -ErrorAction SilentlyContinue) }
function HyperV-List { if (HyperV-On) { @(Get-VM | ForEach-Object { @{ name = $_.Name; state = [string]$_.State; memory_mb = [int]($_.MemoryAssigned / 1MB); cpus = $_.ProcessorCount } }) } else { @() } }
function HyperV-Action($b) {
  if (-not (HyperV-On)) { return 409, @{ error = "Hyper-V is not switched on in this Windows" } }
  $n = [string]$b.name
  switch ([string]$b.action) {
    "start" { Start-VM -Name $n } "stop" { Stop-VM -Name $n } "checkpoint" { Checkpoint-VM -Name $n -SnapshotName ("c1-" + (Get-Date -Format yyyyMMddTHHmmss)) }
    "export" { Export-VM -Name $n -Path $Backups } default { return 400, @{ error = "start, stop, checkpoint or export" } }
  }
  Audit $b.by "hyperv-$($b.action)" @{ name = $n }
  return 200, @{ ok = $true }
}

function Backup($b) {
  $stamp = Get-Date -Format "yyyyMMddTHHmmss"
  $dir = Join-Path $Backups $stamp; New-Item -ItemType Directory -Force -Path $dir | Out-Null
  $done = @()
  $names = if ($b.names) { @($b.names) } else { @(Environments | ForEach-Object { $_.name }) }
  foreach ($n in $names) { $c, $r = Env-Export @{ name = $n; by = $b.by } $dir; $done += @{ name = $n; ok = ($c -eq 200); size_mb = $r.size_mb; sha256 = $r.sha256 } }
  Copy-Item (WslConfig) $dir -ErrorAction SilentlyContinue
  Audit $b.by "backup" @{ dir = $stamp; count = $done.Count }
  return 200, @{ ok = (@($done | Where-Object { -not $_.ok }).Count -eq 0); backup = $dir; environments = $done }
}

function State {
  $os = Get-CimInstance Win32_OperatingSystem; $cs = Get-CimInstance Win32_ComputerSystem
  $envs = @(Environments)
  $hasEngine = [bool]($envs | Where-Object { $_.name -eq $Engine })
  $kvm = "no engine"
  if ($hasEngine -and ($envs | Where-Object { $_.name -eq $Engine -and $_.state -eq "Running" })) { $kvm = if ((Engine-Docker "test -e /dev/kvm && echo yes || echo no" 30).out.Trim() -eq "yes") { "yes" } else { "no" } }
  $vm = Get-Process vmmem, vmmemWSL -ErrorAction SilentlyContinue | Measure-Object WorkingSet64 -Sum
  return @{
    windows = "$($os.Caption) $($os.Version)"; cpus = $cs.NumberOfLogicalProcessors; ram_gb = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
    free_ram_gb = [math]::Round($os.FreePhysicalMemory / 1MB, 1); linux_vm_ram_mb = [math]::Round($vm.Sum / 1MB, 1)
    backends = @{ wsl = (Wsl-Version); hyperv = $(if (HyperV-On) { "on" } else { "off" }); kvm_in_engine = $kvm }
    resources = (Resources-Get); environments = $envs; images = @($Images.Keys | Sort-Object)
    containers = $(if ($hasEngine) { @(Containers) } else { @() }); compose = $(if ($hasEngine) { @(ComposeProjects) } else { @() })
    volumes = $(if ($hasEngine) { @((Engine-Docker "docker volume ls -q" 60).out -split "`r?`n" | Where-Object { $_ }) } else { @() })
    networks = $(if ($hasEngine) { @((Engine-Docker "docker network ls --format '{{.Name}}'" 60).out -split "`r?`n" | Where-Object { $_ }) } else { @() })
    hyperv_vms = @(HyperV-List)
  }
}

# ------------------------------------------------------------------ HTTP
$Routes = @{
  "/env/create" = { param($b) Env-Create $b }; "/env/start" = { param($b) Env-Start $b }; "/env/stop" = { param($b) Env-Stop $b }
  "/env/delete" = { param($b) Env-Delete $b }; "/env/export" = { param($b) Env-Export $b }; "/env/import" = { param($b) Env-Import $b }
  "/env/exec" = { param($b) Env-Exec $b }; "/resources" = { param($b) Resources-Set $b }; "/engine/install" = { param($b) Engine-Install $b }
  "/docker/containers" = { param($b) 200, @{ containers = @(Containers) } }; "/docker/action" = { param($b) Docker-Action $b }
  "/compose/up" = { param($b) Compose $b "up" }; "/compose/down" = { param($b) Compose $b "down" }; "/compose/ps" = { param($b) Compose $b "ps" }
  "/docker/volumes" = { param($b) 200, @{ volumes = @((Engine-Docker "docker volume ls -q").out -split "`r?`n" | Where-Object { $_ }) } }
  "/docker/networks" = { param($b) 200, @{ networks = @((Engine-Docker "docker network ls --format '{{.Name}}'").out -split "`r?`n" | Where-Object { $_ }) } }
  "/logs" = { param($b) Logs $b }; "/hyperv/list" = { param($b) 200, @{ vms = @(HyperV-List) } }; "/hyperv/action" = { param($b) HyperV-Action $b }
  "/backup" = { param($b) Backup $b }
}

function Reply($ctx, [int]$code, $obj) {
  $bytes = [Text.Encoding]::UTF8.GetBytes(($obj | ConvertTo-Json -Depth 8 -Compress))
  $ctx.Response.StatusCode = $code; $ctx.Response.ContentType = "application/json"
  $ctx.Response.ContentLength64 = $bytes.Length; $ctx.Response.OutputStream.Write($bytes, 0, $bytes.Length); $ctx.Response.Close()
}

function Same([string]$a, [string]$b) {   # constant-time compare
  if ($a.Length -ne $b.Length) { return $false }; $d = 0
  for ($i = 0; $i -lt $a.Length; $i++) { $d = $d -bor ([int]$a[$i] -bxor [int]$b[$i]) }; return $d -eq 0
}

if ($NoServe) { return }   # dot-sourced by the installer and the benchmark: functions only

# Who may call: this machine, and the WSL side of Windows (where the CreatorOne engine and dashboard run)
function Allowed([Net.IPAddress]$ip) {
  if ([Net.IPAddress]::IsLoopback($ip)) { return $true }
  foreach ($a in (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.InterfaceAlias -like "vEthernet (WSL*" })) {
    $mask = [uint32]([math]::Pow(2, 32) - [math]::Pow(2, 32 - $a.PrefixLength))
    $n1 = [BitConverter]::ToUInt32(([Net.IPAddress]::Parse($a.IPAddress).GetAddressBytes()[3..0]), 0)
    $n2 = [BitConverter]::ToUInt32(($ip.GetAddressBytes()[3..0]), 0)
    if (($n1 -band $mask) -eq ($n2 -band $mask)) { return $true }
  }
  return $false
}

$l = New-Object Net.HttpListener
foreach ($b_ in ($Bind -split ",")) { $l.Prefixes.Add("http://$($b_.Trim()):$Port/") }
$l.Start()
Write-Host "CreatorOne Windows host agent on http://${Bind}:$Port/ ($((Wsl-Version)), Hyper-V $(if (HyperV-On) {'on'} else {'off'}))"
while ($l.IsListening) {
  $ctx = $l.GetContext()
  try {
    $path = $ctx.Request.Url.AbsolutePath
    if (-not (Allowed $ctx.Request.RemoteEndPoint.Address)) { Reply $ctx 403 @{ error = "not allowed from this address" }; continue }
    if ($path -eq "/healthz") { Reply $ctx 200 @{ ok = $true }; continue }
    if (-not (Same ([string]$ctx.Request.Headers["X-C1-Host-Token"]) $Token)) { Reply $ctx 401 @{ error = "token needed" }; continue }
    if ($ctx.Request.HttpMethod -eq "GET" -and $path -eq "/state") { Reply $ctx 200 (State); continue }
    if ($ctx.Request.HttpMethod -eq "POST" -and $Routes.ContainsKey($path)) {
      $sr = New-Object IO.StreamReader($ctx.Request.InputStream, [Text.Encoding]::UTF8)
      $raw = $sr.ReadToEnd(); $b = if ($raw.Trim()) { $raw | ConvertFrom-Json } else { [pscustomobject]@{} }
      $code, $res = & $Routes[$path] $b
      Reply $ctx $code $res; continue
    }
    Reply $ctx 404 @{ error = "not found" }
  } catch {
    try { Reply $ctx 500 @{ error = $_.Exception.Message } } catch {}
  }
}
