#!/usr/bin/env python3
"""Build, relocation, archive, identity, and overwrite regression tests; no hosts."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('plugin_build', ROOT / 'scripts/build-plugin.py')
BUILD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BUILD)
CHECK = runpy.run_path(str(ROOT / 'scripts/check-source.py'))


# Manifests that shadow or overlay the portable root on some host; none may ship.
RETIRED_MANIFESTS = ('.plugin/plugin.json', '.codex-plugin/plugin.json', '.antigravity-plugin/plugin.json',
                     '.gemini-plugin/plugin.json', '.github/plugin/plugin.json')


class DshPatchLoader(yaml.SafeLoader):
    """Keep Cordis expressions as data when checking the generated patch."""


DshPatchLoader.add_constructor('tag:yaml.org,2002:js', lambda loader, node: loader.construct_scalar(node))


class PluginBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='engineer-build-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'source with spaces'
        self.root.mkdir()
        for entry in (*BUILD.INCLUDE, 'packaging', 'Makefile', 'README.md', '.claude-plugin', '.agents',
                      '.cursor-plugin', '.windsurf'):
            src, dst = ROOT / entry, self.root / entry
            if src.is_dir():
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            else:
                shutil.copy2(src, dst)

    def test_identity_discovery_and_relocation(self):
        target = BUILD.build(self.root)
        identity = json.loads((self.root / 'packaging/plugin.json').read_text())
        del identity['$schema']
        identity['version'] = BUILD.version(self.root)
        for rel in BUILD.MANIFEST_PATHS:
            meta = json.loads((target / rel).read_text())
            for key, value in identity.items():
                with self.subTest(manifest=rel, key=key):
                    if key == 'keywords' and rel == '.cursor-plugin/plugin.json':
                        self.assertNotIn(key, meta)
                    else:
                        self.assertEqual(meta[key], value)
        portable = json.loads((target / 'plugin.json').read_text())
        self.assertEqual(portable['$schema'], BUILD.SCHEMA)
        self.assertEqual(set(portable['extensions']), {'com.openai'})
        self.assertEqual(set(portable['extensions']['com.openai']), {'interface'})
        self.assertEqual(portable['extensions']['com.openai']['interface']['displayName'], 'Engineer')
        for retired in RETIRED_MANIFESTS:
            with self.subTest(retired=retired):
                self.assertFalse((target / retired).exists())
        self.assertEqual({path.name for path in target.iterdir()}, BUILD.PLUGIN_ROOT_ENTRIES)
        self.assertTrue((target / 'skills/engineer/SKILL.md').is_file())
        wrapper = (target / 'commands/audit.md').read_text()
        self.assertIn('${CLAUDE_PLUGIN_ROOT}/skills/engineer/commands/engineer-audit.md', wrapper)
        self.assertNotIn(str(self.root), wrapper)
        self.assertEqual(len(list((target / 'commands').glob('*.md'))),
                         len(list((ROOT / 'commands').glob('engineer-*.md'))))
        self.assertFalse((target / 'mcp.json').exists())
        CHECK['check_marketplaces'](self.root, identity)
        CHECK['check_workspace_pointers'](self.root, identity['name'])
        renamed = self.root.with_name('relocated source')
        self.root.rename(renamed)
        BUILD.build(renamed, check=True)
        result = subprocess.run(['bash', str(renamed / 'plugins/engineer/skills/engineer/scripts/engineer-scan.sh'), '--help'], capture_output=True)
        self.assertEqual(result.returncode, 0)

    def test_manifest_identity_drift_is_rejected(self):
        target = BUILD.build(self.root)
        for rel in BUILD.MANIFEST_PATHS:
            path = target / rel
            original = path.read_bytes()
            for field in ('name', 'version', 'description', 'license', 'author', 'homepage', 'repository'):
                with self.subTest(manifest=rel, field=field):
                    meta = json.loads(original)
                    meta[field] = 'drift'
                    path.write_bytes(BUILD.encoded(meta))
                    with self.assertRaisesRegex(ValueError, 'bundle drift'):
                        BUILD.build(self.root, check=True)
            path.write_bytes(original)

    def test_invalid_manifest_fields_are_rejected(self):
        target = BUILD.build(self.root)
        def interface(**changes):
            def mutate(meta):
                meta['extensions']['com.openai']['interface'].update(changes)
                return meta
            return mutate

        def extension(namespace, value):
            def mutate(meta):
                meta['extensions'][namespace] = value
                return meta
            return mutate

        schema = 'Agent Plugins 1.0.0 schema'
        mutations = (
            ('plugin.json', {'displayName': 'Engineer'}, schema + r'.*unsupported field displayName'),
            ('plugin.json', {'$schema': 'https://agent-plugins.org/schemas/1.1.0/plugin.schema.json'}, schema),
            ('plugin.json', {'name': 'Engineer'}, schema + '.*does not match'),
            ('plugin.json', {'name': 'engineer\n'}, schema + '.*does not match'),
            ('plugin.json', {'name': 'a--b'}, schema + '.*does not match'),
            ('plugin.json', {'name': 'x' * 65}, schema + '.*length'),
            ('plugin.json', {'version': 141}, schema + r'.*version: expected string'),
            ('plugin.json', {'keywords': ['ok', 3]}, schema + r'.*keywords\[1\]: expected string'),
            ('plugin.json', {'author': {'name': 'devsolux', 'handle': 'x'}}, schema + '.*unsupported field handle'),
            ('plugin.json', {'extensions': {'com.openai': 'interface'}}, schema + r'.*com\.openai: expected object'),
            ('plugin.json', extension('com.google.antigravity', {}), 'extensions must contain only com.openai'),
            ('plugin.json', extension('com.openai', {'interface': {}, 'hooks': './hooks.json'}), 'only interface'),
            ('plugin.json', interface(defaultPrompt='Run it'), 'interface contains unsupported fields'),
            ('plugin.json', interface(displayName='x' * 31), 'displayName must be 1–30'),
            ('plugin.json', interface(websiteURL='http://example.com'), 'HTTPS URL'),
            ('plugin.json', interface(brandColor='black'), 'brandColor'),
            ('plugin.json', interface(composerIcon='../logo.svg'), 'invalid composerIcon path'),
            ('plugin.json', interface(logo='./skills/engineer/assets/missing.svg'), 'unbundled logo path'),
            ('plugin.json', b'{"$schema": "' + BUILD.SCHEMA.encode() + b'", "name": "engineer", "name": "x"}',
             "duplicate JSON key 'name'"),
            ('.claude-plugin/plugin.json', b'[]', 'expected a JSON object'),
            ('.claude-plugin/plugin.json', {'defaultEnabled': True}, 'unsupported manifest fields: defaultEnabled'),
            ('.claude-plugin/plugin.json', {'skills': './skills/'}, 'unsupported manifest fields: skills'),
            ('.cursor-plugin/plugin.json', {'agents': './skills/engineer/agents/'}, 'unsupported manifest fields: agents'),
            ('.cursor-plugin/plugin.json', {'logo': '/logo.svg'}, 'invalid logo path'),
            ('.cursor-plugin/plugin.json', {'logo': './skills/missing.svg'}, 'unbundled logo path'),
            ('.cursor-plugin/plugin.json', {'skills': '../skills/'}, 'invalid skills path'),
            ('.cursor-plugin/plugin.json', {'skills': './commands/'}, 'unbundled skills path'),
            ('.claude-plugin/plugin.json', {'agents': ['./agents/missing.md']}, 'unbundled agents path'),
            ('.claude-plugin/plugin.json', {'icon': './bad.svg'}, 'unbundled icon path'),
            ('.claude-plugin/plugin.json', {'hooks': {}}, 'must not declare hooks'),
            ('.cursor-plugin/plugin.json', {'mcpServers': {}}, 'must not declare mcpServers'),
            ('.cursor-plugin/plugin.json', {'author': {'name': 'other'}}, 'identity field author'),
        )
        for rel, change, error in mutations:
            with self.subTest(manifest=rel, change=change):
                path = target / rel
                original = path.read_bytes()
                if isinstance(change, bytes):
                    path.write_bytes(change)
                elif callable(change):
                    path.write_bytes(BUILD.encoded(change(json.loads(original))))
                else:
                    path.write_bytes(BUILD.encoded({**json.loads(original), **change}))
                with self.assertRaisesRegex(ValueError, error):
                    BUILD.validate_manifests(BUILD.actual_files(target))
                path.write_bytes(original)
        BUILD.validate_manifests(BUILD.actual_files(target))
        (target / 'mcp.json').write_text('{}\n')
        with self.assertRaisesRegex(ValueError, r'unexpected plugin root entries \(possible activation files\): mcp.json'):
            BUILD.validate_manifests(BUILD.actual_files(target))

    def test_portable_discovery_and_activation_boundaries(self):
        target = BUILD.build(self.root)
        self.assertIn('plugin.json', BUILD.actual_files(target))
        for relative in (*RETIRED_MANIFESTS, 'mcp_config.json', 'mcp.json', '.mcp.json', '.lsp.json', 'hooks.json',
                         'hooks/hooks.json', 'rules/always.md', 'agents/reviewer.md', 'rules.json', 'sidecar.json',
                         'settings.json', 'bin/tool', 'monitors/monitors.json', 'output-styles/terse.md',
                         'com.google.antigravity/mcp_config.json', 'com.github.copilot/agents/reviewer.md',
                         '.antigravity-plugin/skills/extra/SKILL.md', '.claude-plugin/marketplace.json',
                         '.cursor-plugin/rules/always.mdc', 'commands/nested/audit.md', 'commands/audit.txt'):
            with self.subTest(path=relative):
                path = target / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'{}')
                with self.assertRaisesRegex(ValueError, 'unexpected plugin root entries'):
                    BUILD.validate_manifests(BUILD.actual_files(target))
                path.unlink()
        extra = target / 'skills/Extra/SKILL.md'
        extra.parent.mkdir()
        extra.write_bytes(b'---\nname: Extra\ndescription: x\n---\nBody\n')
        with self.assertRaisesRegex(ValueError, 'skills/Extra/SKILL.md: skill name must be lowercase kebab-case'):
            BUILD.validate_manifests(BUILD.actual_files(target))
        extra.write_bytes(b'---\nname: other\ndescription: x\n---\nBody\n')
        with self.assertRaisesRegex(ValueError, 'match its directory'):
            BUILD.validate_manifests(BUILD.actual_files(target))
        extra.write_bytes(b'No frontmatter\n')
        with self.assertRaisesRegex(ValueError, 'missing frontmatter'):
            BUILD.validate_manifests(BUILD.actual_files(target))
        shutil.rmtree(extra.parent)
        (target / 'skills/engineer/SKILL.md').unlink()
        with self.assertRaisesRegex(ValueError, 'portable skill directory is missing'):
            BUILD.validate_manifests(BUILD.actual_files(target))

    def test_pinned_portable_schema(self):
        schema = BUILD.portable_schema(self.root)
        self.assertEqual(schema['$id'], BUILD.SCHEMA)
        self.assertEqual(schema['properties']['$schema']['const'], BUILD.SCHEMA)
        self.assertEqual(schema['required'], ['$schema', 'name'])
        self.assertIs(schema['additionalProperties'], False)
        self.assertEqual(BUILD.schema_errors({'$schema': BUILD.SCHEMA, 'name': 'engineer'}, schema), [])
        self.assertEqual(BUILD.schema_errors({'$schema': BUILD.SCHEMA, 'name': 'a.b-c', 'version': 'not semver'}, schema), [])
        self.assertIn('plugin.json: missing required field name', BUILD.schema_errors({'$schema': BUILD.SCHEMA}, schema))
        self.assertEqual(BUILD.schema_errors([], schema), ['plugin.json: expected object'])
        with self.assertRaisesRegex(ValueError, 'unsupported keywords: oneOf'):
            BUILD.schema_errors({}, {**schema, 'oneOf': []})
        with self.assertRaisesRegex(ValueError, "unsupported type 'integer'"):
            BUILD.schema_errors(1, {'type': 'integer'})
        path = self.root / BUILD.SCHEMA_FILE
        original = path.read_bytes()
        path.write_bytes(original.replace(b'"maxLength": 64', b'"maxLength": 128'))
        with self.assertRaisesRegex(ValueError, 'digest differs from the pinned Agent Plugins 1.0.0 schema'):
            BUILD.render(self.root)
        path.write_bytes(original)
        BUILD.render(self.root)

    def test_antigravity_rejects_truncated_skill_body(self):
        skill = self.root / 'SKILL.md'
        with skill.open('ab') as stream:
            stream.write(b'\n' + b'x' * 24_000)
        with self.assertRaisesRegex(ValueError, 'skill body within 24000 bytes'):
            BUILD.build(self.root)

    def test_marketplace_drift_is_rejected(self):
        identity = json.loads((self.root / 'packaging/plugin.json').read_text())
        for rel in CHECK['CATALOGS']:
            path = self.root / rel
            original = path.read_bytes()
            for field, value in (('name', 'other'), ('description', 'other'), ('source', './')):
                with self.subTest(catalog=rel, field=field):
                    catalog = json.loads(original)
                    catalog['plugins'][0][field] = value
                    path.write_bytes(BUILD.encoded(catalog))
                    with self.assertRaisesRegex(ValueError, field):
                        CHECK['check_marketplaces'](self.root, identity)
            for extra in ({'name': 'other'}, {'plugins': []}, {'plugins': [{}, {}]}):
                with self.subTest(catalog=rel, changes=extra):
                    path.write_bytes(BUILD.encoded({**json.loads(original), **extra}))
                    with self.assertRaisesRegex(ValueError, 'expected one entry in devsolux-engineer'):
                        CHECK['check_marketplaces'](self.root, identity)
            catalog = json.loads(original)
            catalog['plugins'].append({'name': 'unrelated', 'source': './plugins/unrelated'})
            path.write_bytes(BUILD.encoded(catalog))
            CHECK['check_marketplaces'](self.root, identity)
            catalog['plugins'].append(catalog['plugins'][0])
            path.write_bytes(BUILD.encoded(catalog))
            with self.assertRaisesRegex(ValueError, 'expected one entry in devsolux-engineer'):
                CHECK['check_marketplaces'](self.root, identity)
            path.write_bytes(original)
        (self.root / 'plugin.json').write_text('{}\n')
        with self.assertRaisesRegex(ValueError, 'only in the generated plugin root'):
            CHECK['check_marketplaces'](self.root, identity)

    def test_workspace_pointer_drift_is_rejected(self):
        BUILD.build(self.root)
        check = CHECK['check_workspace_pointers']
        check(self.root, 'engineer')
        settings = self.root / '.vscode/settings.json'
        settings.parent.mkdir()
        settings.write_text('{"chat.agentSkillsLocations": {"plugins/engineer/skills": true}}\n')
        with self.assertRaisesRegex(ValueError, 'do not ship VS Code workspace settings'):
            check(self.root, 'engineer')
        shutil.rmtree(settings.parent)
        rule = self.root / '.windsurf/rules/engineer.md'
        workflow = self.root / '.windsurf/workflows/engineer.md'
        for path, transform, error in (
            (rule, lambda text: text.replace('model_decision', 'always_on'), 'trigger must be model_decision'),
            (rule, lambda text: text + '\n' * 21, 'exceeds 20 lines'),
            (workflow, lambda text: text + '\n' * 16, 'exceeds 15 lines'),
            (workflow, lambda text: text.replace('skills/engineer', 'skills/missing'), 'shared SKILL.md'),
        ):
            with self.subTest(file=path, error=error):
                original = path.read_text()
                path.write_text(transform(original))
                with self.assertRaisesRegex(ValueError, error):
                    check(self.root, 'engineer')
                path.write_text(original)
        extra_workflow = workflow.with_name('additional.md')
        extra_workflow.write_bytes(workflow.read_bytes())
        with self.assertRaisesRegex(ValueError, 'expected one engineer.md'):
            check(self.root, 'engineer')
        extra_workflow.unlink()
        workflow.unlink()
        with self.assertRaisesRegex(ValueError, 'expected one engineer.md'):
            check(self.root, 'engineer')

    def test_tracked_vscode_files_are_rejected(self):
        BUILD.build(self.root)
        extra = self.root / '.vscode/settings.json'
        extra.parent.mkdir()
        extra.write_text('{}\n')
        subprocess.run(['git', 'init', '-q', '-b', 'main'], cwd=self.root, check=True)
        CHECK['check_workspace_pointers'](self.root, 'engineer')
        subprocess.run(['git', 'add', '-f', '.vscode/settings.json'], cwd=self.root, check=True)
        with self.assertRaisesRegex(ValueError, 'do not ship VS Code workspace settings'):
            CHECK['check_workspace_pointers'](self.root, 'engineer')
        # An unstaged deletion of the tracked file is the migration in progress, not a shipped file.
        extra.unlink()
        CHECK['check_workspace_pointers'](self.root, 'engineer')

    def test_readme_installation_order_and_placeholders(self):
        check = CHECK['check_installation_readme']
        check(self.root)
        path = self.root / 'README.md'
        original = path.read_text()
        for before, after, error in (
            ('### Codex CLI', '### DeepSeek Harness Desktop', 'host subsections'),
            ('[Claude Code](#claude-code)', '[Antigravity CLI](#antigravity-cli)', 'navigation'),
            ('[Claude Code](#claude-code)', '[Claude Code](#codex-cli)', 'navigation'),
            ('agy plugin install ./plugins/engineer', 'agy plugin install <plugin-root>', 'placeholder'),
        ):
            with self.subTest(before=before):
                path.write_text(original.replace(before, after))
                with self.assertRaisesRegex(ValueError, error):
                    check(self.root)

    def test_reproducible_archive_and_exclusions(self):
        (self.root / 'templates/.env').write_text('PRIVATE_FIXTURE_ONLY=not-a-real-secret\n')
        target = BUILD.build(self.root)
        one = BUILD.package(self.root, target).read_bytes()
        self.assertEqual(one, BUILD.package(self.root, BUILD.build(self.root)).read_bytes())
        BUILD.build(self.root, check=True)
        with zipfile.ZipFile(BUILD.package(self.root, target)) as archive:
            names = archive.namelist()
            self.assertEqual(names, sorted(names))
            self.assertTrue(set(BUILD.MANIFEST_PATHS).issubset(names))
            self.assertFalse(set(RETIRED_MANIFESTS) & set(names))
            for catalog in CHECK['CATALOGS']:
                self.assertNotIn(catalog, names)
            self.assertIn('skills/engineer/SKILL.md', names)
            self.assertFalse(any('.env' in Path(n).parts or '__pycache__' in n or n.startswith(('research/', 'evals/')) for n in names))
            self.assertEqual(archive.getinfo('skills/engineer/scripts/engineer-scan.sh').external_attr >> 16 & 0o777, 0o755)

    def test_dsh_archive_identity_payload_and_relocation(self):
        target = BUILD.build(self.root)
        path = BUILD.package_dsh(self.root, target)
        first = path.read_bytes()
        self.assertEqual(first, BUILD.package_dsh(self.root, target).read_bytes())
        self.assertEqual(path.with_suffix('.tgz.sha256').read_text(),
                         hashlib.sha256(first).hexdigest() + '  ' + path.name + '\n')
        portable = json.loads((target / 'plugin.json').read_text())
        built = BUILD.actual_files(target)
        payload = {'package/' + name: value for name, value in built.items() if name.startswith('skills/')}
        installed = self.root / 'relocated profile' / 'node_modules' / 'devsolux-engineer'
        installed.mkdir(parents=True)
        with tarfile.open(path) as archive:
            members = archive.getmembers()
            self.assertEqual([member.name for member in members],
                             sorted(set(payload) | {'package/package.json', 'package/cordis.patch.yml',
                                                    'package/README.md', 'package/LICENSE'}))
            for member in members:
                self.assertTrue(member.isfile())
                data = archive.extractfile(member).read()
                if member.name in payload:
                    self.assertEqual((data, member.mode), payload[member.name])
                file = installed / member.name.removeprefix('package/')
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
        manifest = json.loads((installed / 'package.json').read_text())
        self.assertEqual(manifest, {
            **{field: portable[field] for field in (*BUILD.IDENTITY_FIELDS, 'version')},
            'name': 'devsolux-engineer',
            'private': True,
            'engines': {'dsh': '0.3.0-rc.1 || 0.3.0-rc.2'},
            'exports': {'./package.json': './package.json'},
            'dsh': {'bundle': {'patch': './cordis.patch.yml'}},
        })
        patch = yaml.load((installed / 'cordis.patch.yml').read_text(), Loader=DshPatchLoader)
        root_expression = (
            "process.getBuiltinModule('node:path').join(process.getBuiltinModule('node:path').dirname("
            "process.getBuiltinModule('node:module').createRequire(baseUrl).resolve('devsolux-engineer/package.json')), 'skills')"
        )
        self.assertEqual(patch, [{'insert': [{
            'id': 'devsolux-engineer-skills',
            'name': '@deepseek-ai/dsh-skill-filesystem',
            'config': {
                'providerName': 'devsolux-engineer', 'includeDefaultRoots': False,
                'watch': False, 'customSkillDirs': [root_expression],
            },
        }]}])
        for anchor in (installed.parent.parent, installed):
            with self.subTest(anchor=anchor):
                result = subprocess.check_output(
                    ['node', '-e', 'const baseUrl = process.argv[1]; console.log(' + root_expression + ')',
                     anchor.as_uri() + '/'], cwd=self.root, text=True)
                self.assertEqual(Path(result.strip()).resolve(), (installed / 'skills').resolve())
        skills = list((installed / 'skills').glob('*/SKILL.md'))
        self.assertEqual([skill.parent.name for skill in skills], ['engineer'])
        frontmatter = yaml.safe_load(skills[0].read_text().split('---', 2)[1])
        self.assertEqual(frontmatter['name'], 'engineer')
        self.assertTrue(frontmatter['description'].strip())
        self.assertTrue((skills[0].parent / 'references/MANIFEST.md').is_file())

    def test_dsh_compatibility_lists_exact_inspected_releases(self):
        # An open range would claim releases whose plugin contract nobody inspected.
        version = r'[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.]+)?'
        self.assertRegex(BUILD.DSH_COMPATIBILITY, rf'\A{version}(?: \|\| {version})*\Z')

    def test_command_wrappers_reuse_canonical_descriptions(self):
        target = BUILD.build(self.root)
        for source in sorted((self.root / 'commands').glob('engineer-*.md')):
            wrapper = (target / 'commands' / (source.stem.removeprefix('engineer-') + '.md')).read_text()
            description = json.loads(wrapper.split('\n')[1].removeprefix('description: '))
            self.assertEqual(description, BUILD.command_description(source))
            self.assertNotIn('workflow"', wrapper.split('\n')[1])
        path = self.root / 'commands/engineer-audit.md'
        path.write_text('# /engineer-audit\n\nNo frontmatter.\n')
        with self.assertRaisesRegex(ValueError, 'description'):
            BUILD.render(self.root)

    def test_desktop_metadata_never_blocks_or_ships(self):
        target = BUILD.build(self.root)
        for rel in ('.DS_Store', 'skills/engineer/.DS_Store', 'commands/._audit.md'):
            (target / rel).write_bytes(b'\0metadata')
        BUILD.build(self.root, check=True)
        with zipfile.ZipFile(BUILD.package(self.root, target)) as archive:
            self.assertFalse(any(Path(n).name in {'.DS_Store', '._audit.md'} for n in archive.namelist()))
        BUILD.build(self.root)
        self.assertFalse((target / '.DS_Store').exists())
        (self.root / 'references/.DS_Store').write_bytes(b'\0metadata')
        self.assertNotIn('skills/engineer/references/.DS_Store', BUILD.render(self.root))

    def test_checkout_umask_is_not_drift(self):
        target = BUILD.build(self.root)
        for rel in ('README.md', 'skills/engineer/scripts/engineer-scan.sh'):
            path = target / rel
            path.chmod(path.stat().st_mode | 0o020)
        BUILD.build(self.root, check=True)
        BUILD.build(self.root)
        (target / 'skills/engineer/scripts/engineer-scan.sh').chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'drift'):
            BUILD.build(self.root, check=True)

    def test_modified_generated_file_is_preserved(self):
        target = BUILD.build(self.root)
        path = target / 'README.md'
        path.write_text('user edit\n')
        with self.assertRaisesRegex(ValueError, 'modified'):
            BUILD.build(self.root)
        self.assertEqual(path.read_text(), 'user edit\n')

    def test_unowned_directory_is_preserved(self):
        target = self.root / 'plugins/engineer'
        target.mkdir(parents=True)
        path = target / 'mine.txt'
        path.write_text('preserve')
        with self.assertRaisesRegex(ValueError, 'unowned'):
            BUILD.build(self.root)
        self.assertEqual(path.read_text(), 'preserve')

    def test_unexpected_file_and_symlink_are_rejected(self):
        target = BUILD.build(self.root)
        (target / 'unexpected').write_text('do not delete')
        with self.assertRaisesRegex(ValueError, 'unexpected'):
            BUILD.build(self.root)
        (self.root / 'templates/link').symlink_to(ROOT / 'SKILL.md')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            BUILD.render(self.root)

    def test_source_change_requires_rebuild(self):
        BUILD.build(self.root)
        path = self.root / 'commands/engineer-audit.md'
        path.write_text(path.read_text() + '\nReviewed source edit.\n')
        with self.assertRaisesRegex(ValueError, r'drift \(changed: .*skills/engineer/commands/engineer-audit\.md'):
            BUILD.build(self.root, check=True)
        BUILD.build(self.root)
        BUILD.build(self.root, check=True)
        (self.root / 'assets/new-icon.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"/>\n')
        with self.assertRaisesRegex(ValueError, r'drift \(missing: skills/engineer/assets/new-icon\.svg; changed: \.engineer-build\.json\)'):
            BUILD.build(self.root, check=True)

    def test_clean_preserves_source_and_session_state(self):
        for rel in ('.engineer/receipt.json', '.venv/keep', '.build/tests/log', 'dist/archive'):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('preserve unless disposable')
        result = subprocess.run([sys.executable, str(self.root / 'scripts/clean-build.py')], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for rel in ('.engineer/receipt.json', '.venv/keep', 'SKILL.md'):
            self.assertTrue((self.root / rel).is_file())
        self.assertFalse((self.root / '.build').exists())
        self.assertFalse((self.root / 'dist').exists())
        outside = Path(self.tmp.name) / 'outside'
        outside.mkdir()
        (outside / 'keep').write_text('preserve')
        (self.root / 'dist').symlink_to(outside, target_is_directory=True)
        result = subprocess.run([sys.executable, str(self.root / 'scripts/clean-build.py')], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((outside / 'keep').read_text(), 'preserve')

    def test_release_requires_reviewed_dist_before_any_publication_step(self):
        # These refusals happen before gh, git, network access, or the release gates run.
        release = ['make', 'release', 'PYTHON=' + sys.executable]
        result = subprocess.run(release, cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('run make dist and review dist/engineer-', result.stderr)
        BUILD.package(self.root, BUILD.build(self.root))
        zip_path = self.root / 'dist' / ('engineer-' + BUILD.version(self.root) + '-plugin.zip')
        zip_path.write_bytes(zip_path.read_bytes() + b'tampered')
        result = subprocess.run(release, cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('does not match its checksum', result.stderr)

    def test_make_install_identifiers_without_installing(self):
        result = subprocess.run(['make', '-n', 'install-claude', 'install-codex', 'PYTHON=' + sys.executable], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('claude plugin install engineer@devsolux-engineer', result.stdout)
        self.assertIn('codex plugin add engineer@devsolux-engineer', result.stdout)
        self.assertNotIn('devsolux@engineer', result.stdout)


if __name__ == '__main__':
    unittest.main(verbosity=2)
