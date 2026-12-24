> **Note:** this document was written for the earlier PHP/Laravel backend. The backend is now Python/FastAPI (`backend/`). Framework names, file paths and commands here are out of date; the [README](../../README.md) is current. The two-machine layout, judging flow and data model are unchanged.

# CodePrince scalability and distributed infrastructure

This document describes how CodePrince works **today** and how it can grow away from its single-VM deployment. It is a proposal built on the code in the repository (commit `9d51348`); nothing marked PROPOSED or FUTURE exists yet.

**Status labels used throughout**

| Label | Meaning |
| --- | --- |
| **IMPLEMENTED** | Exists in the repository and is used |
| **PARTIALLY IMPLEMENTED** | Exists but incomplete or not wired in |
| **PROPOSED** | Recommended, not in the repository |
| **FUTURE** | Advanced capability for a later stage, only if load justifies it |

**No capacity is guaranteed here.** The only measurement in the repository is a README load test on a 2 vCPU / 4 GB VM: 100 simultaneous Run requests, all 100 correct, median wait about 27 seconds. Every number a stage would support has to come from a load test of that stage, not from this document.

Diagrams: [`distributed-infrastructure`](distributed-infrastructure.svg), [`code-execution-pipeline`](code-execution-pipeline.svg), [`scalability-evolution`](scalability-evolution.svg).

## 1. What exists today

| Capability | Status | Evidence |
| --- | --- | --- |
| Judging runs outside the web request (queued jobs) | IMPLEMENTED | `SubmitAndCheckAllTestcasesJob`, `RunSamplesJob`, `QUEUE_CONNECTION=redis` |
| Judge0 sandbox on an internal network | IMPLEMENTED | `docker-compose.prod.yml` |
| Judge0 workers scale by replica count | IMPLEMENTED (on one VM) | README: `--scale worker=N`, `--scale queue=N` |
| Per-user rate limits (10 submits, 30 runs per minute) | IMPLEMENTED | `RouteServiceProvider`, `config/judge.php` |
| Job failure handling and stuck-submission cleanup | IMPLEMENTED | `failed()` handlers, 5-minute expiry in `SubmissionController::show` |
| Same Docker image for web and workers | IMPLEMENTED | `Dockerfile`, `x-app` in compose |
| Multiple web instances, load balancer, CDN | Not present | single `web` service publishes 80/443 |
| Managed or replicated database, backups | Not present | README: "Backups are not configured" |
| Redis for cache and sessions | IMPLEMENTED (production template) | `SESSION_DRIVER=redis`, `CACHE_DRIVER=redis` in `deploy/.env.production.example` |
| Object storage for uploads and media | Not present | no upload storage; avatar code is a placeholder (PARTIALLY IMPLEMENTED) |
| Monitoring, error tracking, central logs | Not present | `LOG_CHANNEL=stderr` only; Telescope is local-only |
| CI/CD, staging environment | Not present | no `.github`, no pipeline files |

## 2. Existing bottlenecks, most serious first

1. **One VM runs everything.** Web, MySQL, Redis, queue workers and the whole Judge0 stack share 2 vCPU and 4 GB in the reference setup. Heavy judging slows the website, and one failure takes the whole platform down (README "Limitations").
2. **No backups.** A disk loss or bad migration loses all accounts, problems and submissions.
3. **The web tier cannot be duplicated as it stands.** Sessions and cache use the local file driver. Worse, the Run result state (`run:{id}`) lives in the file cache, so a second web instance without a shared volume would return 404 when the browser polls it. The `app-storage` Docker volume currently masks this.
4. **Judge0 privileged containers and cgroup v1.** The sandbox needs `privileged: true` and a VM switched to cgroup v1, which limits where it can run and means it must be isolated from everything else.
5. **Missing database indexes.** `testcases.problem_id` and `explored_problems(user_id, problem_id)` have no index or key in the migrations, and neither has a foreign-key constraint, so MySQL creates no implicit index. Every submission loads test cases by `problem_id`, and every leaderboard and dashboard query joins `explored_problems`. `related_topics` and `similar_problems` are in the same position. This is cheap to fix and matters more as rows grow.
6. **Analytics computed per request.** Leaderboard, rank and heat map are aggregated from `explored_problems` and `submissions` on every page view with no caching.
7. **Mail is sent inside the request.** `Roster::importStudents` and password resets call `Mail::send` synchronously, so a slow SMTP server stalls the admin's import. Gmail also caps daily volume (README: roughly 500 per day).
8. **`tries = 1` on judging jobs.** One transient Judge0 or network error fails the submission and the student must resubmit.
9. **Lazy cleanup.** A stuck submission is closed only when someone requests it; nothing sweeps them on a schedule. The scheduler is not running anyway: `Console\Kernel` schedules only `telescope:prune` and there is no scheduler process in the compose file.
10. **Result delivery by polling.** Each waiting student polls `GET /submissions/{id}`. This is simple and works, but adds request load during a burst such as an exam.
11. **Deploy has downtime and a race.** Redeploying is `up -d --force-recreate`, and the `web` entrypoint runs `migrate --force` on every start, which would race if several web instances started together.
12. **Route caching is disabled** because `routes/web.php` contains a closure route. This is a small startup cost, not a scaling blocker.

