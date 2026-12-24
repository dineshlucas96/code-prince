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
        W[web<br/>FrankenPHP + Laravel] --> M[(MySQL 8)]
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
| `web` | A | `codeprince-app` (built from `Dockerfile`) | Laravel app served by FrankenPHP (Caddy + PHP), automatic Let's Encrypt HTTPS. Runs migrations on start when `RUN_MIGRATIONS=1`. Only service that publishes ports (80, 443) |
| `queue-submit` (x4), `queue-run` (x2) | A | `codeprince-app` | `php artisan queue:work redis --queue=submit,run,default` and `--queue=run,submit,default` (`--sleep=1 --tries=1 --timeout=120`). Two pools so Run is never starved by a Submit backlog. Sends jobs to Judge0 over HTTP and waits; runs no student code. One worker holds one job, so the worker count is the number of runs in flight |
| `mysql` | A | `mysql:8.0` | Application database |
| `redis` | A | `redis:7-alpine` | Queues, sessions and cache, password protected, persistence on, never evicts keys, capped by `maxmemory` |
| `server` | B | `judge0/judge0:1.13.1` | Judge0 REST API, published on Machine B's private address only, token required |
| `worker` (x4) | B | `judge0/judge0:1.13.1` | Compiles and runs code in the `isolate` sandbox; about one per usable core |
| `judge-db`, `judge-redis` | B | `postgres:16.2`, `redis:7.2.4` | Judge0's own state, configured in `judge0.env` |

Compose files: `docker-compose.app.yml` (Machine A), `docker-compose.judge.yml` (Machine B), `docker-compose.prod.yml` (everything on one VM), `docker-compose.yml` (local Judge0 only).

**Growing it:** add judge capacity first, by raising `worker` replicas or adding judge machines, and scale on how long a Run waits in the queue rather than on user counts. A second web machine needs only the Redis sessions already in place plus a load balancer. See `docs/architecture/` for diagrams, sizing and the growth plan.

## Tech stack

- **Backend:** PHP 8.3, Laravel 10, Laravel Queue (Redis), Laravel Mail (SMTP)
- **Frontend:** Vue 3, Inertia.js, Tailwind CSS, Vite, Ziggy, Axios, Ace editor
- **Data:** MySQL 8 (production), SQLite (local and tests), Redis
- **Execution:** Judge0 CE 1.13.1
- **Serving:** FrankenPHP (Caddy) with automatic HTTPS
- **Infrastructure:** Docker Compose on two Ubuntu machines (application and judge), or one VM as a fallback
- **Tests:** PHPUnit feature tests

## How judging works

There is no `Solution` class. A submission is a complete program that reads standard input and writes standard output.

**Submit**

1. `SubmissionController@submit` validates the request, stores a `submissions` row as `queued` and dispatches `SubmitAndCheckAllTestcasesJob`.
2. A queue worker loads every test case (sample and hidden) and posts one batch to Judge0 (`POST /submissions/batch`) with source code, language id, stdin, CPU time limit and memory limit.
3. A Judge0 worker compiles and runs each item in the sandbox and reports status, stdout, stderr, time and memory.
4. The job polls the batch, compares each output with the expected output using `Judge::sameOutput` (ignores trailing whitespace and line endings), then sets the submission to `right`, `wrong`, `error` or `tle`, with `passed_count` and `runtime_ms`.
5. On a pass the problem is recorded as solved in `explored_problems`.
6. The browser polls `GET /submissions/{id}` until the status is final.

**Run** uses the same Judge0 path, but only with the problem's sample inputs or the student's own inputs, and never touches hidden tests. `POST /problems/{problem}/run` returns `202` with an id at once; `RunSamplesJob` stores its outcome in the cache for 10 minutes, and the browser polls `GET /problems/{problem}/run/{runId}`. Results are visible only to the user who started the run. Queuing runs keeps web threads free when a whole class presses Run together.

**Failure handling**

- Jobs use `$tries = 1` with a `failed()` handler that marks the submission `error` ("Judging was interrupted. Please submit again.").
- `SubmissionController@show` closes any submission still `queued` or `processing` after 5 minutes as `error`, so nothing stays stuck.
- Per-user rate limits: 10 submits per minute and 30 runs per minute (`config/judge.php`).
- Java and JavaScript get a higher memory floor (`min_memory_kb`) because the JVM and V8 reserve large address space.

## Data model

| Group | Tables |
| --- | --- |
| Accounts | `users` (adds `role` = admin/faculty/student, reg no, dept, year, section, phone; `is_admin` kept in sync), `password_reset_tokens` |
| Courses | `courses` (code, name, description, active), `course_user` (enrolment), `course_faculty` (faculty assignment with optional dept, year, section), `faculty_student` (explicit mapping) |
| Problems | `problems`, `difficulties`, `topics`, `related_topics`, `similar_problems`, `examples`, `hints`, `constraints`, `scaffholdings` (starter code per language), `testcases` (input, expected output, `is_trivial` marks samples) |
| Activity | `submissions` (code, language, status, passed count, runtime), `explored_problems` (per user per problem: attempted or solved, with timestamps) |
| Framework | `jobs`, `failed_jobs`, `personal_access_tokens`, `migrations` |

