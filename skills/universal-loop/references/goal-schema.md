format_version: 1
schema: goal-registry/v1

goal_id: unique id, e.g. inbox-digest-001
name: short human label
description: 1-3 sentences on what success looks like

persona:
  profile: hermes profile name, e.g. default, research
  soul_anchor: path or selector the persona loader reads
  memory_scope: session | profile | goal

pipeline:
  id: vault-6-stage | raw-loop | ...
  module: importable module path if built
  config:
    stage_overrides: optional dict per stage

connectors:
  required: [ gmail, telegram, obsidian, filesystem ]
  forbidden: []
  env: list of required env var names

input:
  source: manual | cron | webhook | event
  params: dict of source-specific params
  files: optional list of input file globs/paths

state:
  path: ~/.hermes/loop-state/<goal_id>.jsonl
  checkpoint_every: iteration count or cron cadence
  retain: number of checkpoints to keep

runtime:
  max_iterations: 50
  retry:
    max: 3
    backoff: exponential seconds
    on: [ timeout, transient_api_error, bad_media ]
    not_on: [ human_gate_rejected, schema_error ]
  subagents: true | false
  parallel: 3
  permissions: read | write | network | execute

human_gate:
  required: true | false
  approval_channel: telegram
  auto_approve_after: 24h

completion:
  success_condition: boolean expr or function path
  deliver_to: origin | telegram | email | profile
  output_artifact: path or list of paths
