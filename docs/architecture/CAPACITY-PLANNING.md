> **Note:** this document was written for the earlier PHP/Laravel backend. The backend is now Python/FastAPI (`backend/`). Framework names, file paths and commands here are out of date; the [README](../../README.md) is current. The two-machine layout, judging flow and data model are unchanged.

# Capacity planning for 300 concurrent students

Diagram: [300-user workload](workload-300-users.svg).

**Read this first.** Every number below is an **assumption or arithmetic from assumptions**, not a measurement. The only measured data in the repository is the README test (100 simultaneous Run requests, 2 vCPU VM, median wait about 27 s). No configuration here is promised to support 300 users until it passes the tests in [PERFORMANCE-TESTING.md](PERFORMANCE-TESTING.md).

## Assumptions (change them to match your real exam)

- 300 logged-in students, not all active at once.
- 8 database queries per web request, 0.15 s average PHP time, about 80 MB per PHP worker.
- 15 test cases per problem, 0.5 s per test case on one core (compile time for Java and C++ not included, so real times are longer).
- Result polling of one request per 2 s per waiting student.

## Three scenarios

| Metric | A: normal | B: peak browsing | C: submission spike |
|---|---|---|---|
| Behaviour | 1 request per 8 s per student | 1 request per 3 s per student | 90 students (30%) submit within 60 s, rest browse and poll |
| Requests per second | about 38 | about 100 | about 90 (40 browsing + 45 polling + 1.5 submits) |
| Concurrent PHP requests (rps x 0.15 s) | about 6 | about 15 | about 14 |
| Database queries per second (rps x 8) | about 300 | about 800 | about 720 |
| DB connections | about 10 | about 20 | about 20 (incl. 2 queue workers) |
| Web RAM | about 2 to 4 GB incl. MySQL and Redis | about 4 GB | about 4 GB |
| Bandwidth | low; static files cached | about 25 Mbps at 30 KB per response (assumed) | about 25 Mbps |
| Execution load | near idle | near idle | 675 core-seconds in the first minute |
| Queue | empty | empty | backlog drains at execution speed |

MySQL's default `max_connections` is 151, so connection count is not the first limit; CPU and cache hit rate are likely to be.

## Execution wait (the real constraint)

Formula: `wait = submissions x tests per submission x seconds per test / usable cores`.

| Usable cores | 90 submissions (scenario C) | All 300 submit at once |
|---|---|---|
| 2 | about 338 s | about 1,125 s |
| 3 | about 225 s | about 750 s |
| 6 | about 113 s | about 375 s |
| 7 | about 96 s | about 321 s |

Consequence: 300 students are comfortable only if submissions are spread out or tests are few. For a synchronised exam, either add execution cores, reduce tests per run, queue with clear "waiting" feedback, or stagger the exam start. These are the levers, in order of cost.

**Memory limits matter as much as cores.** The repository sets a Java memory floor of 2,000,000 KB per run. Four concurrent Java runs reserve about 8 GB, so on an 8 GB execution VPS Java concurrency must be capped near 3; on 16 GB near 6, after allowing about 1.5 GB (assumed) for the Judge0 stack. Check `COUNT` and the Judge0 limits in `judge0.env` before sizing.

## Configurations evaluated

| Configuration | As application VPS | As execution VPS | Verdict |
|---|---|---|---|
| 1 vCPU / 1 GB | Cannot hold MySQL, Redis and PHP workers comfortably | Cannot run Java within its memory floor | Not suitable |
| 2 vCPU / 4 GB | Possible for web only, at the edge for web + MySQL | 1 usable core, about 1 Java at a time | Dev, staging, or one-VPS fallback for small cohorts |
| 2 vCPU / 6 GB | Web + MySQL + Redis with limited headroom | 2 usable cores, 2 concurrent Java | Fallback; likely long spike waits |
| 4 vCPU / 8 GB | Reasonable for web + MySQL + Redis | 3 usable cores, about 3 Java | Recommended starting point for VPS 1; minimum for VPS 2 |
| 4 vCPU / 16 GB | Headroom for growth | 3 usable cores, about 6 Java | Recommended for VPS 2 if the budget allows; more cores shorten waits |

These rows are reasoning, not benchmarks.

## Recommended starting specification (to be validated)

| Role | CPU | RAM | Storage | Notes |
|---|---|---|---|---|
| VPS 1 application | 4 vCPU | 8 GB | 40 GB SSD | 12 to 16 PHP workers, MySQL buffer pool 1 to 2 GB, Redis under 512 MB |
| VPS 2 execution | 4 vCPU (more is better) | 16 GB | 60 GB SSD | Compilers and images use several GB; Judge0 Postgres small |
| Database later | 2 to 4 vCPU | 8 GB | 50 GB | Only when DB is the measured bottleneck; pool about 50 connections |
| Network | 1 Gbps shared is plenty for the API | | | Videos must not pass through VPS 1: 300 viewers at an assumed 2.5 Mbps is about 750 Mbps |

Storage growth (assumed): 300 students x 20 submissions/day x 5 KB is about 30 MB/day of submission rows; negligible against disk size, but needs retention rules.
