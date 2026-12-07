#!/usr/bin/env python3
"""Build a multi-host plugin from one canonical skill; standard library only.

No network, host installation, model calls, or source/fixture rewriting. The
checked-in generated bundle makes Git marketplace installs build-hook-free.
Existing generated files are replaced only after checking their recorded hash
and mode. Unexpected files and user modifications are never deleted silently.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
MARKER = '.engineer-build.json'
SCHEMA = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
ANTIGRAVITY_SCHEMA = 'https://antigravity.google/schemas/v1/plugin.json'
ANTIGRAVITY_MANIFEST = '.antigravity-plugin/plugin.json'
ANTIGRAVITY_SKILL_BODY_BYTES = 24_000
DSH_COMPATIBILITY = '0.2.2-rc.5 || 0.2.3-alpha.4'
DSH_PATCH = 'cordis.patch.yml'
IDENTITY_FIELDS = ('name', 'description', 'author', 'homepage', 'repository', 'license', 'keywords')
PORTABLE_FIELDS = {'$schema', *IDENTITY_FIELDS, 'version', 'extensions'}
ANTIGRAVITY_FIELDS = {'$schema', *IDENTITY_FIELDS, 'version', 'displayName', 'logo'}
MANIFEST_PATHS = ('plugin.json', '.plugin/plugin.json', '.claude-plugin/plugin.json',
                  '.codex-plugin/plugin.json', ANTIGRAVITY_MANIFEST, '.cursor-plugin/plugin.json')
INCLUDE = ('SKILL.md', 'COMPAT.md', 'LICENSE', 'SECURITY.md', 'agents', 'assets',
           'commands', 'references', 'scripts', 'templates', 'docs')
EXCLUDE = {'__pycache__', 'node_modules', '.venv', '.git', '.engineer'}
# Desktop metadata (Finder/Explorer) is never bundle content; ignoring it keeps
# drift checks and rebuilds working after a generated tree is browsed locally.
OS_METADATA = {'.DS_Store', 'Thumbs.db', 'desktop.ini'}


def encoded(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()


def version(root: Path) -> str:
    match = re.search(r'^  version: "([0-9]+\.[0-9]+\.[0-9]+)"$',
                      (root / 'SKILL.md').read_text(encoding='utf-8'), re.M)
    if not match:
        raise ValueError('SKILL.md must declare metadata.version as a semver string')
    return match[1]


def is_os_metadata(name: str) -> bool:
    return name in OS_METADATA or name.startswith('._')


def command_description(path: Path) -> str:
    """Return the canonical command's frontmatter description (required)."""
    text = path.read_text(encoding='utf-8')
    match = re.match(r'---\n(.*?)\n---\n', text, re.S)
    for line in (match[1].splitlines() if match else ()):
        if line.startswith('description:'):
            value = line.split(':', 1)[1].strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
                value = value[1:-1].strip()
            if value:
                return value
    raise ValueError(f'command frontmatter must declare a description: commands/{path.name}')


def source_files(root: Path):
    for entry in INCLUDE:
        base = root / entry
        if not base.exists() or base.is_symlink():
            raise ValueError(f'missing or symlinked bundle input: {entry}')
        for path in ([base] if base.is_file() else sorted(base.rglob('*'))):
            rel = path.relative_to(root)
            if any(p in EXCLUDE or is_os_metadata(p) for p in rel.parts):
                continue
            if path.is_symlink():
                raise ValueError(f'symlink in bundle input: {rel}')
            if path.is_dir():
                continue
            if not path.is_file():
                raise ValueError(f'non-regular bundle input: {rel}')
            if path.suffix in {'.pyc', '.pyo'} or path.name.startswith('.env'):
                continue
            yield rel.as_posix(), path


