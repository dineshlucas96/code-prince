> **Note:** this document was written for the earlier PHP/Laravel backend. The backend is now Python/FastAPI (`backend/`). Framework names, file paths and commands here are out of date; the [README](../../README.md) is current. The two-machine layout, judging flow and data model are unchanged.

# Existing architecture (as found in the repository)

Everything here comes from reading the source (routes, controllers, services, jobs, migrations, compose files), not only the README. Status labels: **IMPLEMENTED**, **PARTIALLY IMPLEMENTED**, **NOT PRESENT**. Nothing in this document is proposed; for proposals see [RECOMMENDED-ARCHITECTURE.md](RECOMMENDED-ARCHITECTURE.md).

Diagrams: [system architecture](system-architecture.svg) · [components](component-architecture.svg) · [database](database-er-diagram.svg) · [auth flow](authentication-flow.svg) · [data flow](data-flow-diagram.svg) · [execution pipeline](code-execution-pipeline.svg). Full module detail: [ARCHITECTURE.md](ARCHITECTURE.md).

## Inventory (Phase 1 checklist)

| # | Area | Finding | Status |
|---|---|---|---|
| 1 | Frontend | Vue 3 + Inertia.js, Tailwind, Vite, Ziggy, Axios, Ace code editor | IMPLEMENTED |
| 2 | Backend | Laravel 10 (PHP 8.3 image), controllers + `Judge`, `Progress`, `Roster` services, two queue jobs | IMPLEMENTED |
| 3 | Database | MySQL 8 in production, SQLite locally and in tests | IMPLEMENTED |
| 4 | Authentication | Breeze session guard; no public sign-up; accounts created by admin or roster import, random password emailed | IMPLEMENTED |
| 5 | Authorization | `users.role` (admin / faculty / student), `EnsureRole`, `EnsureUserIsAdmin`, `User::canAccessProblem` | IMPLEMENTED |
| 6 | Email verification | `User` does not implement `MustVerifyEmail` | PARTIAL (scaffold only) |
| 7 | Courses and lessons | Problems, topics, enrolment. No lessons, videos or course-material model | NOT PRESENT |
| 8 | Student dashboard | Progress via `explored_problems`, `Progress` service | IMPLEMENTED |
| 9 | Faculty / admin | Reports, roster import, account management | IMPLEMENTED |
| 10 | Coding environment | Ace editor in the browser | IMPLEMENTED |
| 11 | Execution engine | Judge0 CE 1.13.1 (isolate sandbox) with its own Postgres and Redis | IMPLEMENTED |
| 12 | Evaluation | One Judge0 submission per test case, batch call, verdict right/wrong/error/tle | IMPLEMENTED |
| 13 | File / media storage | Avatar upload is a placeholder; S3 disk defined but Flysystem S3 package not in `composer.json` | NOT PRESENT |
| 14 | Background work | Redis queue, `queue:work redis --tries=1 --timeout=120`, 2 workers, `failed()` handlers | IMPLEMENTED |
| 15 | Integrations | Gmail SMTP; Sanctum used only for `GET /api/user`; Telescope local only | PARTIAL |
| 16 | Deployment | One Ubuntu VM, Docker Compose, FrankenPHP/Caddy automatic HTTPS, `restart: unless-stopped`, app Redis `appendonly yes` | IMPLEMENTED |

## Judging flow

1. `SubmissionController` validates and throttles (10 submits/min, 30 runs/min per user) and dispatches `SubmitAndCheckAllTestcasesJob` or `RunSamplesJob`.
2. The worker POSTs a batch to Judge0 `/submissions/batch`, one entry per test case, and polls every 0.4 s for up to 90 s.
3. Verdict is written to MySQL; `explored_problems` is upserted when solved. Run results live in the **file** cache under `run:{id}` for 10 minutes.
4. Hidden test cases are never sent to the browser (only `is_trivial` samples).
5. Submissions pending more than 5 minutes are closed when viewed.

## What is shared on the single VM

Web, MySQL, Redis, both queue workers and the Judge0 stack all share the same CPU and memory. The only measurement in the repository is a README load test: 100 simultaneous Run requests on a 2 vCPU VM, all correct, median wait about 27 s. No other capacity data exists.

## Gaps found (evidence-based)

- Sessions and cache use the `file` driver, so the web tier cannot be scaled to a second instance without changing the drivers.
- No CI/CD, no staging, no backups, no monitoring, no scheduler process (`Console\Kernel` schedules only `telescope:prune`).
- `testcases.problem_id`, `explored_problems`, `related_topics`, `similar_problems` have no indexes or foreign keys; `explored_problems` has no primary key.
- Route caching is disabled because of a closure route.
- Judge0 runs privileged containers on the same VM as the application.
- Legacy models `Description` and `TcParameter` have no tables; `UserController` is unrouted.

## Limits of this analysis

Static reading only. No runtime profiling, query logs or load test was possible, so N+1 queries and slow queries are not confirmed; they are listed as items to measure in [PERFORMANCE-TESTING.md](PERFORMANCE-TESTING.md).
