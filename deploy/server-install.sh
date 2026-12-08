#!/bin/bash
# Idempotent installer. Run on the server as: sudo bash server-install.sh /path/to/release.tar.gz
# Touches only: user/dir "neuintern", /opt/neuintern, /etc/neuintern, MySQL db+user "neuintern"
# (and a throwaway "neuintern_migcheck"), systemd units neuintern*, /var/backups/neuintern.
set -euo pipefail
TARBALL="${1:?usage: server-install.sh release.tar.gz}"
APP=/opt/neuintern
ENVF=/etc/neuintern/neuintern.env
PORT=8001
REL="$APP/releases/$(date +%Y%m%d%H%M%S)"

id neuintern >/dev/null 2>&1 || useradd --system --home "$APP" --shell /usr/sbin/nologin neuintern
mkdir -p "$APP/releases" /etc/neuintern
mkdir -p "$REL" && tar -xzf "$TARBALL" -C "$REL"

[ -d "$APP/venv" ] || python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q --upgrade pip
"$APP/venv/bin/pip" install -q -r "$REL/backend/requirements.txt"

# ---- database + secrets (first run only) ----
if [ ! -f "$ENVF" ]; then
  DBPW=$(openssl rand -hex 16)
  mysql <<SQL
CREATE DATABASE IF NOT EXISTS neuintern CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'neuintern'@'127.0.0.1' IDENTIFIED BY '$DBPW';
ALTER USER 'neuintern'@'127.0.0.1' IDENTIFIED BY '$DBPW';
GRANT ALL PRIVILEGES ON neuintern.* TO 'neuintern'@'127.0.0.1';
GRANT ALL PRIVILEGES ON neuintern_migcheck.* TO 'neuintern'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
  umask 077
  cat > "$ENVF" <<ENV
ENVIRONMENT=production
JWT_SECRET=$(openssl rand -hex 32)
DATABASE_URL=mysql+pymysql://neuintern:$DBPW@127.0.0.1:3306/neuintern?charset=utf8mb4
CORS_ORIGIN=https://neuintern.in
FRONTEND_URL=https://neuintern.in
API_PUBLIC_URL=https://api.neuintern.in
ADMIN_PASSWORD=$(openssl rand -base64 18 | tr -d '/+=')
UPLOAD_STORAGE=database
SCHEDULER_ENABLED=true
REMINDERS_ENABLED=false
SMTP_HOST=
SMTP_USER=
SMTP_PASSWORD=
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=
ENV
  chown root:neuintern "$ENVF"; chmod 640 "$ENVF"
fi
chown -R neuintern:neuintern "$REL"

run_app() { sudo -u neuintern bash -c "set -a; . $ENVF; set +a; cd $REL/backend; $1"; }

# ---- migration dry run on a throwaway MySQL database ----
mysql -e "DROP DATABASE IF EXISTS neuintern_migcheck; CREATE DATABASE neuintern_migcheck CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -e "GRANT ALL PRIVILEGES ON neuintern_migcheck.* TO 'neuintern'@'127.0.0.1'; FLUSH PRIVILEGES;" || true
run_app "DATABASE_URL=\"\${DATABASE_URL/3306\/neuintern?/3306\/neuintern_migcheck?}\" $APP/venv/bin/alembic upgrade head"
mysql -e "DROP DATABASE neuintern_migcheck;"
echo "== migration dry run OK =="

# ---- real migrations ----
run_app "$APP/venv/bin/alembic upgrade head"

# ---- switch release, units ----
ln -sfn "$REL" "$APP/current"
install -m 755 "$REL/deploy/backup.sh" "$APP/backup.sh"
for u in neuintern.service neuintern-backup.service neuintern-backup.timer; do
  install -m 644 "$REL/deploy/$u" /etc/systemd/system/$u
done
systemctl daemon-reload
systemctl enable --now neuintern.service neuintern-backup.timer
systemctl restart neuintern.service

for i in $(seq 1 30); do
  curl -fsS "http://127.0.0.1:$PORT/api/health" && echo && break
  sleep 1
  [ "$i" = 30 ] && { journalctl -u neuintern -n 40 --no-pager; exit 1; }
done
run_app "$APP/venv/bin/python -m app.deploy_check" || true
echo "== install finished: $REL =="
