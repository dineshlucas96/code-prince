> **Note:** this document was written for the earlier PHP/Laravel backend. The backend is now Python/FastAPI (`backend/`). Framework names, file paths and commands here are out of date; the [README](../../README.md) is current. The two-machine layout, judging flow and data model are unchanged.

# Cost analysis

No prices are quoted because plans and billing change; check the provider page before committing. Free-tier terms below were looked up on 2026-12-16 and change often.

## Free and low-cost options, classified

| Option | Class | What you get | Problems for CodePrince |
|---|---|---|---|
| Oracle Cloud Always Free, Ampere A1 (Arm) | Conditional free | Docs now state 1,500 OCPU-hours and 9,000 GB-hours per month, i.e. about 2 OCPU and 12 GB. InfoQ reports the cut from 4 OCPU / 24 GB took effect 2026-06-15. | Idle instances can be reclaimed; "out of host capacity" at creation is common; keep within the limit or the Arm instances are disabled after the trial; Judge0 CE official arm64 images are not confirmed (community arm64 builds exist), so test before relying on it |
| Oracle Always Free, E2.1.Micro | Permanently free (conditional) | Up to two VMs with 1/8 OCPU and 1 GB | Too small for Judge0 or MySQL |
| Google Cloud e2-micro | Permanently free, tiny | One e2-micro (2 shared vCPU, 1 GB) in selected US regions, 30 GB disk, 1 GB egress | Too small; extras (static IP, disk, egress) cost money |
| Google Cloud $300 credit | Time-limited trial | 90 days | Expires; needs a card |
| AWS Free plan (new accounts) | Time-limited trial | $100 credit plus up to $100 more; plan runs up to 6 months | Not a standing server |
| Cloudflare free plan | Free (verify) | DNS, TLS, caching, basic DDoS | Does not hide an exposed origin IP |
| Uptime Kuma, Sentry free tier, Grafana/Prometheus, k6 | Free / open source | Monitoring and load testing | Self-hosting costs RAM and time |
| Docker Compose, Caddy/FrankenPHP (or Nginx), MySQL, Redis, Judge0 CE | Open source | The whole stack | You operate it |
| Any 4 vCPU / 8-16 GB VPS | Paid | Capacity to meet CAPACITY-PLANNING.md | Price varies by provider |

## Hidden costs

Egress and static IP charges on hyperscalers, backup storage, a domain name, transactional email beyond Gmail limits, your time for patching, and the cost of an outage during an exam.

## Practical recommendation

1. **Development, staging, small cohorts:** one Oracle A1 VPS if you can get it and Judge0 runs on Arm in a test; otherwise any small x86 VPS. This is the one-VPS fallback.
2. **300-student exam:** zero budget is unlikely to cover 4+ usable execution cores and 16 GB for Java concurrency. Lowest-cost path: keep the free machine for the app and rent a larger execution VPS only for the exam period, if your provider bills hourly. Confirm billing before relying on this.
3. Do not assume two free VPS instances will be available; design for one and keep the second as an optional move ([DEPLOYMENT.md](DEPLOYMENT.md), section 9).

## Sources

- [Oracle: Always Free resources](https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm)
- [InfoQ: Oracle cuts Always Free Ampere A1 allowance](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)
- [Google Cloud: free features and trial](https://docs.cloud.google.com/free)
- [AWS Free Tier changes (Rackspace Spot explainer)](https://spot.rackspace.com/blog/aws-free-tier)
- [gVisor FAQ](https://gvisor.dev/faq)
- [Judge0 changelog](https://www.github.com/judge0/judge0/blob/master/CHANGELOG.md)
