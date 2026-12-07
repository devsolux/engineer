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
                      '.cursor-plugin', '.vscode', '.windsurf'):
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
        codex = json.loads((target / '.codex-plugin/plugin.json').read_text())
        self.assertEqual(codex['interface'], portable['extensions']['com.openai']['interface'])
        self.assertEqual((target / 'plugin.json').read_bytes(), (target / '.plugin/plugin.json').read_bytes())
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
        mutations = (
            ('.plugin/plugin.json', None, 'byte for byte'),
            ('plugin.json', {'displayName': 'Engineer'}, 'unsupported portable manifest fields'),
            ('.cursor-plugin/plugin.json', {'logo': '/logo.svg'}, 'invalid logo path'),
            ('.cursor-plugin/plugin.json', {'logo': './skills/missing.svg'}, 'unbundled logo path'),
            ('.codex-plugin/plugin.json', {'skills': '../skills/'}, 'invalid skills path'),
            ('.codex-plugin/plugin.json', {'skills': './commands/'}, 'unbundled skills path'),
            ('.codex-plugin/plugin.json', {'interface': {'composerIcon': '../logo.svg'}}, 'invalid composerIcon path'),
            ('.claude-plugin/plugin.json', {'agents': ['./agents/missing.md']}, 'unbundled agents path'),
            ('.claude-plugin/plugin.json', {'icon': './bad.svg'}, 'unbundled icon path'),
            ('.claude-plugin/plugin.json', {'hooks': {}}, 'must not declare hooks'),
            ('.cursor-plugin/plugin.json', {'mcpServers': {}}, 'must not declare mcpServers'),
            (BUILD.ANTIGRAVITY_MANIFEST, {'$schema': BUILD.SCHEMA}, 'expected only the native schema'),
            (BUILD.ANTIGRAVITY_MANIFEST, {'skills': './skills/'}, 'expected only the native schema'),
            (BUILD.ANTIGRAVITY_MANIFEST, {'logo': './missing.svg'}, 'unbundled logo path'),
            (BUILD.ANTIGRAVITY_MANIFEST, {'author': {'name': 'other'}}, 'identity field author'),
        )
        for rel, fields, error in mutations:
            with self.subTest(manifest=rel, changes=fields):
                path = target / rel
                original = path.read_bytes()
                if fields is None:
                    path.write_bytes(original + b'\n')
                else:
                    path.write_bytes(BUILD.encoded({**json.loads(original), **fields}))
                with self.assertRaisesRegex(ValueError, error):
                    BUILD.validate_manifests(BUILD.actual_files(target))
                path.write_bytes(original)
        (target / 'mcp.json').write_text('{}\n')
        with self.assertRaisesRegex(ValueError, 'unexpected plugin activation files: mcp.json'):
            BUILD.validate_manifests(BUILD.actual_files(target))

    def test_antigravity_default_discovery_and_activation_boundaries(self):
        target = BUILD.build(self.root)
        bundle = BUILD.actual_files(target)
        self.assertIn('plugin.json', bundle)
        self.assertIn(BUILD.ANTIGRAVITY_MANIFEST, bundle)
        self.assertEqual(json.loads(bundle[BUILD.ANTIGRAVITY_MANIFEST][0])['$schema'], BUILD.ANTIGRAVITY_SCHEMA)
        self.assertNotIn('skills', json.loads(bundle[BUILD.ANTIGRAVITY_MANIFEST][0]))
        for relative in ('mcp_config.json', 'hooks.json', 'rules/always.md', 'agents/reviewer.md',
                         'rules.json', 'sidecar.json', '.antigravity-plugin/skills/extra/SKILL.md'):
            with self.subTest(path=relative):
                path = target / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'')
                with self.assertRaisesRegex(ValueError, 'unexpected plugin activation files'):
                    BUILD.validate_manifests(BUILD.actual_files(target))
                path.unlink()
        (target / 'skills/engineer/SKILL.md').unlink()
        with self.assertRaisesRegex(ValueError, 'Antigravity default skill directory is missing'):
            BUILD.validate_manifests(BUILD.actual_files(target))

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
        settings = self.root / '.vscode/settings.json'
        original = settings.read_bytes()
        settings.write_text('{"chat.agentSkillsLocations": {"plugins/engineer/skills": true}, "extra": true}\n')
        with self.assertRaisesRegex(ValueError, 'only the shared skill location'):
            check(self.root, 'engineer')
        settings.write_bytes(original)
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

    def test_other_tracked_vscode_files_are_rejected(self):
        BUILD.build(self.root)
        extra = self.root / '.vscode/mcp.json'
        extra.write_text('{}\n')
        subprocess.run(['git', 'init', '-q', '-b', 'main'], cwd=self.root, check=True)
        CHECK['check_workspace_pointers'](self.root, 'engineer')
        subprocess.run(['git', 'add', '-f', '.vscode/mcp.json'], cwd=self.root, check=True)
        with self.assertRaisesRegex(ValueError, 'only tracked VS Code file'):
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
            self.assertEqual(archive.read('plugin.json'), archive.read('.plugin/plugin.json'))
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
            'engines': {'dsh': '0.2.2-rc.5 || 0.2.3-alpha.4'},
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

    def test_make_install_identifiers_without_installing(self):
        result = subprocess.run(['make', '-n', 'install-claude', 'install-codex', 'PYTHON=' + sys.executable], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('claude plugin install engineer@devsolux-engineer', result.stdout)
        self.assertIn('codex plugin add engineer@devsolux-engineer', result.stdout)
        self.assertNotIn('devsolux@engineer', result.stdout)


if __name__ == '__main__':
    unittest.main(verbosity=2)
