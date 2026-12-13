# Creates (or re-creates) the Windows Firewall rules AdGuard Home needs.
# Run as Administrator:  powershell -ExecutionPolicy Bypass -File D:\AdGuard\scripts\firewall-rules.ps1
# Access is limited to the local network (LocalSubnet) and Tailscale (100.64.0.0/10).
# Note: LocalSubnet = whatever network the PC is currently on (also a cafe/hotel Wi-Fi).
# See README.md Problem 9 to limit these rules to the Private profile.
$exe    = 'D:\AdGuard\AdGuardHome\AdGuardHome.exe'
$remote = @('LocalSubnet', '100.64.0.0/10')

# Remove old/auto-created rules (Windows creates "adguardhome" rules tied to the exe path
# the first time the program opens a port; they break if the exe is moved).
Get-NetFirewallRule -ErrorAction SilentlyContinue |
  Where-Object { $_.DisplayName -eq 'adguardhome' -or $_.DisplayName -like 'AdGuard Home *' } |
  Remove-NetFirewallRule

New-NetFirewallRule -DisplayName 'AdGuard Home DNS (UDP 53)' -Direction Inbound -Action Allow -Protocol UDP -LocalPort 53 -Program $exe -RemoteAddress $remote -Profile Any | Out-Null
New-NetFirewallRule -DisplayName 'AdGuard Home DNS (TCP 53)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 53 -Program $exe -RemoteAddress $remote -Profile Any | Out-Null
New-NetFirewallRule -DisplayName 'AdGuard Home Web UI (TCP 80)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 80 -Program $exe -RemoteAddress $remote -Profile Any | Out-Null

Get-NetFirewallRule -DisplayName 'AdGuard Home *' | Format-Table DisplayName, Enabled, Action, Profile -AutoSize
