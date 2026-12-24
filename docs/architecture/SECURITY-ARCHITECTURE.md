# Security architecture

Status per item: IMPLEMENTED (in the repository), PARTIAL, PROPOSED.

| Area | Today | Gap | Proposed action |
|---|---|---|---|
| Authentication | Session guard, no public sign-up, login attempts limited to 5, passwords hashed | Random initial password sent by email | Force password change on first login |
| Authorization | Role middleware (`EnsureRole`, `EnsureUserIsAdmin`), `canAccessProblem` | Enrolment checks only where used | Add feature tests for each role and route |
| Email verification | Not enforced (`MustVerifyEmail` not implemented) | Wrong email can hold an account | Decide whether needed; accounts are admin-created so low priority |
| Rate limiting | 10 submits/min and 30 runs/min per user | No global cap; per-IP limits would hurt a lab sharing one IP | Keep per-user limits; add a global queue-depth guard |
| DDoS | None | Origin exposed | Cloudflare free plan; firewall origin to Cloudflare ranges only |
| HTTPS | Caddy automatic HTTPS (IMPLEMENTED) | None | Keep; HSTS |
| Secrets | `.env` on the VM | Same VM runs untrusted code | Move Judge0 to VPS 2 with no app secrets; never copy `.env` there |
| SQL injection | Eloquent / query builder | Raw queries not audited | Grep for `DB::raw` and `whereRaw` in review |
| Input validation | Form requests and controller validation | Not audited per endpoint | Add tests for submission size limits |
| Sessions | Redis driver in the production template (IMPLEMENTED) | No secure-cookie review | `SESSION_SECURE_COOKIE=true`, `same_site=lax` |
| Code execution | Judge0 isolate with limits; hidden tests never sent to browser | Privileged containers on the web VM | VPS 2, no egress, no DB route, only dispatch workers allowed on port 2358 |
| Backups | None | Data loss risk | Nightly dump off-site plus a tested restore; consider more frequent dumps during exams |
| Monitoring and logging | Telescope local only | No production visibility | Uptime Kuma, Sentry free tier, log rotation, queue-depth alert |
| Failure recovery | `failed()` handlers, `restart: unless-stopped` | No drills | Run drills in [PERFORMANCE-TESTING.md](PERFORMANCE-TESTING.md) |

## Execution isolation

Do not assume Docker isolation alone is enough. Layers, strongest first:

1. **Separate machine** with no credentials and no route to the database (IMPLEMENTED: `docker-compose.judge.yml`). The API is reachable only over a WireGuard link, behind a static token, with a host firewall allowing only Machine A (`deploy/wireguard-link.sh`, `deploy/firewall-judge.sh`). Host internet egress lock is optional (PROPOSED).
2. **Judge0 isolate** with CPU, memory, process, file and time limits (IMPLEMENTED).
3. **gVisor** runtime for the Judge0 containers: supports x86_64 and ARM64 and can run Docker containers, but compatibility with Judge0's privileged isolate use is unverified; test before adopting (PROPOSED, optional).
4. **Firecracker** micro-VMs: strongest, but needs KVM that many VPS plans do not expose, and needs a custom runner instead of Judge0; not recommended at this stage (FUTURE).

Judge0 CE 1.13.1 is the version in the repository; earlier releases had three critical vulnerabilities fixed in 1.13.1, so keep it updated and do not expose its API publicly.

## Single points of failure

| SPOF | Affordable mitigation |
|---|---|
| VPS 1 | Backups and a documented rebuild; warm standby only at Stage 2 |
| VPS 2 | A second small Judge0 node later; until then jobs fail cleanly and students retry |
| MySQL | Off-site dumps, then replica |
| Redis | AOF persistence (already on in production for the app Redis) |
| DNS / Cloudflare | Low risk; keep registrar access |
| Gmail SMTP | Daily send limits; use a transactional provider if email volume grows |
