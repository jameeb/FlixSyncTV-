<#
CreatorOne on Windows: one installer for the Windows host agent, the Linux engine and the platform.

  Right-click PowerShell > Run as administrator, then:
  powershell -ExecutionPolicy Bypass -File infrastructure\creatorone-platform\windows\install.ps1

What it does (safe to run again; it keeps what exists):
  1. Checks Windows (10 version 2004 or newer, or 11), WSL and Hyper-V. If WSL itself is missing it
     switches it on and asks for one restart, then you run this again.
  2. Sets the RAM and cores all Linux environments may use (.wslconfig), leaving Windows its share,
     and asks Windows for nested virtualization (needed for Windows workstations and Firecracker
     inside the engine; Windows 11 with a CPU that supports it).
  3. Creates the Linux engine "c1-engine" (Ubuntu 24.04, pinned image) with Docker Engine and Compose.
  4. Installs the CreatorOne platform inside the engine with the Linux deployment kit (deploy/install.sh),
     which sizes every service for what the engine has.
  5. Installs the Windows host agent, connects it to the dashboard ("Windows host" tab) with a token,
     and starts the agent and the engine at sign-in, so everything comes back after a restart.
Settings: -WindowsReserveGB 4 (RAM kept for Windows), -Domain c1.lan, -SkipPlatform (engine only),
-SkipMove (install without copying the code in from GitHub; the move then runs on its timer).
#>
param([int]$WindowsReserveGB = 4, [string]$Domain = "c1.lan", [switch]$SkipPlatform, [switch]$SkipMove, [int]$Port = 8098)
$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Platform = Split-Path -Parent $Here
$Root = "$env:ProgramData\CreatorOne"
function Step($t) { Write-Host ""; Write-Host "== $t" }

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Write-Host "Run this from PowerShell opened with 'Run as administrator'."; exit 1 }

Step "1/6 Windows, WSL and Hyper-V"
$os = Get-CimInstance Win32_OperatingSystem
$build = [int]$os.BuildNumber
Write-Host "$($os.Caption) build $build"
if ($build -lt 19041) { Write-Host "Windows 10 version 2004 (build 19041) or newer is needed for WSL2."; exit 1 }
. (Join-Path $Here "agent\c1host.ps1") -NoServe -Home_ $Root
$wsl = Wsl-Version
Write-Host "WSL: $wsl"
if ($wsl -eq "not installed") {
  & wsl.exe --install --no-distribution
  Write-Host "WSL was switched on. Restart Windows, then run this installer again."
  exit 3010
}
& wsl.exe --update 2>$null | Out-Null
& wsl.exe --set-default-version 2 2>$null | Out-Null
Write-Host "Hyper-V: $(if (HyperV-On) { 'on' } else { 'off (not needed for the engine; Hyper-V VMs are listed only when it is on)' })"

Step "2/6 RAM and cores for Linux"
$cs = Get-CimInstance Win32_ComputerSystem
$ramGB = [math]::Floor($cs.TotalPhysicalMemory / 1GB)
$give = [math]::Max(4, $ramGB - $WindowsReserveGB)
$cores = [math]::Max(2, $cs.NumberOfLogicalProcessors - 1)
$c, $r = Resources-Set @{ memory = "${give}GB"; processors = $cores; nested = ($build -ge 22000); by = "installer" }
Write-Host "Linux may use $give GB of $ramGB GB and $cores cores; Windows keeps the rest."

Step "3/6 Linux engine with Docker Engine and Compose"
& wsl.exe --shutdown
$c, $r = Engine-Install @{ by = "installer" }
if (-not $r.ok) { Write-Host "Engine setup failed: $($r.error)"; exit 1 }
& wsl.exe --terminate $Engine; Start-Sleep 2      # restart once so systemd and Docker start the normal way
$r2 = Engine-Docker "for i in `$(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 2; done; docker version --format '{{.Server.Version}}'" 120
Write-Host "Docker Engine $($r2.out.Trim()) in $Engine"
$kvm = (Engine-Docker "test -e /dev/kvm && echo yes || echo no" 30).out.Trim()
Write-Host "Nested virtualization in the engine (/dev/kvm): $kvm"

