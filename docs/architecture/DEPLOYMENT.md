> **Note:** this document was written for the earlier PHP/Laravel backend. The backend is now Python/FastAPI (`backend/`). Framework names, file paths and commands here are out of date; the [README](../../README.md) is current. The two-machine layout, judging flow and data model are unchanged.

# CodePrince deployment

Status labels: **IMPLEMENTED** (in the repository), **PARTIALLY IMPLEMENTED**, **PROPOSED**, **FUTURE**. See [SCALABILITY.md](SCALABILITY.md) for the reasoning behind the proposals.

## 1. Environments at a glance

| Environment | Status | What it is |
| --- | --- | --- |
| Development | IMPLEMENTED | Local PHP and Vite on the developer's machine, Judge0 in Docker (`docker-compose.yml`), SQLite |
| Staging | PROPOSED | No staging configuration exists in the repository |
| Production | IMPLEMENTED as one VM or as two machines (section 9) | `docker-compose.prod.yml` on one Ubuntu VM |

## 2. Development environment (IMPLEMENTED)

Described in the README:

1. Requirements: PHP 8.3 with `zip`, `pdo_sqlite`, `bcmath`; Composer; Node 20; Docker.
2. `composer install`, `npm install`, `cp .env.example .env`, `php artisan key:generate`.
3. Create `database/database.sqlite` and set `DB_CONNECTION=sqlite`. Note that `.env.example` itself defaults to `mysql` and `QUEUE_CONNECTION=sync`.
4. `php artisan migrate --seed` creates difficulty levels plus demo users, a course and problems.
5. `docker compose up -d` starts a local Judge0 on `http://localhost:2358`; `npm run dev` (Vite); `php artisan serve`; `php artisan queue:work` (needed for Submit and Run when the queue is not `sync`).
6. `php artisan app:create-admin <email> "<name>"` creates an administrator.

Caveats: Docker Desktop uses cgroup v2, which Judge0 1.13.1 cannot use, so `docker/judge0.conf` enables a per-process limit fallback and **Java does not work** there. Tests (`php artisan test`) use in-memory SQLite, a synchronous queue and a faked Judge0.

Laravel Telescope is registered only when `APP_ENV=local`.

## 3. Staging environment (PROPOSED)

A smaller copy of production used to rehearse releases and migrations.

- Same Docker image and the same compose or infrastructure definition as production, with its own `.env`, its own database and its own domain.
- Seeded with anonymous demo data, never a copy of real student records.
- Receives every merge to the main branch automatically; production is promoted manually from the image that passed staging.
- Run with small instance sizes and stop it when idle.
- Use a test mail sink instead of real SMTP so imports cannot email real people.

## 4. Production environment

### 4.1 Current reference deployment (IMPLEMENTED)

One Azure VM (2 vCPU, 4 GB, Ubuntu 22.04 or 24.04) with a DuckDNS host name, per the README. All of these run as Compose services on that VM:

| Component | Image or tool | Role |
| --- | --- | --- |
| `web` | `codeprince-app` (FrankenPHP + Laravel) | HTTPS, app, runs migrations when `RUN_MIGRATIONS=1` |
| `queue` | `codeprince-app` | `php artisan queue:work redis --sleep=1 --tries=1 --timeout=120` |
| `mysql` | `mysql:8.0` | Application database |
| `redis` | `redis:7-alpine` | Queue, password protected, append-only persistence |
| `server`, `worker` | `judge0/judge0:1.13.1` | Judge0 API and sandbox workers (privileged) |
| `judge-db`, `judge-redis` | `postgres:16.2`, `redis:7.2.4` | Judge0 state |

Setup steps (from the README):

1. `sudo bash deploy/setup-vm.sh` (no argument: single VM) installs Docker, switches the kernel to cgroup v1, opens only SSH, 80 and 443 in `ufw`, adds 4 GB swap and reboots. Also open 80 and 443 in the cloud firewall.
2. Point DNS at the VM and wait for it to resolve.
3. Upload the code to `~/codeprince`; create `.env.production` and `judge0.env` from `deploy/.env.production.example` and `deploy/judge0.env.example`, replacing every `CHANGE_ME`.
4. `docker build -t codeprince-app .` then `docker compose -f docker-compose.prod.yml --env-file .env.production up -d --scale queue=2 --scale worker=2`.
5. Create the first admin with `docker exec -it codeprince-web-1 php artisan app:create-admin ...`.

The `Dockerfile` is multi-stage: Composer dependencies, Node 20 asset build, then `dunglas/frankenphp:1-php8.3` with `pdo_mysql`, `zip`, `bcmath`, `opcache`, `pcntl` and `redis`.

