#!/bin/bash
# DPR Drishti on an Ubuntu VM (Oracle Always Free or any VPS). Run once:  bash oracle-setup.sh
# Optional: DOMAIN=your.duckdns.org bash oracle-setup.sh   (gets automatic HTTPS via Caddy)
set -e
sudo apt-get update
sudo apt-get install -y python3-venv python3-pip git tesseract-ocr libgl1 libglib2.0-0
[ -d ~/dpr-drishti ] || git clone https://github.com/Arya202004/dpr-drishti.git ~/dpr-drishti
cd ~/dpr-drishti && git pull
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
mkdir -p store
[ -f ~/dpr-drishti.env ] || { echo "GEMINI_API_KEY=" > ~/dpr-drishti.env; echo ">> Put your key in ~/dpr-drishti.env, then: sudo systemctl restart dpr-drishti"; }
# Server secret: signs sign-in tokens and keys the audit-log chain. Generated once, kept in the (private) env file.
grep -q '^DRISHTI_SECRET=' ~/dpr-drishti.env || echo "DRISHTI_SECRET=$(python3 -c 'import secrets;print(secrets.token_hex(32))')" >> ~/dpr-drishti.env
# Privacy and quota defaults (documented in docs/SECURITY.md and docs/OPERATIONS.md); edit to change.
grep -q '^AI_SEND_IMAGES=' ~/dpr-drishti.env || echo "AI_SEND_IMAGES=0" >> ~/dpr-drishti.env
grep -q '^AI_CALLS_PER_RUN=' ~/dpr-drishti.env || echo "AI_CALLS_PER_RUN=12" >> ~/dpr-drishti.env
chmod 600 ~/dpr-drishti.env
sudo tee /etc/systemd/system/dpr-drishti.service >/dev/null <<EOF
[Unit]
Description=DPR Drishti
After=network.target
[Service]
User=$USER
WorkingDirectory=$HOME/dpr-drishti
EnvironmentFile=$HOME/dpr-drishti.env
Environment=PORT=8080
ExecStart=$HOME/dpr-drishti/.venv/bin/gunicorn -w 1 --threads 8 -t 300 --keep-alive 75 --graceful-timeout 30 -b 0.0.0.0:8080 server.app:app
Restart=always
[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now dpr-drishti
# open the OS firewall (Oracle images block ports by default); also open 80/443/8080 in the VCN security list
sudo iptables -I INPUT -p tcp -m multiport --dports 80,443,8080 -j ACCEPT || true
# Cited page images (WebP) and spreadsheet views are prepared once, in a separate process, so no request waits for pdfium or a
# workbook. Needs the NHAI documents in ~/nh753b (see docs/OPERATIONS.md); the service also starts it in the background.
if [ -d "$HOME/nh753b" ]; then .venv/bin/python -m server.prepare || true; fi
if [ -n "$DOMAIN" ]; then
  sudo apt-get install -y caddy
  # deploy/Caddyfile: hashed static files with pre-compressed copies and immutable caching, zstd/gzip for the rest, proxy to gunicorn
  sed -e "s#__DOMAIN__#$DOMAIN#" -e "s#__ROOT__#$HOME/dpr-drishti#" deploy/Caddyfile | sudo tee /etc/caddy/Caddyfile >/dev/null
  sudo caddy validate --config /etc/caddy/Caddyfile && sudo systemctl restart caddy
fi
echo "Done. Health check: curl localhost:8080/api/health"
