#!/usr/bin/env python3
"""Check CHANGELOG.md against Keep a Changelog 1.1.0 and print release notes (offline, read-only).

The file opens with `# Changelog` and an `## [Unreleased]` section, followed by
one `## [<version>] - <YYYY-MM-DD>` section per release, newest first. Sections
hold only `### Added`, `### Changed`, `### Deprecated`, `### Removed`, `### Fixed`
and `### Security`, in that order, each at most once and never empty; every
release has at least one. Link references close the file: `[Unreleased]`
compares the newest tag with HEAD, each release compares the previous tag, and
the oldest release links its own tag. The newest release must match the
`SKILL.md` version, so a version bump and its changelog section land together.

`--notes <version>` prints that release's section as the GitHub release body. It
refuses while `[Unreleased]` still has entries, because they would ship
undocumented.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG = Path('CHANGELOG.md')
TYPES = ('Added', 'Changed', 'Deprecated', 'Removed', 'Fixed', 'Security')
VERSION = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'
RELEASE = re.compile(rf'^## \[({VERSION})\] - ([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}})(?: \[YANKED\])?$')
UNRELEASED = '## [Unreleased]'
LINK = re.compile(r'^\[([^\]]+)\]: (\S+)$')
SKILL_VERSION = re.compile(r'^  version: "([^"]*)"$', re.M)


class InputError(RuntimeError):
    """A required input file is missing or unreadable."""


@dataclass
class Section:
    name: str
    line: int
    date: datetime.date | None = None
    types: dict[str, bool] = field(default_factory=dict)  # change type -> has content
    body: list[str] = field(default_factory=list)


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split('.'))


def parse(text: str) -> tuple[list[Section], dict[str, str], list[str]]:
    lines = text.splitlines()
    problems = []
    if not lines or lines[0] != '# Changelog':
        problems.append('line 1: the title must be "# Changelog"')
    sections: list[Section] = []
    links: dict[str, str] = {}
    current_type = None
    in_links = False
    for number, line in enumerate(lines[1:], start=2):
        where = f'line {number}'
        link = LINK.match(line)
        if line.startswith('## '):
            if in_links:
                problems.append(f'{where}: section after the link references: {line}')
            current_type = None
            if line == UNRELEASED:
                if sections:
                    problems.append(f'{where}: duplicate "{UNRELEASED}" section')
                sections.append(Section('Unreleased', number))
                continue
            if not sections:
                problems.append(f'{where}: the first section must be "{UNRELEASED}"')
                sections.append(Section('Unreleased', number))  # keeps releases at sections[1:]
            match = RELEASE.match(line)
            if not match:
                problems.append(f'{where}: release headings must read "## [<x.y.z>] - <YYYY-MM-DD>": {line}')
                sections.append(Section('?', number))
                continue
            section = Section(match.group(1), number)
            try:
                section.date = datetime.date.fromisoformat(match.group(2))
            except ValueError:
                problems.append(f'{where}: invalid release date {match.group(2)}')
            sections.append(section)
        elif line.startswith('#'):
            section = sections[-1] if sections and not in_links else None
            name = line[4:].strip() if line.startswith('### ') else None
            if section is None or name is None:
                problems.append(f'{where}: unexpected heading: {line}')
            elif name not in TYPES:
                problems.append(f'{where}: unknown change type "{name}"; use one of {", ".join(TYPES)}')
            elif name in section.types:
                problems.append(f'{where}: duplicate "### {name}" under [{section.name}]')
            elif any(TYPES.index(seen) > TYPES.index(name) for seen in section.types):
                problems.append(f'{where}: "### {name}" is out of order under [{section.name}]; '
                                f'the order is {", ".join(TYPES)}')
            else:
                section.types[name] = False
                current_type = name
            if section is not None:
                section.body.append(line)
        elif link and sections:
            in_links = True
            label, url = link.groups()
            if label in links:
                problems.append(f'{where}: duplicate link reference [{label}]')
            links[label] = url
        elif in_links:
            if line.strip():
                problems.append(f'{where}: text after the link references')
        elif sections:
            sections[-1].body.append(line)
            if line.strip():
                if current_type is None:
                    if sections[-1].name != '?':  # the malformed heading is already reported
                        problems.append(f'{where}: text under [{sections[-1].name}] outside a change type')
                else:
                    sections[-1].types[current_type] = True
    return sections, links, problems


def check_sections(sections: list[Section]) -> list[str]:
    problems = []
    if not sections:
        return [f'no "{UNRELEASED}" section']
    for section in sections:
        for name, filled in section.types.items():
            if not filled:
                problems.append(f'line {section.line}: empty "### {name}" under [{section.name}]')
        if section.name not in ('Unreleased', '?') and not section.types:
            problems.append(f'line {section.line}: release [{section.name}] has no entries')
    releases = [s for s in sections[1:] if s.name not in ('Unreleased', '?')]
    for newer, older in zip(releases, releases[1:]):
        if version_key(newer.name) <= version_key(older.name):
            problems.append(f'line {older.line}: [{older.name}] must come after a lower version, '
                            f'not below [{newer.name}]; list releases newest first')
        elif newer.date and older.date and newer.date < older.date:
            problems.append(f'line {older.line}: [{older.name}] is dated after the newer [{newer.name}]')
    return problems


def expected_links(releases: list[str], repository: str) -> dict[str, str]:
    if not releases:
        return {}
    expected = {'Unreleased': f'{repository}/compare/v{releases[0]}...HEAD'}
    for newer, older in zip(releases, releases[1:]):
        expected[newer] = f'{repository}/compare/v{older}...v{newer}'
    expected[releases[-1]] = f'{repository}/releases/tag/v{releases[-1]}'
    return expected


def check_links(sections: list[Section], links: dict[str, str], repository: str) -> list[str]:
    releases = [s.name for s in sections if s.name not in ('Unreleased', '?')]
    expected = expected_links(releases, repository)
    problems = []
    for label, url in expected.items():
        if label not in links:
            problems.append(f'missing link reference: [{label}]: {url}')
        elif links[label] != url:
            problems.append(f'link reference [{label}] is {links[label]}; expected {url}')
    for label in links:
        if label not in expected and (label == 'Unreleased' or re.fullmatch(VERSION, label)):
            problems.append(f'link reference [{label}] matches no section')
    return problems


def repository_url(root: Path) -> str:
    try:
        identity = json.loads((root / 'packaging/plugin.json').read_text(encoding='utf-8'))
        url = identity['repository']
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise InputError(f'cannot read the repository URL from packaging/plugin.json: {exc}') from exc
    if not isinstance(url, str) or not url.startswith('https://'):
        raise InputError('packaging/plugin.json "repository" must be an https URL')
    return url.rstrip('/').removesuffix('.git')


def skill_version(root: Path) -> str:
    try:
        match = SKILL_VERSION.search((root / 'SKILL.md').read_text(encoding='utf-8'))
    except OSError as exc:
        raise InputError(f'cannot read SKILL.md: {exc}') from exc
    if not match:
        raise InputError('SKILL.md has no metadata version')
    return match.group(1)


def check(root: Path) -> tuple[list[Section], list[str]]:
    try:
        text = (root / CHANGELOG).read_text(encoding='utf-8')
    except OSError as exc:
        raise InputError(f'cannot read {CHANGELOG}: {exc}') from exc
    sections, links, problems = parse(text)
    problems += check_sections(sections)
    problems += check_links(sections, links, repository_url(root))
    releases = [s.name for s in sections if s.name not in ('Unreleased', '?')]
    version = skill_version(root)
    if not releases or releases[0] != version:
        newest = releases[0] if releases else 'none'
        problems.append(f'the newest release is {newest} but SKILL.md is {version}; '
                        f'move the [Unreleased] entries under "## [{version}] - <YYYY-MM-DD>"')
    return sections, problems


def release_notes(sections: list[Section], version: str) -> str:
    unreleased = sections[0]
    if unreleased.types:
        raise ValueError(f'[Unreleased] still has entries; move them under "## [{version}] - <YYYY-MM-DD>" '
                           'before releasing')
    for section in sections:
        if section.name == version:
            return '\n'.join(section.body).strip('\n') + '\n'
    raise ValueError(f'{CHANGELOG} has no "## [{version}] - <YYYY-MM-DD>" section')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--root', type=Path, default=ROOT, help='repository root (default: this checkout)')
    parser.add_argument('--notes', metavar='VERSION', help="print this release's section after the checks pass")
    args = parser.parse_args()
    try:
        sections, problems = check(args.root.resolve())
        if problems:
            for problem in problems:
                print(f'changelog: {problem}', file=sys.stderr)
            return 1
        if args.notes:
            sys.stdout.write(release_notes(sections, args.notes))
            return 0
    except InputError as exc:
        print(f'changelog: {exc}', file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f'changelog: {exc}', file=sys.stderr)
        return 1
    releases = len(sections) - 1
    pending = 'entries pending' if sections[0].types else 'empty'
    print(f'Changelog: ok (Keep a Changelog; {releases} releases, newest {sections[1].name}; '
          f'[Unreleased] {pending})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