## 3. Distributed infrastructure design (PROPOSED)

The principle is that no single machine runs everything. The design splits the platform into tiers that fail and scale independently. See the [infrastructure diagram](distributed-infrastructure.svg).

| Tier | Contents | Scaling | Status |
| --- | --- | --- | --- |
| Edge | CDN with WAF, load balancer with health checks | managed | PROPOSED |
| Application | Laravel API instances, one scheduler | add instances behind the load balancer | PROPOSED (image is IMPLEMENTED) |
| Background | Judge dispatch workers (`queue:work`), mail and analytics workers | add workers by queue depth | judge dispatch workers IMPLEMENTED; others PROPOSED |
| Data | MySQL primary, Redis for cache and sessions, Redis for queues | vertical first, read replica later | primary and queue Redis exist on the VM; managed/replica PROPOSED or FUTURE |
| Execution | Judge0 API, Judge0 worker nodes, its Postgres and Redis | add worker nodes | single-VM stack IMPLEMENTED; separate nodes PROPOSED |
| Storage | Object storage behind the CDN for materials and uploads | managed | PROPOSED (nothing stored today) |
| Observability | logs, metrics, error tracking, uptime checks, backups | managed or self-hosted | PROPOSED |

The code stays a **modular monolith**. Nothing here requires splitting Laravel into microservices. The judging engine is already a separate system (Judge0), and background workloads already run as separate processes from the same image.

## 4. Horizontal scaling and stateless API design (PROPOSED)

To run more than one API instance, these things must move out of the instance:

| State today | Move to | Config change |
| --- | --- | --- |
| Sessions in files | Redis | `SESSION_DRIVER=redis` |
| Cache in files, including `run:{id}` Run results | Redis | `CACHE_DRIVER=redis` |
| Local disk for storage | Object storage | `FILESYSTEM_DISK=s3` (the disk is defined in `config/filesystems.php`, but the Flysystem S3 package is not in `composer.json` and would need adding) |
| Migrations on container start | One release step | stop setting `RUN_MIGRATIONS=1` on every instance |
| Scheduled tasks | Exactly one scheduler | run `schedule:work` on a single container |
| TLS terminated by Caddy | Load balancer or CDN | `TrustProxies` already exists in the middleware stack |

Also needed: a **health endpoint** for the load balancer (Laravel 10 has none by default), a graceful shutdown so in-flight requests finish during a deploy, and rate limits keyed in Redis so throttling is shared across instances. Throttles already key on user id, so this is only a store change.

## 5. Database scalability

Work in this order, and stop when load no longer justifies the next step.

1. **Managed MySQL with automated backups and point-in-time recovery** (PROPOSED). This fixes the largest durability risk and gives failover options. Test a restore before relying on it.
2. **Fix indexes and constraints** (IMPLEMENTED for `testcases`, `explored_problems` and `submissions` in migrations `2026_12_17_000001` and `000002`, which also collapse existing duplicate `explored_problems` rows; `related_topics` and `similar_problems` remain PROPOSED): index `testcases.problem_id`, add a unique key on `explored_problems(user_id, problem_id)` (this also enforces the "one row per student per problem" rule that code currently enforces alone), index `related_topics` and `similar_problems`. Check existing rows for duplicates first.
3. **Connection budget.** The compose file sets `--max-connections=100`, and FrankenPHP is allowed 48 threads plus every queue worker. Count connections before adding instances, and add a pooling proxy (FUTURE) when instances times threads approach the database limit.
4. **Cache the expensive reads** (see section 6) before adding replicas.
5. **Read replica** (FUTURE) for dashboards, reports and the leaderboard. Remember replication lag: a student must not see a stale verdict, so verdict reads stay on the primary.
6. **Query review.** Capture slow queries from the managed service and tune from evidence. `Progress::studentsOfFaculty` builds nested subqueries per assignment and is the first place to look.
7. **Data growth.** `submissions.code` stores full source text. Plan a retention rule (for example, keep the latest N accepted and failed attempts per problem per student). Partitioning `submissions` by date (FUTURE) is only justified when the table is large enough for maintenance to hurt. Sharding is not justified for this workload.

