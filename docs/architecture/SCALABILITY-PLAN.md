# Scalability plan

Diagram: [scalability evolution](scalability-evolution.svg). Stage numbers are **targets to validate**, not claims. Move up a stage when a metric says so, never because a user count was reached.

## Ranked bottlenecks (from code reading; confirm by measurement)

| Rank | Bottleneck | Evidence | Impact |
|---|---|---|---|
| 1 | Judge0 CPU shared with web and database | One VM runs all; README test: median 27 s wait at 100 runs on 2 vCPU | Submission spikes slow the whole site |
| 2 | Judge0 memory floors | Java 2,000,000 KB, JS 1,048,576 KB per run | A few concurrent Java runs can exhaust a small VPS |
| 3 | Single point of failure | One VM, no backups | Outage and data loss |
| 4 | File sessions and file cache | `SESSION_DRIVER=file` | Blocks a second web instance; `run:{id}` lost if the disk is replaced |
| 5 | Judge0 test-case fan-out | One Judge0 submission per test case | Load grows with test count, not only users |
| 6 | Missing indexes | `testcases.problem_id`, `explored_problems` | Slower reads as data grows |
| 7 | Per-user throttles only | 10 submits and 30 runs per min per user | Does not cap total load |
| 8 | Polling for results | 0.4 s poll, 90 s cap | Worker slot held while waiting |
| 9 | `tries=1` jobs | Failed job is not retried | Lost verdict if worker or Judge0 hiccups; student must resubmit |
| 10 | No monitoring | None | Problems found by students |
| 11 | No CI/staging | `.github` absent | Risky deploys during exams |
| 12 | Route cache disabled | Closure route | Minor CPU cost per request |

## Stages

| Stage | Target | Change | Move on when |
|---|---|---|---|
| 1 | up to 300 concurrent | VPS 1 app + DB + Redis, VPS 2 Judge0, backups, uptime and error alerts | Queue wait p95 above target during a test, or DB CPU sustained high, or web CPU sustained high |
| 2 | 1,000 | Second web instance and load balancer (needs Redis sessions), dedicated MySQL and Redis, more Judge0 workers, CDN | One web or DB node saturated; failover needed |
| 3 | 5,000 | Read replica for reports, separate worker pools for exams and practice, autoscaled workers, central metrics | Replica lag, report queries hurting writes |
| 4 | 10,000+ | DB failover and partitioned submissions, worker orchestration, infrastructure as code, DR drills | Single-zone risk unacceptable |

Do not adopt Kubernetes or split services before a specific metric requires it. A service is extracted only if one workload (for example judging) must scale or fail independently and the monolith cannot do that.

## Stateless checklist for Stage 2

- [ ] Sessions, cache, run results in Redis
- [ ] Uploads in object storage
- [ ] One scheduler instance only
- [ ] Same image on every instance; configuration through environment
- [ ] Health endpoint for the load balancer
