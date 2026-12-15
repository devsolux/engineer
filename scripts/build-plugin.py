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
# Agent Plugins 1.0.0 is the only published release (1.1.0 is a working draft).
# The official schema is vendored and pinned so offline checks never fetch it.
SCHEMA = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
SCHEMA_FILE = 'packaging/schemas/agent-plugins-1.0.0-plugin.schema.json'
SCHEMA_SHA256 = '0a4aad95ce337878ad38802ebf0daa3fde76abe3f65400c86bcbb1ec0b3ab883'
# Antigravity truncates a skill body beyond this many bytes after frontmatter.
SKILL_BODY_BYTES = 24_000
SKILL_NAME = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
# Exact DeepSeek Harness releases whose plugin manager, bundle patch, and
# skill-filesystem provider were inspected at their release tags.
DSH_COMPATIBILITY = '0.3.0-rc.1 || 0.3.0-rc.2'
DSH_PATCH = 'cordis.patch.yml'
IDENTITY_FIELDS = ('name', 'description', 'author', 'homepage', 'repository', 'license', 'keywords')
# Hosts that implement Agent Plugins read the root manifest; Claude Code and
# Cursor read only their native manifests. Nothing else may ship a manifest:
# .antigravity-plugin/ and .gemini-plugin/ would shadow the portable root, and
# .codex-plugin/, .plugin/ and .github/plugin/ are fallback or legacy overlays.
MANIFEST_PATHS = ('plugin.json', '.claude-plugin/plugin.json', '.cursor-plugin/plugin.json')
MANIFEST_FIELDS = {
    'plugin.json': {'$schema', *IDENTITY_FIELDS, 'version', 'extensions'},
    '.claude-plugin/plugin.json': {*IDENTITY_FIELDS, 'version'},
    '.cursor-plugin/plugin.json': {*IDENTITY_FIELDS, 'version', 'logo', 'skills'} - {'keywords'},
}
# Only presentation metadata crosses into the OpenAI namespace; hooks, apps,
# and onboarding skills would add capabilities that no host has approved.
OPENAI_EXTENSION = 'com.openai'
OPENAI_INTERFACE_FIELDS = {'displayName', 'shortDescription', 'longDescription', 'developerName', 'category',
                           'capabilities', 'websiteURL', 'privacyPolicyURL', 'termsOfServiceURL', 'brandColor',
                           'composerIcon', 'logo'}
# Everything a host may discover at the plugin root. Any other entry (mcp.json,
# hooks, rules/, agents/, bin/, a namespace directory, another manifest) is new
# activation surface and must be reviewed and approved per host before it ships.
PLUGIN_ROOT_ENTRIES = {'plugin.json', '.claude-plugin', '.cursor-plugin', 'LICENSE', 'README.md',
                       'commands', 'skills', MARKER}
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
    # Codex reads OpenAI settings inline from the portable root; an inline
    # extensions.com.openai object replaces any .codex-plugin overlay.
    return {
        'plugin.json': encoded({'$schema': source['$schema'], **identity,
                                'extensions': {OPENAI_EXTENSION: {'interface': interface}}}),
        '.claude-plugin/plugin.json': encoded(identity),
        '.cursor-plugin/plugin.json': encoded({
            **{key: value for key, value in identity.items() if key != 'keywords'},
            'logo': logo, 'skills': './skills/',
        }),
    }


