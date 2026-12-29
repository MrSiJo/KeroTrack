# Working in this repo

Public repo. Deployment specifics (host, broker, paths) live in the gitignored
`CLAUDE.local.md`, never here. Read `docs/claude-notes.md` before touching
sensor ingest, noise/refill detection or consumption analysis.

## Security contract (non negotiable)

Pinned by `backend/tests/api/test_security_invariants.py` and the pre-commit
hooks. If a change collides with one of these, adjust the change, not the
contract.

### Endpoints
* Every new `/api/*` route requires authentication. Exempt paths are
  `api/auth_middleware.py::EXEMPT_PATHS`; do not extend that set without
  explicit user sign off.
* Mutating verbs on authenticated routes are CSRF checked by
  `api/csrf.py::CSRFMiddleware` (frontend sends `X-CSRF-Token`). Pre-flight and
  login are the only legitimate exemptions.
* `/api/setup` is one shot, enforced race safely in
  `services/auth_service.py::bootstrap_user`. A second successful setup is a
  bug, whatever the payload.

### Auth + secrets
* Argon2id via `security/crypto.py`; no plaintext comparisons or other hashes.
* `MIN_PASSWORD_LENGTH = 12` in `services/auth_service.py`, mirrored by
  `min_length=12` on `setup` and `change-password` bodies (login is
  `min_length=1` on purpose so legacy short passwords can still rotate).
* `APP_SECRET_KEY` lives only in `.env`, must be ≥32 chars and not a
  placeholder (`bootstrap.py::Bootstrap._validate_secret_key`). Never commit,
  log, or read it from anywhere else.
* Operational secrets live in the `settings` table with `is_secret=True` so
  they redact on read and in the audit log. New secret bearing settings must
  set the flag. Deployment specific values (postcode, quote email pattern,
  broker address) exist only in the prod settings table, never in the repo.

### Cookies + transport
* Session cookie is `HttpOnly`, `SameSite=Lax`, `Secure` when
  `SESSION_COOKIE_SECURE=true` (default; TLS terminates at the reverse proxy).
  Tests opt out with `SESSION_COOKIE_SECURE=false`.
* **CSP:** the full CSP (with the inline bootstrap script hash) is emitted by
  SvelteKit `kit.csp` hash mode as a meta tag. The nginx header carries only
  `object-src` / `base-uri` / `frame-ancestors`. Never put `script-src` back in
  `frontend/nginx-frontend.conf`: it blanked the whole UI for three months.

### Rate limiting
* `slowapi` limits setup, login and change-password at `5/minute`
  (`api/rate_limit.py`). Tests disable with `app.state.limiter.enabled = False`.
* Keyed on the immediate peer IP unless uvicorn trusts `X-Forwarded-For`
  (`FORWARDED_ALLOW_IPS`, default `127.0.0.1`), so by default every client
  shares ONE bucket keyed on the nginx container. Keep any trust range narrow:
  the backend port is also published, so a wide range lets callers spoof XFF.

### Outbound HTTP / SSRF
* The price scraper and Apprise notifier reach URLs from settings. Any new
  user supplied URL fetch needs `http`/`https` scheme validation at minimum and
  an allowlist where feasible. The Apprise guard allows RFC 1918 hosts (LAN
  Gotify) but still blocks loopback, link local and metadata addresses.

### Database access
* All ORM access is parameter bound. The only f-string SQL is
  `migration/v1_to_v2.py` (CLI only, hardcoded tables) and
  `db_migrate.ensure_columns` (identifier checked names, `_ALLOWED_TYPES`),
  each annotated `# nosec B608  # noqa: S608`. Don't add others.

## Pre-commit and tests

```bash
pre-commit install                    # gitleaks, bandit, ruff S, forbid-environment-ips
pre-commit run --all-files
cd backend && python -m pytest -q     # use the repo root .venv
python -m pytest backend/tests/api/test_security_invariants.py -q   # ~7s; also a manual-stage hook
cd frontend && npm test && npm run build
```

