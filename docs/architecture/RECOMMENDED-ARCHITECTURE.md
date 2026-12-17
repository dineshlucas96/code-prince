# Recommended architecture for 300 concurrent students

Diagrams: [recommended production](recommended-production-architecture.svg) · [VPS deployment](vps-deployment-architecture.svg) · [queue and workers](queue-worker-architecture.svg) · [execution pipeline](code-execution-pipeline.svg) · [failure handling](failure-recovery-architecture.svg).

Status: everything in this document is **PROPOSED** unless it says IMPLEMENTED. No capacity is guaranteed; see [CAPACITY-PLANNING.md](CAPACITY-PLANNING.md) and [PERFORMANCE-TESTING.md](PERFORMANCE-TESTING.md).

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

**Cache and sessions.** Move `SESSION_DRIVER` and `CACHE_DRIVER` from `file` to Redis, including the `run:{id}` result cache. Use one Redis with persistence on; if memory is tight, use two instances so cache eviction can never drop queued jobs. Set no-eviction for the queue instance.

**Storage.** Course materials and videos do not exist in the code today. When added, store files in object storage or an external video host and serve them directly, not through PHP.

**Code execution.** Judge0 with isolate is already in place. Requirements for the execution VPS:

- No route to MySQL or application Redis; only the dispatch workers may reach port 2358.
- No internet egress.
- Memory and process limits per run (repo values: Java floor 2,000,000 KB, JS 1,048,576 KB).
- Worker count chosen from measured cores and worst-case memory, not guessed.

**Isolation options.** Judge0 needs privileged containers and cgroup access, so plain Docker is not a strong boundary by itself; the VM boundary (separate VPS) is the main protection. gVisor supports x86_64 and ARM64 and runs Docker containers, but whether Judge0's isolate works inside it is unverified and must be tested before relying on it. Firecracker needs KVM, which most low-cost VPS plans do not expose; not recommended at this stage.

**Result delivery.** Polling is sufficient. WebSockets/Reverb would add a moving part and are not needed to reach 300 users.

## Small application changes this requires (none made)

- Sessions, cache and run results to Redis (environment change plus verification).
- `Judge::http` to point at a configurable Judge0 host (already environment driven in compose; confirm).
- Indexes on `testcases.problem_id` and `explored_problems(user_id, problem_id)`; add a primary key.
- Autosave for exams, if exams are in scope, as an upsert of the latest draft.

## Trade-offs

Two machines add a network hop and one more thing to patch. Co-locating MySQL and the web tier is cheaper but couples their failures. Redis shared by cache and queue is simpler but riskier under memory pressure.
