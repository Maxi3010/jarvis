# Removes the JARVIS login tasks again.
Stop-ScheduledTask -TaskName "JARVIS Clap Listener" -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName "JARVIS Clap Listener" -Confirm:$false -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName "JARVIS Boot" -Confirm:$false -ErrorAction SilentlyContinue
Write-Host "Autostart removed."
