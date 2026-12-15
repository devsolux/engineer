#!/usr/bin/env python3
"""Enforce this repository's release-only GitHub Actions policy (offline, read-only).

CI, tests, scans, and scheduled audits run locally (`make ci`, `make security`,
the pre-commit/pre-push hooks, and an opt-in launchd agent). A workflow under
`.github/workflows/` may therefore start only from `workflow_dispatch` or a tag
push. It must default to read-only token permissions, serialize runs through a
top-level `concurrency` group, and pin every remote action or reusable workflow
to a full commit SHA. A Dependabot configuration is rejected: dependency checks
run locally through `make security` and `make audit`.

PyYAML is imported only when a workflow file exists.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = Path('.github/workflows')
DEPENDABOT_FILES = (Path('.github/dependabot.yml'), Path('.github/dependabot.yaml'))
TAG_FILTERS = {'tags', 'tags-ignore'}
READ_ONLY_SCOPES = {'read', 'none'}
SHA_PINNED = re.compile(r'^[^@\s]+@[0-9a-f]{40}$')
DIGEST_PINNED = re.compile(r'^docker://[^@\s]+@sha256:[0-9a-f]{64}$')
LOCAL_INSTEAD = {
    'schedule': 'use the opt-in launchd agent (make schedule-audit)',
    'pull_request': 'run make ci through the pre-push hook',
    'pull_request_target': 'run make ci through the pre-push hook',
    'merge_group': 'run make ci through the pre-push hook',
    'workflow_run': 'chain local Make targets instead',
}


def workflow_files(root: Path) -> list[Path]:
    directory = root / WORKFLOW_DIR
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.iterdir() if p.is_file() and p.suffix in {'.yml', '.yaml'})


def require_yaml():
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError('PyYAML is required to read workflow files (make setup)') from exc
    return yaml


def normalize_triggers(raw) -> dict | None:
    if isinstance(raw, str):
        return {raw: None}
    if isinstance(raw, list) and all(isinstance(item, str) for item in raw):
        return dict.fromkeys(raw)
    if isinstance(raw, dict):
        return raw
    return None


def trigger_problems(doc: dict) -> list[str]:
    # YAML 1.1 reads a bare `on` key as boolean true.
    raw = doc.get('on', doc.get(True))
    triggers = normalize_triggers(raw)
    if not triggers:
        return ['declares no recognizable `on:` triggers']
    problems = []
    for event, config in triggers.items():
        if event == 'workflow_dispatch':
            continue
        if event == 'push':
            filters = set(config) if isinstance(config, dict) else set()
            if not filters or not filters <= TAG_FILTERS:
                problems.append('`push` must be limited to tags (`tags: [\'v*\']`); '
                                'branch pushes run make ci through the pre-push hook')
            continue
        hint = LOCAL_INSTEAD.get(event, 'run it locally through make ci or make security')
        problems.append(f'trigger `{event}` is not allowed on GitHub-hosted runners; {hint}')
    return problems


def permission_problems(doc: dict) -> list[str]:
    if 'permissions' not in doc:
        return ['missing top-level `permissions: contents: read`']
    permissions = doc['permissions']
    if not isinstance(permissions, dict):
        return [f'top-level `permissions: {permissions}` must be a mapping such as `contents: read`; '
                'grant writes at job level']
    return [f'top-level permission `{scope}: {level}` must be read or none; grant writes at job level'
            for scope, level in permissions.items() if level not in READ_ONLY_SCOPES]


def pin_problems(doc: dict) -> list[str]:
    references = []
    jobs = doc.get('jobs') if isinstance(doc.get('jobs'), dict) else {}
    for name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        if isinstance(job.get('uses'), str):
            references.append((name, job['uses']))
        for step in job.get('steps') or []:
            if isinstance(step, dict) and isinstance(step.get('uses'), str):
                references.append((name, step['uses']))
    problems = []
    for job, ref in references:
        if ref.startswith('./'):
            continue
        if ref.startswith('docker://'):
            if not DIGEST_PINNED.match(ref):
                problems.append(f'job `{job}` uses `{ref}`; pin container images by sha256 digest')
        elif not SHA_PINNED.match(ref):
            problems.append(f'job `{job}` uses `{ref}`; pin it to a full commit SHA')
    return problems


def check(root: Path) -> tuple[list[str], int]:
    violations = []
    for config in DEPENDABOT_FILES:
        if (root / config).is_file():
            violations.append(f'{config}: Dependabot is disabled for this repository; '
                              'run dependency checks locally (make security, make audit)')
    files = workflow_files(root)
    yaml = require_yaml() if files else None
    for path in files:
        rel = path.relative_to(root)
        try:
            doc = yaml.safe_load(path.read_text(encoding='utf-8'))
        except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
            violations.append(f'{rel}: unreadable workflow: {exc}')
            continue
        if not isinstance(doc, dict):
            violations.append(f'{rel}: workflow is not a mapping')
            continue
        problems = trigger_problems(doc) + permission_problems(doc)
        if not doc.get('concurrency'):
            problems.append('missing top-level `concurrency` group to prevent overlapping release runs')
        problems += pin_problems(doc)
        violations.extend(f'{rel}: {problem}' for problem in problems)
    return violations, len(files)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--root', type=Path, default=ROOT, help='repository root (default: this checkout)')
    args = parser.parse_args()
    try:
        violations, count = check(args.root.resolve())
    except RuntimeError as exc:
        print(f'workflow policy: {exc}', file=sys.stderr)
        return 2
    if violations:
        for violation in violations:
            print(f'workflow policy: {violation}', file=sys.stderr)
        return 1
    scope = 'no workflows; GitHub Actions unused' if count == 0 else f'{count} release-only workflow(s)'
    print(f'Workflow policy: ok ({scope})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
