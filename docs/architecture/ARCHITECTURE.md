> **Note:** this document was written for the earlier PHP/Laravel backend. The backend is now Python/FastAPI (`backend/`). Framework names, file paths and commands here are out of date; the [README](../../README.md) is current. The two-machine layout, judging flow and data model are unchanged.

# CodePrince architecture

Reverse-engineered from the repository at commit `9d51348` (`kuga-2204/code-prince`). Every box and arrow in the diagrams below corresponds to code, configuration or migrations in that commit. Anything the README claims but the code does not show is flagged, and anything absent is listed under [Gaps](#gaps-and-unclear-details).

| Diagram | Editable source | Image |
| --- | --- | --- |
| High-level system architecture | [`system-architecture.mmd`](system-architecture.mmd) | [SVG](system-architecture.svg) |
| Component architecture | [`component-architecture.mmd`](component-architecture.mmd) | [SVG](component-architecture.svg) |
| Database ER diagram | [`database-er-diagram.mmd`](database-er-diagram.mmd) | [SVG](database-er-diagram.svg) |
| Authentication flow | [`authentication-flow.mmd`](authentication-flow.mmd) | [SVG](authentication-flow.svg) |
| Data flow | [`data-flow-diagram.mmd`](data-flow-diagram.mmd) | [SVG](data-flow-diagram.svg) |
| Distributed infrastructure (proposed) | [`distributed-infrastructure.mmd`](distributed-infrastructure.mmd) | [SVG](distributed-infrastructure.svg) |
| Code execution pipeline | [`code-execution-pipeline.mmd`](code-execution-pipeline.mmd) | [SVG](code-execution-pipeline.svg) |
| Scalability and deployment evolution | [`scalability-evolution.mmd`](scalability-evolution.mmd) | [SVG](scalability-evolution.svg) |

Companion documents: [SCALABILITY.md](SCALABILITY.md) (distributed design, bottlenecks, improvement order) and [DEPLOYMENT.md](DEPLOYMENT.md) (environments, CI/CD, configuration).

**Status labels and styling.** Every component is one of **IMPLEMENTED** (purple, solid border), **PARTIALLY IMPLEMENTED** (amber, dashed), **PROPOSED** (blue, dashed) or **FUTURE** (grey, dotted). The first five diagrams show the repository as it is, so they contain IMPLEMENTED components plus amber PARTIAL and grey "not implemented" notes; the last three add PROPOSED and FUTURE components.

To re-render after editing: `mmdc -i <name>.mmd -o <name>.svg -c mermaid-theme.json -b '#0b1020'` (Mermaid CLI). `mermaid-theme.json` holds the dark navy/purple/blue theme.

## 1. Overall architecture

CodePrince is a **server-rendered Laravel 10 monolith with a Vue 3 front end delivered through Inertia.js**, plus an asynchronous **judging pipeline**. Pages are returned by Laravel controllers as Inertia responses; only the code editor talks to JSON endpoints with Axios (run, submit, polling).

Production runs as Docker Compose services on **one VM** (`docker-compose.prod.yml`):

- `web`: FrankenPHP (Caddy plus PHP) serves HTTPS and the Laravel app.
- `queue`: Laravel queue workers (`queue:work redis --tries=1 --timeout=120`).
- `mysql`, `redis`: application database and job queue.
- `server`, `worker`, `judge-db`, `judge-redis`: a Judge0 CE 1.13.1 stack that compiles and runs student code in its `isolate` sandbox, reachable only on the internal Compose network.

Only `web` publishes ports (80 and 443). Outbound, the app uses Gmail SMTP, and Caddy requests certificates automatically.

## 2. Technology stack

| Layer | Technology | Evidence |
| --- | --- | --- |
| Frontend | Vue 3, Inertia.js (`@inertiajs/vue3`), Tailwind CSS, Vite, Ziggy (named routes in JS), Axios, Ace editor, FontAwesome | `package.json`, `resources/js` |
| Backend | PHP (`^8.1` in `composer.json`; 8.3 in the README and Docker image), Laravel 10, Eloquent ORM, Laravel Queue, Laravel Mail | `composer.json`, `README.md` |
| Auth | Laravel Breeze scaffolding, session guard, bcrypt hashing | `routes/auth.php`, `User` casts |
| Database | MySQL 8 (production), SQLite (local and tests) | `docker-compose.prod.yml`, `.env.example`, README |
| Queue, cache, sessions | Redis 7 (queue db 0, cache and sessions db 1); the old `.env` template used the file driver | `deploy/.env.production.example` |
| Code execution | Judge0 CE 1.13.1 (server, workers, Postgres, Redis) | `docker-compose.prod.yml`, `app/Services/Judge.php` |
| Serving | FrankenPHP with Caddy, automatic HTTPS | `deploy/Caddyfile` |
| Infrastructure | Docker Compose on one Ubuntu VM, `deploy/setup-vm.sh` | `deploy/` |
| Dev tooling | PHPUnit, Pint, Telescope (local only) | `composer.json`, `AppServiceProvider` |

## 3. Main modules

Status key: **IMPLEMENTED** (routed and used), **PARTIALLY IMPLEMENTED** (code present but incomplete or unused), **Not present** (named in your template, absent from the repository; recommendations for some of these are PROPOSED in [SCALABILITY.md](SCALABILITY.md)).

| Module | Status | Where it lives |
| --- | --- | --- |
| Authentication (login, logout, password reset) | IMPLEMENTED | `routes/auth.php`, `Http/Controllers/Auth/*` |
| Email verification | PARTIALLY IMPLEMENTED: routes exist, but `User` does not implement `MustVerifyEmail`, so it is never required | `routes/auth.php`, `User.php` |
| Authorization (roles) | IMPLEMENTED | `EnsureRole`, `EnsureUserIsAdmin`, `User::canAccessProblem` |
| Account management (admin creates, imports, edits, deletes, resets passwords) | IMPLEMENTED | `Admin/StudentController`, `Admin/FacultyController`, `Admin/AccountController`, `Roster` |
| Course management (courses, topics, enrolment, faculty assignment) | IMPLEMENTED | `Admin/CourseController`, `Course`, `Topic`, `CourseFaculty` |
| Problem authoring (statement, examples, hints, constraints, starter code, test cases, CSV import/export) | IMPLEMENTED | `Admin/ProblemController`, `Admin/TestcaseController`, `TestcaseCsv` |
| Problem browsing and coding | IMPLEMENTED | `ProblemController`, `EditorPage.vue`, `CodeEditor.vue` |
| Code execution (Run on samples/custom input) | IMPLEMENTED | `SubmissionController::run`, `RunSamplesJob` |
| Assessment and evaluation (judge against all tests, verdicts) | IMPLEMENTED | `SubmitAndCheckAllTestcasesJob`, `Judge` |
| Progress tracking (per-course progress, heat map, leaderboard rank) | IMPLEMENTED | `ProgressController`, `Progress` service, `explored_problems` |
| Faculty dashboards and CSV reports | IMPLEMENTED | `FacultyController`, `Progress::csv` |
| Admin dashboard (overall progress, leaderboard) | IMPLEMENTED | `Admin/DashboardController` |
| Profile (edit, change password, delete account) | IMPLEMENTED | `ProfileController` |
| Token API | PARTIALLY IMPLEMENTED: only `GET /api/user` behind `auth:sanctum`; the UI does not call it | `routes/api.php` |
| Avatar upload | PARTIALLY IMPLEMENTED: `ProfileController::update` calls `Storage::set` with a fake image URL, and only when an avatar is already set; the form shows an image but has no working upload | `ProfileController.php`, `Profile/Edit.vue` |
| Notifications | PARTIALLY IMPLEMENTED: only emails (temporary password, password reset, email verification routes); no in-app or push notifications | `AccountCreated`, `Roster` |
| Scheduled tasks | PARTIALLY IMPLEMENTED: `Console\Kernel` schedules only `telescope:prune`, and no scheduler process is defined in the compose file | `Console/Kernel.php`, `docker-compose.prod.yml` |
| File and media storage | Not present: spreadsheet uploads are parsed from the request and not kept; no object storage | `app/`, `config/filesystems.php` |
| Analytics | IMPLEMENTED (basic): counts, rank and heat map computed per request | `Progress` service |
| Lessons or lecture content | Not present: topics only group problems | no lesson tables or controllers |
| Timed exams, plagiarism checks, custom output checkers | Not present | README "Limitations" |
| Live updates over WebSockets | Not present: Echo setup is commented out and the UI polls | `resources/js/bootstrap.js`, `BROADCAST_DRIVER=log` |
| Automated backups, email-delivery monitoring | Not present | README "Operations" |

## 4. Database structure

MySQL 8 in production (see the [ER diagram](database-er-diagram.svg)). Migrations define:

- **Accounts:** `users` (adds `role`, `reg_no`, `faculty_id`, `dept`, `year`, `section`, `phone`; `is_admin` is kept in sync with `role`), `password_reset_tokens`.
- **Courses:** `courses`, `course_user` (enrolment), `course_faculty` (assignment with optional dept/year/section), `faculty_student` (explicit mapping).
- **Problems:** `problems`, `difficulties`, `topics`, `related_topics`, `similar_problems`, `examples`, `hints`, `constraints`, `scaffholdings` (starter code per language), `testcases` (`is_trivial = true` marks the visible samples).
- **Activity:** `submissions` (code, language, status, passed/total counts, runtime), `explored_problems` (per user and problem: `attempted` or `solved`).
- **Framework:** `jobs`, `failed_jobs`, `personal_access_tokens`, `migrations`.

Two things the diagram makes visible that the README does not state:

1. **Several relationships are logical only, with no database constraint**: `problems.course_id`, `problems.difficulty_id`, `topics.course_id`, `testcases.problem_id`, `related_topics`, `similar_problems` and `explored_problems`. Deleting a parent row will not cascade to or be blocked by these tables.
2. **`explored_problems` has no primary key**, so "one row per student per problem" is enforced only by application code.

The `jobs` table exists but production uses Redis (`QUEUE_CONNECTION=redis`); `.env.example` defaults to `sync`.

## 5. Authentication and authorization

See the [authentication flow](authentication-flow.svg).

- **No public registration.** The registration routes were removed. An admin creates accounts one by one or by `.xlsx`/`.csv` import. `Roster` generates a random 10-character password, stores it hashed and emails it through `AccountCreated`.
- **Login:** `POST /login` runs `LoginRequest`, which limits failed attempts (5 per email and IP), calls `Auth::attempt`, regenerates the session and redirects to the intended URL or `/dashboard`.
- **Session:** classic cookie session with the `file` driver, CSRF protection on web routes, encrypted cookies. Sessions are not in Redis or the database.
- **Role-based access:** the `role` column holds `admin`, `faculty` or `student`.
  - `/admin/*` requires `auth` plus `admin` (checks `is_admin`).
  - `/faculty/*` requires `auth` plus `role:faculty,admin`.
  - `/progress` requires `role:student`.
  - Other student routes require only `auth`; `User::canAccessProblem` then allows a student only into **active, enrolled courses and published problems**, and faculty only into courses they are assigned to.
  - `GET /dashboard` redirects each role to its own home.
- **Faculty visibility of students:** by explicit mapping (`faculty_student`) or by a `course_faculty` assignment that matches the student's course, dept, year and section (`Progress::studentsOfFaculty`).

## 6. Communication between components

| From | To | How |
| --- | --- | --- |
| Browser | `web` | HTTPS; Inertia page visits and Axios JSON calls with the session cookie |
| Controllers | MySQL | Eloquent models and query builder |
| `SubmissionController` | Redis | dispatches `RunSamplesJob` or `SubmitAndCheckAllTestcasesJob` |
| `SubmissionController` and `RunSamplesJob` | File cache | run state stored under `run:{id}` for 10 minutes (web and workers share the `app-storage` volume) |
| Queue worker | Judge0 | HTTP `POST /submissions/batch`, then polling `GET /submissions/batch` every 0.4 s for up to 90 s |
| Queue worker | MySQL | verdict, counts and runtime on `submissions`; `explored_problems` updated on a pass |
| Browser | `web` | polls `GET /submissions/{id}` or `GET /problems/{id}/run/{runId}`; there is no push channel |
| `Roster` | Gmail SMTP | synchronous `Mail::send` during the request (not queued) |
| Caddy | Let's Encrypt | automatic certificate issuance |

## 7. Important architectural decisions

1. **Inertia instead of a separate SPA and API.** Laravel owns routing and authorization; Vue renders the pages. This is why there is almost no JSON API.
2. **Asynchronous judging.** Submit and Run return `202` immediately and a worker does the slow work, so web threads are not held by a class pressing Run together. The Caddyfile also raises FrankenPHP to 48 PHP threads; its comment says Run holds a thread while waiting for the judge, but Run is now queued, so that comment may be stale.
3. **Judge0 isolated from the app.** Student code runs only in Judge0's `isolate` sandbox on an internal network, never in the Laravel process. The Judge0 container is privileged and the VM must use cgroup v1.
4. **Hidden tests never reach the browser.** The problem page loads only `is_trivial` test cases, Run uses only samples or the student's own input, and a failing hidden input is withheld from the verdict.
5. **Failure containment.** Jobs use `tries = 1` with a `failed()` handler, and `SubmissionController::show` closes any submission still pending after 5 minutes as `error`. Run and submit are throttled per user (30 and 10 per minute).
6. **Derived analytics, not precomputed.** Leaderboard, heat map and reports are computed from `explored_problems` and `submissions` per request.
7. **Dependency-free spreadsheet reader.** `.xlsx` is parsed with `ZipArchive` and `SimpleXML`.
8. **One-VM deployment.** Simple and cheap, at the cost of the website, database and judge sharing CPU and memory.

## Gaps and unclear details

- **Backups:** none configured; MySQL, Redis and Judge0 data live in Docker volumes on the single VM.
- **Single point of failure and scaling:** `docker-compose.prod.yml` runs everything on one VM. Sessions and cache now live in Redis, so the `web` container can be scaled out; `docker-compose.app.yml` + `docker-compose.judge.yml` split off the untrusted Judge0 machine.
- **Email verification is not enforced** (see section 3). Because accounts are admin-created this matters little today, but the routes suggest otherwise.
- **Dead or legacy code:** `Description` and `TcParameter` models have no migrations or table. `UserController` has no route. `similar_problems` and `related_topics` are used by models but have no constraints.
- **Admin and faculty asymmetries:** `/progress` is student-only (`role:student`), and `GET /submissions/{id}` allows the owner or an admin but not faculty. This may be intended but is not documented.
- **Stuck-submission cleanup is lazy:** a pending submission is only closed when someone requests it, and a pending Run has no equivalent beyond its 10-minute cache expiry.
- **Mail is synchronous**, so a slow SMTP server slows the import request. Failures are caught and reported per row.
- **Output comparison is text-only**, with no custom checker for multiple valid answers or floating-point tolerance (README).
- **Judge0 `MAX_*` and queue limits** are in `judge0.env`, which is not committed, so actual production limits could not be verified from the repository.
- **Not verified by running the system:** this document is a static reading of the code. Runtime behaviour such as the quoted capacity of 30 to 50 concurrent students comes from the README, not from my own test.

## Production planning set (300 concurrent students)

Documents: [EXISTING-ARCHITECTURE](EXISTING-ARCHITECTURE.md) · [RECOMMENDED-ARCHITECTURE](RECOMMENDED-ARCHITECTURE.md) · [SCALABILITY](SCALABILITY.md) · [CAPACITY-PLANNING](CAPACITY-PLANNING.md) · [PERFORMANCE-TESTING](PERFORMANCE-TESTING.md) · [SECURITY-ARCHITECTURE](SECURITY-ARCHITECTURE.md) · [DEPLOYMENT](DEPLOYMENT.md) · [COST-ANALYSIS](COST-ANALYSIS.md)

Diagrams: [recommended production](recommended-production-architecture.svg) · [VPS deployment](vps-deployment-architecture.svg) · [queue and workers](queue-worker-architecture.svg) · [300-user workload](workload-300-users.svg) · [failure recovery](failure-recovery-architecture.svg)
