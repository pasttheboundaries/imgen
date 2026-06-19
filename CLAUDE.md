# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Status: greenfield

This repo currently contains only `_dev/concept.md` (the spec) and `.idea/`.
There is **no code, no git repo, and no `.venv` yet**. The first tasks are to
init git, create `.venv`, and scaffold the Flask app. Read `_dev/concept.md`
before starting — it is the source of truth for required functionality.

## What this is

A private (family) Flask web service that generates AI images via the **OpenAI
Images API** (pay-as-you-go API key). Note: image generation is OpenAI here by
design — this is the one place where the "default to Claude models" rule does
not apply, because the feature *is* OpenAI image generation. API docs:
https://developers.openai.com/api/docs/guides/images-vision

Core features (see concept for the full list): generate image from prompt,
estimate generation cost, a **shared** gallery (all users see all images), per
image actions (save/delete/download/note/name/rename), and an admin panel
(user list, per-user generation limit default 10, gallery editor, bulk
download).

## Auth: integration with krigo_auth (`~/projects/krigo_auth`)

Authentication is **not** implemented in this app. It delegates to the existing
`krigo_auth` JWT service. Key facts for building imgen:

- Copy `~/projects/krigo_auth/utilities/auth.py` into this app and use the
  `login_required` decorator. Plain-WSGI validate URL: `http://127.0.0.1:5608/auth/validate`.
- This app must be **registered as a service** in krigo_auth (`manage.py
  add_service <name>` + `grant <email> <service> [role]`). Treat the service
  name as config, not a literal.
- Roles are **per-service**: a user is `admin` or `user` *within this service*.
  There is no global role. The admin panel must gate on `role == "admin"` for
  this service.
- **The stock `auth.py` decorator does not expose user identity to the route.**
  The concept requires identifying the logged-in user (to attribute gallery
  images and enforce per-user limits). To get the email (`sub`) and `role`,
  call `/auth/validate?service=<name>` yourself with the `krigo_jwt` cookie and
  read `{sub, services, role}` from the JSON — do not decode the JWT here
  (the client never holds `JWT_SECRET`). Plan to extend the decorator (e.g.
  stash `sub`/`role` on `flask.g`) rather than duplicating the request.
- The set of "users who logged in" (needed for the admin user list and
  per-user limits) is **not** available from krigo_auth — krigo_auth knows all
  registered users, not who used *this* app. Record each user locally in this
  app's DB on first authenticated request.

## Conventions (from global CLAUDE.md)

- Code and code-comments/docs in **English**; prose/chat in **Polish**.
- Python deps install **only** into the project venv:
  `/Users/claude/projects/imgen/.venv/bin/python -m pip install <pkg>` —
  never system pip.
- Project layout convention: `_dev/` (dev docs, git-ignored), `_dev/data/` (do
  not edit), `test/` (tests). `.gitignore` should cover `.*`, `.*/`, `_dev/`,
  `*secret*`.
- Git: commit after each change; push when a task is done. Commit message
  format `<version>  <description>`, version is `version.branch.commit` (e.g.
  `0.1.0`). On push, update `__version__` in the package `__init__`.
- Secrets (OpenAI API key, etc.) go in `.env` / `*secret*` files, never
  committed.
- Never write under `/Users/apeinsuit/` (read-only at most).
