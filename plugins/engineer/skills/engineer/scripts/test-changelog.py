#!/usr/bin/env python3
"""Keep a Changelog checks and release-note extraction on synthetic changelogs; no network."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'scripts/check-changelog.py'
REPO = 'https://github.com/example/project'
VALID = f"""# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

## [1.1.0] - 2026-02-01

### Added

- Feature B.

### Fixed

- Bug A.

## [1.0.0] - 2026-01-01

### Added

- Initial release.

[Unreleased]: {REPO}/compare/v1.1.0...HEAD
[1.1.0]: {REPO}/compare/v1.0.0...v1.1.0
[1.0.0]: {REPO}/releases/tag/v1.0.0
"""


class ChangelogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='engineer-changelog-test-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'packaging').mkdir()
        (self.root / 'packaging/plugin.json').write_text(json.dumps({'repository': REPO}))
        self.write(VALID, version='1.1.0')

    def write(self, changelog, version='1.1.0'):
        (self.root / 'CHANGELOG.md').write_text(changelog)
        (self.root / 'SKILL.md').write_text(f'---\nname: engineer\nmetadata:\n  version: "{version}"\n---\n')

    def run_checker(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), *args],
                              capture_output=True, text=True)

    def assert_rejected(self, changelog, message, version='1.1.0'):
        self.write(changelog, version)
        result = self.run_checker()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(message, result.stderr)
        notes = self.run_checker('--notes', version)
        self.assertEqual(notes.returncode, 1)
        self.assertEqual(notes.stdout, '', 'an invalid changelog must not yield release notes')

    def test_repository_changelog_passes(self):
        result = subprocess.run([sys.executable, str(SCRIPT)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Changelog: ok', result.stdout)

    def test_valid_changelog_passes_and_yields_notes_without_link_references(self):
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('2 releases, newest 1.1.0; [Unreleased] empty', result.stdout)
        notes = self.run_checker('--notes', '1.1.0')
        self.assertEqual(notes.returncode, 0, notes.stderr)
        self.assertEqual(notes.stdout, '### Added\n\n- Feature B.\n\n### Fixed\n\n- Bug A.\n')
        oldest = self.run_checker('--notes', '1.0.0')
        self.assertEqual(oldest.returncode, 0, oldest.stderr)
        self.assertEqual(oldest.stdout, '### Added\n\n- Initial release.\n')

    def test_yanked_release_is_accepted(self):
        self.write(VALID.replace('## [1.0.0] - 2026-01-01', '## [1.0.0] - 2026-01-01 [YANKED]'))
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_notes_refuse_pending_unreleased_entries(self):
        self.write(VALID.replace('## [Unreleased]\n', '## [Unreleased]\n\n### Added\n\n- Pending.\n'))
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('[Unreleased] entries pending', result.stdout)
        notes = self.run_checker('--notes', '1.1.0')
        self.assertEqual(notes.returncode, 1)
        self.assertIn('[Unreleased] still has entries', notes.stderr)
        self.assertEqual(notes.stdout, '')

    def test_notes_refuse_a_missing_release(self):
        notes = self.run_checker('--notes', '9.9.9')
        self.assertEqual(notes.returncode, 1)
        self.assertIn('has no "## [9.9.9] - <YYYY-MM-DD>" section', notes.stderr)

    def test_format_violations_are_rejected(self):
        cases = {
            'title': (VALID.replace('# Changelog', '# Changes'), 'the title must be "# Changelog"'),
            'unbracketed heading': (VALID.replace('## [1.1.0] - 2026-02-01', '## 1.1.0 — 2026-02-01'),
                                    'release headings must read'),
            'no unreleased': (VALID.replace('## [Unreleased]\n\n', ''), 'the first section must be'),
            'duplicate unreleased': (VALID.replace('## [1.0.0]', '## [Unreleased]\n\n## [1.0.0]'),
                                     'duplicate "## [Unreleased]" section'),
            'unknown type': (VALID.replace('### Fixed', '### Bugfixes'), 'unknown change type "Bugfixes"'),
            'type order': (VALID.replace('### Added\n\n- Feature B.\n\n### Fixed\n\n- Bug A.',
                                         '### Fixed\n\n- Bug A.\n\n### Added\n\n- Feature B.'),
                           '"### Added" is out of order under [1.1.0]'),
            'duplicate type': (VALID.replace('- Bug A.', '- Bug A.\n\n### Fixed\n\n- Bug C.'),
                               'duplicate "### Fixed" under [1.1.0]'),
            'empty type': (VALID.replace('### Fixed\n\n- Bug A.\n', '### Fixed\n'),
                           'empty "### Fixed" under [1.1.0]'),
            'prose outside a type': (VALID.replace('## [1.0.0] - 2026-01-01\n', '## [1.0.0] - 2026-01-01\n\nLoose prose.\n'),
                                     'text under [1.0.0] outside a change type'),
            'release without entries': (VALID.replace('### Added\n\n- Initial release.\n', ''),
                                        'release [1.0.0] has no entries'),
            'deeper heading': (VALID.replace('- Initial release.', '- Initial release.\n\n#### Details'),
                               'unexpected heading: #### Details'),
            'version order': (VALID.replace('## [1.0.0] - 2026-01-01', '## [1.2.0] - 2026-01-01'),
                              'list releases newest first'),
            'date order': (VALID.replace('## [1.0.0] - 2026-01-01', '## [1.0.0] - 2026-03-01'),
                           '[1.0.0] is dated after the newer [1.1.0]'),
            'invalid date': (VALID.replace('2026-02-01', '2026-02-30'), 'invalid release date 2026-02-30'),
            'wrong compare link': (VALID.replace('compare/v1.0.0...v1.1.0', 'compare/v0.9.0...v1.1.0'),
                                   'link reference [1.1.0] is'),
            'missing link': (VALID.replace(f'[1.0.0]: {REPO}/releases/tag/v1.0.0\n', ''),
                             'missing link reference: [1.0.0]'),
            'stale unreleased link': (VALID.replace('compare/v1.1.0...HEAD', 'compare/v1.0.0...HEAD'),
                                      'link reference [Unreleased] is'),
            'orphan version link': (VALID + f'[0.9.0]: {REPO}/releases/tag/v0.9.0\n',
                                    'link reference [0.9.0] matches no section'),
            'duplicate link': (VALID + f'[1.0.0]: {REPO}/releases/tag/v1.0.0\n', 'duplicate link reference [1.0.0]'),
            'text after links': (VALID + '\nTrailing prose.\n', 'text after the link references'),
            'section after links': (VALID + '\n## [0.9.0] - 2025-12-01\n', 'section after the link references'),
        }
        for name, (changelog, message) in cases.items():
            with self.subTest(case=name):
                self.assertNotEqual(changelog, VALID, 'the mutation must change the fixture')
                self.assert_rejected(changelog, message)

    def test_newest_release_must_match_skill_version(self):
        self.assert_rejected(VALID, 'the newest release is 1.1.0 but SKILL.md is 1.2.0', version='1.2.0')

    def test_unreadable_inputs_are_errors(self):
        (self.root / 'packaging/plugin.json').unlink()
        result = self.run_checker()
        self.assertEqual(result.returncode, 2)
        self.assertIn('packaging/plugin.json', result.stderr)

    def test_validate_and_release_use_the_checker(self):
        makefile = (ROOT / 'Makefile').read_text()
        release = makefile.split('\nrelease:', 1)[1].split('\n\n', 1)[0]
        self.assertIn('scripts/check-changelog.py --notes "$(VERSION)" > "$(RELEASE_NOTES)"', release)
        self.assertNotIn('awk', release, 'release notes must come from the checked changelog')
        self.assertIn('python3 scripts/check-changelog.py', (ROOT / 'scripts/validate-repo.sh').read_text())


if __name__ == '__main__':
    unittest.main(verbosity=2)
