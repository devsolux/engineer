#!/usr/bin/env bash
# Fixture tests for check-workflow-policy.py (release-only GitHub Actions gate).
# Usage: bash scripts/test-workflow-policy.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GATE="$ROOT/scripts/check-workflow-policy.py"
FAILURES=0
SHA="3d3c42e5aac5ba805825da76410c181273ba90b1"
DIGEST="$(printf 'a%.0s' $(seq 1 64))"

TMP="$(mktemp -d "${TMPDIR:-/tmp}/workflow-policy-test.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

fixture() { # $1=file name, $2=workflow body; prints a fresh fixture root
  local dir
  dir="$(mktemp -d "$TMP/case.XXXXXX")"
  mkdir -p "$dir/.github/workflows"
  printf '%s\n' "$2" >"$dir/.github/workflows/$1"
  printf '%s\n' "$dir"
}

expect() { # label, fixture root, expected exit, expected output fragment ('' = none)
  local label="$1" dir="$2" want="$3" fragment="$4" out code=0
  out="$(python3 "$GATE" --root "$dir" 2>&1)" || code=$?
  if [[ "$code" -ne "$want" ]]; then
    echo "FAIL $label: exit $code, expected $want"
    echo "$out"
    FAILURES=$((FAILURES + 1))
  elif [[ -n "$fragment" ]] && ! grep -Fq -- "$fragment" <<<"$out"; then
    echo "FAIL $label: output lacks '$fragment'"
    echo "$out"
    FAILURES=$((FAILURES + 1))
  else
    echo "ok   $label"
  fi
}

release() { # $1=on block, $2=permissions block, $3=concurrency block, $4=steps
  printf 'name: Release\n%s\n%s\n%s\njobs:\n  publish:\n    runs-on: ubuntu-latest\n    permissions:\n      contents: write\n    steps:\n%s\n' \
    "$1" "$2" "$3" "$4"
}
ON_RELEASE=$'on:\n  push:\n    tags: [\'v*\']\n  workflow_dispatch:'
PERMS=$'permissions:\n  contents: read'
CONC=$'concurrency:\n  group: release-${{ github.ref }}\n  cancel-in-progress: false'
STEPS="      - uses: actions/checkout@$SHA # v7.0.1
      - uses: ./.github/actions/local
      - run: make dist"

# The repository itself must comply.
expect "repository complies" "$ROOT" 0 "Workflow policy: ok"

mkdir -p "$TMP/empty"
expect "no .github directory" "$TMP/empty" 0 "GitHub Actions unused"

expect "tag push + manual release" \
  "$(fixture release.yml "$(release "$ON_RELEASE" "$PERMS" "$CONC" "$STEPS")")" 0 "1 release-only workflow"
expect "manual-only release (.yaml)" \
  "$(fixture release.yaml "$(release 'on: workflow_dispatch' "$PERMS" "$CONC" "$STEPS")")" 0 ""
expect "tags-ignore only" \
  "$(fixture r.yml "$(release $'on:\n  push:\n    tags-ignore: [\'nightly-*\']' "$PERMS" "$CONC" "$STEPS")")" 0 ""
expect "empty top-level permissions" \
  "$(fixture r.yml "$(release "$ON_RELEASE" 'permissions: {}' "$CONC" "$STEPS")")" 0 ""
expect "digest-pinned container step" \
  "$(fixture r.yml "$(release "$ON_RELEASE" "$PERMS" "$CONC" "      - uses: docker://alpine@sha256:$DIGEST")")" 0 ""

expect "schedule rejected" \
  "$(fixture r.yml "$(release $'on:\n  schedule:\n    - cron: \'0 3 * * *\'' "$PERMS" "$CONC" "$STEPS")")" 1 "make schedule-audit"
expect "branch push rejected" \
  "$(fixture r.yml "$(release $'on:\n  push:\n    branches: [main]' "$PERMS" "$CONC" "$STEPS")")" 1 "limited to tags"
expect "tags plus branches rejected" \
  "$(fixture r.yml "$(release $'on:\n  push:\n    tags: [\'v*\']\n    branches: [main]' "$PERMS" "$CONC" "$STEPS")")" 1 "limited to tags"
expect "bare push rejected" \
  "$(fixture r.yml "$(release 'on: push' "$PERMS" "$CONC" "$STEPS")")" 1 "limited to tags"
expect "pull_request list rejected" \
  "$(fixture r.yml "$(release 'on: [workflow_dispatch, pull_request]' "$PERMS" "$CONC" "$STEPS")")" 1 "trigger \`pull_request\`"
expect "pull_request_target rejected" \
  "$(fixture r.yml "$(release $'on:\n  pull_request_target:\n    types: [opened]' "$PERMS" "$CONC" "$STEPS")")" 1 "trigger \`pull_request_target\`"
expect "workflow_run rejected" \
  "$(fixture r.yml "$(release $'on:\n  workflow_run:\n    workflows: [ci]' "$PERMS" "$CONC" "$STEPS")")" 1 "trigger \`workflow_run\`"
expect "release event rejected" \
  "$(fixture r.yml "$(release $'on:\n  release:\n    types: [published]' "$PERMS" "$CONC" "$STEPS")")" 1 "trigger \`release\`"

expect "missing permissions rejected" \
  "$(fixture r.yml "$(release "$ON_RELEASE" '' "$CONC" "$STEPS")")" 1 "missing top-level \`permissions"
expect "top-level write rejected" \
  "$(fixture r.yml "$(release "$ON_RELEASE" $'permissions:\n  contents: write' "$CONC" "$STEPS")")" 1 "grant writes at job level"
expect "write-all rejected" \
  "$(fixture r.yml "$(release "$ON_RELEASE" 'permissions: write-all' "$CONC" "$STEPS")")" 1 "must be a mapping"
expect "missing concurrency rejected" \
  "$(fixture r.yml "$(release "$ON_RELEASE" "$PERMS" '' "$STEPS")")" 1 "concurrency"

expect "tag-pinned action rejected" \
  "$(fixture r.yml "$(release "$ON_RELEASE" "$PERMS" "$CONC" '      - uses: actions/checkout@v7')")" 1 "full commit SHA"
expect "short SHA rejected" \
  "$(fixture r.yml "$(release "$ON_RELEASE" "$PERMS" "$CONC" "      - uses: actions/checkout@${SHA:0:12}")")" 1 "full commit SHA"
expect "unpinned container rejected" \
  "$(fixture r.yml "$(release "$ON_RELEASE" "$PERMS" "$CONC" '      - uses: docker://alpine:3')")" 1 "sha256 digest"
REUSABLE=$'name: Release\non: workflow_dispatch\npermissions:\n  contents: read\nconcurrency: release\njobs:\n  call:\n    uses: octo/shared/.github/workflows/release.yml@main'
expect "unpinned reusable workflow rejected" "$(fixture r.yml "$REUSABLE")" 1 "job \`call\` uses"

expect "malformed YAML rejected" "$(fixture r.yml $'on: [unterminated\n')" 1 "unreadable workflow"

DEP="$TMP/dependabot"
mkdir -p "$DEP/.github"
printf 'version: 2\nupdates: []\n' >"$DEP/.github/dependabot.yml"
expect "dependabot config rejected" "$DEP" 1 "Dependabot is disabled"

if [[ "$FAILURES" -ne 0 ]]; then
  echo "$FAILURES workflow-policy case(s) failed" >&2
  exit 1
fi
echo "Workflow policy fixtures: ok"