### 4.2 Target production topology (PROPOSED)

| Component | Where it runs | Notes |
| --- | --- | --- |
| CDN and WAF | provider edge | caches the Vite build and media |
| Load balancer | provider managed | TLS termination, health checks on a new health endpoint |
| API instances (2 or more) | separate VMs or a container service | same image, sessions and cache in Redis |
| Scheduler (1) | any single instance | `schedule:work` |
| Judge dispatch workers | worker VMs | `queue:work` with named queues |
| Background workers | worker VMs | mail, analytics, reports |
| Managed MySQL | database service | backups and point-in-time recovery |
| Managed Redis (two logical instances) | cache service | cache or sessions separate from queues |
| Judge0 API plus worker nodes | dedicated execution VMs | cgroup v1, privileged, isolated network |
| Judge0 Postgres and Redis | execution tier | persistent volumes or managed services |
| Object storage | provider managed | only when materials or uploads are added |
| Error tracking, metrics, logs, uptime | managed or self-hosted | alerts to the team |

The infrastructure diagram is [`distributed-infrastructure.svg`](distributed-infrastructure.svg).

## 5. Deployment strategy

**Today (IMPLEMENTED, manual):**

```bash
docker build -t codeprince-app .
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --force-recreate --scale queue=2 --scale worker=2
```

This recreates containers, so the site is briefly unavailable, and in-flight judging jobs on a recreated worker fail and are closed as `error` by the `failed()` handler or the 5-minute expiry. Deploy outside exam windows.

**Proposed:**

1. Build the image once in CI, tag it with the commit, and push it to a container registry. Deploy that exact tag to staging, then production.
2. Run `php artisan migrate --force` once as a release step before new instances start, and remove `RUN_MIGRATIONS=1` from the instances. Make migrations backward-compatible with the previous release for one deploy.
3. Roll instances one at a time behind the load balancer, waiting for the health check to pass, so there is no downtime.
4. Drain queue workers (`php artisan queue:restart`, or stop after the current job) before replacing them; never kill a worker mid-judging if it can be avoided.
5. Keep the previous image tag for rollback, and keep a database backup taken just before each migration.
6. Deploy Judge0 changes separately and less often than the app.

## 6. CI/CD

**Today:** none (no pipeline files in the repository).

**Proposed pipeline** (the code is hosted on GitHub, so GitHub Actions is a natural fit):

| Stage | Steps |
| --- | --- |
| On every pull request | `composer install`, Pint style check, `php artisan test`, `npm ci && npm run build` |
| On merge to main | build and tag the Docker image, push to the registry, deploy to staging, run a smoke test (log in, load a problem, run a sample against a test Judge0) |
| Release | manual approval, run migrations, rolling deploy to production, post-deploy health check, automatic rollback on failure |
| Scheduled | nightly dependency vulnerability scan, weekly backup-restore test |

Secrets live in the CI provider's secret store, never in the repository.

## 7. Environment configuration

Real secrets are never committed; `.env.production` and `judge0.env` are gitignored.

### Application (`deploy/.env.production.example`)