## 6. Caching strategy (PROPOSED)

| What | Key and TTL | Invalidate when |
| --- | --- | --- |
| Sessions | Redis, 120 min (`SESSION_LIFETIME`) | logout |
| Run results `run:{id}` | Redis, 10 min (as today) | expiry |
| Course and problem statements | per problem or course, minutes to hours | admin edits a problem, course, topic or its test-case set |
| Leaderboard and per-course progress | per course, 30 to 120 s | a verdict `right` for a student in that course (or accept short staleness) |
| Heat map | per user, minutes | new submission by that user |

Rules: never cache hidden test cases or any per-user data under a shared key; keep a separate Redis for queues so an eviction policy on the cache can never drop jobs. Prefer short TTLs over complicated invalidation first.

## 7. Code execution scalability

The pipeline is shown in the [code execution diagram](code-execution-pipeline.svg).

**Today (IMPLEMENTED):** the API validates, stores the submission as `queued`, and dispatches a job. A queue worker posts every test case to Judge0 in one batch and polls every 0.4 seconds for up to 90 seconds. Judge0 workers run each case in the `isolate` sandbox with the problem's CPU time limit and memory limit (with a higher memory floor for Java and JavaScript), capped by `MAX_CPU_TIME_LIMIT`, `MAX_WALL_TIME_LIMIT`, `MAX_MEMORY_LIMIT` from `judge0.env`. `MAX_QUEUE_SIZE` is 2000 so a burst queues instead of being rejected. The API never executes student code.

**Proposed changes**

1. **Move the Judge0 stack to its own VM or VMs** so judging can never starve the web tier. This is the single most valuable infrastructure change.
2. **Separate worker pool for execution nodes.** Add Judge0 worker nodes on dedicated VMs that share the Judge0 API's Redis and Postgres over a private network. Check the Judge0 documentation for your version before relying on workers spread across machines.
3. **Match concurrency end to end.** Total queue-worker slots, Judge0 worker slots and CPU cores should agree. More dispatch workers than the judge can run only moves the queue into polling loops.
4. **Named queues with priority** (`exam`, `submit`, `run`) so practice runs never delay graded work. Run workers with `--queue=exam,submit,run`.
5. **Retry only infrastructure failures.** Allow one or two retries with backoff when Judge0 is unreachable or times out, and never retry when the code itself failed. Judging is idempotent because the verdict overwrites the same submission row.
6. **Queue monitoring and alerts** on depth, wait time and failure rate. Laravel Horizon is the usual tool for a Redis queue.
7. **A scheduled sweeper** that closes submissions stuck in `queued` or `processing`, instead of waiting for someone to open them.
8. **Malicious-code protection.** Already in place: sandbox, CPU, wall-time and memory limits, 64 KB source limit, allow-listed languages, per-user throttles, Judge0 not exposed publicly. Add: a network that blocks internet egress and any route from the execution tier to MySQL, Redis or the app, no secrets on execution nodes, and process or disk quotas confirmed in Judge0's configuration. Judge0's per-submission network option is not set by the app, so check the server default for your version.
9. **Pre-scale for exams.** Add workers before a scheduled exam rather than waiting for autoscaling to react.
10. **Result push** (FUTURE): WebSockets instead of polling, only if polling load becomes a problem.

## 8. Background processing (PROPOSED)

- **Mail:** dispatch `AccountCreated` and reset emails through a queue instead of `Mail::send` in the request, and use a transactional provider with proper domain authentication instead of Gmail.
- **Notifications:** none exist beyond emails. If added, put them on the same background queue.
- **Analytics and progress:** compute leaderboard and report aggregates in a worker on a schedule, and have pages read the cached result.
- **Scheduled tasks:** run one scheduler process. The stuck-submission sweeper, cache warmers and failed-job pruning belong here.
- **Reports:** generate large faculty CSVs in a job and notify when ready, if they become slow.

## 9. High availability and recovery

| Concern | Design | Status |
| --- | --- | --- |
| Web tier | at least two instances in separate failure domains, load balancer health checks, replace unhealthy ones | PROPOSED |
| Database | managed primary with standby failover, automated backups, point-in-time recovery, tested restores | PROPOSED |
| Redis | managed Redis with replica, separate instances for cache and queues | PROPOSED |
| Execution | more than one Judge0 worker node so one loss only reduces throughput | PROPOSED |
| Multi-zone | spread tiers across zones | FUTURE |
| Disaster recovery | off-site backups plus a documented rebuild from the Docker image and `.env` templates | PROPOSED |
| Failure isolation | separate networks and resource limits per tier, queue buffering absorbs Judge0 outages | partly IMPLEMENTED (queue and internal Judge0 network) |

