#!/bin/bash
# DPR Drishti on an Ubuntu VM that may be SHARED with another service. Run as the service user (not root), from a checkout:
#     bash deploy/oracle-setup.sh                    # defaults below
#     PORT=8081 DOMAIN=drishti.example.org bash deploy/oracle-setup.sh
#
# What it never does: overwrite /etc/caddy/Caddyfile, bind 0.0.0.0, touch another service's unit, directory, env file or port,
# open firewall ports, or start the (slow) preparation of the cited pages. Everything it would have changed on a shared host is
# printed for you to apply. Set DRY_RUN=1 to print the plan and write nothing.
#
# Settings (environment variables):
#   PORT=8081            gunicorn listens on 127.0.0.1:PORT (8081 for this deployment; the other service keeps 8080)
#   APP_DIR=<checkout>   where the code is (default: the directory above this script)
#   SERVICE=dpr-drishti  systemd unit name; an existing unit with that name is NEVER overwritten (the new one is written to
#                        ./$SERVICE.service.new and printed) unless OVERWRITE_UNIT=1
#   ENV_FILE=$HOME/$SERVICE.env   plain KEY=value lines (no quotes, systemd 249 keeps them); created 0600 if missing
#   DATASET_DIR=         folder with the 15 cited source documents (sets DRISHTI_DATASET_DIR); optional
#   PUBLIC_BASE_URL=     public origin for absolute URLs (default https://drishti.3-111-119-33.sslip.io); DRISHTI_TRUST_PROXY=1 is written too (loopback proxy only)
#   STORE_DIR=$APP_DIR/store
#   MEMORY_MAX=1500M     cgroup limit of the unit
#   PREPARE_AT_BOOT=0    DRISHTI_PREPARE in the env file: 0 = prepare by hand first (recommended, see docs/OPERATIONS.md), 1 = the service does it
#   DOMAIN=              host name for the Caddy site block (printed; appended only with APPEND_CADDY=1)
#   CADDYFILE=/etc/caddy/Caddyfile   APPEND_CADDY=0
#   PYTHON=python3       needs 3.10 or newer
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8081}"
APP_DIR="${APP_DIR:-$(cd "$HERE/.." && pwd)}"
SERVICE="${SERVICE:-dpr-drishti}"
ENV_FILE="${ENV_FILE:-$HOME/$SERVICE.env}"
STORE_DIR="${STORE_DIR:-$APP_DIR/store}"
MEMORY_MAX="${MEMORY_MAX:-1500M}"
PREPARE_AT_BOOT="${PREPARE_AT_BOOT:-0}"
CADDYFILE="${CADDYFILE:-/etc/caddy/Caddyfile}"
PYTHON="${PYTHON:-python3}"
DRY_RUN="${DRY_RUN:-0}"
RUN_USER="${USER:-$(id -un)}"

say() { printf '%s\n' "$*"; }
do_() { if [ "$DRY_RUN" = 1 ]; then say "[dry run] $*"; else "$@"; fi; }

# ---- preflight: refuse early, change nothing
case "$PORT" in ''|*[!0-9]*) say "PORT must be a number"; exit 2;; esac
if [ "$PORT" -lt 1024 ] || [ "$PORT" -gt 65535 ]; then say "PORT must be 1024-65535"; exit 2; fi
if [ "$(id -u)" = 0 ]; then say "Run as the service user, not root."; exit 2; fi
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || { say "Python 3.10 or newer is required ($PYTHON is $("$PYTHON" -V 2>&1))."; exit 2; }
[ -f "$APP_DIR/server/app.py" ] || { say "No server/app.py under APP_DIR=$APP_DIR"; exit 2; }
if command -v ss >/dev/null 2>&1 && ss -ltn "sport = :$PORT" 2>/dev/null | grep -q LISTEN; then
  say "Port $PORT is already in use on this host (see: ss -ltnp | grep $PORT). Choose another PORT."; exit 2
fi

# ---- packages: only what this app needs; nothing is removed or upgraded beyond that
if [ "${SKIP_APT:-0}" != 1 ]; then
  do_ sudo apt-get install -y --no-install-recommends python3-venv python3-pip tesseract-ocr libgl1 libglib2.0-0
fi

# ---- virtualenv from requirements.txt (the install source on 3.10; requirements.lock pins Python 3.12 only)
cd "$APP_DIR"
if [ ! -x .venv/bin/python ]; then do_ "$PYTHON" -m venv .venv; fi
do_ .venv/bin/pip install -q -r requirements.txt
do_ mkdir -p "$STORE_DIR"
# first real check on this interpreter: compile everything, then import without starting anything
do_ .venv/bin/python -m compileall -q server
if [ "$DRY_RUN" != 1 ]; then
  DRISHTI_PREPARE=0 DRISHTI_STORE="$STORE_DIR" .venv/bin/python -c "import server.app" && say "import ok (nothing started)"
else say "[dry run] would import server.app with DRISHTI_PREPARE=0"; fi

