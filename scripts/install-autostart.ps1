# Registers JARVIS to run every time you log in to Windows:
#   "JARVIS Boot"           - the boot show, once right after login
#   "JARVIS Clap Listener"  - waits in the background for a double clap
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File scripts\install-autostart.ps1
# Only the show:                powershell -ExecutionPolicy Bypass -File scripts\install-autostart.ps1 -NoClap

param([switch]$NoClap)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$user = "$env:USERDOMAIN\$env:USERNAME"

if (-not (Test-Path $pythonw)) {
    throw "No virtual environment found. Run scripts\setup.ps1 first."
}

$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

# --- boot show ---
$action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$(Join-Path $root 'boot.py')`"" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$trigger.Delay = "PT5S"   # give Windows a few seconds to load the desktop first
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -StartWhenAvailable
Register-ScheduledTask -TaskName "JARVIS Boot" -Action $action -Trigger $trigger -Settings $settings `
    -Principal $principal -Description "Iron Man style boot show" -Force | Out-Null
Write-Host "Boot show installed."

# --- clap listener ---
if (-not $NoClap) {
    $action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$(Join-Path $root 'clap_trigger.py')`"" -WorkingDirectory $root
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $trigger.Delay = "PT40S"  # start after the login show is over
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName "JARVIS Clap Listener" -Action $action -Trigger $trigger -Settings $settings `
        -Principal $principal -Description "Starts the JARVIS show on a double clap" -Force | Out-Null
    Start-ScheduledTask -TaskName "JARVIS Clap Listener"
    Write-Host "Clap listener installed and running. Clap twice to start the show."
}

Write-Host "Remove everything again with scripts\uninstall-autostart.ps1"
