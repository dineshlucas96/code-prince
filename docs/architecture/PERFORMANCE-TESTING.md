# Performance testing plan

Targets below are **objectives to validate**, not existing performance. Do not run destructive load tests against production; use a staging copy with the same VPS sizes, or run during a maintenance window with the database restored afterwards.

## Tool choice

| Tool | Strengths | Weakness | Use |
|---|---|---|---|
| k6 (open source) | Scripts in JavaScript, thresholds that fail a run, low load-generator cost | Limited protocol extras | Primary tool |
| Locust | Python user flows, easy to model a student session | More CPU per virtual user | Alternative if the team prefers Python |
| Apache JMeter | GUI, mature | Heavy, XML plans | Not needed |

Run the generator from a separate machine so it does not steal CPU from the system under test.

## Scenarios

Each level is run for at least 10 minutes after ramp-up. Virtual users follow the student journey: log in, open dashboard, browse problem list, open a problem, Run samples, Submit, poll for the result.

| Step | Users | Purpose |
|---|---|---|
| 1 | 50 | Baseline and script validation |
| 2 | 100 | Compare with the README measurement |
| 3 | 200 | Find first knee in the curve |
| 4 | 300 | Target |
| 5 | 500 | Headroom |
| 6 | 1,000 | Stage 2 trigger data |

Three profiles at each level: A normal (think time about 8 s), B peak browsing (about 3 s), C submission spike (30% submit within 60 s using real problems with realistic test counts and languages including Java).

## What to measure

Login and session, dashboard, course and problem browsing, API latency, database latency and slow-query log, Run and Submit enqueue time, queue wait, execution completion time, CPU and RAM on each VPS, Redis memory, Judge0 failures, error rate.

## Targets to validate

| Metric | Target |
|---|---|
| Ordinary API p50 / p95 / p99 | below 150 ms / below 500 ms / below 1.5 s (p50 and p99 are suggestions) |
| Error rate | below 1% at 300 users |
| Throughput | at least the scenario rps in CAPACITY-PLANNING.md |
| DB query latency p95 | below 50 ms (suggested) |
| Queue wait | agree with faculty a limit, for example p95 below 30 s for Run |
| Execution completion | agree a limit, for example p95 below 60 s for Submit under spike |
| Resources | no sustained CPU above 85% or RAM exhaustion or swapping |
| Integrity | no lost accepted submission; every submission ends in a verdict or a clear failure |

## Pass rule

A configuration is "validated for 300 concurrent students" only if the 300-user run passes every target in all three profiles and two consecutive runs agree. Record the date, commit, VPS sizes and the test script with the result.

## Order of work

1. Enable the slow-query log and request logging on staging.
2. Seed 300 test accounts and realistic problems.
3. Run steps 1 to 6 with profile A, then B, then C.
4. Fix the top bottleneck, repeat the failing step only.
5. Run the failure drills: stop Judge0, kill a worker, restart Redis, and confirm [failure handling](failure-recovery-architecture.svg) behaves as drawn.
