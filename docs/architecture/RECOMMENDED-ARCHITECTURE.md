> **Note:** this document was written for the earlier PHP/Laravel backend. The backend is now Python/FastAPI (`backend/`). Framework names, file paths and commands here are out of date; the [README](../../README.md) is current. The two-machine layout, judging flow and data model are unchanged.

# Recommended architecture for 300 concurrent students

Diagrams: [recommended production](recommended-production-architecture.svg) · [VPS deployment](vps-deployment-architecture.svg) · [queue and workers](queue-worker-architecture.svg) · [execution pipeline](code-execution-pipeline.svg) · [failure handling](failure-recovery-architecture.svg).

Status: **PROPOSED** unless it says IMPLEMENTED. Implemented on this branch: the two-machine split, Redis sessions and cache, named queues and two worker pools, indexes and the `explored_problems` unique key, `maxmemory`, WireGuard link, preflight check, backups. No capacity is guaranteed; see [CAPACITY-PLANNING.md](CAPACITY-PLANNING.md) and [PERFORMANCE-TESTING.md](PERFORMANCE-TESTING.md).

## Principles

1. Keep the modular monolith. The repository does not justify microservices.
2. Separate **trusted** work (web, database) from **untrusted** work (running student code) onto different machines.
3. Make the web tier stateless so a second instance can be added later without redesign.
4. Prefer free, open-source parts; every part must be movable to another VPS by changing environment variables.

## Layout

| Machine | Runs | Why |
|---|---|---|
| VPS 1 (application) | FrankenPHP/Caddy, Laravel, dispatch workers, MySQL 8, Redis | Trusted code and data; one place to back up |
| VPS 2 (execution) | Judge0 API, Judge0 workers, its Postgres and Redis | Untrusted code isolated; no database credentials, no app secrets |
| Cloudflare free plan | DNS, TLS, static cache, basic DDoS filtering | Free; hides nothing unless the origin only accepts Cloudflare addresses |
| External storage | Videos and large files | Not served through VPS 1 |

Fallback with one VPS: [VPS deployment diagram](vps-deployment-architecture.svg), option B.

## Component decisions

**Database.** Keep MySQL 8 on VPS 1 first. The code already runs on it; moving engines is churn with no evidence of benefit. Move it to its own VPS only when DB CPU or I/O wait is the measured bottleneck. Free managed databases usually have connection and storage limits and are shared; treat them as a backup target, not the primary.

**Queue.** Keep the Redis queue (IMPLEMENTED). RabbitMQ adds an operations burden for no feature the app uses. A database queue would add write load to MySQL during spikes. Add named queues (exam, submit, run, mail) so run requests do not delay exam submissions.

**Cache and sessions.** Move `SESSION_DRIVER` and `CACHE_DRIVER` from `file` to Redis, including the `run:{id}` result cache. Use one Redis with persistence on; if memory is tight, use two instances so cache eviction can never drop queued jobs. This branch uses one Redis with `noeviction` and a `maxmemory` cap.

**Storage.** Course materials and videos do not exist in the code today. When added, store files in object storage or an external video host and serve them directly, not through PHP.

**Code execution.** Judge0 with isolate is already in place. Requirements for the execution VPS:

- No route to MySQL or application Redis; only the dispatch workers may reach port 2358.
- No internet egress for student code (Judge0's default). Host egress lock is optional, a last step in `deploy/firewall-judge.sh`, because it blocks updates and image pulls until lifted.
- Memory and process limits per run (repo values: Java floor 2,000,000 KB, JS 1,048,576 KB).
- Worker count chosen from measured cores and worst-case memory, not guessed.

**Isolation options.** Judge0 needs privileged containers and cgroup access, so plain Docker is not a strong boundary by itself; the VM boundary (separate VPS) is the main protection. gVisor supports x86_64 and ARM64 and runs Docker containers, but whether Judge0's isolate works inside it is unverified and must be tested before relying on it. Firecracker needs KVM, which most low-cost VPS plans do not expose; not recommended at this stage.

**Result delivery.** Polling is sufficient. WebSockets/Reverb would add a moving part and are not needed to reach 300 users.

## Application changes (IMPLEMENTED unless noted)

- Sessions, cache and run results in Redis (environment change; `SESSION_CONNECTION=cache`).
- `JUDGE0_URL` and `JUDGE0_AUTH_TOKEN` environment driven; `deploy/check-judge.sh` proves the link and token.
- Indexes on `testcases.problem_id` and `submissions`, a unique key on `explored_problems(user_id, problem_id)` with race-safe writes (migrations `2026_12_17_000001/2`).
- Named queues `submit` and `run`, served by two worker pools (`queue-submit`, `queue-run`) so neither starves the other.
- PROPOSED: autosave for exams, if exams are in scope, as an upsert of the latest draft; judging that releases the worker between polls.

## Trade-offs

Two machines add a network hop and one more thing to patch. Co-locating MySQL and the web tier is cheaper but couples their failures. Redis shared by cache and queue is simpler but riskier under memory pressure.
