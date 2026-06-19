# imgen — deployment runbook (imgen.krigo.pl)

Target: OVH VPS `147.135.210.125`, Apache2 + mod_wsgi, **SQLite**, behind Cloudflare.
Pattern follows the krigo conventions (`wsgi_app_setup.md`, `wsgi_git_deploy.md`,
`app_files_location.md`, `cf-certs.md`) and mirrors filmmed, minus Postgres/WeasyPrint.

> **Who runs what.** Every command here needs `sudo` and/or the GitHub SSH key.
> On this VPS the key is on **`ubuntu`** and sudo belongs to `ubuntu`/`apeinsuit`.
> Run all of this as that human user — Claude Code (`claude`) has no sudo and is
> forbidden from touching system files, so it cannot execute these steps.
>
> Layout (krigo convention):
> - code  → `/opt/imgen`                (git checkout, owned `imgen:imgen`, group-writable)
> - data  → `/var/opt/imgen/data`       (SQLite db + generated images; owned `imgen:imgen`)
> - config→ `/etc/krigo/imgen/secrets.env`  (640 `imgen:imgen`)
> - vhost → `/etc/apache2/sites-available/imgen.krigo.pl.conf`

App is `APP=imgen`. Registered in the krigo registry: port 5614, UID 5614 (the port
is nominal — mod_wsgi serves the app on :443; nothing binds 5614).

---

## 0. Preflight

```bash
apache2ctl -M | grep -E 'wsgi|proxy|ssl'      # mod_wsgi, mod_proxy, mod_ssl present?
id ubuntu                                      # confirm you are an admin user
```

If mod_wsgi is missing: `sudo apt-get install -y libapache2-mod-wsgi-py3`.

## 1. System user + groups

```bash
sudo useradd --system --no-create-home --shell /usr/sbin/nologin imgen
sudo usermod -aG imgen ubuntu          # ubuntu manages /opt/imgen via the group
sudo usermod -aG imgen www-data        # Apache must traverse/read the checkout
# Re-login ubuntu (or `newgrp imgen`) so the new group membership applies.
```

## 2. Directories

```bash
sudo install -d -o imgen -g imgen -m 750 /opt/imgen
sudo install -d -o imgen -g imgen -m 750 /var/opt/imgen
sudo install -d -o imgen -g imgen -m 750 /var/opt/imgen/data
sudo install -d -o imgen -g imgen -m 750 /var/opt/imgen/data/media
sudo install -d -o imgen -g imgen -m 750 /etc/krigo/imgen
```

## 3. Code — git checkout + venv (run as `ubuntu`)

```bash
# /opt is root-owned and the SSH key is on ubuntu, so clone into a dir ubuntu can
# write, then re-own to imgen (see knowledge/wsgi_git_deploy.md).
sudo rm -rf /opt/imgen && sudo install -d -o ubuntu -g imgen /opt/imgen
git clone ssh://git@github.com/pasttheboundaries/imgen.git /opt/imgen

python3 -m venv /opt/imgen/.venv            # venv is NOT relocatable — build in place
/opt/imgen/.venv/bin/pip install --upgrade pip
/opt/imgen/.venv/bin/pip install -r /opt/imgen/requirements.txt

sudo chown -R imgen:imgen /opt/imgen
sudo chmod -R g+w /opt/imgen                # group-writable so ubuntu can `git pull`
sudo -u imgen git -C /opt/imgen config core.sharedRepository group
```

## 4. Secrets / env file

```bash
sudo install -m 640 -o imgen -g imgen \
    /opt/imgen/deploy/imgen.env.example /etc/krigo/imgen/secrets.env
sudo -e /etc/krigo/imgen/secrets.env        # fill in:
#   IMGEN_SECRET_KEY = python3 -c "import secrets; print(secrets.token_hex(32))"
#   OPENAI_API_KEY   = your pay-as-you-go OpenAI key
# DATABASE_URL and IMGEN_MEDIA_ROOT already point at /var/opt/imgen/data.
```

`wsgi.py` loads this file before the app imports, so mod_wsgi picks it up with no
extra Apache `SetEnv`.

