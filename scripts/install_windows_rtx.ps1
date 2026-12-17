<#
.SYNOPSIS
  One-step setup & launcher for RTX Spark Control Daemon on a Windows RTX workstation.
  Enables real GPU/VRAM telemetry, real directory/media search, Ollama TTFT probing,
  virtual desktop capture, ToDesk access gate, and authenticated controlled execution.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\install_windows_rtx.ps1 -MediaRoots "D:\Media","C:\Users\$env:USERNAME\Desktop"
#>
param(
  [ValidateSet("127.0.0.1", "0.0.0.0")]
  [string]$BindHost = "127.0.0.1",
  [switch]$Lan,
  [switch]$SystemControl,
  [switch]$EmitToken,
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

if ($Lan) { $BindHost = "0.0.0.0" }
elseif ($BindHost -ne "127.0.0.1") { throw "Use -Lan to listen outside loopback." }
$EnableControl = $SystemControl -and !$NoSystemControl
Write-Output "[INFO] Scheduled tasks run with standard privileges. Controlling system services requires administrator privileges."

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $ScriptDir
$DaemonPyModules = @("spark_daemon.py", "ssh_channel.py", "desktop_win.py")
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

foreach ($mod in $DaemonPyModules) {
  $modSrc = Join-Path $RepoRoot ("daemon\" + $mod)
  if (Test-Path -LiteralPath $modSrc) {
    Copy-IfDifferent $modSrc (Join-Path $DaemonDir $mod)
  } else {
    Write-Output "[INFO] Optional daemon module not present yet, skipping: daemon\$mod"
  }
}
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
if (!(Test-Path -LiteralPath $TokenFile)) {
  New-Item -ItemType File -Path $TokenFile | Out-Null
}
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
function Protect-TokenFile {
  & icacls.exe $TokenFile /inheritance:r /grant:r "*${sid}:(F)" | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "Cannot restrict token file permissions." }
  $acl = Get-Acl -LiteralPath $TokenFile
  foreach ($ace in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
    if ($ace.IdentityReference.Value -ne $sid) {
      & icacls.exe $TokenFile /remove "*$($ace.IdentityReference.Value)" | Out-Null
      if ($LASTEXITCODE -ne 0) { throw "Cannot remove previous token file grants." }
    }
  }
}
Protect-TokenFile
if ([string]::IsNullOrWhiteSpace($Token)) {
  $Token = [IO.File]::ReadAllText($TokenFile).Trim()
}
if ([string]::IsNullOrWhiteSpace($Token)) {
  $bytes = New-Object byte[] 24
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $Token = ([BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
}
if ($Token -notmatch '\A[ -~]+\z') { throw "Use a printable ASCII token." }
[IO.File]::WriteAllText($TokenFile, $Token, [Text.Encoding]::ASCII)
$TokenPreview = if ($Token.Length -gt 4) { $Token.Substring(0,4) + [char]0x2026 } else { [string][char]0x2026 }

if ($Lan) {
  # Allow the local subnet only.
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
}

# Serialize data separately from launcher code, including media paths.
$ArgList = @($DaemonPath, "--host", $BindHost, "--port", "$Port", "--interval", "$Interval")
if (!$NoExec) { $ArgList += "--allow-exec" }
if ($EnableControl) { $ArgList += "--allow-system-control" }
foreach ($r in $MediaRoots) {
  if (![string]::IsNullOrWhiteSpace($r)) {
    $ArgList += @("--media-root", $r)
  }
}
$LaunchJson = ConvertTo-Json -Compress -InputObject (@($PyCmd) + $ArgList)
$LaunchData = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($LaunchJson))

# Read credentials at launch, never embed them in the generated command.
$RunScript = Join-Path $StateDir "start_rtx_spark.ps1"
@"
`$env:SPARK_TOKEN = [IO.File]::ReadAllText((Join-Path `$PSScriptRoot 'token.txt'))
`$env:SPARK_ALLOW_EXEC = '0'
`$launch = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$LaunchData')) | ConvertFrom-Json
`$exe, `$daemonArgs = `$launch
`$log = Join-Path `$PSScriptRoot 'daemon.out.log'
& `$exe @daemonArgs *>> `$log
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
    Start-Process -FilePath powershell.exe -ArgumentList "-ExecutionPolicy Bypass -File `"$RunScript`"" -WindowStyle Hidden -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog
  }
  for ($i = 0; $i -lt 8; $i++) {
    Start-Sleep -Milliseconds 600
    if (Test-LocalDaemonHealth $Port $Token) { break }
  }
}

$Healthy = Test-LocalDaemonHealth $Port $Token
if (!$Healthy) {
  throw "RTX Spark daemon did not answer on 127.0.0.1:$Port. Check local logs."
}

$LanIps = @()
if ($Lan) {
  $LanIps = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
    Select-Object -ExpandProperty IPAddress)
}
$PrimaryUrl = if ($LanIps.Count -gt 0) { "http://{0}:{1}" -f $LanIps[0], $Port } else { "http://127.0.0.1:{0}" -f $Port }
$ReportedToken = if ($EmitToken) { $Token } else { $TokenPreview }
$DeployJson = ([ordered]@{
  ok = $true
  url = $PrimaryUrl
  port = $Port
  token = $ReportedToken
  token_file = $TokenFile
  system_control_enabled = $EnableControl
  ips = $LanIps
  interactive_session = $StartedViaTask
  exec_enabled = (!$NoExec)
} | ConvertTo-Json -Compress)

Write-Output "[OK] URL: $PrimaryUrl"
Write-Output "=== RTX Spark Daemon Running ==="
foreach ($ip in $LanIps) {
  Write-Output ("  Mac App URL : http://{0}:{1}" -f $ip, $Port)
}
Write-Output ("  Token saved : {0}" -f $TokenFile)
Write-Output ("  Interactive : {0}" -f $StartedViaTask)
Write-Output ("  Exec enabled: {0}" -f (!$NoExec))
Write-Output ("SPARK_DEPLOY_JSON={0}" -f $DeployJson)
