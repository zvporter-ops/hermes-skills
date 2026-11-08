# Local Maintenance Cron Pattern

Use when creating recurring jobs that touch only local state: wiki backfill,
memory grooming, file hygiene, index linting, or vault maintenance.

## Pattern

- Workdir: absolute path to the project/vault root
- Toolsets: restrict to `["file", "terminal"]` or narrower if no shell is needed
- Model: cheap/stable model is fine; this is deterministic bookkeeping
- Delivery: `local` so output is not noisily delivered unless useful
- Prompt: include exact paths, exact actions (create/update/log/index), and an
  explicit no-fabrication clause

## Pitfalls

- Do not build local maintenance on top of unverified data sources; if the
  source is local state, the job should read before it writes.
- Do not let these jobs recursively schedule more cron jobs.
- Keep the prompt self-contained so a future run has no dependency on the
  session that created it.
