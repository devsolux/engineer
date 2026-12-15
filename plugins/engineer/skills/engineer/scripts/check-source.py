#!/usr/bin/env python3
"""Offline syntax, local links, and packaging identity checks (no execution)."""
from __future__ import annotations
import ast
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
try:
    import yaml
except ImportError:
    print("FAIL source validation requires the PyYAML version pinned in requirements-dev.txt; use make setup",
          file=sys.stderr)
    raise SystemExit(1)

class UniqueLoader(yaml.SafeLoader):
    """Reject ambiguous duplicate mapping keys in configuration files."""
    pass

def unique_mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise ValueError(f"duplicate YAML key: {key}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping

UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = 'plugins/engineer'
SKILLS_DIR = PLUGIN_ROOT + '/skills'
CATALOGS = ('.claude-plugin/marketplace.json', '.agents/plugins/marketplace.json',
            '.cursor-plugin/marketplace.json')
INSTALL_HOSTS = ('Claude Code', 'Codex CLI', 'Antigravity CLI',
                 'DeepSeek Harness Desktop', 'Other hosts')


def check_marketplaces(root: Path, identity: dict) -> None:
    if (root / 'plugin.json').exists():
        raise ValueError('plugin.json belongs only in the generated plugin root')
    destination = './' + PLUGIN_ROOT
    for path in CATALOGS:
        catalog = json.loads((root / path).read_text(encoding='utf-8'))
        plugins = catalog.get('plugins')
        if catalog.get('name') != 'devsolux-engineer' or not isinstance(plugins, list):
            raise ValueError(f'{path}: expected one entry in devsolux-engineer with plugin name {identity["name"]}')
        entries = [item for item in plugins if item.get('name') == identity['name']]
        if len(entries) != 1:
            raise ValueError(f'{path}: expected one entry in devsolux-engineer with plugin name {identity["name"]}')
        entry = entries[0]
        for field in ('name', 'description'):
            if entry.get(field) != identity[field]:
                raise ValueError(f'{path}: plugin {field} differs from packaging/plugin.json')
        source = entry.get('source')
        if path == '.agents/plugins/marketplace.json':
            if source != {'source': 'local', 'path': destination}:
                raise ValueError(f'{path}: expected a local source at {destination}')
            source = source['path']
            if entry.get('policy') != {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'}:
                raise ValueError(f'{path}: unexpected Codex marketplace policy')
            if entry.get('category') != 'Productivity' or not catalog.get('interface', {}).get('displayName'):
                raise ValueError(f'{path}: missing Codex marketplace presentation')
        elif catalog.get('owner') != identity['author']:
            raise ValueError(f'{path}: marketplace owner differs from the plugin author')
        if source != destination or (root / source).resolve() != root.resolve() / PLUGIN_ROOT:
            raise ValueError(f'{path}: source must resolve to {destination}')


def check_vscode_workspace(root: Path) -> None:
    """VS Code installs Engineer as an agent plugin; the repository ships no editor settings.

    chat.agentSkillsLocations is deprecated, and workspace discovery would enable the
    skill implicitly for anyone who opens a checkout.
    """
    if (root / '.git').exists():
        tracked = subprocess.run(['git', 'ls-files', '-z', '--', '.vscode/'], cwd=root,
                                 capture_output=True, text=True, check=True).stdout.split('\0')
        # A tracked file deleted in the working tree is on its way out, not shipped.
        shipped = [path for path in tracked if path and (root / path).is_file()]
    else:
        shipped = [str(path) for path in (root / '.vscode').rglob('*') if path.is_file()]
    if shipped:
        raise ValueError('.vscode/: do not ship VS Code workspace settings; install the plugin instead '
                         '(chat.agentSkillsLocations is deprecated)')


def check_workspace_pointers(root: Path, skill_name: str) -> None:
    check_vscode_workspace(root)
    skills = sorted((root / SKILLS_DIR).glob('*/SKILL.md'))
    if {path.parent.name for path in skills} != {skill_name}:
        raise ValueError(f'{SKILLS_DIR}: expected the shared {skill_name} skill')
    targets = {path.relative_to(root).as_posix() for path in skills}
    for directory, limit in (('rules', 20), ('workflows', 15)):
        base = root / '.windsurf' / directory
        files = sorted(base.glob('*.md'))
        if {path.stem for path in files} != {skill_name}:
            raise ValueError(f'.windsurf/{directory}: expected one {skill_name}.md')
        for path in files:
            rel = path.relative_to(root)
            body = path.read_text(encoding='utf-8')
            if len(body.splitlines()) > limit:
                raise ValueError(f'{rel}: exceeds {limit} lines')
            parts = re.match(r'---\n(.*?)\n---\n(.*)', body, re.S)
            if not parts:
                raise ValueError(f'{rel}: missing frontmatter')
            frontmatter = yaml.load(parts[1], Loader=UniqueLoader)
            description = frontmatter.get('description') if isinstance(frontmatter, dict) else None
            if not isinstance(description, str) or not description.strip():
                raise ValueError(f'{rel}: missing description')
            if directory == 'rules' and frontmatter.get('trigger') != 'model_decision':
                raise ValueError(f'{rel}: trigger must be model_decision')
            references = set(re.findall(r'`([^`\n]*SKILL\.md)`', parts[2]))
            if references != targets:
                raise ValueError(f'{rel}: must point to the shared SKILL.md')


def check_installation_readme(root: Path) -> None:
    readme = (root / 'README.md').read_text(encoding='utf-8')
    section = re.search(r'^## Installation\n(.*?)(?=^## |\Z)', readme, re.M | re.S)
    if section is None or tuple(re.findall(r'^### (.+)$', section[1], re.M)) != INSTALL_HOSTS:
        raise ValueError('README.md: Installation host subsections must match the documented order')
    links = re.findall(r'^[ \t]*- \[([^\]]+)\]\(#([^\n)]+)\)', readme[:section.start()], re.M)
    expected_links = [(host, host.lower().replace(' ', '-')) for host in INSTALL_HOSTS]
    if [(host, anchor) for host, anchor in links if host in INSTALL_HOSTS] != expected_links:
        raise ValueError('README.md: Installation navigation must match the host subsection order')
    if re.search(r'<[^<>\n]+>|\{\{[^\n]+\}\}|/path/to/|owner/repo', section[1]):
        raise ValueError('README.md: Installation contains an unexpanded placeholder')


def main() -> int:
    errors = []
    count = 0
    for path in sorted(ROOT.rglob('*')):
        rel = path.relative_to(ROOT)
        if any(p in {'.git', '.venv', '.build', 'dist', 'plugins', '__pycache__', 'node_modules', '.engineer'} for p in rel.parts):
            continue
        if not path.is_file():
            continue
        try:
            if path.suffix == '.py':
                ast.parse(path.read_text(), filename=str(rel))
            elif path.suffix == '.sh':
                result = subprocess.run(['bash', '-n', str(path)], capture_output=True, text=True)
                if result.returncode:
                    raise ValueError(result.stderr.strip())
            elif path.suffix == '.json':
                json.loads(path.read_text())
            elif path.suffix in {'.yaml', '.yml'}:
                list(yaml.load_all(path.read_text(), Loader=UniqueLoader))
            elif path.suffix == '.svg':
                ET.fromstring(path.read_bytes())
            else:
                continue
            count += 1
        except (ValueError, TypeError, SyntaxError, OSError, ET.ParseError, yaml.YAMLError) as exc:
            errors.append(f'{rel}: {exc}')
    for rel in ('README.md', 'COMPAT.md', 'CONTRIBUTING.md', 'CHANGELOG.md'):
        path = ROOT / rel
        if not path.is_file():
            errors.append('required document missing: ' + rel)
            continue
        for target in re.findall(r'\]\(([^)\s]+)(?:\s+[^)]*)?\)', path.read_text()):
            if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', target) or target.startswith('#'):
                continue
            resolved = path.parent / target.split('#')[0]
            if not resolved.exists():
                errors.append(f'{rel}: broken local link: {target}')
    try:
        identity = json.loads((ROOT / 'packaging/plugin.json').read_text(encoding='utf-8'))
        skill = yaml.load((ROOT / 'SKILL.md').read_text(encoding='utf-8').split('---', 2)[1],
                          Loader=UniqueLoader)
        if any(identity[key] != skill[key] for key in ('name', 'license')):
            raise ValueError('plugin name and license must match SKILL.md')
        check_marketplaces(ROOT, identity)
        check_workspace_pointers(ROOT, skill['name'])
        check_installation_readme(ROOT)
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError,
            subprocess.CalledProcessError, yaml.YAMLError) as exc:
        errors.append('plugin layout: ' + str(exc))
    if errors:
        print('\n'.join('FAIL ' + error for error in errors))
        return 1
    print(f'PASS syntax/structure: {count} files; links, marketplace identity, workspace pointers, and install order')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