# ---- environment file: created once, appended to safely (a last line without a newline would glue two settings together)
if [ "$DRY_RUN" != 1 ]; then
  [ -f "$ENV_FILE" ] || { : > "$ENV_FILE"; say "Created $ENV_FILE: put GEMINI_API_KEY=... in it (the review works without a key)."; }
  chmod 600 "$ENV_FILE"
  [ -s "$ENV_FILE" ] && [ -n "$(tail -c1 "$ENV_FILE")" ] && echo >> "$ENV_FILE"
  ensure() { grep -q "^$1=" "$ENV_FILE" || echo "$1=$2" >> "$ENV_FILE"; }
  ensure DRISHTI_SECRET "$("$PYTHON" -c 'import secrets;print(secrets.token_hex(32))')"
  ensure DRISHTI_STORE "$STORE_DIR"
  ensure DRISHTI_PREPARE "$PREPARE_AT_BOOT"
  ensure PUBLIC_BASE_URL "${PUBLIC_BASE_URL:-https://drishti.3-111-119-33.sslip.io}"
  ensure DRISHTI_TRUST_PROXY 1
  ensure AI_SEND_IMAGES 0
  ensure AI_CALLS_PER_RUN 12
  [ -z "${DATASET_DIR:-}" ] || ensure DRISHTI_DATASET_DIR "$DATASET_DIR"
else
  say "[dry run] would create/extend $ENV_FILE (DRISHTI_SECRET, DRISHTI_STORE, DRISHTI_PREPARE=$PREPARE_AT_BOOT, AI_SEND_IMAGES, AI_CALLS_PER_RUN)"
fi

# ---- systemd unit: never overwrite an existing one
UNIT="/etc/systemd/system/$SERVICE.service"
render_unit() {
  sed -e "s#__SERVICE__#$SERVICE#g" -e "s#__USER__#$RUN_USER#g" -e "s#__APP_DIR__#$APP_DIR#g" -e "s#__ENV_FILE__#$ENV_FILE#g" \
      -e "s#__PORT__#$PORT#g" -e "s#__MEMORY_MAX__#$MEMORY_MAX#g" "$HERE/dpr-drishti.service"
}
if [ -e "$UNIT" ] && [ "${OVERWRITE_UNIT:-0}" != 1 ]; then
  [ "$DRY_RUN" = 1 ] || render_unit > "./$SERVICE.service.new"
  say "A unit named $SERVICE already exists: left untouched. The new one is in ./$SERVICE.service.new; compare, then:"
  say "  sudo cp -p $UNIT $UNIT.bak && sudo cp ./$SERVICE.service.new $UNIT && sudo systemctl daemon-reload && sudo systemctl restart $SERVICE"
elif [ "$DRY_RUN" = 1 ]; then
  say "[dry run] would write $UNIT:"; render_unit
else
  render_unit | sudo tee "$UNIT" >/dev/null
  sudo systemctl daemon-reload && sudo systemctl enable --now "$SERVICE"
  say "Service $SERVICE started on 127.0.0.1:$PORT. Check: curl -s 127.0.0.1:$PORT/api/health"
fi

# ---- Caddy: a block to add, never a replacement of the file
if [ -n "${DOMAIN:-}" ]; then
  SNIPPET="$(mktemp)"
  sed -e '/^#/d' -e "s#__DOMAIN__#$DOMAIN#g" -e "s#__PORT__#$PORT#g" "$HERE/Caddyfile" > "$SNIPPET"
  if command -v caddy >/dev/null 2>&1; then
    caddy validate --config "$SNIPPET" --adapter caddyfile >/dev/null 2>&1 && say "The site block validates on its own." || say "caddy could not validate the block on its own (check the output of: caddy validate --config $SNIPPET)."
  else
    say "caddy is not installed here: the block was not validated."
  fi
  if [ "${APPEND_CADDY:-0}" = 1 ] && [ "$DRY_RUN" != 1 ]; then
    if grep -q "^$DOMAIN" "$CADDYFILE"; then say "$CADDYFILE already has a block for $DOMAIN: not appended."; else
      sudo cp -p "$CADDYFILE" "$CADDYFILE.bak-$(date +%Y%m%d%H%M%S)"
      sudo tee -a "$CADDYFILE" < "$SNIPPET" >/dev/null
      if sudo caddy validate --config "$CADDYFILE" --adapter caddyfile; then say "Appended and validated. Apply with: sudo systemctl reload caddy (graceful)"; else
        sudo cp -p "$(ls -t "$CADDYFILE".bak-* | head -1)" "$CADDYFILE"; say "Validation failed: $CADDYFILE restored from the backup."; exit 1
      fi
    fi
  else
    say "--- add this to $CADDYFILE (sudo tee -a), validate, then reload:"; cat "$SNIPPET"; say "--- sudo caddy validate --config $CADDYFILE && sudo systemctl reload caddy"
  fi
  rm -f "$SNIPPET"
fi

# ---- the slow part is yours to start, on purpose
cat <<EOT
Next (not started by this script):
  1. Copy the cited source documents to the server and set DRISHTI_DATASET_DIR in $ENV_FILE (check afterwards: /api/system/status, dataset.found).
  2. Prepare the page images and sheet views before visitors arrive (45-90 minutes on a t3.medium; resumable; keep it low priority):
       cd $APP_DIR && set -a && . $ENV_FILE && set +a
       nohup nice -n 10 .venv/bin/python -m server.prepare > prepare.log 2>&1 &
     If the host stalls: pkill -f server.prepare (it resumes where it stopped).
  3. Verify: ss -ltnp | grep -E ':8080|:$PORT'; curl -s 127.0.0.1:$PORT/api/health
EOT