Step "4/6 Windows host agent"
New-Item -ItemType Directory -Force -Path "$Root\agent" | Out-Null
Copy-Item -Force (Join-Path $Here "agent\c1host.ps1") "$Root\agent\c1host.ps1"
& netsh http delete urlacl url="http://+:$Port/" 2>$null | Out-Null
& netsh http add urlacl url="http://+:$Port/" user="$env:USERDOMAIN\$env:USERNAME" | Out-Null
Get-NetFirewallRule -DisplayName "CreatorOne host agent (WSL only)" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName "CreatorOne host agent (WSL only)" -Direction Inbound -Protocol TCP -LocalPort $Port `
  -InterfaceAlias "vEthernet (WSL*)" -Action Allow -Profile Any | Out-Null
$act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Root\agent\c1host.ps1`" -Bind + -Port $Port"
$trg = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit 0
Register-ScheduledTask -TaskName "CreatorOne host agent" -Action $act -Trigger $trg -Settings $set -Force | Out-Null
# the engine keeps running while the agent runs; this task starts it at sign-in too
$act2 = New-ScheduledTaskAction -Execute "wsl.exe" -Argument "-d $Engine --exec /bin/sleep 2147483647"
Register-ScheduledTask -TaskName "CreatorOne Linux engine" -Action $act2 -Trigger $trg -Settings $set -Force | Out-Null
Start-ScheduledTask -TaskName "CreatorOne host agent"; Start-ScheduledTask -TaskName "CreatorOne Linux engine"
Write-Host "Agent on port $Port (this machine and the WSL side only), started at sign-in."

if ($SkipPlatform) { Write-Host "Engine ready; platform not installed (-SkipPlatform)."; exit 0 }

Step "5/6 CreatorOne platform inside the engine"
$src = (& wsl.exe -d $Engine --exec wslpath -a ($Platform -replace '\\', '/')).Trim()
$token = [IO.File]::ReadAllText("$Root\host_token").Trim()
$inner = @"
set -e
mkdir -p /opt/creatorone/secrets
rm -rf /tmp/c1src && cp -r '$src' /tmp/c1src
# a copy checked out or unzipped on Windows can have Windows line endings, which Linux scripts can't run
grep -rIl --null `$(printf '\r') /tmp/c1src | xargs -0 -r sed -i 's/\r`$//'
C1_SKIP_MOVE='$(if ($SkipMove) { 1 } else { 0 })' C1_DOMAIN='$Domain' C1_HOME=/opt/creatorone bash /tmp/c1src/deploy/install.sh
printf '%s' '$token' > /opt/creatorone/secrets/winhost_token; chown 1000:1000 /opt/creatorone/secrets/winhost_token; chmod 600 /opt/creatorone/secrets/winhost_token
cd /opt/creatorone && bash deploy/winhost-ip.sh && docker compose up -d control
"@
$r = Engine-Docker $inner 7200
$r.out | Select-Object -Last 15 | ForEach-Object { Write-Host $_ }
if ($r.rc -ne 0) {
  Write-Host "Platform install failed. Last steps:"
  ($r.out -split "`n") | Where-Object { $_.Trim() } | Select-Object -Last 25 | ForEach-Object { Write-Host "  $_" }
  Write-Host "Last messages:"
  ($r.err -split "`n") | Where-Object { $_.Trim() -and $_ -notmatch "Deprecation|pulling|verifying sha256|writing manifest| Container " } | Select-Object -Last 25 | ForEach-Object { Write-Host "  $_" }
  exit 1
}

Step "6/6 Done"
# the dashboard and Git names point at this PC, so the browser finds them without any DNS setup
$hosts = "$env:SystemRoot\System32\drivers\etc\hosts"
$line = "127.0.0.1 control.$Domain git.$Domain"
if (-not (Select-String -Path $hosts -SimpleMatch -Quiet "control.$Domain")) { Add-Content -Path $hosts -Value "`r`n$line" }
$pw = (Engine-Docker "cat /opt/creatorone/secrets/gitea_admin_password" 60).out.Trim()
Write-Host "Dashboard: https://control.$Domain"
Write-Host "Sign in as jamee with this password (it stays only on this PC): $pw"
Write-Host "The Windows host tab in the dashboard manages Linux environments, containers, Compose, Hyper-V, resources and backups."