def plugin_manifests(root: Path) -> dict[str, bytes]:
    source = json.loads((root / 'packaging/plugin.json').read_text(encoding='utf-8'))
    if not isinstance(source, dict) or set(source) != {'$schema', *IDENTITY_FIELDS}:
        raise ValueError('packaging/plugin.json must contain only the schema identifier and shared identity; '
                         'version belongs in SKILL.md')
    if source['$schema'] != SCHEMA:
        raise ValueError('incorrect portable plugin schema identifier')
    if source['repository'] != 'https://github.com/devsolux/engineer':
        raise ValueError('repository must be devsolux/engineer')
    if source['name'] != 'engineer':
        raise ValueError('packaging metadata must name engineer')
    identity = {field: source[field] for field in IDENTITY_FIELDS}
    identity['version'] = version(root)
    logo = './skills/engineer/assets/logo.svg'
    skills = './skills/'
    interface = {
        'displayName': 'Engineer',
        'shortDescription': 'Full-stack engineering tools',
        'longDescription': identity['description'],
        'developerName': identity['author']['name'],
        'category': 'Productivity',
        'websiteURL': identity['homepage'],
        'brandColor': '#111827',
        'composerIcon': logo,
        'logo': logo,
    }
    portable = encoded({'$schema': source['$schema'], **identity,
                        'extensions': {'com.openai': {'interface': interface}}})
    return {
        'plugin.json': portable,
        '.plugin/plugin.json': portable,
        '.claude-plugin/plugin.json': encoded(identity),
        '.codex-plugin/plugin.json': encoded({**identity, 'skills': skills, 'interface': interface}),
        ANTIGRAVITY_MANIFEST: encoded({
            '$schema': ANTIGRAVITY_SCHEMA, **identity,
            'displayName': interface['displayName'], 'logo': logo,
        }),
        '.cursor-plugin/plugin.json': encoded({
            **{key: value for key, value in identity.items() if key != 'keywords'},
            'logo': logo, 'skills': skills,
        }),
    }


def validate_manifest_fields(fields: dict, files: set[str], manifest: str) -> None:
    for key, value in fields.items():
        if key in {'mcpServers', 'mcp', 'hooks'}:
            raise ValueError(f'{manifest}: plugin must not declare {key}')
        if key in {'skills', 'agents', 'logo', 'icon', 'composerIcon'}:
            paths = value if isinstance(value, list) and key in {'skills', 'agents'} else [value]
            for path in paths:
                if not isinstance(path, str) or not path or '\\' in path:
                    raise ValueError(f'{manifest}: invalid {key} path {path!r}')
                relative = Path(path)
                name = relative.as_posix()
                if relative.is_absolute() or '..' in relative.parts or name == '.':
                    raise ValueError(f'{manifest}: invalid {key} path {path!r}')
                if key == 'skills':
                    exists = name + '/engineer/SKILL.md' in files
                elif key == 'agents':
                    exists = name in files or any(p.startswith(name + '/') for p in files)
                else:
                    exists = name in files
                if not exists:
                    raise ValueError(f'{manifest}: unbundled {key} path {path!r}')
        if isinstance(value, dict):
            validate_manifest_fields(value, files, manifest)


