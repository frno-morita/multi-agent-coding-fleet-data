#!/bin/bash
# For every CI run on main in the study window, list job conclusions and the first failing step.
out=/work/probes/A1/ci-jobs.tsv
: > "$out"
for id in $(python3 -I -c "
import json
d=json.load(open('/work/probes/A1/ci-runs.json'))
for r in d:
  if r['createdAt'] < '2026-08-20T06':
    print(r['databaseId'])
"); do
  gh api "repos/frno-morita/northern-lights/actions/runs/$id/jobs?per_page=50" --jq ".jobs[] | [\"$id\", .head_sha[0:8], .started_at, .name, .conclusion, ([.steps[] | select(.conclusion==\"failure\") | .name] | join(\";\"))] | @tsv" >> "$out"
done
wc -l "$out"
