# Deployment plan (two VPS, one-VPS fallback)

Diagram: [VPS deployment](vps-deployment-architecture.svg). Today's single-VM steps are in [DEPLOYMENT.md](DEPLOYMENT.md). Everything here is **PROPOSED**.

## Phase 0: before moving anything

1. Take a database dump and keep a copy off the VM. Restore it on a scratch machine to prove it works.
2. Record current `.env` values in a password manager (never in the repository).
3. Create a staging copy (the one-VPS fallback is a good staging target).

## Phase 1: split Judge0 onto VPS 2

1. Provision VPS 2 (see [CAPACITY-PLANNING.md](CAPACITY-PLANNING.md)); confirm cgroup support (Judge0 1.13.1 needs cgroup v1 on the host, as on the current VM).
2. Install Docker; deploy the existing Judge0 compose and `judge0.env` there. Do not copy the application `.env`.
3. Connect VPS 1 to VPS 2 over a private network or WireGuard. Firewall VPS 2: allow only port 2358 from VPS 1, SSH from your admin address, and no outbound internet except package mirrors during maintenance.
4. On VPS 1 set the Judge0 URL environment variable to VPS 2. Run one Run request and one Submit end to end in staging.
5. Remove the Judge0 services from VPS 1's compose once verified.

## Phase 2: make the web tier stateless

1. Install Redis for cache and sessions (AOF on); change `SESSION_DRIVER` and `CACHE_DRIVER` to `redis`; keep the queue on Redis with a no-eviction policy.
2. Add indexes and the missing primary key through migrations, tested on staging first.
3. Use named queues and start workers with an explicit queue order.

## Phase 3: operations

1. Cloudflare in front; origin firewall allows only Cloudflare ranges.
2. Nightly database dump to off-site storage; weekly restore test; retention rule.
3. Uptime Kuma for site, login and Judge0 health; Sentry free tier; alert on queue depth and wait time.
4. GitHub Actions: tests, image build, manual deploy; keep the previous image for rollback.

## Rollout rule

Change one thing at a time, run the staging smoke test and the 50-user load step, then deploy. Never deploy during an exam window.

## One-VPS fallback

Run the existing compose on one machine, but: cap Judge0 CPU and memory through compose limits so MySQL and PHP keep headroom, set workers to match cores, keep the per-user throttles, add backups and monitoring, and tell faculty the expected wait during a synchronised submission. This is the zero-budget path for small groups, not a 300-student exam path (see CAPACITY-PLANNING.md).

## Migration to separate machines later

Only environment variables change: database host, Redis host, Judge0 URL, storage disk. No code change is needed if these are not hard-coded; verify with a search before the move.
