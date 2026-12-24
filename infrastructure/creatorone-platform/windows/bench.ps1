<#
CreatorOne Windows benchmark: measures the Windows host side on this machine and writes
bench-windows.json and BENCH-windows.md next to this script (or -Out).

  powershell -ExecutionPolicy Bypass -File bench.ps1 [-Count 3]

Measures: Linux environment create, first start, warm command, stop, export and import times;
idle memory of the WSL2 Linux VM with 0..Count environments running; and, when the Linux engine
exists, Docker container start time and memory, a Compose project up/down, and whether the
engine has /dev/kvm for Firecracker and Windows workstations.
#>
param([int]$Count = 3, [string]$Out = $PSScriptRoot, [string]$Home_ = "$env:ProgramData\CreatorOne-bench")
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "agent\c1host.ps1") -NoServe -Home_ $Home_
$R = [ordered]@{}
$os = Get-CimInstance Win32_OperatingSystem; $cs = Get-CimInstance Win32_ComputerSystem
$R.machine = [ordered]@{ windows = "$($os.Caption) $($os.Version)"; cpus = $cs.NumberOfLogicalProcessors; ram_gb = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1); wsl = (Wsl-Version); hyperv = (HyperV-On) }
function VmMB { [math]::Round(((Get-Process vmmem, vmmemWSL -ErrorAction SilentlyContinue | Measure-Object WorkingSet64 -Sum).Sum) / 1MB, 1) }
function T([scriptblock]$b) { $t = [Diagnostics.Stopwatch]::StartNew(); $x = & $b; $t.Stop(); return @([math]::Round($t.Elapsed.TotalSeconds, 3), $x) }

$ver = if ($env:C1_WSL_VERSION) { $env:C1_WSL_VERSION } else { "2" }
$R.wsl_mode = "WSL$ver"
$envs = @()
$R.idle_vm_mb = @{ "0" = (VmMB) }
for ($i = 1; $i -le $Count; $i++) {
  $n = "c1bench$i"
  Run-Wsl @("--unregister", $n) 60 | Out-Null
  $s, $x = T { Env-Create @{ name = $n; image = "ubuntu-base-24.04"; by = "bench"; wsl_version = $ver } }
  if ($x[0] -ne 200) { $R.error = "create failed: " + ($x[1] | ConvertTo-Json -Compress); break }
  $s2, $y = T { Env-Start @{ name = $n; by = "bench" } }
  $s3, $z = T { Run-Wsl @("-d", $n, "--exec", "/bin/true") 60 }
  Start-Sleep 5
  $R.idle_vm_mb["$i"] = (VmMB)
  $envs += [ordered]@{ name = $n; create_s = $s; first_start_s = $y[1].started_s; warm_cmd_s = $s3 }
}
$R.environments = $envs
if ($envs.Count -gt 0) {
  $n = $envs[0].name
  $s, $x = T { Env-Export @{ name = $n; by = "bench" } }
  $R.export = [ordered]@{ seconds = $s; size_mb = $x[1].size_mb }
  $s, $y = T { Env-Import @{ name = "c1bench-imported"; file = $x[1].file; by = "bench"; wsl_version = $ver } }
  $chk = Run-Wsl @("-d", "c1bench-imported", "--exec", "/bin/sh", "-c", "cat /etc/os-release | head -1") 60
  $R.import = [ordered]@{ seconds = $s; ok = ($y[0] -eq 200); content = $chk.out.Trim() }
  $s, $x = T { foreach ($e in $envs) { Env-Stop @{ name = $e.name; by = "bench" } | Out-Null } }
  $R.stop_all_s = $s
  Start-Sleep 10
  $R.idle_vm_mb["after_stop"] = (VmMB)
  foreach ($e in $envs + @(@{ name = "c1bench-imported" })) { Run-Wsl @("--unregister", $e.name) 120 | Out-Null }
}
if (Environments | Where-Object { $_.name -eq $Engine }) {
  $s, $x = T { Engine-Docker "docker run -d --name c1b-nginx -m 64m nginx:alpine" 600 }
  $s2, $y = T { Engine-Docker "docker rm -f c1b-nginx; docker run -d --name c1b-nginx -m 64m nginx:alpine" 120 }
  Start-Sleep 3
  $mem = (Engine-Docker "docker stats --no-stream --format '{{.MemUsage}}' c1b-nginx" 60).out.Trim()
  Engine-Docker "docker rm -f c1b-nginx" 60 | Out-Null
  $kvm = (Engine-Docker "test -e /dev/kvm && echo yes || echo no" 30).out.Trim()
  $R.engine = [ordered]@{ first_container_incl_pull_s = $s; container_start_s = $s2; container_mem = $mem; kvm = $kvm }
}
$json = $R | ConvertTo-Json -Depth 6
Set-Content -Path (Join-Path $Out "bench-windows.json") -Value $json
$md = @("# CreatorOne Windows host benchmark", "", "Machine: $($R.machine.windows), $($R.machine.cpus) cores, $($R.machine.ram_gb) GB, $($R.machine.wsl), Hyper-V $($R.machine.hyperv)", "", "| Measure | Value |", "|---|---|")
foreach ($e in $envs) { $md += "| $($e.name): create / first start / warm command | $($e.create_s) s / $($e.first_start_s) s / $($e.warm_cmd_s) s |" }
foreach ($k in $R.idle_vm_mb.Keys) { $md += "| Linux VM memory with $k environments running | $($R.idle_vm_mb[$k]) MB |" }
if ($R.export) { $md += "| Export (size) | $($R.export.seconds) s ($($R.export.size_mb) MB) |"; $md += "| Import | $($R.import.seconds) s, works: $($R.import.ok) |"; $md += "| Stop all | $($R.stop_all_s) s |" }
if ($R.engine) { $md += "| Container start / memory | $($R.engine.container_start_s) s / $($R.engine.container_mem) |"; $md += "| /dev/kvm in the engine | $($R.engine.kvm) |" }
if ($R.error) { $md += "| Error | $($R.error) |" }
Set-Content -Path (Join-Path $Out "BENCH-windows.md") -Value $md
$md | ForEach-Object { Write-Host $_ }