def validate_manifests(bundle: dict[str, tuple[bytes, int]]) -> None:
    files = set(bundle)
    portable = json.loads(bundle['plugin.json'][0])
    if set(portable) - PORTABLE_FIELDS:
        raise ValueError('plugin.json contains unsupported portable manifest fields')
    if bundle['plugin.json'][0] != bundle['.plugin/plugin.json'][0]:
        raise ValueError('.plugin/plugin.json must match plugin.json byte for byte')
    antigravity = json.loads(bundle[ANTIGRAVITY_MANIFEST][0])
    if set(antigravity) != ANTIGRAVITY_FIELDS or antigravity['$schema'] != ANTIGRAVITY_SCHEMA:
        raise ValueError(f'{ANTIGRAVITY_MANIFEST}: expected only the native schema and presentation fields')
    if not isinstance(antigravity['displayName'], str) or not antigravity['displayName'].strip():
        raise ValueError(f'{ANTIGRAVITY_MANIFEST}: missing displayName')
    if not isinstance(antigravity['logo'], str) or not re.fullmatch(r'\S+\.(svg|png|jpe?g|webp)', antigravity['logo'], re.I):
        raise ValueError(f'{ANTIGRAVITY_MANIFEST}: invalid logo format')
    skill = bundle.get('skills/engineer/SKILL.md')
    if skill is None:
        raise ValueError('Antigravity default skill directory is missing skills/engineer/SKILL.md')
    body = re.fullmatch(rb'---\r?\n.*?\r?\n---\r?\n(.*)', skill[0], re.S)
    if body is None or len(body[1].strip()) > ANTIGRAVITY_SKILL_BODY_BYTES:
        raise ValueError('Antigravity requires a skill body within 24000 bytes after frontmatter')
    interface = portable['extensions']['com.openai']['interface']
    for key, limit in (('displayName', 30), ('shortDescription', 30),
                       ('longDescription', 4000), ('developerName', 80)):
        if not isinstance(interface[key], str) or not 0 < len(interface[key]) <= limit:
            raise ValueError(f'OpenAI interface {key} must be 1–{limit} characters')
    capabilities = interface.get('capabilities', [])
    if (not isinstance(capabilities, list) or len(capabilities) > 20
            or any(not isinstance(item, str) or not 0 < len(item) <= 120 for item in capabilities)):
        raise ValueError('OpenAI interface supports at most 20 capabilities of 1–120 characters each')
    for manifest in MANIFEST_PATHS:
        fields = json.loads(bundle[manifest][0])
        for field in (*IDENTITY_FIELDS, 'version'):
            if field == 'keywords' and manifest == '.cursor-plugin/plugin.json':
                if field in fields:
                    raise ValueError(f'{manifest}: Cursor manifest must omit keywords')
            elif fields.get(field) != portable[field]:
                raise ValueError(f'{manifest}: identity field {field} differs from plugin.json')
        validate_manifest_fields(fields, files, manifest)
    if json.loads(bundle['.codex-plugin/plugin.json'][0])['interface'] != interface:
        raise ValueError('Codex interface differs from the portable OpenAI interface')
    activation_files = files & {'.mcp.json', 'mcp.json', 'mcp_config.json', '.github/mcp.json', 'hooks.json',
                                'hooks/hooks.json', 'com.github.copilot/hooks/hooks.json',
                                'rules.json', 'agents.json', 'skills.json', 'sidecar.json', 'sidecars.json'}
    activation_files |= {path for path in files if path.startswith(('rules/', 'agents/', 'sidecars/'))
                         or (path.startswith('.antigravity-plugin/') and path != ANTIGRAVITY_MANIFEST)}
    if activation_files:
        raise ValueError('unexpected plugin activation files: ' + ', '.join(sorted(activation_files)))


def render(root: Path) -> dict[str, tuple[bytes, int]]:
    result = {name: (data, 0o644) for name, data in plugin_manifests(root).items()}
    result.update({
              'LICENSE': ((root / 'LICENSE').read_bytes(), 0o644),
              'README.md': (b'# Engineer plugin\n\nGenerated from the canonical devsolux/engineer sources.\n'
                            b'Read skills/engineer/SKILL.md; do not edit this generated tree.\n'
                            b'This package contains the Engineer skill and its supporting files.\n\n'
                            b'Installation and host verification: '
                            b'https://github.com/devsolux/engineer#installation\n\n'
                            b'Research notes, the eval bank, and maintainer suites (make check/test)\n'
                            b'live only in the source repository: https://github.com/devsolux/engineer\n', 0o644)})
    for rel, path in source_files(root):
        result['skills/engineer/' + rel] = (path.read_bytes(), 0o755 if path.stat().st_mode & 0o111 else 0o644)
    for path in sorted((root / 'commands').glob('engineer-*.md')):
        verb = path.stem.removeprefix('engineer-')
        # Use literal absolute host substitution; no relative traversal or tool grants.
        content = ('---\ndescription: ' + json.dumps(command_description(path), ensure_ascii=False)
                   + '\n---\n\n'
                   'Read `${CLAUDE_PLUGIN_ROOT}/skills/engineer/SKILL.md`, then '
                   '`${CLAUDE_PLUGIN_ROOT}/skills/engineer/commands/' + path.name + '`.\n'
                   'Resolve ENGINEER to `${CLAUDE_PLUGIN_ROOT}/skills/engineer` when running bundled tools.\n'
                   'Follow the loaded workflow for this task, preserving repository instructions, '
                   'permission boundaries, and required approvals.\n\nTask: $ARGUMENTS\n')
        result['commands/' + verb + '.md'] = (content.encode(), 0o644)
    validate_manifests(result)
    hashes = {name: {'sha256': hashlib.sha256(data).hexdigest(), 'mode': mode}
              for name, (data, mode) in sorted(result.items())}
    result[MARKER] = (encoded({'format': 1, 'generator': 'scripts/build-plugin.py',
                               'version': version(root), 'files': hashes}), 0o644)
    return result