Set explicit recovery targets (how much data loss and how long an outage is acceptable) before choosing tiers; they decide how much the standby and multi-zone options cost.

## 10. Deployment evolution

See the [evolution diagram](scalability-evolution.svg).

**Stage 1: small user base (PROPOSED)**
- Modular monolith on one API instance.
- Managed MySQL with backups; the Judge0 stack moves to its own VM.
- Redis for sessions, cache and run state (also sets up Stage 2).
- Error tracking, uptime alerts, CI that runs tests and builds the image.
- Architectural change: split the one VM into web, data and execution machines, and fix the missing indexes.

**Stage 2: growing platform, thousands of concurrent users as a design target (PROPOSED)**
- Two or more API instances behind a load balancer with health checks; CDN for the Vite build and media.
- Separate Redis for cache or sessions and for queues; background workers; one scheduler.
- Independent Judge0 worker pool that scales on queue depth; named priority queues.
- Cached leaderboard and, if the database shows pressure, a read replica.
- Autoscaling, centralized logs, metrics and queue alerts.
- Architectural change: no per-instance state anywhere (section 4).

**Stage 3: large-scale platform (FUTURE)**
- Multi-zone API and database failover; several worker pools (exams, practice, per language).
- Container orchestration and infrastructure as code once the number of services makes manual operation error-prone.
- Extract a service (for example a judging gateway or analytics) only when it needs independent deployment or scaling. Do not split the LMS core.
- Partitioning of `submissions`, advanced caching, full observability, regular disaster-recovery drills.

**Rules.** Do not adopt Kubernetes or split services before a specific metric requires it. Extract a service only if one workload (for example judging) must scale or fail independently and the monolith cannot do that.

**Stateless checklist for Stage 2:** sessions, cache and run results in Redis (done); uploads in object storage; one scheduler instance only; the same image on every instance with configuration through environment; a health endpoint for the load balancer.

**When to move on:** use measured signals, not user counts: queue wait time during peaks, CPU on API and worker nodes, database connection and slow-query metrics, and error rate. Run a load test that mimics a full class pressing Submit at the same moment before each stage.

## 11. Cost and trade-offs

Prices are not included because they depend on provider, region and current rates, which I did not look up. The drivers and trade-offs are:

| Choice | Benefit | Cost or risk |
| --- | --- | --- |
| Managed database | backups, failover, patches handled | larger fixed bill than a container; less tuning control |
| Separate Judge0 VM | web protected from judging load; can be stopped when idle | second machine to patch; needs cgroup v1 and privileged containers |
| Load balancer and two API instances | tolerates one instance failing | doubles web compute and adds balancer cost; requires the stateless changes in section 4 |
| Redis for sessions and cache | enables scale-out and faster pages | another service to operate; sessions lost if Redis is lost without persistence |
| CDN | offloads static traffic, cuts latency | small cost; cache invalidation on deploy |
| Autoscaling workers | pays for capacity only when queued | slow to react to an exam start; needs pre-scaling |
| Read replica | offloads reports | extra instance; replication lag; code must route reads |
| Kubernetes or microservices | independent scaling at large scale | high operational cost; not justified for this team size and load yet |

Cost control: stop non-production environments when idle (the README already recommends deallocating the VM), size workers to queue behaviour rather than peak users, and scale up only around known exam windows.

## 12. Recommended improvements in implementation order

1. Automated nightly database backup to off-site storage, and test a restore (smallest effort, biggest risk removed).
2. Add the missing indexes and the unique key on `explored_problems`.
3. Add error tracking and uptime alerting, and ship logs somewhere durable.
4. Add CI (tests, style check, image build) and a staging environment.
5. Move sessions and cache to Redis; queue the emails.
6. Move the Judge0 stack to a separate VM; set the execution network rules.
7. Move MySQL to a managed service.
8. Add named queues, retry with backoff for infrastructure failures, queue monitoring and a stuck-submission sweeper.
9. Add a health endpoint, a release-time migration step and a second API instance behind a load balancer; add the CDN.
10. Cache leaderboard and progress; add the object storage and finish the avatar upload only if the feature is wanted.
11. Add a Judge0 worker pool that scales on queue depth, and load-test before each exam season.
12. Read replica, WebSocket result push and multi-zone only when measurements show the need.