The leaderboard, heat map and faculty reports are derived from `explored_problems` and `submissions` at request time. Nothing is pre-computed.

## Roles and access rules

- `EnsureRole` middleware (`role:student`, `role:faculty,admin`) guards the student and faculty areas; the `admin` middleware guards `/admin`.
- `GET /dashboard` redirects each role to its own home.
- A **student** can open only the courses they are enrolled in, and only published problems.
- A **faculty** member sees a student when the student is enrolled in one of the faculty's courses **and** either is mapped to them (`faculty_student`) or matches a `course_faculty` assignment (course plus optional dept, year, section).
- Report CSVs neutralise cells that start with `=`, `+`, `-` or `@` to prevent spreadsheet formula injection.

## HTTP routes

Routes are in `routes/web.php` and `routes/auth.php`. Registration routes are removed.

| Area | Routes |
| --- | --- |
| Auth | login, logout, forgot/reset password, confirm password, email verification |
| Student | `/dashboard`, `/progress`, `/courses/{course}`, `/problems`, `/problems/{problem}`, `POST /problems/{problem}/run`, `GET /problems/{problem}/run/{runId}`, `POST /problems/{problem}/submit`, `GET /problems/{problem}/submissions`, `GET /submissions/{submission}` |
| Faculty | `/faculty`, `/faculty/courses/{course}`, `/faculty/courses/{course}/report` |
| Admin | `/admin`, `/admin/students` (index, import, template, store, show, update, destroy), `/admin/faculty` (same set), `/admin/accounts/{user}/reset-password`, `/admin/courses` (resource, add/remove students, topics), `/admin/problems` (resource) and `/admin/problems/{problem}/testcases` (list, import, export, delete), `/admin/testcases/template` |

## Spreadsheet imports

Both uploads accept `.xlsx` or `.csv`. Row 1 holds the headings. Matching ignores case and any text in brackets, and the admin pages have a **Template** button. The reader is dependency-free (`ZipArchive` and `SimpleXML`) in `app/Services/SpreadsheetReader.php`. Upload **faculty first**, then students.

**Faculty sheet:** Faculty Id (required, unique), Name, Gmail Id (required, unique), Mobile No, Course Handled, Dept, Year, Section. A person who teaches several courses or sections gets one row per course or section; re-uploading replaces their assignments.

**Student sheet:** Reg No (required, unique), Name, Gmail Id (required, unique), Year, Dept, Section, Phone No, Courses (codes separated by commas), Faculty Ids (separated by commas).

- Course codes must already exist, otherwise the row is reported as an error.
- Re-uploading updates people and does **not** change passwords or resend email.
- New accounts get a random 10-character password, emailed through `AccountCreated`.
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
| `APP_KEY` | Generate with `php artisan key:generate --show` |
| `DB_*`, `DB_ROOT_PASSWORD` | MySQL connection |
| `REDIS_HOST`, `REDIS_PASSWORD`, `QUEUE_CONNECTION=redis` | Queue backend |
| `SESSION_DRIVER=redis`, `SESSION_CONNECTION=cache`, `CACHE_DRIVER=redis` | Sessions and cache in Redis (db 1), so more than one web machine can share them |
| `JUDGE_QUEUE_RUN`, `JUDGE_QUEUE_SUBMIT` | Queue names for Run and Submit (default `default`; production sets `run` and `submit`) |
| `JUDGE0_URL` | `http://judge0:2358` on one VM; `http://<Machine B private ip>:2358` on two machines |
| `JUDGE0_AUTH_TOKEN` | Judge0 token; required in the two-machine setup and equal to `AUTHN_TOKEN` in `judge0.env` |
| `MAIL_*` | Gmail SMTP: host `smtp.gmail.com`, port 587, TLS, an **App Password** (needs 2-step verification) |

`judge0.env` holds Judge0's Redis and Postgres settings, `MAX_CPU_TIME_LIMIT`, `MAX_WALL_TIME_LIMIT`, `MAX_MEMORY_LIMIT` and `MAX_QUEUE_SIZE` (2000, so a burst of runs queues instead of being rejected).

App-level limits are in `config/judge.php`: languages and ids, `max_code_bytes` (65535), `submissions_per_minute` (10) and `run_per_minute` (30).

## Local development

Requirements: PHP 8.3 with the `zip`, `pdo_sqlite` and `bcmath` extensions, Composer, Node 20, Docker.