def actual_files(target: Path) -> dict[str, tuple[bytes, int]]:
    actual = {}
    if target.is_symlink():
        raise ValueError('refusing symlinked output directory')
    for path in sorted(target.rglob('*')):
        if is_os_metadata(path.name):
            continue
        if path.is_symlink():
            raise ValueError(f'refusing symlink in output: {path}')
        if path.is_file():
            # Git records only the executable bit; checkouts apply the user's umask (e.g. 0664).
            mode = 0o755 if path.stat().st_mode & 0o111 else 0o644
            actual[path.relative_to(target).as_posix()] = (path.read_bytes(), mode)
        elif not path.is_dir():
            raise ValueError(f'non-regular output: {path}')
    return actual


def ensure_owned(target: Path) -> None:
    if not target.exists():
        return
    actual = actual_files(target)
    if MARKER not in actual:
        raise ValueError(f'refusing to overwrite unowned directory: {target}')
    marker = json.loads(actual[MARKER][0])
    if marker.get('format') != 1 or marker.get('generator') != 'scripts/build-plugin.py':
        raise ValueError('unrecognized generated bundle marker')
    expected = marker.get('files')
    if not isinstance(expected, dict) or set(actual) != set(expected) | {MARKER}:
        raise ValueError('generated bundle has unexpected/missing files; preserve your changes before rebuilding')
    for name, (data, mode) in actual.items():
        if name == MARKER:
            continue
        if expected[name] != {'sha256': hashlib.sha256(data).hexdigest(), 'mode': mode}:
            raise ValueError(f'locally modified generated file: {name}; edit canonical source instead')


def drift_summary(desired: dict[str, tuple[bytes, int]], actual: dict[str, tuple[bytes, int]]) -> str:
    """Name the drifted paths (bounded) so a failed check is actionable."""
    groups = (('missing', sorted(set(desired) - set(actual))),
              ('unexpected', sorted(set(actual) - set(desired))),
              ('changed', sorted(n for n in set(desired) & set(actual) if desired[n] != actual[n])))
    parts = []
    for label, names in groups:
        if names:
            shown = ', '.join(names[:5]) + (f' (+{len(names) - 5} more)' if len(names) > 5 else '')
            parts.append(f'{label}: {shown}')
    return '; '.join(parts)


def build(root: Path, check: bool = False) -> Path:
    target = root / 'plugins/engineer'
    if (root / 'plugins').is_symlink():
        raise ValueError('refusing symlinked plugins directory')
    desired = render(root)
    if check:
        if not target.is_dir():
            raise ValueError('plugin bundle drift (missing: plugins/engineer); run make build and review generated changes')
        actual = actual_files(target)
        if actual != desired:
            raise ValueError(f'plugin bundle drift ({drift_summary(desired, actual)}); '
                             'run make build and review generated changes')
        return target
    ensure_owned(target)
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.engineer-stage-', dir=target.parent) as stage:
        staged = Path(stage) / 'engineer'
        staged.mkdir()
        for name, (data, mode) in desired.items():
            path = staged / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(mode)
        backup = Path(stage) / 'previous'
        if target.exists():
            target.rename(backup)
        try:
            staged.rename(target)
        except BaseException:
            if backup.exists():
                backup.rename(target)
            raise
    return target