* `forbid-environment-ips` blocks RFC 1918 literals everywhere except `docs/`.
* If gitleaks fails with `WinError 4551` (Application Control), commit from
  WSL. Never `--no-verify`.

## Deploy

**A push to `main` on Forgejo IS the production deploy.** `.forgejo/workflows/deploy.yml`
runs the backend pytest and ruff S rules and the frontend check, test and build
on the Forgejo runner, then the docker host's `ci-deploy` (`kerotrack` block,
copy in `deploy/ci-deploy-block.sh`) snapshots the SQLite DB, builds
`kerotrack-api:main-<sha7>` and `kerotrack-ui:main-<sha7>` from that commit,
re-pins and recreates only `backend` and `frontend`, health checks, and rolls
back on failure. Other branches only run the tests (`.forgejo/workflows/ci.yml`);
a push touching only `docs/` or `*.md` deploys nothing.

* `deploy/compose.yaml` is the source of truth for the host stack (project
  `kerotrack-v2`, network and volumes external, so compose never creates an
  empty volume). ci-deploy re-pins tags but never copies it: change it by hand
  on the host too. Host paths are in `CLAUDE.local.md`.
* Production no longer pulls GHCR. The root `compose.yaml` and the GitHub
  workflows (release-please, `build-images`) stay for public users. Never
  `docker compose up` the root compose against the deploy host: it would put
  the GHCR images back over the CI build and take the containers off the host
  stack.
* Verify after a deploy: `/api/health` gives `status: ok`, `db: ok`,
  `mqtt_connected: true`, `scheduler_running: true` and a recent
  `last_reading_at`; UI returns 200. The SPA caches hard: Ctrl+Shift+R after UI
  deploys.

* **Settings only changes** need no deploy: `MSYS_NO_PATHCONV=1 docker --context docker-host exec kerotrack-api python -m kerotrack.cli set-setting <key> "<value>"`.
  `SettingsService.on_change` reschedules or reconnects live. Other CLI verbs:
  `run-job <job> [--test]`, `dump-settings`, refill log commands.
* Git Bash mangles `/`-prefixed paths in `docker exec`; always prefix
  `MSYS_NO_PATHCONV=1`.
* Never raw copy the live DB while WAL is active: snapshot it inside the
  container with Python's `sqlite3.backup()` (no sqlite3 binary), then `docker cp`.
* **Releases:** release-please tags with `GITHUB_TOKEN`, which does NOT trigger
  `build-images` on the tag. After merging a release PR run
  `gh workflow run build-images.yml --ref vX.Y.Z` to get versioned images.
* Not Dockge managed: since 2026-11-07 the host stack exists for CI, but
  `deploy/compose.yaml` in this repo stays the source of truth (this replaces
  the 2026-07-26 "no host copy" decision). Never edit it in Dockge.
* Phase level work: update the status table in
  `docs/plans/2026-04-25-v2-implementation.md`. Current specs and plans are
  in `docs/superpowers/`.

## Development ritual (fleet standard, all *Track apps)

Every non trivial change follows it; do not skip steps because a change seems small.

1. **Spec first.** Agree a short spec (what, why, out of scope). Ask if ambiguous.
2. **Plan** with TDD. Fan independent items out as **parallel waves of sub-agents**, each agent's model matched to its difficulty; one commit per logical change.
3. **Build** with full backend and frontend suites green before every commit; pre-commit must pass.
4. **Verify in the browser** against a **local instance seeded with synthetic data**, never prod. Screenshot affected flows, check the console.
5. **Back up before schema/data changes**, API stopped so the copy is consistent:
   `docker stop kerotrack-api && cp -a <host data dir> <host backups dir>/kerotrack-$(date +%Y%m%d-%H%M%S)` (paths in `CLAUDE.local.md`).
   Rollback = restore the copy + start the rollback image.
6. **Deploy** by pushing to `main` on Forgejo (above), then verify health, smoke checks and logs.
7. **Ship.** Conventional commits (they drive release-please), push `origin/main`, confirm Actions go green.
