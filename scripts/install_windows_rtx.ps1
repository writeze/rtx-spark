<#
.SYNOPSIS
  One-step setup & launcher for RTX Spark Control Daemon on a Windows RTX workstation.
  Enables real GPU/VRAM telemetry, real directory/media search, Ollama TTFT probing,
  virtual desktop capture, ToDesk access gate, and authenticated controlled execution.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\install_windows_rtx.ps1 -MediaRoots "D:\Media","C:\Users\$env:USERNAME\Desktop"
#>
param(
  [string]$BindHost = "0.0.0.0",
  [int]$Port = 7860,
  [string]$Token = "",
  [int]$Interval = 30,
  [string[]]$MediaRoots = @(),
  [switch]$NoExec,
  [switch]$NoSystemControl,
  [switch]$RegisterStartup
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir
$DaemonSrc = Join-Path $RepoRoot "daemon\spark_daemon.py"
$PwaSrc = Join-Path $RepoRoot "daemon\mobile_pwa.html"
$IconSrc = Join-Path $RepoRoot "assets\icons\AppIcon-1024.png"

$InstallDir = Join-Path $env:USERPROFILE "rtx-spark"
$DaemonDir = Join-Path $InstallDir "daemon"
$IconDir = Join-Path $InstallDir "assets\icons"
$StateDir = Join-Path $env:USERPROFILE ".rtx-spark"

New-Item -ItemType Directory -Force -Path $DaemonDir, $IconDir, $StateDir | Out-Null

function Copy-IfDifferent([string]$Src, [string]$Dst) {
  if (!(Test-Path -LiteralPath $Src)) { return }
  $fullSrc = [IO.Path]::GetFullPath($Src)
  $fullDst = [IO.Path]::GetFullPath($Dst)
  if ($fullSrc -ieq $fullDst) { return }
  Copy-Item -Force -LiteralPath $Src -Destination $Dst
}

Copy-IfDifferent $DaemonSrc (Join-Path $DaemonDir "spark_daemon.py")
Copy-IfDifferent $PwaSrc (Join-Path $DaemonDir "mobile_pwa.html")
Copy-IfDifferent $IconSrc (Join-Path $IconDir "AppIcon-1024.png")

$DaemonPath = Join-Path $DaemonDir "spark_daemon.py"
if (!(Test-Path -LiteralPath $DaemonPath)) {
  throw "spark_daemon.py not found at $DaemonPath"
}

# Resolve a real Python 3.9+ executable (skip Microsoft Store WindowsApps alias stubs)
$PyCmd = $null
$PyCandidates = New-Object System.Collections.Generic.List[string]
foreach ($cmdName in @("python", "python3", "py")) {
  foreach ($c in @(Get-Command $cmdName -All -ErrorAction SilentlyContinue)) {
    if ($c.Source -and ($c.Source -notlike "*\WindowsApps\*")) {
      $PyCandidates.Add($c.Source)
    }
  }
}
foreach ($glob in @(
  "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe",
  "C:\Python3*\python.exe",
  "$env:USERPROFILE\miniconda3\python.exe",
  "$env:USERPROFILE\anaconda3\python.exe",
  "$env:USERPROFILE\.local\share\uv\python\cpython-3*\python.exe",
  "C:\ProgramData\miniconda3\python.exe",
  "C:\ProgramData\anaconda3\python.exe"
)) {
  foreach ($hit in @(Get-Item $glob -ErrorAction SilentlyContinue)) {
    $PyCandidates.Add($hit.FullName)
  }
}
foreach ($cand in ($PyCandidates | Select-Object -Unique)) {
  try {
    $ver = & $cand -c "import sys; print(sys.version_info >= (3, 9))" 2>$null
    if ($LASTEXITCODE -eq 0 -and ($ver -join "").Trim() -eq "True") {
      $PyCmd = $cand
      break
    }
  } catch {}
}
if (!$PyCmd) {
  throw "Python 3.9+ not found on Windows RTX. Please install Python 3.9+ first."
}

# Generate or reuse persistent Bearer token
$TokenFile = Join-Path $StateDir "token.txt"
if ([string]::IsNullOrWhiteSpace($Token)) {
  if (Test-Path -LiteralPath $TokenFile) {
    $Token = (Get-Content -Raw -LiteralPath $TokenFile).Trim()
  } else {
    $bytes = New-Object byte[] 24
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $Token = ([BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
    Set-Content -Path $TokenFile -Value $Token -NoNewline -Encoding ASCII
  }
} else {
  Set-Content -Path $TokenFile -Value $Token -NoNewline -Encoding ASCII
}

# Ensure LocalSubnet-only Windows Firewall rule for port (covers both Private & Public Wi-Fi profiles, never Internet)
$RuleName = "RTX Spark Daemon (LAN $Port)"
try {
  $existingRule = Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
  if ($existingRule) {
    Remove-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue | Out-Null
  }
  New-NetFirewallRule `
    -DisplayName $RuleName `
    -Direction Inbound `
    -Action Allow `
    -Protocol TCP `
    -LocalPort $Port `
    -Profile Private,Public `
    -RemoteAddress LocalSubnet | Out-Null
  Write-Output "[OK] Configured LocalSubnet firewall rule for TCP $Port"
} catch {
  Write-Output "[WARN] Firewall rule skipped: $($_.Exception.Message)"
}

# Build daemon arguments
$ArgList = @(
  "`"$DaemonPath`"",
  "--host", $BindHost,
  "--port", "$Port",
  "--interval", "$Interval",
  "--token", "`"$Token`""
)
if (!$NoExec) { $ArgList += "--allow-exec" }
if (!$NoSystemControl) { $ArgList += "--allow-system-control" }
foreach ($r in $MediaRoots) {
  if (![string]::IsNullOrWhiteSpace($r)) {
    $ArgList += @("--media-root", "`"$r`"")
  }
}
$ArgString = $ArgList -join " "

# Write local launcher script (contains token locally only, outside git)
$RunScript = Join-Path $StateDir "start_rtx_spark.ps1"
$DaemonLog = Join-Path $StateDir "daemon.out.log"
@"
& `"$PyCmd`" $ArgString *>> `"$DaemonLog`"
"@ | Set-Content -Path $RunScript -Encoding UTF8

# Stop any prior spark_daemon.py instance
Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -like "*spark_daemon.py*" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

function Test-LocalDaemonHealth([int]$P, [string]$Tok) {
  try {
    $hdr = @{ Authorization = "Bearer $Tok" }
    $h = Invoke-RestMethod -Uri ("http://127.0.0.1:{0}/v1/health" -f $P) -Headers $hdr -TimeoutSec 2
    return [bool]$h.ok
  } catch {
    return $false
  }
}

$TaskName = "RTXSparkDaemon"
$StartedViaTask = $false
if ($RegisterStartup) {
  try {
    $Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-WindowStyle Hidden -ExecutionPolicy Bypass -File `"$RunScript`""
    $Trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
    $Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
    $Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings -Force | Out-Null
    Write-Output "[OK] Registered interactive logon Scheduled Task: $TaskName"
    Start-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    for ($i = 0; $i -lt 5; $i++) {
      Start-Sleep -Milliseconds 700
      if (Test-LocalDaemonHealth $Port $Token) {
        $StartedViaTask = $true
        break
      }
    }
  } catch {
    Write-Output "[WARN] Interactive scheduled task skipped: $($_.Exception.Message)"
  }
}