def write_package(root: Path, name: str, write_archive) -> Path:
    dist = root / 'dist'
    if dist.is_symlink():
        raise ValueError('refusing symlinked dist directory')
    dist.mkdir(exist_ok=True)
    filename = dist / name
    if filename.is_symlink():
        raise ValueError('refusing symlinked archive destination')
    checksum = filename.with_suffix(filename.suffix + '.sha256')
    if checksum.is_symlink():
        raise ValueError('refusing symlinked checksum destination')
    with tempfile.TemporaryDirectory(prefix='.engineer-package-', dir=dist) as tmp:
        staged = Path(tmp) / filename.name
        write_archive(staged)
        staged_checksum = Path(tmp) / checksum.name
        staged_checksum.write_text(hashlib.sha256(staged.read_bytes()).hexdigest() + '  ' + filename.name + '\n')
        os.replace(staged, filename)
        os.replace(staged_checksum, checksum)
    return filename


def package(root: Path, target: Path) -> Path:
    def write_zip(path: Path) -> None:
        with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, (data, mode) in sorted(actual_files(target).items()):
                info = zipfile.ZipInfo(name, date_time=(2026, 10, 11, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (0o100000 | mode) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, data)

    return write_package(root, 'engineer-' + version(root) + '-plugin.zip', write_zip)


def package_dsh(root: Path, target: Path) -> Path:
    bundle = actual_files(target)
    portable = json.loads(bundle['plugin.json'][0])
    name = 'devsolux-' + portable['name']
    identity = {field: portable[field] for field in (*IDENTITY_FIELDS, 'version')}
    manifest = {
        **identity,
        'name': name,
        'private': True,
        'engines': {'dsh': DSH_COMPATIBILITY},
        'exports': {'./package.json': './package.json'},
        'dsh': {'bundle': {'patch': './' + DSH_PATCH}},
    }
    # This is the shipped provider and the same baseUrl/createRequire lookup
    # used by DSH's preset bundles. Insert a separate provider so no layer or
    # defaults from another bundle are replaced.
    patch = (
        '- insert:\n'
        f'    - id: {name}-skills\n'
        "      name: '@deepseek-ai/dsh-skill-filesystem'\n"
        '      config:\n'
        f'        providerName: {name}\n'
        '        includeDefaultRoots: false\n'
        '        watch: false\n'
        '        customSkillDirs:\n'
        "          - !!js process.getBuiltinModule('node:path').join("
        "process.getBuiltinModule('node:path').dirname("
        f"process.getBuiltinModule('node:module').createRequire(baseUrl).resolve('{name}/package.json')), 'skills')\n"
    )
    payload = {path: value for path, value in bundle.items() if path.startswith('skills/')}
    payload.update({'package.json': (encoded(manifest), 0o644), DSH_PATCH: (patch.encode(), 0o644),
                    'LICENSE': bundle['LICENSE'], 'README.md': bundle['README.md']})

    def write_tarball(path: Path) -> None:
        with path.open('wb') as stream, gzip.GzipFile(filename='', mode='wb', fileobj=stream, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w', format=tarfile.PAX_FORMAT) as archive:
                for relative, (data, mode) in sorted(payload.items()):
                    entry = tarfile.TarInfo('package/' + relative)
                    entry.size = len(data)
                    entry.mode = mode
                    archive.addfile(entry, io.BytesIO(data))

    return write_package(root, f'{name}-{portable["version"]}.tgz', write_tarball)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='read-only drift check')
    parser.add_argument('--package', action='store_true', help='build reproducible plugin ZIP and DSH tarball')
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    if args.check and args.package:
        parser.error('--check and --package are mutually exclusive')
    try:
        root = args.root.resolve(strict=True)
        target = build(root, args.check)
        print(('Verified ' if args.check else 'Built ') + str(target))
        if args.package:
            print('Packaged ' + str(package(root, target)))
            print('Packaged ' + str(package_dsh(root, target)))
        return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f'plugin build: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