## 5. Initialize the database (and verify the app imports)

No migrations: the app calls `db.create_all()` on first import, creating the SQLite
tables + the settings singleton under `/var/opt/imgen/data`. Do it once as `imgen`:

```bash
sudo -u imgen bash -c '
  set -a; . /etc/krigo/imgen/secrets.env; set +a
  cd /opt/imgen && .venv/bin/python -c "import wsgi; print(\"app import OK + db created\")"'
ls -l /var/opt/imgen/data/imgen.db          # should now exist, owned imgen:imgen
```

## 6. Apache vhost

```bash
sudo cp /opt/imgen/deploy/imgen.krigo.pl.conf \
        /etc/apache2/sites-available/imgen.krigo.pl.conf
sudo a2enmod ssl proxy proxy_http wsgi
sudo a2ensite imgen.krigo.pl
sudo apache2ctl configtest
sudo systemctl restart apache2          # restart (not reload): group change in step 1
```

If you hit **403 "search permissions ... on a component of the path"**, Apache
(www-data) can't traverse `/opt/imgen` — confirm www-data is in the `imgen` group
(step 1) and the tree is group-readable, then `systemctl restart apache2`.

The vhost expects the CF origin cert at `/etc/ssl/certs/krigo-cf-origin.crt` (+ key).
If absent, install it per `knowledge/cf-certs.md` or switch the vhost to the commented
snakeoil cert + Cloudflare "Full" (non-strict).

## 7. krigo_auth — service + admin grant  (ALREADY DONE — verify only)

You already ran `add_service imgen` and granted your user `admin`. Verify:

```bash
cd /opt/krigo_auth          # krigo_auth deployment dir (adjust if different)
docker cp manage.py krigo_auth:/krigo/manage.py 2>/dev/null || true
docker compose exec krigo_auth python manage.py -d /krigo/data/krigo_auth.db list_services   # imgen listed?
docker exec krigo_auth rm -f /krigo/manage.py 2>/dev/null || true
```

Auth is co-hosted: the vhost proxies `/auth/*` to 5608, so login lives at
`https://imgen.krigo.pl/auth/login` and the `krigo_jwt` cookie is first-party.

## 8. Cloudflare (DNS + TLS)

- DNS: `imgen` A/CNAME → the VPS origin, **proxied** (orange cloud).
- SSL/TLS mode: **Full (strict)** with the origin cert (step 6), or **Full** with snakeoil.

---

## 9. Smoke tests

```bash
curl --max-time 10 -sk  https://127.0.0.1/healthz -H 'Host: imgen.krigo.pl'
#   -> {"status":"ok","version":"x.y.z"}
curl --max-time 10 -skI https://127.0.0.1/        -H 'Host: imgen.krigo.pl'   # 302 -> /auth/login (gated)
```

Then in a browser via Cloudflare:
- `https://imgen.krigo.pl/` → redirects to login; after login the gallery loads.
- `https://imgen.krigo.pl/generate` → generate ONE cheap image (gpt-image-1-mini /
  low / 1024x1024 ≈ $0.005) to validate the live OpenAI call end-to-end; it should
  appear in the gallery with author = your email.
- `https://imgen.krigo.pl/admin/` → admin panel loads (your user is admin); set the
  daily limit / model whitelist; a non-admin user gets 403 here.

## 10. Routine redeploy (after this first one)

```bash
cd /opt/imgen && git pull                         # as ubuntu
.venv/bin/pip install -r requirements.txt         # only if deps changed
touch /opt/imgen/wsgi.py                           # reload just this app's mod_wsgi daemon
```

New DB columns are NOT auto-added by `create_all()` on an existing SQLite file; if a
future change alters the schema, back up `/var/opt/imgen/data/imgen.db` first and
migrate by hand (or drop+recreate in dev).

## 11. Rollback

```bash
sudo a2dissite imgen.krigo.pl && sudo systemctl reload apache2   # disable the site
# data is a single file — keep a copy before risky changes:
sudo -u imgen cp /var/opt/imgen/data/imgen.db /var/opt/imgen/data/imgen.db.bak
```