```bash
composer install
npm install
cp .env.example .env
php artisan key:generate
touch database/database.sqlite          # DB_CONNECTION=sqlite in .env
php artisan migrate --seed              # seeds difficulty levels plus demo users, a course and problems

docker compose up -d                    # local Judge0 stack (docker-compose.yml)
npm run dev                             # Vite
php artisan serve
php artisan queue:work --queue=submit,run,default   # needed for Submit and Run
```

Notes for **Docker Desktop**: it uses cgroup v2, which Judge0 1.13.1 cannot use, so `docker/judge0.conf` enables the per-process limit fallback. Java does not work in this mode; use the production VM to test Java. If the page is blank, delete a stale `public/hot` file left by a stopped Vite dev server.

Create an administrator at any time:

```bash
php artisan app:create-admin admin@example.com "Admin Name"   # prompts for a password (min 10 chars)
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

5. **Create the first admin:** `docker exec -it codeprince-web-1 php artisan app:create-admin you@example.com "Your Name"`.
6. Open `https://<your-host>`. Caddy obtains the certificate on first start.

`deploy/entrypoint.sh` runs on container start: it retries `php artisan migrate --force` up to 30 times (so `web` waits for MySQL), seeds the difficulty levels, and caches config and views. Route caching is intentionally not used because `routes/web.php` contains closures.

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

`.env.production.example` now uses Redis for sessions and cache and names separate `run` and `submit` queues; two worker pools serve them. Switching sessions to Redis logs everyone out once. New migrations add indexes on `testcases` and `submissions` and make `explored_problems` unique per student and problem (existing duplicates are collapsed first). Run results are polled after 0.6 s five times, then every 1.5 s.

## Operations

- **Status:** `docker compose -f docker-compose.prod.yml --env-file .env.production ps`
- **Logs:** `docker logs -f codeprince-web-1`, or `codeprince-queue-1`, `codeprince-server-1`, `codeprince-worker-1`
- **Stop and start:** stop the VM from the cloud portal as **deallocated** to stop compute billing. On start, containers restart by themselves; allow about 3 minutes.
- **Capacity (one VM, 2 vCPU, 4 GB):** about 30 to 50 students coding at once. A load test of 100 simultaneous Run requests completed with 100 of 100 correct results, with a median wait of about 27 seconds and no errors. On two machines, size Machine B (judge) first: Java reserves 2 GB per run, so memory limits Java concurrency as much as cores do. Treat every capacity figure as an estimate until a load test passes.
- **Mail:** Gmail allows roughly 500 messages a day. Mail from a free dynamic-DNS host name often lands in spam; a proper domain, or a transactional provider with DKIM, improves delivery.
- **Backups:** run `deploy/backup-mysql.sh` nightly (more often on lab days) and restore one dump to prove it works. Set `COMPOSE_FILE=docker-compose.prod.yml` on a single VM.
- **Judge0 sizing:** `MAX_QUEUE_SIZE` bounds how many runs can wait. Add more `worker` replicas, or a larger VM, to raise throughput.

## Testing

```bash
php artisan test
```

The suite uses SQLite in memory, a synchronous queue and a faked Judge0 (`Http::fake`). It covers imports (xlsx and csv, header aliases, re-upload without duplicates), roles and redirects, faculty scoping and reports, rank calculation, the CSV-injection guard, manual CRUD, problem creation with test cases, stuck-submission expiry, and queued Run polling including ownership and judge-down handling.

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
app/
  Console/Commands/CreateAdmin.php        app:create-admin
  Http/Controllers/                       Student, Faculty and Auth controllers
  Http/Controllers/Admin/                 Students, Faculty, Courses, Problems, Testcases, Accounts, Dashboard
  Http/Middleware/EnsureRole.php          Role guard
  Jobs/SubmitAndCheckAllTestcasesJob.php  Full judging
  Jobs/RunSamplesJob.php                  Queued Run
  Mail/AccountCreated.php                 Temporary-password email
  Services/                               Judge, Progress, Roster, SpreadsheetReader, TestcaseCsv
config/judge.php                          Languages, limits, Judge0 URL
database/migrations/                      Schema (courses and roles added 2026-12)
deploy/                                   Caddyfile, entrypoint, setup-vm.sh, backup-mysql.sh, firewall-judge.sh, wireguard-link.sh, check-judge.sh, env examples
docs/architecture/                        Diagrams and planning documents
docker/judge0.conf                        Local Judge0 settings
docker-compose.yml                        Local Judge0 stack
docker-compose.app.yml                    Machine A: web, queue workers, MySQL, Redis
docker-compose.judge.yml                  Machine B: Judge0 only
docker-compose.prod.yml                   One-VM production stack
Dockerfile                                Multi-stage: composer, node assets, FrankenPHP runtime
resources/js/                             Inertia pages, layouts, components, composables
tests/Feature/                            PHPUnit tests
```
