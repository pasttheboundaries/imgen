# imgen

Private (family) Flask service that generates AI images via the **OpenAI Images API**
(pay-as-you-go), with a shared gallery, authentication delegated to **krigo_auth**, and
an admin panel for service-wide cost/key protection.

## Features

- Generate images from a prompt — choose **model**, **size**, **quality**, and **n** (variants).
- **Live cost estimate** before generating (static per-image price table).
- **Shared gallery** (all users see all images), with per-image **download / rename / note /
  delete (with confirm)**. Each image shows its author.
- **krigo_auth** integration: identity (`sub`) + per-service `role` from `/auth/validate`.
- **Admin panel** (krigo_auth role `admin` for this service):
  - daily image limit (default 10; unit = images = sum of `n`),
  - block / unblock the whole service (API-key protection),
  - model whitelist (restrict which models users may pick),
  - per-user login & generation overview,
  - delete any image.
- Passes the authenticated user's email to OpenAI as the `user` parameter (abuse/audit).
- Content `moderation` defaults to `auto` (family-safe).

Inpainting / image editing (`/v1/images/edits` + browser mask editor) is **Phase 2**.

## Layout

```
app/
  __init__.py        # app factory
  config.py          # env-driven config (+ ~/.imgen.env secrets file)
  auth.py            # krigo_auth integration: Author, current_author, require_author/admin
  models.py          # User, Generation, Image, ServiceSettings
  services/
    openai_images.py # OpenAI Images API client
    pricing.py       # per-image price table + cost estimate
    limits.py        # blocked / whitelist / daily-limit enforcement
  gallery/           # shared gallery + generation + image actions
  admin/             # admin panel
wsgi.py              # gunicorn / mod_wsgi entrypoint (port 5614)
```

## Local development

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env          # DEV_NO_AUTH=1 injects a fixed admin author
# put your key in ~/.imgen.env :  OPENAI_API_KEY=sk-...
.venv/bin/python wsgi.py      # http://127.0.0.1:5614
```

With `DEV_NO_AUTH=1` the app runs without krigo_auth (a fixed `dev@imgen.local` admin).
A real `OPENAI_API_KEY` is only needed to actually generate images.

### Tests

```bash
.venv/bin/python -m pytest test/
```

Tests mock the OpenAI client (no spend) and cover cost estimation, daily-limit (sum of n)
enforcement, the model whitelist, and auth gating (admin vs non-admin).

## krigo_auth setup (one-time, on the auth host)

```bash
python ~/projects/krigo_auth/manage.py add_service imgen
python ~/projects/krigo_auth/manage.py grant <email> imgen admin
```

`KRIGO_AUTH_SERVICE` must equal the registered service name (`imgen`).

## Notes / caveats

- **Cost**: OpenAI bills gpt-image by tokens; the per-image table in `services/pricing.py`
  is the documented effective price and may differ a few percent. Confirm against the live
  pricing page and keep the table in sync; whitelisted models must have a price entry.
- **Storage**: images are PNGs under `data/media/`; deletes remove the file too.
- **Port 5614** (see `krigo/registry/krigo_services.py`). Never bind `0.0.0.0`; serve behind
  the reverse proxy on the VPS.
