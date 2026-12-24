# Code Prince

A coding-practice platform for colleges. Administrators publish courses and problems, enrol faculty and students from spreadsheets, and students solve problems in an in-browser editor. Every submission is compiled and run in a sandbox and judged against hidden test cases. Faculty get class dashboards and downloadable reports.

There is **no public signup**. Every account is created by an administrator, and a temporary password is emailed to the new user.

- [Features](#features)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [How judging works](#how-judging-works)
- [Data model](#data-model)
- [Roles and access rules](#roles-and-access-rules)
- [HTTP routes](#http-routes)
- [Spreadsheet imports](#spreadsheet-imports)
- [Configuration](#configuration)
- [Local development](#local-development)
- [Production deployment (one VM)](#production-deployment-one-vm)
- [Two-machine production](#two-machine-production-recommended-for-lab-sessions)
- [Operations](#operations)
- [Testing](#testing)
- [Security notes](#security-notes)
- [Limitations](#limitations)
- [Project layout](#project-layout)

## Features

| Role | Capabilities |
| --- | --- |
| **Admin** | Bulk-register faculty and students from Excel/CSV, add/edit/delete people by hand, reset passwords, create courses with topics, create problems with test cases (CSV upload), overall progress and leaderboard, filters by year, dept, section and faculty |
| **Faculty** | List of mapped courses, per-course dashboard (student count, top students, solved by difficulty), filterable student table, **Generate report** CSV (reg no, name, solved Easy/Medium/Hard, total) |
| **Student** | Home with enrolled courses and progress, course page grouped by topic, split-pane editor (statement left, code right), **Run** on sample/custom inputs, **Submit** against all test cases, submission history, dashboard with course-wise progress, a daily activity heat map, and a per-course leaderboard showing own rank out of all students in the course |

Supported languages: Python 3, C++, C, Java (class must be named `Main`) and JavaScript.

## Architecture

Production is split into two machines. **Machine A** (trusted) runs the website, database and job queue. **Machine B** (untrusted code) runs only Judge0 and holds no application secrets. A one-VM stack is kept as a fallback for development and small groups.

```mermaid
flowchart LR
    B[Browser<br/>Vue 3 + Inertia] -->|HTTPS 443| W
    subgraph A["Machine A: application (trusted)"]
        W[web<br/>Caddy + FastAPI] --> M[(MySQL 8)]
        W -->|enqueue run / submit| R[(Redis<br/>queues, sessions, cache)]
        R --> Q[queue workers<br/>submit pool + run pool]
        Q --> M
        W -->|SMTP 587| G[Gmail SMTP]
    end
    subgraph J["Machine B: judge (no app secrets)"]
        S[Judge0 server] --> JR[(judge-redis)]
        S --> JD[(judge-db<br/>Postgres)]
        JW[Judge0 workers<br/>isolate sandbox] --> JR
        JW --> JD
    end
    Q -->|"batch submit + poll<br/>private link, token"| S
```

| Service | Machine | Image | Purpose |
| --- | --- | --- | --- |
| `caddy` | A | `caddy:2-alpine` | Automatic Let's Encrypt HTTPS, reverse proxy to `web`. Only service that publishes ports (80, 443) |
| `web` | A | `codeprince-app` (built from `Dockerfile`) | FastAPI on uvicorn (`WEB_WORKERS` processes). Creates missing tables on start when `RUN_MIGRATIONS=1` |
| `queue-submit` (x4), `queue-run` (x2) | A | `codeprince-app` | RQ workers: `python -m backend.manage worker --queues submit,run,default` and `--queues run,submit,default`. Two pools so Run is never starved by a Submit backlog. Sends jobs to Judge0 over HTTP and waits; runs no student code. One worker holds one job, so the worker count is the number of runs in flight |
| `mysql` | A | `mysql:8.0` | Application database |
| `redis` | A | `redis:7-alpine` | Queues, sessions and cache, password protected, persistence on, never evicts keys, capped by `maxmemory` |
| `server` | B | `judge0/judge0:1.13.1` | Judge0 REST API, published on Machine B's private address only, token required |
| `worker` (x4) | B | `judge0/judge0:1.13.1` | Compiles and runs code in the `isolate` sandbox; about one per usable core |
| `judge-db`, `judge-redis` | B | `postgres:16.2`, `redis:7.2.4` | Judge0's own state, configured in `judge0.env` |

Compose files: `docker-compose.app.yml` (Machine A), `docker-compose.judge.yml` (Machine B), `docker-compose.prod.yml` (everything on one VM), `docker-compose.yml` (local Judge0 only).

**Growing it:** add judge capacity first, by raising `worker` replicas or adding judge machines, and scale on how long a Run waits in the queue rather than on user counts. A second web machine needs only the Redis sessions already in place plus a load balancer. See `docs/architecture/` for diagrams, sizing and the growth plan.

## Tech stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, RQ (Redis queue), uvicorn
- **Frontend:** Vue 3, Inertia.js, Tailwind CSS, Vite, Axios, Ace editor. FastAPI speaks the Inertia protocol (`backend/inertia.py`), so pages receive their data as props
- **Data:** MySQL 8 (production), SQLite (local and tests), Redis
- **Execution:** Judge0 CE 1.13.1
- **Serving:** Caddy with automatic HTTPS in front of uvicorn
- **Infrastructure:** Docker Compose on two Ubuntu machines (application and judge), or one VM as a fallback
- **Tests:** pytest

## How judging works

There is no `Solution` class. A submission is a complete program that reads standard input and writes standard output.

**Submit**

1. `POST /problems/{problem}/submit` validates the request, stores a `submissions` row as `queued` and enqueues `jobs.judge_submission`.
2. A queue worker loads every test case (sample and hidden) and posts one batch to Judge0 (`POST /submissions/batch`) with source code, language id, stdin, CPU time limit and memory limit.
3. A Judge0 worker compiles and runs each item in the sandbox and reports status, stdout, stderr, time and memory.
4. The job polls the batch, compares each output with the expected output using `judge.same_output` (ignores trailing whitespace and line endings), then sets the submission to `right`, `wrong`, `error` or `tle`, with `passed_count` and `runtime_ms`.
5. On a pass the problem is recorded as solved in `explored_problems`.
6. The browser polls `GET /submissions/{id}` until the status is final.

**Run** uses the same Judge0 path, but only with the problem's sample inputs or the student's own inputs, and never touches hidden tests. `POST /problems/{problem}/run` returns `202` with an id at once; `jobs.run_samples` stores its outcome in the cache for 10 minutes, and the browser polls `GET /problems/{problem}/run/{runId}`. Results are visible only to the user who started the run. Queuing runs keeps web threads free when a whole class presses Run together.

**Failure handling**

- Jobs are not retried; a failure handler marks the submission `error` ("Judging was interrupted. Please submit again.").
- `GET /submissions/{id}` closes any submission still `queued` or `processing` after 5 minutes as `error`, so nothing stays stuck.
- Per-user rate limits: 10 submits per minute and 30 runs per minute (`backend/config.py`).
- Java and JavaScript get a higher memory floor (`min_memory_kb`) because the JVM and V8 reserve large address space.

## Data model

| Group | Tables |
| --- | --- |
| Accounts | `users` (adds `role` = admin/faculty/student, reg no, dept, year, section, phone; `is_admin` kept in sync), `password_reset_tokens` |
| Courses | `courses` (code, name, description, active), `course_user` (enrolment), `course_faculty` (faculty assignment with optional dept, year, section), `faculty_student` (explicit mapping) |
| Problems | `problems`, `difficulties`, `topics`, `related_topics`, `similar_problems`, `examples`, `hints`, `constraints`, `scaffholdings` (starter code per language), `testcases` (input, expected output, `is_trivial` marks samples) |
| Activity | `submissions` (code, language, status, passed count, runtime), `explored_problems` (per user per problem: attempted or solved, with timestamps) |

Tables are defined in `backend/models.py` with the same names and columns as the earlier Laravel schema, so an existing database keeps working. `migrate` creates missing tables only; it does not alter existing ones (add Alembic when a column first needs to change).

The leaderboard, heat map and faculty reports are derived from `explored_problems` and `submissions` at request time. Nothing is pre-computed.

## Roles and access rules

- The `roles(...)` dependency (`backend/deps.py`) guards the student progress page, the faculty area and `/admin`.
- Sessions are server-side (memory locally, Redis in production); every state-changing request needs the `X-XSRF-TOKEN` header, which Axios sends by itself.
- `GET /dashboard` redirects each role to its own home.
- A **student** can open only the courses they are enrolled in, and only published problems.
- A **faculty** member sees a student when the student is enrolled in one of the faculty's courses **and** either is mapped to them (`faculty_student`) or matches a `course_faculty` assignment (course plus optional dept, year, section).
- Report CSVs neutralise cells that start with `=`, `+`, `-` or `@` to prevent spreadsheet formula injection.

## HTTP routes

Routes are in `backend/routers/`. There are no registration routes. In development, interactive API docs are at `/api/docs`. The Vue pages call `route('name')`, whose table comes from the FastAPI route names.

| Area | Routes |
| --- | --- |
| Auth | login, logout, forgot/reset password, confirm password, email verification |
| Student | `/dashboard`, `/progress`, `/courses/{course}`, `/problems`, `/problems/{problem}`, `POST /problems/{problem}/run`, `GET /problems/{problem}/run/{runId}`, `POST /problems/{problem}/submit`, `GET /problems/{problem}/submissions`, `GET /submissions/{submission}` |
| Faculty | `/faculty`, `/faculty/courses/{course}`, `/faculty/courses/{course}/report` |
| Admin | `/admin`, `/admin/students` (index, import, template, store, show, update, destroy), `/admin/faculty` (same set), `/admin/accounts/{user}/reset-password`, `/admin/courses` (resource, add/remove students, topics), `/admin/problems` (resource) and `/admin/problems/{problem}/testcases` (list, import, export, delete), `/admin/testcases/template` |

## Spreadsheet imports

Both uploads accept `.xlsx` or `.csv`. Row 1 holds the headings. Matching ignores case and any text in brackets, and the admin pages have a **Template** button. The reader uses only the standard library (`backend/services/spreadsheet.py`). Upload **faculty first**, then students.

**Faculty sheet:** Faculty Id (required, unique), Name, Gmail Id (required, unique), Mobile No, Course Handled, Dept, Year, Section. A person who teaches several courses or sections gets one row per course or section; re-uploading replaces their assignments.

**Student sheet:** Reg No (required, unique), Name, Gmail Id (required, unique), Year, Dept, Section, Phone No, Courses (codes separated by commas), Faculty Ids (separated by commas).

- Course codes must already exist, otherwise the row is reported as an error.
- Re-uploading updates people and does **not** change passwords or resend email.
- New accounts get a random 10-character password, emailed to them.
- The result page lists failed rows with the reason.

**Test-case CSV** for a problem: columns `input`, `expected_output`, `is_sample` (1 = shown to students and used by Run).

```csv
input,expected_output,is_sample
"3
1 2 3",6,1
"2
-5 5",0,1
"1
-7",-7,0
```

## Configuration

Copy `deploy/.env.production.example` to `.env.production` and `deploy/judge0.env.example` to `judge0.env`, then replace every `CHANGE_ME`. Neither file may be committed (both are ignored).

| Variable | Meaning |
| --- | --- |
| `APP_URL`, `SERVER_NAME` | Public URL, and the bare host name Caddy requests a certificate for |
| `APP_ENV`, `APP_KEY` | `production` enables the safety checks; key from `openssl rand -hex 32` |
| `WEB_WORKERS` | uvicorn processes in the `web` container (default 4) |
| `DB_CONNECTION`, `DB_*`, `DB_ROOT_PASSWORD` | `sqlite` or `mysql`, and the MySQL connection |
| `REDIS_HOST`, `REDIS_PASSWORD` | Redis: db 0 holds the queue, db 1 sessions, run results and rate limits |
| `QUEUE_CONNECTION` | `redis` (workers), `thread` (inside the web process, local default) or `sync` |
| `CACHE_DRIVER` | `redis` (required in production) or `memory` |
| `JUDGE_QUEUE_RUN`, `JUDGE_QUEUE_SUBMIT` | Queue names for Run and Submit (default `default`; production sets `run` and `submit`) |
| `JUDGE0_URL` | `http://judge0:2358` on one VM; `http://<Machine B private ip>:2358` on two machines |
| `JUDGE0_AUTH_TOKEN` | Judge0 token; required in the two-machine setup and equal to `AUTHN_TOKEN` in `judge0.env` |
| `MAIL_MAILER`, `MAIL_*` | `log` prints mail to the console; `smtp` for Gmail: host `smtp.gmail.com`, port 587, TLS, an **App Password** |

`judge0.env` holds Judge0's Redis and Postgres settings, `MAX_CPU_TIME_LIMIT`, `MAX_WALL_TIME_LIMIT`, `MAX_MEMORY_LIMIT` and `MAX_QUEUE_SIZE` (2000, so a burst of runs queues instead of being rejected).

App-level limits are in `backend/config.py`: languages and ids, `max_code_bytes` (65535), `submissions_per_minute` (10) and `run_per_minute` (30).

## Local development

Requirements: Python 3.11+, Node 20. Docker only if you want Run and Submit to execute code.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt      # Windows: .venv\Scripts\pip
npm install
cp .env.example .env
.venv/bin/python -m backend.manage migrate --seed  # SQLite database plus demo users, a course and problems
npm run build
.venv/bin/uvicorn backend.main:app --reload        # http://localhost:8000
```

Demo logins (password `password`): `admin@uni.edu`, `faculty@uni.edu`, `student@uni.edu`.

For hot reload of the Vue pages, run `npm run dev` and set `VITE_DEV_SERVER=http://localhost:5173` in `.env`. For code execution, `docker compose up -d` starts a local Judge0.

Notes for **Docker Desktop**: it uses cgroup v2, which Judge0 1.13.1 cannot use, so `docker/judge0.conf` enables the per-process limit fallback. Java does not work in this mode; use the production VM to test Java.

Create an administrator at any time:

```bash
.venv/bin/python -m backend.manage create-admin admin@example.com "Admin Name"   # prompts for a password (min 10 chars)
```

## Production deployment (one VM)

For development, trials and small groups. For lab sessions use [Two-machine production](#two-machine-production-recommended-for-lab-sessions) below.

The one-VM reference setup is one Azure VM (2 vCPU, 4 GB, Ubuntu 22.04 or 24.04) with a DuckDNS host name. Any Ubuntu VM with a public IP works.

1. **Prepare the VM:** run `sudo bash deploy/setup-vm.sh`. It installs Docker, switches the kernel to **cgroup v1** (`systemd.unified_cgroup_hierarchy=0`, required by Judge0's sandbox), opens only SSH, 80 and 443 in `ufw`, adds 4 GB of swap, and reboots. Also open ports 80 and 443 in the cloud firewall.
2. **Point DNS** at the VM's public IP, and wait until it resolves.
3. **Upload the code** to `~/codeprince`, then create `.env.production` and `judge0.env`.
4. **Build and start:**

   ```bash
   docker build -t codeprince-app .
   docker compose -f docker-compose.prod.yml --env-file .env.production up -d --scale queue=2 --scale worker=2
   ```

5. **Create the first admin:** `docker exec -it codeprince-web-1 python -m backend.manage create-admin you@example.com "Your Name"`.
6. Open `https://<your-host>`. Caddy obtains the certificate on first start.

`deploy/entrypoint.sh` runs on container start: in `web` it retries `python -m backend.manage migrate` up to 30 times (so it waits for MySQL), which also seeds the difficulty levels.

**Redeploying after a code change**

```bash
docker build -t codeprince-app .
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --force-recreate --scale queue=2 --scale worker=2
```

## Two-machine production (recommended for lab sessions)

Machine A (trusted) runs `web`, `queue`, MySQL and Redis. Machine B (untrusted code) runs only Judge0 and holds no application secrets. The one-VM stack above remains as a fallback.

1. **Prepare:** `sudo bash deploy/setup-vm.sh app` on Machine A and `sudo bash deploy/setup-vm.sh judge` on Machine B (only B gets cgroup v1 and neither opens unneeded ports).
2. **Encrypted link:** Judge0's API is plain HTTP with a static token, so run `deploy/wireguard-link.sh` (steps in its header) to get A = `10.10.0.1`, B = `10.10.0.2`. Never point `JUDGE0_URL` at a public or shared-provider address.
3. **Machine B:** copy `deploy/judge0.env.example` to `judge0.env` and set `AUTHN_TOKEN` (`openssl rand -hex 32`), then `JUDGE0_BIND=10.10.0.2 docker compose -f docker-compose.judge.yml up -d` and `sudo bash deploy/firewall-judge.sh 10.10.0.1 <Machine A public ip>`.
4. **Machine A:** in `.env.production` set `JUDGE0_URL=http://10.10.0.2:2358` and the same token as `JUDGE0_AUTH_TOKEN`; run `bash deploy/check-judge.sh` (reachable with the token, refused without it); then `docker compose -f docker-compose.app.yml --env-file .env.production up -d --build`.
5. **Backups:** schedule `deploy/backup-mysql.sh` with `BACKUP_REMOTE` set (nightly, more often on lab days) and restore one dump to prove it works.
6. **Scale:** add judge capacity by raising `worker` replicas on Machine B first. Watch the time a Run waits in the queue, not the user count.

`.env.production.example` uses Redis for sessions and cache and names separate `run` and `submit` queues; two worker pools serve them. Run results are polled after 0.6 s five times, then every 1.5 s.

**Moving from the Laravel version:** the database carries over and existing passwords keep working. Everyone has to log in again, `.env.production` needs `APP_KEY`, and the old database must already have had the last Laravel migrations applied.

## Operations

- **Status:** `docker compose -f docker-compose.prod.yml --env-file .env.production ps`
- **Logs:** `docker logs -f codeprince-web-1`, or `codeprince-queue-1`, `codeprince-server-1`, `codeprince-worker-1`
- **Stop and start:** stop the VM from the cloud portal as **deallocated** to stop compute billing. On start, containers restart by themselves; allow about 3 minutes.
- **Capacity (one VM, 2 vCPU, 4 GB):** about 30 to 50 students coding at once. An earlier load test of the Laravel version completed 100 simultaneous Run requests correctly with a median wait of about 27 seconds; the FastAPI version has not been load tested. On two machines, size Machine B (judge) first: Java reserves 2 GB per run, so memory limits Java concurrency as much as cores do. Treat every capacity figure as an estimate until a load test passes.
- **Mail:** Gmail allows roughly 500 messages a day. Mail from a free dynamic-DNS host name often lands in spam; a proper domain, or a transactional provider with DKIM, improves delivery.
- **Backups:** run `deploy/backup-mysql.sh` nightly (more often on lab days) and restore one dump to prove it works. Set `COMPOSE_FILE=docker-compose.prod.yml` on a single VM.
- **Judge0 sizing:** `MAX_QUEUE_SIZE` bounds how many runs can wait. Add more `worker` replicas, or a larger VM, to raise throughput.

## Testing

```bash
.venv/bin/pytest
```

The suite uses a temporary SQLite database, a synchronous queue and a faked Judge0. It covers imports (xlsx and csv, header aliases, re-upload without duplicates), roles and redirects, faculty scoping and reports, rank calculation, the CSV-injection guard, manual CRUD, problem creation with test cases, stuck-submission expiry, and queued Run polling including ownership and judge-down handling.

## Security notes

- No public registration; every account is admin-created. Passwords are hashed (bcrypt).
- Student code runs only inside Judge0's `isolate` sandbox with CPU, wall-time and memory limits. Judge0 is never published outside the Compose network.
- The Judge0 container is **privileged**, which the sandbox needs. Keep the VM firewall tight and do not run other workloads on it.
- Secrets live only in `.env.production` and `judge0.env` on the server. Both are in `.gitignore`.
- Throttling on Run and Submit is per user. Uploaded spreadsheets are parsed server-side and never executed.

## Limitations

- Output is compared as text. Problems with several valid answers, or floating-point tolerances, need a custom checker, which does not exist yet.
- No LeetCode-style function templates; programs read stdin and write stdout.
- On the one-VM stack the website, database and judge share CPU and memory, so heavy judging slows the whole site. The two-machine setup above removes that.
- Backups are a script you must schedule, and there is no email-delivery or queue-wait monitoring yet.

## Project layout

```
backend/
  main.py          FastAPI app, error handling
  routers/         auth, profile, problems, submissions, faculty, admin_people, admin_content
  services/        judge, progress, roster, spreadsheet, testcase_csv, mail
  models.py        SQLAlchemy tables
  inertia.py       Inertia protocol, page shell, pagination
  forms.py         request parsing and Pydantic validation
  sessions.py      server-side sessions and CSRF
  jobs.py queue.py judging jobs (RQ, thread or inline)
  config.py        settings, languages, limits
  manage.py        migrate, create-admin, worker
resources/         Vue pages, layouts, components, CSS
tests/             pytest
deploy/            Caddyfile, entrypoint, setup and backup scripts, env examples
docs/architecture/ Diagrams and planning documents (some still describe the Laravel version)
docker-compose*.yml, Dockerfile
```
