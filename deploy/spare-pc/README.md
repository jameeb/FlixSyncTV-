# FlixSyncTV on a spare PC

One site (FlixSyncTV + CreatorOne Studios at /studios), CPU only, data kept in Docker volumes.
Running the installer again updates the code and keeps your data and secrets.

- Linux (Ubuntu 24.04 tested): `curl -fsSL https://raw.githubusercontent.com/jameeb/FlixSyncTV-/ecosystem-arch-dec21/deploy/spare-pc/install-linux.sh | sudo bash`
- Windows 10/11 (not yet tested on Windows): PowerShell as Administrator,
  `irm https://raw.githubusercontent.com/jameeb/FlixSyncTV-/ecosystem-arch-dec21/deploy/spare-pc/install-windows.ps1 | iex`

The site answers on port 8080 of the PC. To put it on flixsynctv.com without changing the router,
create a free Cloudflare Tunnel pointing at http://localhost:8080 and run the Linux installer again with
`CF_TUNNEL_TOKEN=<token>`; then flixsynctv.com's nameservers at GoDaddy move to Cloudflare.
Coolify is the other option: deploy `deploy/flixsynctv/docker-compose.coolify.yml` from Coolify on the same PC.
