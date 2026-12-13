# AdGuard Home Server — Setup Documentation

This PC (Windows 11) runs **AdGuard Home** as a network-wide DNS server that blocks ads, trackers, malware, phishing and scam domains.

> **Addresses in this document are examples.** Private details were removed before publishing: this PC is shown as `192.168.1.10`, the router as `192.168.1.1`, other devices as `192.168.1.20`–`27`, the Tailscale IP as `100.64.0.10`, the PC's IPv6 link-local address as `fe80::aaaa:bbbb:cccc:dddd`, and the ISP's IPv6 prefixes as `2001:db8:…`. Replace them with your own (`ipconfig`, `tailscale ip`).
>
> Sections 1–10 cover the **Windows** install on this PC. For **Linux, macOS or Docker**, see [section 11](#11-running-on-linux-and-macos--docker).

| Item | Value |
|---|---|
| Version | AdGuard Home **v1.0.2** (windows_amd64) |
| Installed in | `D:\AdGuard\AdGuardHome\` |
| Runs as | Windows service **`AdGuardHome`**, Startup type **Automatic** (starts at boot, no login needed), account `LocalSystem` |
| DNS server | port **53** (UDP + TCP), all interfaces |
| Admin panel | **http://127.0.0.1/** on this PC · **http://192.168.1.10/** from the LAN · http://100.64.0.10/ over Tailscale |
| Admin login | user `admin`; the password is in `D:\AdGuard\admin-credentials.txt` |
| Upstream DNS | AdGuard DNS → Quad9 → Cloudflare (all encrypted DNS-over-HTTPS) |
| Blocklists | 30 public lists (~1.94 million rules) + 1 custom list (`D:\AdGuard\blocklists\custom-blocklist.txt`) |
| Setup date | 2026-12-12 |

---

## Contents

1. [Folder layout](#1-folder-layout)
2. [Starting and stopping the server](#2-starting-and-stopping-the-server)
3. [Using the server from your devices](#3-using-the-server-from-your-devices)
4. [Setup steps, in order](#4-setup-steps-in-order)
5. [Blocklists installed](#5-blocklists-installed)
6. [Upstream DNS configuration](#6-upstream-dns-configuration)
7. [Problems encountered and how each was solved](#7-problems-encountered-and-how-each-was-solved)
8. [Maintenance](#8-maintenance)
9. [Quick troubleshooting](#9-quick-troubleshooting)
10. [Custom blocklist and query-log analysis](#10-custom-blocklist-and-query-log-analysis)
11. [Running on Linux (and macOS / Docker)](#11-running-on-linux-and-macos--docker)

---

## 1. Folder layout

```
D:\AdGuard\
├── SETUP.md                  ← this document
├── admin-credentials.txt     ← web-panel username/password (keep private; not in git)
├── .gitignore                ← keeps the items marked (not in git) out of the GitHub repo
├── setup-first-run.log       ← log from the very first run (not in git: contains public IPs)
├── blocklists\
│   ├── custom-blocklist.txt  ← OUR OWN blocklist (editable, loaded by AdGuard Home) — section 10
│   ├── ANALYSIS-phone.md ← query-log analysis that produced it
│   ├── PROCESSED-REVIEW.md   ← every allowed domain, and why it is allowed or was blocked
│   └── ADBLOCK-TEST-REVIEW.md ← ad-block test sites: what failed, what was blocked, what can't be
├── scripts\
│   ├── analyze-client.py     ← analyse one device's query log (section 10)
│   ├── start-adguard.bat     ← start the server
│   ├── stop-adguard.bat      ← stop the server
│   ├── restart-adguard.bat   ← restart the server
│   ├── status-adguard.bat    ← show status + test lookup (no admin needed)
│   ├── install-service.bat   ← register the Windows service (one-time)
│   ├── uninstall-service.bat ← remove the Windows service (keeps settings)
│   └── firewall-rules.ps1    ← (re)create the Windows Firewall rules
└── AdGuardHome\              ← the server itself — ADMINISTRATORS ONLY (see Problem 3; not in git)
    ├── AdGuardHome.exe
    ├── AdGuardHome.yaml      ← all settings
    ├── data\                 ← blocklists, query log, statistics
    ├── CHANGELOG.md, LICENSE.txt, README.md
```

`D:\AdGuard\AdGuardHome\` can only be opened by an administrator. AdGuard Home sets this on purpose every time it starts, because the service runs as SYSTEM. If Explorer says *"You don't currently have permission to access this folder"*, click **Continue** and approve the UAC prompt. The permission is removed again the next time the service starts, which is normal.

---

## 2. Starting and stopping the server

The server runs as a Windows service and **starts automatically when the PC boots**. Normally you never need to start it by hand.

### Option A — the scripts (easiest)

Double-click a file in `D:\AdGuard\scripts\`. Each script requests administrator rights itself (UAC prompt: click **Yes**), then shows the service state and waits for a key press.

| To… | Double-click |
|---|---|
| Start | `start-adguard.bat` |
| Stop | `stop-adguard.bat` |
| Restart (e.g. after editing the YAML) | `restart-adguard.bat` |
| Check if it's running and blocking | `status-adguard.bat` (no admin needed) |

### Option B — command line (run as Administrator)

```powershell
# AdGuard Home's own service commands
D:\AdGuard\AdGuardHome\AdGuardHome.exe -s start
D:\AdGuard\AdGuardHome\AdGuardHome.exe -s stop
D:\AdGuard\AdGuardHome\AdGuardHome.exe -s restart
D:\AdGuard\AdGuardHome\AdGuardHome.exe -s status

# or the standard Windows commands
Start-Service AdGuardHome
Stop-Service AdGuardHome
Restart-Service AdGuardHome
Get-Service AdGuardHome          # (works without admin)
```

### Option C — Services app

Press `Win + R`, type `services.msc`, find **AdGuardHome**, then right-click → Start / Stop / Restart.

### Pausing blocking without stopping the server

If a site is broken and you want to rule out blocking, open the admin panel and use **Disable protection** on the dashboard. DNS keeps working but nothing is blocked. You can pause it for a chosen length of time (it switches back on automatically) or until you re-enable it. This is safer than stopping the service, because when the service is stopped **every device that uses this PC for DNS loses internet name resolution**.

### Turning off auto-start at boot

Run `scripts\uninstall-service.bat`. This removes the service but keeps every setting. To re-enable it later, run `scripts\install-service.bat`.

To run it temporarily without the service (for testing), open an Administrator terminal and run:
```powershell
D:\AdGuard\AdGuardHome\AdGuardHome.exe -w D:\AdGuard\AdGuardHome
```
Press `Ctrl + C` to stop it.

---

## 3. Using the server from your devices

AdGuard Home only filters devices that send their DNS queries to it. **This step was not done automatically**, because it changes your router or other devices.

**⚠ First, give this PC a fixed IP.** It currently gets `192.168.1.10` from the router by DHCP. If that address changes, every device that points to it loses DNS. In the router's admin page, create a **DHCP reservation** for this PC's Wi-Fi adapter so it always gets `192.168.1.10`.

Then choose one:

- **Whole network (recommended):** in the router's DHCP/DNS settings, set the DNS server to `192.168.1.10`. Remove any secondary DNS such as 8.8.8.8, or devices will bypass the filter part of the time. Then reconnect your devices or reboot them.
- **Single device:** set that device's DNS manually to `192.168.1.10`.
  - Windows: Settings → Network & internet → *adapter* → DNS server assignment → Edit → Manual → IPv4 → `192.168.1.10`.
  - Android: Settings → Wi-Fi → long-press the network → Modify → IP settings: Static → DNS 1.
    ⚠ **Not enough on its own on this network** (Problem 18): the router also announces its own IPv6 DNS server (`fe80::1`), and Android uses it alongside DNS 1, so part of the phone's lookups skip AdGuard. Use Tailscale on the phone (below) or fix the router.
  - iPhone: Settings → Wi-Fi → (i) → Configure DNS → Manual.
- **This PC itself:** set its DNS to `127.0.0.1` the same way as for Windows above. Note that if the service is stopped, this PC can't resolve names either.
- **Over Tailscale:** in the Tailscale admin console → DNS → add nameserver `100.64.0.10` (this PC's Tailscale IP).

To check that a device is being filtered, open http://doubleclick.net on it. It should fail to load. The query should also appear in the admin panel under **Query Log** with that device's IP.

---

## 4. Setup steps, in order

Everything below was done on 2026-12-12. Commands are shown so the setup can be reproduced.

### Step 1 — Inspect the machine

```powershell
# Is the session elevated?  ->  False (see Problem 1)
([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$env:PROCESSOR_ARCHITECTURE                       # AMD64 -> need windows_amd64 build
Get-NetUDPEndpoint -LocalPort 53                  # nothing -> port 53 free
Get-NetTCPConnection -State Listen | ? LocalPort -in 53,80,3000   # nothing -> ports free
Get-NetIPAddress -AddressFamily IPv4              # Wi-Fi 192.168.1.10 (DHCP), Tailscale 100.64.0.10
```
Result: `D:\AdGuard` was empty, the CPU is 64-bit, and ports 53, 80 and 3000 were free. No other DNS server (e.g. the Windows DNS Server role or Internet Connection Sharing) was using port 53.

### Step 2 — Download and verify AdGuard Home

The latest release (v1.0.2) came from the official GitHub releases page: https://github.com/AdguardTeam/AdGuardHome/releases

```bash
curl -sLO https://github.com/AdguardTeam/AdGuardHome/releases/download/v1.0.2/AdGuardHome_windows_amd64.zip
curl -sLO https://github.com/AdguardTeam/AdGuardHome/releases/download/v1.0.2/checksums.txt
sha256sum AdGuardHome_windows_amd64.zip
# 3ebb7126f159271870586c591a5506225f9e3aeea933b3b9a21f0a00cf13c04a  -> matches checksums.txt o
```
The zip was extracted to a temporary folder first, then `AdGuardHome.exe`, `README.md`, `LICENSE.txt` and `CHANGELOG.md` were copied into place. Check: `AdGuardHome.exe --version` → `AdGuard Home, version v1.0.2`.

### Step 3 — First run and initial setup wizard

On first start, AdGuard Home serves a setup wizard on port 3000:
```powershell
AdGuardHome.exe -w <folder> --no-check-update
```
Instead of clicking through the wizard in a browser, the same wizard was completed through its API. This is equivalent to the 5 wizard pages.
```
POST http://127.0.0.1:3000/control/install/check_config   -> web :80 OK, dns :53 OK
POST http://127.0.0.1:3000/control/install/configure
     { web: 0.0.0.0:80, dns: 0.0.0.0:53, username: "admin", password: <random 20 chars> }
```
- The admin password was **randomly generated** (20 characters) and saved to `D:\AdGuard\admin-credentials.txt`.
- After `configure`, the server moved from port 3000 to **port 80 (web) and port 53 (DNS)** and wrote `AdGuardHome.yaml`.
- Check: `Resolve-DnsName example.com -Server 127.0.0.1` resolved, and `doubleclick.net` → `0.0.0.0` (blocked by the default AdGuard DNS filter).

### Step 4 — Upstream DNS: AdGuard DNS, Quad9, Cloudflare

All upstreams were tested with `POST /control/test_upstream_dns` (all returned `OK`), then applied with `POST /control/dns_config`. See [section 6](#6-upstream-dns-configuration) for the exact values and why they were chosen.

### Step 5 — Blocklists

- Enabled the bundled but disabled **AdAway Default Blocklist** (`POST /control/filtering/set_url`).
- Added 11 more lists from AdGuard's official HostlistsRegistry (`POST /control/filtering/add_url`). The URL list came from https://adguardteam.github.io/HostlistsRegistry/assets/filters.json.
- Downloaded them all (`POST /control/filtering/refresh`).
- Fixed one list that got the wrong name (see Problem 4).

The full list is in [section 5](#5-blocklists-installed).

### Step 6 — Browsing security

**Settings → General settings → "Use AdGuard browsing security web service"** was turned on (`POST /control/safebrowsing/enable`). This is a second layer that checks domains against AdGuard's live malware/phishing database using hash prefixes, so your full lookups are not sent. See Problem 5 for how the API call had to be made, and Problem 6 for a testing note.

### Step 7 — Check that blocking works

| Test domain | Result | Blocked by |
|---|---|---|
| `doubleclick.net` | `0.0.0.0` o | ad lists |
| `googleadservices.com` | `0.0.0.0` o | ad lists |
| `03teste.com` (real entry from URLHaus) | blocked o | Malicious URL Blocklist (URLHaus) |
| `0-1-x.16215785.xyz` (real phishing entry) | blocked o | Phishing URL Blocklist |
| `github.com`, `example.com` | resolve normally o | — (answered via AdGuard DNS / Quad9) |

The Query Log confirmed that answers came from `dns.adguard-dns.com` and `dns.quad9.net` over DoH.

### Step 8 — Install as a Windows service

This needs administrator rights, so it ran through a UAC prompt (see Problem 1):
```powershell
cd D:\AdGuard\AdGuardHome
.\AdGuardHome.exe -s install       # registers + starts service "AdGuardHome", Automatic start
```
Result: service `AdGuardHome`, state **Running**, start type **Automatic**, path `D:\AdGuard\AdGuardHome\AdGuardHome.exe -s run`, account `LocalSystem`.

*(The service was first installed directly in `D:\AdGuard`, then removed and reinstalled from the `AdGuardHome\` subfolder to fix a folder-permission problem. See Problem 3.)*

### Step 9 — Firewall

`scripts\firewall-rules.ps1` (run as Administrator) creates three inbound **Allow** rules, all tied to `D:\AdGuard\AdGuardHome\AdGuardHome.exe`:

| Rule | Protocol/Port | Allowed from |
|---|---|---|
| AdGuard Home DNS (UDP 53) | UDP 53 | Local subnet + Tailscale (100.64.0.0/10) |
| AdGuard Home DNS (TCP 53) | TCP 53 | Local subnet + Tailscale |
| AdGuard Home Web UI (TCP 80) | TCP 80 | Local subnet + Tailscale |

The script also deletes the stale auto-created `adguardhome` rules (see Problem 7). Access is limited to the local subnet and Tailscale because the Wi-Fi network is set to the **Public** profile (Problem 9). Even on public Wi-Fi, strangers on the internet can't use this PC's DNS server or admin panel.

### Step 10 — Start/stop scripts and final check

The scripts in `D:\AdGuard\scripts\` were written, then the real `stop-adguard.bat` and `start-adguard.bat` were tested:
- After stop: service `Stopped`, and a DNS query to 127.0.0.1 **failed** (as expected).
- After start: service `Running`, DNS answering again.

`status-adguard.bat` shows the service as RUNNING, ports 53/80 listening, and `doubleclick.net → 0.0.0.0`. All settings (the 13 lists of that day, 3 upstreams, browsing security, protection ON) were confirmed after the folder move and restarts.

---

## 5. Blocklists installed

**30 public lists + the custom list** are enabled: the original 13 from setup (2026-12-12) and 17 more added on 2026-12-13 after testing (5.2). Everything else in AdGuard's catalog was checked and left off, with the reason for each in 5.3. AdGuard Home re-downloads all lists automatically every **24 hours** (Filters → DNS blocklists → *Check for updates* also does it on demand).

`…` = `https://adguardteam.github.io/HostlistsRegistry/assets`. Rule counts change at every update.

### 5.1 The original 13 (setup, 2026-12-12)
The aim was the well-known, widely used ad/tracker and malware/phishing lists, with one list from each maintainer and no near-duplicates.

**Ads & trackers**

| List | Rules | URL | Why this one |
|---|---|---|---|
| AdGuard DNS filter *(default)* | ~204,000 | …/filter_1.txt | AdGuard's own list, built for DNS. Has allow rules that keep sites working |
| AdAway Default Blocklist | ~6,500 | …/filter_2.txt | Small, long-running mobile ad list (Android ad SDKs) |
| OISD Blocklist Big | ~214,000 | …/filter_27.txt | Combines many lists and removes false positives; the "Big" version includes "Small" |
| Steven Black's List | ~88,000 | …/filter_33.txt | Classic, widely used hosts list (ads + malware) |
| HaGeZi's Pro Blocklist | ~234,000 | …/filter_48.txt | Strong ad/tracker list that still avoids breaking apps. Includes HaGeZi Normal |
| Peter Lowe's Blocklist | ~3,600 | …/filter_3.txt | Small, hand-checked ad/tracking servers |

**Malware, phishing, scams**

| List | Rules | URL | Why this one |
|---|---|---|---|
| Malicious URL Blocklist (URLHaus) | ~2,500 | …/filter_11.txt | Live malware-download sites (abuse.ch) |
| Dandelion Sprout's Anti-Malware List | ~12,500 | …/filter_12.txt | Malware, scam and fake-download sites |
| Phishing Army | ~150,000 | …/filter_18.txt | Phishing (fake login / bank) sites |
| Phishing URL Blocklist (PhishTank and OpenPhish) | ~16,000 | …/filter_30.txt | Phishing, from two community/commercial feeds |
| HaGeZi's Threat Intelligence Feeds | ~830,000 | …/filter_44.txt | Malware, command-and-control, cryptojacking, scam domains from many feeds |
| Scam Blocklist by DurableNapkin | ~900 | …/filter_10.txt | Scam shops and fake-support sites |
| Stalkerware Indicators List | ~900 | …/filter_31.txt | Servers of spy apps secretly installed on phones |

### 5.2 Added 2026-12-13 (17 lists, tested against real traffic)
**How they were tested:** each list was downloaded and compared against the **1,990 domains** the network's 8 devices were really using (Query Log, test-site visits excluded). Afterwards, every one of those domains was re-checked with `check_host` (before vs after). Result: only **6** domains changed to blocked, all logging/telemetry or scam domains (below). Call of Duty Mobile, Loklok, Facebook, Instagram, YouTube and Google kept working.

| List | Rules | URL | Purpose |
|---|---|---|---|
| NoCoin Filter List | ~300 | …/filter_8.txt | Browser cryptominers |
| The Big List of Hacked Malware Web Sites | ~13,500 | …/filter_9.txt | Hacked sites that spread malware |
| POL: CERT Polska List of malicious domains | ~108,000 | …/filter_41.txt | National CERT's malicious-domain feed (phishing, malware; not only Polish sites) |
| ShadowWhisperer's Malware List | ~27,000 | …/filter_42.txt | Malware, adware and scam hosting |
| uBlock₀ filters – Badware risks | ~3,400 | …/filter_50.txt | Fake downloads, scareware, "your PC is infected" pages |
| HaGeZi's DynDNS Blocklist | ~1,900 | …/filter_54.txt | Free dynamic-DNS names, much used by phishing. **Needed an exception:** it lists `garenanow.com` (Call of Duty Mobile on 2 devices), so the custom list has `@@||garenanow.com^` |
| HaGeZi's Badware Hoster Blocklist | ~1,400 | …/filter_55.txt | Hosting providers known for serving malware |
| Dan Pollock's List | ~13,000 | …/filter_4.txt | Classic ad/tracker/malware hosts list |
| AWAvenue Ads Rule | ~900 | …/filter_53.txt | Ad SDKs inside Chinese-made apps (Loklok-type apps) |
| AdGuard DNS Popup Hosts filter | ~1,000 | …/filter_59.txt | Pop-up / redirect ad networks (the kind that forced TikTok Shop open) |
| Dandelion Sprout's Game Console Adblock List | ~20 | …/filter_6.txt | Ads on game consoles |
| HaGeZi's Xiaomi / Samsung / Vivo / Huawei / LG webOS / Apple Tracker Blocklists | 100–460 each | …/filter_60, 61, 65, 73, 72, 67.txt | The phone/TV makers' own telemetry, for brands found on the network |

**The 6 domains that became blocked** (each used once or rarely): `ap-singapore.cls.tencentcs.com` (Tencent cloud *logging*, ShadowWhisperer Malware blocks all of `tencentcs.com`. If an app ever fails to load files from a `tencentcs.com` address, add `@@||tencentcs.com^` to the custom list), `fbs.smoot.apple.com` and `iphonesubmissions.apple.com` (Apple feedback/diagnostics), and three random-named scam/ad landing pages added to the custom list (section 10).

### 5.3 Checked and left OFF (and why)

| List(s) | Why it's off |
|---|---|
| OISD Small, HaGeZi Normal | Smaller copies of OISD Big / HaGeZi Pro, which are on. Adds 0 blocks |
| 1Hosts Lite, 1Hosts Xtra, HaGeZi Pro++, HaGeZi Ultimate, ShadowWhisperer Tracking | Too strict: would newly block **57–619** domains your devices use (app logins, Windows, Viber, Google services, NTP time servers…) |
| HaGeZi's The World's Most Abused TLDs | Blocks whole endings like `.cc`, `.site`, `.top`. It would block Loklok's file server `static.ussss.cc` and `h5.loklok.site`, a manga site and a game SDK |
| HaGeZi's DNS Rebind Protection | Blocks any answer that points to a home-network address. Could break local device names (`*.lan`) and smart-home/TV apps on the Wi-Fi |
| HaGeZi's Encrypted DNS/VPN/TOR/Proxy Bypass | Would stop browsers' "secure DNS" bypass, but also blocks `tailscale.com`, VPN apps, `dns.google` (used by Android's Private DNS check on 2 devices) and OPPO's system DNS service |
| HaGeZi's URL Shortener Blocklist | Blocks `bit.ly` and other short links, which are used in messages |
| Dandelion Sprout's Anti Push Notifications | Would block `api.onesignal.com`, breaking push notifications of an app in use |
| Perflyst & Dandelion Sprout's Smart-TV Blocklist | Would block LG TV services in use, including `aic-ngfts.lge.com` (TV firmware updates). HaGeZi's LG webOS list (on) covers LG's tracking without that |
| HaGeZi's Windows/Office Tracker Blocklist | Would block `activity.windows.com`, which Windows clipboard/activity sync uses |
| HaGeZi's OPPO & Realme Tracker Blocklist | Would block `httpdns-push.heytapmobile.com` and other OPPO system services used by 2 devices (push notifications risk) |
| **HaGeZi's Gambling Blocklist** | **Your choice, not a technical problem.** Some devices on the network use online casino apps/sites. Turning this list on blocks them |
| HaGeZi's Anti-Piracy, ShadowWhisperer's Dating, No Google | Topic lists. Piracy/dating are content choices. *No Google* breaks Android, Play Store and YouTube |
| HaGeZi's Allowlist Referral | Not a blocklist: it **un**blocks affiliate/referral links |
| 19 regional lists (Korean, Chinese, Turkish, Polish ad lists, Ukrainian Security…) | Made for websites in those languages, so no benefit here. The two Chinese lists would also block Instagram (`graph.instagram.com`) and Google's video-ad SDK that video players need |

**If a site you need gets blocked:** open the admin panel, then **Query Log**. Find the blocked entry and click **Unblock**. This adds an allow rule under Filters → Custom filtering rules, e.g. `@@||example.com^`. HaGeZi Pro and OISD Big are the lists most likely to cause false positives. If they become a nuisance, disable them in Filters → DNS blocklists.

---

## 6. Upstream DNS configuration

Upstreams are where AdGuard Home forwards the queries it doesn't block. Settings → DNS settings:

```
Upstream DNS servers (in this order):
  https://dns.adguard-dns.com/dns-query      # AdGuard DNS (also blocks ads itself)
  https://dns.quad9.net/dns-query            # Quad9 (blocks known-malicious domains)
  https://cloudflare-dns.com/dns-query       # Cloudflare

Fallback DNS servers (only if ALL upstreams fail):
  9.9.9.9          # Quad9
  1.1.1.1          # Cloudflare

Bootstrap DNS (only used to find the IPs of the DoH servers above):
  94.140.14.140    # AdGuard DNS (unfiltered)
  9.9.9.9          # Quad9
  1.1.1.1          # Cloudflare

Upstream mode:           Load-balancing
DNSSEC:                  enabled
Cache:                   enabled, optimistic caching ON
```

**Design notes**
- All three upstreams use **DNS-over-HTTPS**, so your ISP can't see or alter your lookups.
- **About the order "AdGuard, Quad9, then Cloudflare":** AdGuard Home has no strict "try in order" mode. In **Load-balancing** mode (the default, and the one used here) it sends most queries to whichever upstream is currently fastest and stops using one that fails. All three are used, and Cloudflare also acts as a plain-IP fallback with Quad9. If you want **strict priority**, with Cloudflare used *only* when AdGuard DNS and Quad9 are down, remove Cloudflare from the upstream box and keep it in the Fallback box.
- The other modes are **Parallel requests** (query all three at once and use the fastest answer; quickest, but more traffic) and **Fastest IP address**.

---

## 7. Problems encountered and how each was solved

### Problem 1 — The setup session had no administrator rights
- **Symptom:** the elevation check returned `False`. Installing a Windows service and changing firewall rules both require Administrator.
- **Cause:** the terminal was not started "as Administrator" (normal UAC behaviour).
- **Solution:** steps that don't need admin (download, first run, wizard, DNS settings, blocklists) ran normally. Port 53 and port 80 do **not** need admin on Windows. The admin-only steps (service install, folder move, firewall) were bundled into small PowerShell scripts and launched with `Start-Process … -Verb RunAs`, which shows the UAC prompt. Every `.bat` in `scripts\` relaunches itself this way, so you never need to open an admin terminal first.

### Problem 2 — `permcheck` warnings and "Access is denied" on first run
- **Symptom:** the first-run log (`setup-first-run.log`) showed:
  ```
  [error] permcheck: setting security info type=directory path=D:\AdGuard err="setting security info: Access is denied."
  [info]  permcheck: warning: owner is not in administrators group ...
  [info]  permcheck: warning: unexpected access control entry ... sid=S-1-5-11 / S-1-5-32-545
  ```
- **Cause:** AdGuard Home checks that its folder is writable **only by Administrators/SYSTEM**, and tries to fix it if not. `S-1-5-11` = Authenticated Users and `S-1-5-32-545` = Users had write/read access. As a non-admin process it wasn't allowed to change the permissions.
- **Solution:** harmless for a test run. It resolves itself once AdGuard Home runs as the SYSTEM service. That, however, caused Problem 3.

### Problem 3 — After the service was installed, the whole `D:\AdGuard` folder was locked
- **Symptom:** after `AdGuardHome.exe -s install` (running as SYSTEM), the permcheck "fix" succeeded and changed `D:\AdGuard` to `BUILTIN\Administrators:(F)` only. Normal programs could no longer list the folder or create files in it (`Access to the path 'D:\AdGuard' is denied`), so documentation and scripts could not be kept there.
- **First attempt (failed):** granted `Users` read/list access back (`icacls D:\AdGuard /grant *S-1-5-32-545:(OI)(CI)RX`) and restarted the service. AdGuard Home **removed the grant again on restart**, because it re-applies the lock on every startup.
- **Why it does this (and why it's right):** the service runs as **SYSTEM**. If a normal user could replace `AdGuardHome.exe` or edit its config, that would be an easy way to gain full control of the PC. Fighting the lock would weaken security.
- **Final solution:** separate the server from the documents.
  1. Uninstall the service (`AdGuardHome.exe -s uninstall`).
  2. Reset `D:\AdGuard` permissions to normal inherited ones (`icacls D:\AdGuard /reset /T /C`).
  3. Move `AdGuardHome.exe`, `AdGuardHome.yaml`, `data\` and the readme files into the new subfolder `D:\AdGuard\AdGuardHome\`.
  4. Reinstall the service from there (`cd D:\AdGuard\AdGuardHome; .\AdGuardHome.exe -s install`).

  Now only `D:\AdGuard\AdGuardHome\` is locked (as AdGuard intends), and `D:\AdGuard\` (SETUP.md, scripts, credentials) is a normal folder. All settings, lists and the password carried over unchanged. To edit `AdGuardHome.yaml` by hand, use an editor started as Administrator.

### Problem 4 — One blocklist was added with the wrong name
- **Symptom:** after adding lists, two entries were named "Stalkerware Indicators List", and "Scam Blocklist by DurableNapkin" was missing. The URLs showed the entry for `filter_10.txt` (the scam list) carried the stalkerware name.
- **Cause:** a PowerShell quirk in the setup script. The list names were stored in an `[ordered]` dictionary keyed by the filter number (27, 33, 3, 10, …). For an ordered dictionary, `$dict[10]` with an **integer** means *"the item at position 10"*, not *"the item whose key is 10"*. Most lookups were out of range and returned nothing, so AdGuard Home used each list's built-in title, which happened to be correct. `[3]` and `[10]` landed on real positions; `[10]` returned the 11th name, "Stalkerware Indicators List".
- **Solution:** the entry was renamed through the API (`POST /control/filtering/set_url` with `name = "Scam Blocklist by DurableNapkin"`), and the fix was verified. Lesson: use string keys (`$dict["10"]`) or a plain `@{}` hashtable when keys are numbers.

### Problem 5 — "Enable browsing security" API call rejected (HTTP 415)
- **Symptom:** `Invoke-RestMethod -Method Post …/control/safebrowsing/enable` failed with
  `empty body with content-type "application/x-www-form-urlencoded" not allowed`. Adding `-ContentType application/json` gave the same error with `application/json`.
- **Cause:** AdGuard Home rejects a POST that has a `Content-Type` header but an empty body. PowerShell 5.1 always sends a content type on POST.
- **Solution:** sent the request with `curl -X POST` and **no body and no content type** → HTTP 200, `{"enabled":true}`. In the web UI the same setting is just a checkbox (Settings → General settings), so this only matters for scripting.

### Problem 6 — AdGuard's `*.testcategory.com` test domains were not blocked
- **Symptom:** `malware.testcategory.com` and `phishing.testcategory.com` still resolved, with browsing security enabled.
- **Investigation:** the log showed no errors from the browsing-security lookup. These test domains are meant for AdGuard's **public DNS service** (AdGuard DNS), and the hash-prefix browsing-security database used by AdGuard Home did not return them.
- **Solution / verification:** malware and phishing blocking was instead confirmed with **real entries** from the installed security lists (`03teste.com` → blocked by URLHaus, `0-1-x.16215785.xyz` → blocked by the Phishing URL Blocklist). Both show as *Blocked* in the Query Log. Browsing security stays enabled as an extra layer, and Quad9 and AdGuard DNS also filter malicious domains upstream.

### Problem 7 — Firewall rules pointed to the old program path after the move
- **Symptom:** when `AdGuardHome.exe` first opened its ports, Windows auto-created two inbound rules named `adguardhome` (TCP+UDP, all ports, Private+Public) tied to `D:\adguard\adguardhome.exe`. After the folder move (Problem 3) those rules no longer matched the program. A background service doesn't trigger a new "Allow access?" pop-up, so other devices would have been **silently blocked** from using the DNS server.
- **Solution:** wrote `scripts\firewall-rules.ps1`. It deletes the stale `adguardhome` rules and creates three explicit, narrower rules (UDP 53, TCP 53, TCP 80) for the new path, open only to the local subnet and Tailscale. Run it again if you ever move AdGuard Home.

### Problem 8 — Python `UnicodeEncodeError` while reading the blocklist registry
- **Symptom:** printing the HostlistsRegistry list stopped with `'charmap' codec can't encode character '\u2080'`.
- **Cause:** a list name contains a subscript character, and the Windows console defaults to the cp1252 encoding.
- **Solution:** harmless; all the needed lists (ads + security categories) had already printed. To avoid it next time, run `set PYTHONIOENCODING=utf-8` before the command.

### Problem 9 — The Wi-Fi network is set to "Public"
- **Symptom:** `Get-NetConnectionProfile` shows the `the home Wi-Fi` Wi-Fi as **Public**. Rules made only for the Private profile would not apply.
- **Solution:** the firewall rules apply to **all profiles**, but are restricted to the **local subnet + Tailscale** remote addresses. They are never reachable from the internet. Optionally, mark your home Wi-Fi as Private: Settings → Network & internet → Wi-Fi → *your home Wi-Fi* → Network profile type → **Private network**.
- **Correction (2026-12-13):** "LocalSubnet" means *whatever network the PC is on right now*, not "the home network". If this PC joins another Wi-Fi (café, hotel, school), devices on that Wi-Fi can reach ports 53 and 80 (the DNS and the admin login page). It is harmless if the PC never leaves home. To close it elsewhere, set the home Wi-Fi to **Private** and limit the three rules to the Private profile, as Administrator: `Get-NetFirewallRule -DisplayName 'AdGuard Home *' | Set-NetFirewallRule -Profile Private`. Tailscale is already Private, so it keeps working.

### Problem 10 — Some ads on the phone 192.168.1.20 were still showing
- **Symptom:** ads still appeared on the phone even though 72.7% of its DNS queries were blocked.
- **Cause:** the drama app (`meicaizi.com`) asks many ad networks at once at every ad break and shows whichever answers. The big networks (TradPlus, Pangle, Vungle, Maticoo, DoubleClick, PubNative) were blocked. Five smaller Asian ad networks were on **none** of the 13 installed lists, so they answered and served the ad.
- **Solution:** analysed all 2,155 queries from the device and created `D:\AdGuard\blocklists\custom-blocklist.txt`, which blocks `taxssp.com`, `apicgate.com`, `apicmob.com`, `gamifyspace.com`, `auappservice.com` and `mobile.events.data.microsoft.com`. All six were tested and return `0.0.0.0`, and the app's own domains still work. Full evidence: `blocklists\ANALYSIS-phone.md`. Ads inside Instagram, Facebook, TikTok and YouTube come from the same servers as the content and **cannot** be blocked by DNS (explained in the analysis).

### Problem 11 — Query-log export stopped after 500 entries
- **Symptom:** paging through `/control/querylog` with `older_than=<timestamp>` returned an empty/invalid response on page 2.
- **Cause:** the timestamp contains a `+` (time zone `+08:00`). In a URL, an unencoded `+` is read as a space, so the server rejected the value.
- **Solution:** URL-encode the parameter (Python `urllib.parse.urlencode`). `scripts\analyze-client.py` does this.

### Problem 12 — Adding the local file as a blocklist was refused
- **Symptom:** `path "D:\AdGuard\blocklists\custom-blocklist.txt" does not match safe patterns` (HTTP 400).
- **Cause:** for security, AdGuard Home only loads local filter files from folders listed under `filtering.safe_fs_patterns` in `AdGuardHome.yaml`. The default entry is still `D:\AdGuard\userfilters\*`, which the wizard wrote before the folder move in Problem 3.
- **Solution:** stopped the service, backed up the config to `AdGuardHome.yaml.bak-2026-12-12`, added `- D:\AdGuard\blocklists\*.txt` under `safe_fs_patterns`, and restarted (all done as Administrator). Then the list was added normally. The old `userfilters` entry is harmless and was left as is.

### Problem 13 — Test lookups seemed to show the new rules weren't working
- **Symptom:** right after adding the list, `nslookup dsp.apicgate.com 127.0.0.1` still printed a real IP address.
- **Cause:** a test mistake, not a blocking failure. Windows `nslookup` first tries the name with the network's DNS suffix added (`dsp.apicgate.com.lan`), which is a different name. The Query Log showed the real `dsp.apicgate.com` was `FilteredBlackList` by `||apicgate.com^`.
- **Solution:** test with a trailing dot (`nslookup dsp.apicgate.com. 127.0.0.1`), use `Resolve-DnsName dsp.apicgate.com. -Server 127.0.0.1`, or use the admin panel's **Filters → Custom filtering rules → Check the filtering**.

### Problem 14 — Unknown ad domains could not be identified by web search
- **Symptom:** web searches for `taxssp.com`, `apicgate.com`, `apicmob.com`, `gamifyspace.com` and `auappservice.com` returned nothing relevant, and the domains have no website.
- **Solution:** decided by evidence instead:
  1. They were requested in the same second as blocked ad-auction calls.
  2. Their hostnames use ad-tech terms (`ssp`, `dsp`, `ssptrack`).
  3. They have no public website, typical of ad back ends.
  4. They appear on stricter community lists (HaGeZi Pro++/Ultimate, 1Hosts Xtra), which were downloaded only for comparison.

  1Hosts Xtra alone wasn't trusted, because it also lists the drama app itself, Brave and opencode.ai.

---

## 8. Maintenance

### Changing the admin password
AdGuard Home has no "change password" button; the password is stored as a bcrypt hash in `AdGuardHome.yaml`.
1. Create a hash (Python is installed on this PC):
   ```powershell
   pip install bcrypt
   python -c "import bcrypt,getpass; print(bcrypt.hashpw(getpass.getpass().encode(), bcrypt.gensalt(10)).decode())"
   ```
2. Run `scripts\stop-adguard.bat`.
3. Open Notepad **as Administrator** and open `D:\AdGuard\AdGuardHome\AdGuardHome.yaml`. Under `users:`, replace the `password:` value with the new hash (keep the quotes).
4. Run `scripts\start-adguard.bat`, log in with the new password, and update or delete `admin-credentials.txt`.

### Updating AdGuard Home
When an update exists, the dashboard shows a banner. Click **Update now**; it updates in place and restarts the service. To update manually: stop the service, replace `D:\AdGuard\AdGuardHome\AdGuardHome.exe` with the new one (verify its SHA-256 against `checksums.txt`), then start the service.

### Backup
Copy `D:\AdGuard\AdGuardHome\AdGuardHome.yaml` (all settings, including users and lists). `data\` only holds logs, statistics and downloaded lists, which are re-downloaded automatically.

### Uninstalling completely
1. Run `scripts\uninstall-service.bat`.
2. In an Administrator PowerShell, run `Get-NetFirewallRule -DisplayName 'AdGuard Home *' | Remove-NetFirewallRule`.
3. Point your router and devices back to automatic DNS **before** deleting the folder.
4. Delete `D:\AdGuard`.

---

## 9. Quick troubleshooting

| Symptom | Check / fix |
|---|---|
| No internet names on devices | Run `status-adguard.bat`. If the service is STOPPED, run `start-adguard.bat`. |
| Admin panel won't open | Is the service running? Is something else using port 80 (`netstat -ano \| findstr :80`)? |
| Other devices can't use the DNS | Has this PC's IP changed (`ipconfig`)? Do the firewall rules exist (`Get-NetFirewallRule -DisplayName 'AdGuard Home *'`)? Re-run `firewall-rules.ps1` as admin. |
| Service won't start | The service doesn't write to the Windows Event Log by default. Make sure the service is stopped, then run `D:\AdGuard\AdGuardHome\AdGuardHome.exe -w D:\AdGuard\AdGuardHome` in an **admin** terminal to see the error live. A common cause is another program taking port 53 or 80. |
| A website is broken | Query Log → find the red (blocked) entry → **Unblock**. |
| Can't open `D:\AdGuard\AdGuardHome` | Expected (Problem 3). Click **Continue** in Explorer, or use an admin terminal. |

### Problem 15 — An app kept redirecting the phone to TikTok Shop / Shopee
- **Symptom:** while using the drama app, the phone suddenly jumped into TikTok (Shop) or Shopee.
- **Cause:** auto-redirect ads. The log shows an ad from `apicgate.com`/`apicmob.com` at 21:22:06–10, then TikTok launching at 21:22:15 and loading TikTok Shop images. Another ad burst was followed by `app.adjust.com`, a click-tracking redirect link. AdGuard DNS filter *allow-lists* that domain on purpose (`@@||app.adjust.com^|`) so normal "open in app" links keep working.
- **Solution (AdGuard):** the ad network was already in the custom list, and `||app.adjust.com^$important` was added (`$important` beats the allow-rule; verified FilteredBlackList). Shopee/Lazada etc. were already blocked under **Blocked services** (set in the admin panel, not during setup).
- **Limit:** opening another app is an Android action on the phone itself, with no DNS involved, so DNS can only remove the ads and links that trigger it. To stop the jumps completely, turn off **Open supported links** for TikTok/Shopee/Lazada on the phone. Details: `blocklists\ANALYSIS-phone.md` section 7.

### Problem 16 — Loklok kept showing its own "default" ad after all ad networks were blocked
- **Symptom:** the same fallback ad kept appearing in Loklok, even though no outside ad domain was getting through.
- **Cause:** it's Loklok's **own** promo. When its ad networks fail, the app opens its own web page `h5.meicaizi.com` (plus `h5-api.meicaizi.com`) inside the app, and that page has a banner of Loklok's dramas. Proof: each load is followed in the same second by Android WebView's Safe Browsing check.
- **Solution (experiment):** blocked those two domains in `custom-blocklist.txt`. The popup ("Congratulations / gift / redeem VIP") then came back from **rotated** domains (`h5.loklok.site`, `h5-api.hehekang.com`), so those were blocked too, along with the web app's code hosts `js1.dutun.cc` and `js1.meicaizi.com`. That way a new page address still has no code to run. To spot the next rotation, look for a new `h5.*`/`js1.*` domain at the same second as `ohttp-relay-safebrowsing-android...` in the Query Log.
- **Final result:** the popup kept appearing even with every web-page domain blocked, and also during a test block of Loklok's file server `static.ussss.cc`, which was reverted. It's **built into the Loklok app**, triggered by its main server `api.meicaizi.com`, which also serves the videos. **DNS cannot remove it** without breaking Loklok. Only Loklok VIP or another app gets rid of it. This was proven at the user's request: blocking `api.meicaizi.com` made Loklok load nothing at all (it retried every 20 s with no fallback address), so the block was reverted. Video and subtitle servers stay allowed. If Loklok's in-app web pages (VIP purchase, events) break, comment the two lines out again. If the ad persists, it's built into the app or saved on the phone, and DNS can't remove it. Details: `blocklists\ANALYSIS-phone.md` section 8.

### Problem 17 — Ad-block test websites did not show 100%
- **Symptom:** adblock.turtlecute.org, adblock-tester.com, canyoublockit.com and superadblocktest.com, opened in Brave on the phone, showed some tests as failed.
- **Cause:** two different things. (1) Some test domains really did get through: 49 of the 481 tested domains weren't blocked, some because the AdGuard DNS filter allow-lists them on purpose (`@@` rules). (2) Part of every test is **impossible for any DNS blocker**: cosmetic checks, scripts and banners served from the test site's own domain, ads inside a video player, and URL paths (DNS only sees the domain name). turtlecute's own page says a DNS filter "cannot get 100% without a browser extension".
- **Solution:** every tested domain was extracted from the sites' scripts and checked with `check_host`. 19 safe-to-block ad/tracker/miner domains were added to `custom-blocklist.txt` (`$important` for the allow-listed ones). Now 451 of 481 are blocked (94%). The other 30 stay allowed because blocking them breaks things (cookie-consent boxes, Facebook/Instagram/YouTube, push notifications, e-mail and shop links). For the cosmetic/script part, set Brave Shields to **Aggressive**. Full table: `blocklists\ADBLOCK-TEST-REVIEW.md`.

### Problem 18 — The phone still bypasses AdGuard for part of its lookups (router IPv6 DNS)
- **Symptom:** after Problem 17, the ad-block tests still showed failures. In the second run (04:30), every domain on the custom list showed as blocked in the Query Log, but **318 of the 451 blocked test domains never reached AdGuard Home at all** (e.g. `pagead2.googlesyndication.com`, `connect.facebook.net`, `www.google-analytics.com`).
- **Cause:** the ISP router sends IPv6 router advertisements that name **itself (`fe80::1`) as an IPv6 DNS server**. The phone's static "DNS 1" only replaces the IPv4 DNS. Android still uses the router's IPv6 DNS as well, and its resolver spreads lookups across all its DNS servers. Proof that this server doesn't filter, tested from this PC (which gets the same announcement):

  | Domain | Router `fe80::1` answers | AdGuard answers |
  |---|---|---|
  | `pagead2.googlesyndication.com` | real Google ad server address | `::` (blocked) |
  | `connect.facebook.net` | real Facebook address | `::` (blocked) |
  | `www.google-analytics.com` | real Google address | `::` (blocked) |

  Some of the 318 were also stopped earlier by Brave Shields, which blocks inside the browser so no lookup is made. The log can't tell those two cases apart. A test item that **failed** and never appears in the Query Log went through the router's DNS.
- **Solution (needs a change on the router or the phone, not done automatically):**
  1. **Router (best, covers every device):** in the ISP router settings, either turn off IPv6 on the LAN, or turn off its IPv6 DNS / RDNSS announcement. If the router lets you set the IPv4 DHCP DNS too, set it to `192.168.1.10` (section 3).
     **Tried 2026-12-13: on this ISP router, RA turns itself back on**, probably because the ISP manages the router remotely. Alternative: if the RA or DHCPv6 page has a **DNS server** field, put in this PC's IPv6 *link-local* address `fe80::aaaa:bbbb:cccc:dddd`. AdGuard Home listens on IPv6 (`[::]:53`) and was tested answering on that address. Don't use the PC's `2001:…` address: the ISP changes that prefix (it changed from `2001:db8:1::` to `2001:db8:2::` on 2026-12-13). If the PC's network adapter is replaced or Windows is reinstalled, the link-local address changes; check it with `ipconfig` (*Link-local IPv6 Address*).
  2. **Phone only, no router change:** install **Tailscale** on the phone and add this PC (`100.64.0.10`) as the Tailscale DNS nameserver with *Override local DNS* on (section 3, "Over Tailscale"). Tailscale captures **all** of the phone's DNS, IPv4 and IPv6, and sends it to AdGuard Home. The phone then appears in the Query Log under its Tailscale address.
  3. Not recommended: Android **Private DNS** needs AdGuard Home set up with encryption, a real domain and a valid certificate. Setting it to a public provider instead (e.g. `dns.adguard-dns.com`) would skip this server, the custom list and the Query Log.

### Problem 19 — Blocked sites still open on some devices, and on the extra access point
- **Symptom (2026-12-13):** after the router was pointed at AdGuard Home, blocked sites sometimes still opened on devices on the main Wi-Fi (the home SSID), and always opened through the extra access point.
- **Found:** since 12:49, 8 devices use AdGuard Home, so the router change worked. But the router hands out **two** DNS servers: `192.168.1.10` (AdGuard Home) **and `94.140.14.14`** (AdGuard's *public* DNS), plus its own IPv6 DNS `fe80::1` (Problem 18). Devices switch between them freely, so part of their lookups skip this server. Tested from this PC:

  | Domain (blocked here) | AdGuard Home | `94.140.14.14` | Router `fe80::1` |
  |---|---|---|---|
  | `chatgpt.com` (Blocked services) | blocked | **allowed** | **allowed** |
  | `taxssp.com` (custom list) | blocked | blocked | blocked |
  | `doubleclick.net` (ads) | blocked | blocked | **allowed** |

  The public AdGuard DNS blocks common ads but knows nothing about this server's **Blocked services**, custom list or SafeSearch settings.
- **Also found:** Shopee, Lazada, Temu and Shein are **no longer** in Blocked services; the list was changed in the admin panel (AI services were added). `shopee.ph` and `temu.com` are therefore allowed on purpose by the current settings, not leaking.
- **Access point:** if a device on the access point gets an address outside `192.168.1.x`, the AP is in router mode and hands out its **own** DNS, which never reaches AdGuard Home. Fix: set the AP to bridge/access-point mode, or set the DNS in the AP's own DHCP settings to `192.168.1.10` only.
- **Solution (router/AP settings, done by the network owner):**
  1. In the main router's DHCP settings, set **only** `192.168.1.10` as DNS. Delete the secondary `94.140.14.14`.
  2. Turn off the router's IPv6 DNS / RDNSS, or IPv6 on the LAN (Problem 18).
  3. Fix the access point as above.
  4. On each device, reconnect to Wi-Fi so it picks up the new DNS. Also turn off browser "secure DNS", Android Private DNS and iCloud Private Relay, which bypass any local DNS.
- **Trade-off:** with only one DNS server, **the whole network loses internet names whenever this PC is off, asleep or restarting**. The secondary DNS was added on purpose as this fallback (confirmed by the network owner). The catch: phones, tablets and Macs don't treat a second DNS as "use only if the first is down". They spread lookups across both, so filtering is only partial. Ways to keep a fallback without the leak are in **Keeping a fallback** below. Keep the PC on and set it never to sleep, or run AdGuard Home on an always-on device.

- **Update 20:04:** the router now hands out IPv4 `192.168.1.10` + `94.140.14.14` and IPv6 `fe80::aaaa:bbbb:cccc:dddd` (this PC) + `2a10:50c0::ad1:ff`. The router's own `fe80::1` is gone. Every AI-site lookup that reached this server from any device was blocked (FilteredBlockedService). A device that still opens a blocked site, **with no entry in the Query Log**, didn't ask this server. Usual reasons: it used the fallback (which doesn't know Blocked services), its browser or app still had the old address cached or a connection open, it uses browser "secure DNS" / Private DNS / iCloud Private Relay / a VPN, or it's on the access point.
- **Note:** the *Claude* blocked service also blocks `api.anthropic.com`, which Claude Code on this PC needs. It keeps working only through the fallback DNS.

#### Keeping a fallback
| Option | Filtering | Fallback | Notes |
|---|---|---|---|
| Keep `94.140.14.14` as second DNS (current) | Partial: ads mostly blocked, Blocked services / custom list / SafeSearch only sometimes | Yes | Simple, but devices bypass this server part of the time |
| Second DNS `94.140.14.15` (AdGuard *Family*) instead of `.14`. IPv6 equivalent: `2a10:50c0::bad1:ff` (`2a10:50c0::ad1:ff` is the IPv6 of the plain `.14`). Both tested from this network 2026-12-13 | Partial, but closer: ads, adult sites and forced SafeSearch also on the fallback. Blocked services / custom list still only sometimes | Yes | Good fit when this PC is not always on |
| Only `192.168.1.10` | Full | No | Keep the PC always on and never sleeping. The service starts with Windows but is **not** set to restart after a crash; that needs admin: `sc.exe failure AdGuardHome reset= 86400 actions= restart/5000/restart/5000/restart/5000` |
| **Second AdGuard Home** on another always-on device (old PC, Raspberry Pi), set as second DNS | Full on both | Yes | Copy the settings with `adguardhome-sync` or by copying `AdGuardHome.yaml`. Best of both |

---

## 10. Custom blocklist and query-log analysis

### The custom list
`D:\AdGuard\blocklists\custom-blocklist.txt` is loaded into AdGuard Home as a normal blocklist named **"Custom Blocklist (this network)"** (Filters → DNS blocklists). It holds domains found by analysing real traffic and ad-block test sites that the public lists missed. Currently it has 35 rules (including one `@@` exception); each has a `!` comment explaining it, and the details are in `blocklists\ANALYSIS-phone.md`, `PROCESSED-REVIEW.md` and `ADBLOCK-TEST-REVIEW.md`.

**To add a domain:**
1. Open `custom-blocklist.txt` in Notepad. No admin rights are needed; this folder is not locked.
2. Add a line such as `||badadnetwork.com^`. This blocks the domain **and all its subdomains**. Add a `! comment` line above it saying why.
3. Save, then in the admin panel go to **Filters → DNS blocklists → Check for updates**. Otherwise AdGuard Home picks up the change automatically within 24 h.

**To unblock a domain from it:** delete the line, or put `!` in front of it, then click *Check for updates*.

**Quick one-off blocks** can also go in **Filters → Custom filtering rules** in the admin panel, which takes effect instantly. The file is better for keeping a documented, reusable list.

How AdGuard Home is allowed to read this file: the `safe_fs_patterns` entry `D:\AdGuard\blocklists\*.txt` in `AdGuardHome.yaml` (Problem 12). Any other `.txt` list you put in that folder can be added the same way (Filters → DNS blocklists → Add blocklist → *Add a custom list* → enter the full file path).

### Review of all allowed ("Processed") domains
`blocklists\PROCESSED-REVIEW.md` lists all 164 domains that were allowed, grouped by app, with what each one is and why it stays allowed or was blocked. Result: 20 are now blocked, `cdn.mreceix.com` (an ad image server) was added, and the remaining 143 are needed by the phone or its apps.

### Ad-block test sites
`blocklists\ADBLOCK-TEST-REVIEW.md` checks every domain used by four ad-block test sites (Problem 17): 19 were added to the custom list, 30 stay allowed with the reason for each, and it explains which test items no DNS blocker can pass.

### Finding ads that still get through, for any device
1. Use the device normally for a while, especially the apps that show ads.
2. Run:
   ```powershell
   python D:\AdGuard\scripts\analyze-client.py <device-IP>
   ```
   It prints totals, the most-blocked domains, and every **allowed** domain with its first-seen time, count and CNAME. Domains with ad-like names are marked `<- check`.
3. For each suspicious domain, check the four things used in the analysis:
   - Does it appear only while ads show?
   - Does its name contain ad terms?
   - Does it have no public website?
   - Is it on stricter lists?

   The admin panel's **Query Log** (filter by the client) shows the same data with timestamps.
4. Add confirmed ad domains to `custom-blocklist.txt`. **Don't** add the app's own content domains, login domains (`graph.facebook.com`, `i.instagram.com`) or Firebase/Google Play domains, or the apps will break.

### Ads that force-open other apps (TikTok Shop, Shopee, …)
See Problem 15. In short: AdGuard Home removes the ad networks and click-tracking links behind these redirects, but cannot stop one Android app from launching another. Turn off **Open supported links** for TikTok, Shopee and Lazada on the phone (Settings → Apps → *app* → Set as default) to stop the jumps completely.

**Blocked services** (Filters → Blocked services) currently blocks Shopee, Lazada, Temu, Shein, AliExpress, Amazon, eBay, Mercado Libre, Xiaohongshu, Coolapk and several betting sites for **all** devices. This was set in the admin panel after setup. Untick a service there if you want to use it again.

---

## 11. Running on Linux (and macOS / Docker)

Sections 1–10 describe the **Windows** install on this PC. AdGuard Home itself is the same program on every OS. Everything set in the **admin panel** carries over unchanged: upstream DNS, blocklists, browsing security, Blocked services, custom rules. What differs is installing, running and firewalling it. Commands below are for Debian/Ubuntu/Raspberry Pi OS; Fedora/RHEL notes are inline.

### 11.1 Requirements
- 64-bit x86 → `linux_amd64`. Raspberry Pi 3/4/5 with 64-bit OS → `linux_arm64`. 32-bit Raspberry Pi OS → `linux_armv7`. Check with `uname -m` (`x86_64`, `aarch64` or `armv7l`).
- A **fixed LAN IP** for the machine, either a DHCP reservation in the router (recommended) or a static IP via NetworkManager/netplan.
- `sudo` rights.

### 11.2 Download and verify
```bash
VER=v1.0.2          # newest: https://github.com/AdguardTeam/AdGuardHome/releases
ARCH=amd64          # or arm64 / armv7
cd /tmp
curl -sLO https://github.com/AdguardTeam/AdGuardHome/releases/download/$VER/AdGuardHome_linux_$ARCH.tar.gz
curl -sLO https://github.com/AdguardTeam/AdGuardHome/releases/download/$VER/checksums.txt
grep "AdGuardHome_linux_$ARCH.tar.gz" checksums.txt | sha256sum -c -    # must print: OK
sudo tar -C /opt -xzf AdGuardHome_linux_$ARCH.tar.gz                    # -> /opt/AdGuardHome/
```
(AdGuard also provides a one-line installer that does the same: `curl -s -S -L https://raw.githubusercontent.com/AdguardTeam/AdGuardHome/master/scripts/install.sh | sh -s -- -v`. Read a script before piping it into a shell.)

### 11.3 Free port 53 — the most common Linux problem
Ubuntu, Debian 12+, Fedora and others run **systemd-resolved**, which already listens on `127.0.0.53:53`. AdGuard Home then fails to start with `bind: address already in use`. Check:
```bash
sudo ss -tulpn | grep ':53 '        # if you see systemd-resolve, apply the fix below
```
Fix (from AdGuard's official docs). This keeps systemd-resolved running but turns off its port-53 listener, and makes the machine itself use AdGuard Home:
```bash
sudo mkdir -p /etc/systemd/resolved.conf.d
sudo tee /etc/systemd/resolved.conf.d/adguardhome.conf >/dev/null <<'CONF'
[Resolve]
DNS=127.0.0.1
DNSStubListener=no
CONF
sudo mv /etc/resolv.conf /etc/resolv.conf.backup
sudo ln -s /run/systemd/resolve/resolv.conf /etc/resolv.conf
sudo systemctl reload-or-restart systemd-resolved
```
Other things that can hold port 53: `dnsmasq` (`sudo systemctl disable --now dnsmasq`), libvirt's dnsmasq (binds only to `virbr0`, usually fine), and Pi-hole. Port 80 may be taken by Apache/nginx; if so, pick another web port (e.g. 8080) in the wizard.

### 11.4 Install as a service and run the wizard
```bash
cd /opt/AdGuardHome
sudo ./AdGuardHome -s install       # creates and starts the systemd service "AdGuardHome"
```
Open `http://<machine-ip>:3000` and complete the wizard: web interface on all interfaces port 80, DNS on all interfaces port 53, then create the admin user.

**About permissions (differs from Windows Problem 3):** on Linux the service runs as `root`, and AdGuard Home makes its directory owner-only (`0700` folders, `0600` files). Nothing gets locked the way `D:\AdGuard` did, and no subfolder layout is needed. Just use `sudo` to edit files in `/opt/AdGuardHome`.

### 11.5 Apply this setup's settings
**Option A — in the admin panel (recommended for a fresh server):**
- **Settings → DNS settings:** upstreams, fallback, bootstrap, *Load-balancing*, DNSSEC and optimistic cache exactly as in [section 6](#6-upstream-dns-configuration).
- **Filters → DNS blocklists → Add blocklist → Choose from the list:** tick the 30 lists from [section 5](#5-blocklists-installed).
- **Settings → General settings:** tick *Use AdGuard browsing security web service*.
- **Custom list:** copy `blocklists/custom-blocklist.txt` to `/opt/AdGuardHome/userfilters/`, a folder AdGuard Home allows by default (`<workdir>/userfilters/*`), so no `safe_fs_patterns` edit is needed. Then use *Add a custom list* with the path `/opt/AdGuardHome/userfilters/custom-blocklist.txt`.
  ```bash
  sudo mkdir -p /opt/AdGuardHome/userfilters
  sudo cp blocklists/custom-blocklist.txt /opt/AdGuardHome/userfilters/
  ```

**Option B — copy the Windows config (moving the server):** `AdGuardHome.yaml` is the same format on every OS, and it is not in git, so copy it from the Windows PC (`D:\AdGuard\AdGuardHome\AdGuardHome.yaml`, needs admin).
```bash
sudo systemctl stop AdGuardHome
sudo cp AdGuardHome.yaml /opt/AdGuardHome/AdGuardHome.yaml
sudo nano /opt/AdGuardHome/AdGuardHome.yaml
```
Make two edits: under `filtering.safe_fs_patterns`, replace the `D:\...` entries with `- /opt/AdGuardHome/userfilters/*`. Under `filters:`, change the custom list's `url:` from `D:\AdGuard\blocklists\custom-blocklist.txt` to `/opt/AdGuardHome/userfilters/custom-blocklist.txt`. Copy the list file as in option A, then `sudo systemctl start AdGuardHome`. The admin login stays the same.

### 11.6 Firewall
Ubuntu/Debian with **ufw** (adjust `192.168.0.0/16` to your LAN range; add `100.64.0.0/10` for Tailscale):
```bash
sudo ufw allow from 192.168.0.0/16 to any port 53
sudo ufw allow from 192.168.0.0/16 to any port 80 proto tcp
sudo ufw status
```
Fedora/RHEL with **firewalld**:
```bash
sudo firewall-cmd --permanent --add-service=dns --add-service=http
sudo firewall-cmd --reload
```
If neither is active (`sudo ufw status` → inactive, `firewall-cmd` not found), nothing is blocking and no rule is needed.

### 11.7 Starting and stopping (replaces the .bat scripts)
```bash
sudo systemctl start AdGuardHome
sudo systemctl stop AdGuardHome
sudo systemctl restart AdGuardHome
systemctl status AdGuardHome            # running? since when?
sudo systemctl disable AdGuardHome      # don't start at boot (enable = start at boot again)

# AdGuard Home's own equivalents
sudo /opt/AdGuardHome/AdGuardHome -s start|stop|restart|status

# Logs (unlike Windows, the Linux service logs to the system journal)
sudo journalctl -u AdGuardHome -f       # follow live
sudo journalctl -u AdGuardHome --since "1 hour ago"
```
Quick test, the same as `status-adguard.bat`:
```bash
dig @127.0.0.1 doubleclick.net +short   # -> 0.0.0.0   (dig is in dnsutils / bind-utils)
dig @127.0.0.1 example.com +short       # -> a real IP
```
Use `dig` or add a trailing dot in `nslookup doubleclick.net. 127.0.0.1` to avoid the search-domain mix-up from Problem 13.

### 11.8 Query-log analysis on Linux
`scripts/analyze-client.py` works with Python 3 unchanged; just point it at your credentials file, because its default path is the Windows one:
```bash
python3 scripts/analyze-client.py 192.168.1.50 --creds ~/admin-credentials.txt
# or: --password 'yourpassword'   (lands in shell history — prefer --creds)
# remote server: --server http://192.168.1.10
```

### 11.9 Extra on Linux: AdGuard Home's DHCP server
Unlike Windows, AdGuard Home's built-in **DHCP server works on Linux** (Settings → DHCP settings). Every device that joins the network then gets AdGuard Home as its DNS automatically. **Only one DHCP server may run on a network**, so the router's DHCP must be switched off first; otherwise devices get random settings. The Linux machine also needs a static IP, and when it is off, new devices can't get an address at all.

### 11.10 Updating and uninstalling
- **Update:** the dashboard's *Update now* button works the same as on Windows.
- **Uninstall:**
  ```bash
  sudo /opt/AdGuardHome/AdGuardHome -s uninstall
  sudo rm -rf /opt/AdGuardHome
  # undo the port-53 fix:
  sudo rm /etc/systemd/resolved.conf.d/adguardhome.conf
  sudo rm /etc/resolv.conf && sudo mv /etc/resolv.conf.backup /etc/resolv.conf
  sudo systemctl restart systemd-resolved
  ```
  Point the router and devices back to automatic DNS first.

### 11.11 macOS
- Download `AdGuardHome_darwin_amd64.zip` (Intel) or `AdGuardHome_darwin_arm64.zip` (Apple Silicon), unzip it to e.g. `/Applications/AdGuardHome`, and run `sudo ./AdGuardHome -s install`. This creates a **launchd** service that starts at boot.
- Start/stop with `sudo ./AdGuardHome -s start|stop|restart|status`.
- Port 53 is normally free on macOS; no resolver fix is needed.
- If macOS asks whether AdGuardHome may accept incoming connections, click **Allow**, or the firewall blocks other devices (the same idea as Problem 7).
- The settings in 11.5 and the analysis script in 11.8 apply as-is.

### 11.12 Docker (any OS)
```bash
docker run -d --name adguardhome --restart unless-stopped \
  -v "$PWD/adguard/work:/opt/adguardhome/work" \
  -v "$PWD/adguard/conf:/opt/adguardhome/conf" \
  -p 53:53/tcp -p 53:53/udp -p 80:80/tcp -p 3000:3000/tcp \
  adguard/adguardhome
```
- The wizard runs on port 3000 as usual. The config ends up in `adguard/conf/AdGuardHome.yaml`.
- Put the custom list in `adguard/work/userfilters/`. Inside the container its path is `/opt/adguardhome/work/userfilters/custom-blocklist.txt`.
- Start/stop with `docker start|stop|restart adguardhome`; view logs with `docker logs -f adguardhome`.
- The **port-53 fix in 11.3 still applies** on the host.

### 11.13 What from this repo applies where

| Item | Windows | Linux | macOS | Docker |
|---|---|---|---|---|
| Admin-panel settings (sections 5, 6, 10) | o | o | o | o |
| `blocklists/custom-blocklist.txt` | o | o (in `userfilters/`) | o | o |
| `scripts/analyze-client.py` | o | o (`--creds`) | o (`--creds`) | o |
| `scripts/*.bat`, `firewall-rules.ps1` | o | - use 11.6–11.7 | - | - |
| Problems 1–3, 7, 9 (UAC, folder lock, Windows Firewall) | o | n/a | n/a | n/a |
| Problems 4–6, 8, 10–15 | o | o | o | o |
| Built-in DHCP server | - | o | limited (check AdGuard's docs for your version) | o (host network mode only) |