| Variable | Purpose |
| --- | --- |
| `APP_NAME`, `APP_ENV`, `APP_DEBUG`, `APP_KEY`, `APP_URL` | basics; production uses `APP_ENV=production`, `APP_DEBUG=false` |
| `SERVER_NAME` | host name Caddy requests a certificate for (or `:80`) |
| `DB_CONNECTION=mysql`, `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD`, `DB_ROOT_PASSWORD` | MySQL |
| `REDIS_HOST`, `REDIS_PASSWORD`, `QUEUE_CONNECTION=redis` | queue backend |
| `SESSION_DRIVER=redis`, `SESSION_CONNECTION=cache`, `CACHE_DRIVER=redis` | sessions and cache in Redis db 1, so more than one web instance works (switching from `file` logs everyone out once) |
| `JUDGE_QUEUE_RUN`, `JUDGE_QUEUE_SUBMIT` | named queues; workers start with `--queue=submit,run,default` (or `run,submit,default` for the Run-first pool) |
| `LOG_CHANNEL=stderr` | logs go to the container output |
| `JUDGE0_URL`, `JUDGE0_AUTH_TOKEN` | Judge0 address; the token is required in two-machine mode and must equal `AUTHN_TOKEN` on Machine B. `deploy/check-judge.sh` verifies both |
| `MAIL_MAILER`, `MAIL_HOST`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_ENCRYPTION`, `MAIL_FROM_*` | Gmail SMTP with an app password |

### Judge0 (`deploy/judge0.env.example`)

`RAILS_ENV`, `REDIS_HOST`, `REDIS_PASSWORD`, `POSTGRES_*`, `ALLOW_ORIGIN`, and the execution limits `MAX_CPU_TIME_LIMIT`, `MAX_WALL_TIME_LIMIT`, `MAX_MEMORY_LIMIT`, `MAX_QUEUE_SIZE`. In the example file these are 15 s, 30 s, 2,048,000 KB and 2000. Local development uses `docker/judge0.conf` instead.

### Application limits (`config/judge.php`)

Language ids (Python 3, Java, C++, C, JavaScript), `max_code_bytes` (65535), `submissions_per_minute` (10), `run_per_minute` (30), and `JUDGE0_URL` or `JUDGE0_DOMAIN`.

### Proposed additions

Redis host and password per logical Redis (cache or sessions versus queues), object storage credentials and bucket if uploads are added, error-tracking DSN, and a transactional email provider's credentials.

## 8. Operations (from the README, IMPLEMENTED)

- Status: `docker compose -f docker-compose.prod.yml --env-file .env.production ps`.
- Logs: `docker logs -f codeprince-web-1` (also `-queue-1`, `-server-1`, `-worker-1`).
- Stopping the VM as deallocated stops compute billing; containers restart by themselves and need about 3 minutes.
- **No backups are configured.** Schedule a nightly `mysqldump` of the `mysql` container before storing anything important, and copy it off the VM.
- The compose file defines no health checks for the services except disabling the inherited one on `queue`, and nothing alerts if a container stops.

## 9. Two-machine production (IMPLEMENTED: `docker-compose.app.yml` + `docker-compose.judge.yml`)

Machine A (trusted: web, queue workers, MySQL, Redis) and Machine B (untrusted code: Judge0 and its own Postgres and Redis, no app secrets). The one-VM `docker-compose.prod.yml` remains the fallback and the staging shape.

**Before moving anything:** take a database dump (`deploy/backup-mysql.sh`), keep a copy off the VM and restore it on a scratch machine to prove it works; record the `.env` values in a password manager (never in the repository).

**Order of operations**

1. Machine A: `sudo bash deploy/setup-vm.sh app` (reboots). Machine B: `sudo bash deploy/setup-vm.sh judge` (reboots; it needs cgroup v1, Machine A does not).
2. Encrypted link: Judge0's API is plain HTTP with a static token, so it must never cross a provider network or the internet unencrypted. Run `deploy/wireguard-link.sh` on A (`app`), then B (`judge <A_IP> <A_PUBKEY>`), then A (`peer <B_IP> <B_PUBKEY>`). Link addresses are A `10.10.0.1`, B `10.10.0.2`; UDP 51820 must be open between the machines' public addresses.
3. Machine B: `cp deploy/judge0.env.example judge0.env` and set every `CHANGE_ME` (`AUTHN_TOKEN`: `openssl rand -hex 32`), then `JUDGE0_BIND=10.10.0.2 docker compose -f docker-compose.judge.yml up -d`, then `sudo bash deploy/firewall-judge.sh 10.10.0.1 <A_PUBLIC_IP>`.
4. Machine A: in `.env.production` set `JUDGE0_URL=http://10.10.0.2:2358` and the same token as `JUDGE0_AUTH_TOKEN`; run `bash deploy/check-judge.sh` (it must see 401/403 without the token and 200 with it); then `docker compose -f docker-compose.app.yml --env-file .env.production up -d --build`.
5. Smoke test in staging: one Run and one Submit end to end, then the 50-user load step in [PERFORMANCE-TESTING.md](PERFORMANCE-TESTING.md).

**Operations:** nightly `deploy/backup-mysql.sh` with `BACKUP_REMOTE` set (the script warns when it is not); Cloudflare in front with the origin firewall allowing only Cloudflare ranges; Uptime Kuma on the site, login and Judge0 health; alert on queue depth and on Redis nearing its `maxmemory` (writes fail at the cap rather than evicting jobs). Change one thing at a time and never deploy during an exam window.

**One-VM fallback:** run `docker-compose.prod.yml` but cap Judge0 CPU and memory through compose limits so MySQL and PHP keep headroom, set workers to match cores, keep the per-user throttles, add backups and monitoring, and tell faculty the expected wait during a synchronised submission. It is the zero-budget path for small groups, not a 300-student exam path ([CAPACITY-PLANNING.md](CAPACITY-PLANNING.md)).