def strict_json(data: bytes, name: str) -> dict:
    """Parse one JSON object, refusing duplicate keys that hosts may resolve differently."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'{name}: duplicate JSON key {key!r}')
            result[key] = value
        return result

    try:
        value = json.loads(data, object_pairs_hook=unique)
    except json.JSONDecodeError as exc:
        raise ValueError(f'{name}: invalid JSON: {exc}') from None
    if not isinstance(value, dict):
        raise ValueError(f'{name}: expected a JSON object')
    return value


def portable_schema(root: Path = ROOT) -> dict:
    """Return the vendored official schema after checking its pinned digest."""
    data = (root / SCHEMA_FILE).read_bytes()
    if hashlib.sha256(data).hexdigest() != SCHEMA_SHA256:
        raise ValueError(f'{SCHEMA_FILE}: digest differs from the pinned Agent Plugins 1.0.0 schema')
    schema = strict_json(data, SCHEMA_FILE)
    if schema.get('$id') != SCHEMA:
        raise ValueError(f'{SCHEMA_FILE}: $id must be {SCHEMA}')
    return schema


# The subset of JSON Schema 2020-12 that the pinned schema uses. Any other
# keyword fails closed instead of being skipped.
SCHEMA_KEYWORDS = {'$schema', '$id', 'title', 'description', 'type', 'properties', 'const', 'minLength',
                   'maxLength', 'pattern', 'additionalProperties', 'items', 'required'}
SCHEMA_TYPES = {'object': dict, 'array': list, 'string': str}


def schema_errors(value: object, schema: dict, where: str = 'plugin.json') -> list[str]:
    unsupported = set(schema) - SCHEMA_KEYWORDS
    if unsupported:
        raise ValueError('pinned schema uses unsupported keywords: ' + ', '.join(sorted(unsupported)))
    if 'type' in schema:
        if schema['type'] not in SCHEMA_TYPES:
            raise ValueError(f'pinned schema uses unsupported type {schema["type"]!r}')
        if not isinstance(value, SCHEMA_TYPES[schema['type']]):
            return [f'{where}: expected {schema["type"]}']
    errors = []
    if 'const' in schema and value != schema['const']:
        errors.append(f'{where}: must be {schema["const"]!r}')
    if isinstance(value, str):
        if not schema.get('minLength', 0) <= len(value) <= schema.get('maxLength', len(value)):
            errors.append(f'{where}: length is outside the schema bounds')
        # ECMA-262 '$' never matches before a trailing newline; Python's does.
        if 'pattern' in schema and not re.search(re.sub(r'(?<!\\)\$$', r'\\Z', schema['pattern']), value):
            errors.append(f'{where}: does not match {schema["pattern"]}')
    if isinstance(value, dict):
        errors += [f'{where}: missing required field {key}' for key in schema.get('required', ()) if key not in value]
        properties = schema.get('properties', {})
        additional = schema.get('additionalProperties', True)
        for key, item in value.items():
            if key in properties:
                errors += schema_errors(item, properties[key], f'{where}.{key}')
            elif additional is False:
                errors.append(f'{where}: unsupported field {key}')
            elif isinstance(additional, dict):
                errors += schema_errors(item, additional, f'{where}.{key}')
    if isinstance(value, list) and 'items' in schema:
        for index, item in enumerate(value):
            errors += schema_errors(item, schema['items'], f'{where}[{index}]')
    return errors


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


def validate_plugin_root(files: set[str]) -> None:
    """Allow only the reviewed discovery surface: manifests, flat commands, and skills."""
    unexpected = {path for path in files if path.split('/', 1)[0] not in PLUGIN_ROOT_ENTRIES}
    unexpected |= {path for path in files if path.startswith(('.claude-plugin/', '.cursor-plugin/'))
                   and path not in MANIFEST_PATHS}
    unexpected |= {path for path in files if path.startswith('commands/')
                   and not re.fullmatch(r'commands/[a-z0-9-]+\.md', path)}
    if unexpected:
        raise ValueError('unexpected plugin root entries (possible activation files): '
                         + ', '.join(sorted(unexpected)))


def validate_skills(bundle: dict[str, tuple[bytes, int]]) -> None:
    """Portable hosts load only skills/<name>/SKILL.md, named after its directory."""
    skills = sorted(path for path in bundle if re.fullmatch(r'skills/[^/]+/SKILL\.md', path))
    if 'skills/engineer/SKILL.md' not in skills:
        raise ValueError('portable skill directory is missing skills/engineer/SKILL.md')
    for path in skills:
        parts = re.fullmatch(rb'---\r?\n(.*?)\r?\n---\r?\n(.*)', bundle[path][0], re.S)
        if parts is None:
            raise ValueError(f'{path}: missing frontmatter')
        name = re.search(rb'^name: *([^\r\n]*?) *\r?$', parts[1], re.M)
        directory = path.split('/')[1]
        if name is None or name[1].decode() != directory or not SKILL_NAME.fullmatch(directory) or len(directory) > 64:
            raise ValueError(f'{path}: skill name must be lowercase kebab-case and match its directory')
        if len(parts[2].strip()) > SKILL_BODY_BYTES:
            raise ValueError(f'{path}: Antigravity requires a skill body within {SKILL_BODY_BYTES} bytes '
                             'after frontmatter')


def validate_openai_extension(portable: dict) -> dict:
    extensions = portable.get('extensions', {})
    if set(extensions) != {OPENAI_EXTENSION}:
        raise ValueError(f'plugin.json: extensions must contain only {OPENAI_EXTENSION}')
    if set(extensions[OPENAI_EXTENSION]) != {'interface'}:
        raise ValueError(f'plugin.json: extensions.{OPENAI_EXTENSION} may declare only interface')
    interface = extensions[OPENAI_EXTENSION]['interface']
    if not isinstance(interface, dict) or set(interface) - OPENAI_INTERFACE_FIELDS:
        raise ValueError('OpenAI interface contains unsupported fields')
    for key, limit in (('displayName', 30), ('shortDescription', 30),
                       ('longDescription', 4000), ('developerName', 80)):
        if not isinstance(interface.get(key), str) or not 0 < len(interface[key]) <= limit:
            raise ValueError(f'OpenAI interface {key} must be 1–{limit} characters')
    capabilities = interface.get('capabilities', [])
    if (not isinstance(capabilities, list) or len(capabilities) > 20
            or any(not isinstance(item, str) or not 0 < len(item) <= 120 for item in capabilities)):
        raise ValueError('OpenAI interface supports at most 20 capabilities of 1–120 characters each')
    for key in ('websiteURL', 'privacyPolicyURL', 'termsOfServiceURL'):
        if key in interface and (not isinstance(interface[key], str)
                                 or not re.fullmatch(r'https://\S{1,1016}', interface[key])):
            raise ValueError(f'OpenAI interface {key} must be an HTTPS URL of at most 1024 characters')
    if 'brandColor' in interface and not re.fullmatch(r'#[0-9A-Fa-f]{6}', str(interface['brandColor'])):
        raise ValueError('OpenAI interface brandColor must be #RRGGBB')
    return interface


def validate_manifests(bundle: dict[str, tuple[bytes, int]], root: Path = ROOT) -> None:
    files = set(bundle)
    validate_plugin_root(files)
    manifests = {}
    for manifest in MANIFEST_PATHS:
        if manifest not in bundle:
            raise ValueError(f'missing plugin manifest: {manifest}')
        manifests[manifest] = strict_json(bundle[manifest][0], manifest)
    portable = manifests['plugin.json']
    errors = schema_errors(portable, portable_schema(root))
    if errors:
        raise ValueError('plugin.json does not match the Agent Plugins 1.0.0 schema: ' + '; '.join(errors))
    validate_openai_extension(portable)
    validate_skills(bundle)
    for manifest, fields in manifests.items():
        for field in (*IDENTITY_FIELDS, 'version'):
            if field == 'keywords' and manifest == '.cursor-plugin/plugin.json':
                if field in fields:
                    raise ValueError(f'{manifest}: Cursor manifest must omit keywords')
            elif fields.get(field) != portable.get(field):
                raise ValueError(f'{manifest}: identity field {field} differs from plugin.json')
        validate_manifest_fields(fields, files, manifest)
        unsupported = set(fields) - MANIFEST_FIELDS[manifest]
        if unsupported:
            raise ValueError(f'{manifest}: unsupported manifest fields: ' + ', '.join(sorted(unsupported)))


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
    validate_manifests(result, root)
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