if (!$StartedViaTask) {
  $OutLog = Join-Path $StateDir "daemon.out.log"
  $ErrLog = Join-Path $StateDir "daemon.err.log"
  $CmdLine = "powershell.exe -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$RunScript`""
  try {
    # Spawn via WMI Win32_Process so daemon lives completely outside OpenSSH's Job Object & inherits zero SSH pipes
    $res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $CmdLine }
    Write-Output "[OK] Spawned detached daemon via Win32_Process (PID=$($res.ProcessId), rc=$($res.ReturnValue))"
  } catch {
    Start-Process -FilePath $PyCmd -ArgumentList $ArgString -WindowStyle Hidden -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog
  }
  for ($i = 0; $i -lt 8; $i++) {
    Start-Sleep -Milliseconds 600
    if (Test-LocalDaemonHealth $Port $Token) { break }
  }
}

$Healthy = Test-LocalDaemonHealth $Port $Token
if (!$Healthy) {
  $ErrLog = Join-Path $StateDir "daemon.err.log"
  $ErrTail = if (Test-Path $ErrLog) { (Get-Content -Raw $ErrLog) } else { "Daemon did not answer on 127.0.0.1:$Port" }
  throw "RTX Spark daemon failed to start: $ErrTail"
}

$LanIps = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
  Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
  Select-Object -ExpandProperty IPAddress)

$PrimaryUrl = if ($LanIps.Count -gt 0) { "http://{0}:{1}" -f $LanIps[0], $Port } else { "http://127.0.0.1:{0}" -f $Port }
$DeployJson = ([ordered]@{
  ok = $true
  url = $PrimaryUrl
  port = $Port
  token = $Token
  ips = $LanIps
  interactive_session = $StartedViaTask
  exec_enabled = (!$NoExec)
} | ConvertTo-Json -Compress)

Write-Output "=== RTX Spark Daemon Running ==="
foreach ($ip in $LanIps) {
  Write-Output ("  Mac App URL : http://{0}:{1}" -f $ip, $Port)
}
Write-Output ("  Token saved : {0}" -f $TokenFile)
Write-Output ("  Interactive : {0}" -f $StartedViaTask)
Write-Output ("  Exec enabled: {0}" -f (!$NoExec))
Write-Output ("SPARK_DEPLOY_JSON={0}" -f $DeployJson)
