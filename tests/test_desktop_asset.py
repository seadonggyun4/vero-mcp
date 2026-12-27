import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import validate_metadata as v


class DesktopAssetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); self.plugin = self.root/'plugins/sample'
        self.entry = {'version': '0.2.8', 'source': {'url': 'https://github.com/example/Sample.git', 'path': 'plugins/sample'}}
        self.asset = {'url': 'https://github.com/example/Sample/releases/download/sample-plugin-v0.2.8/sample-launcher-0.2.8.mcpb',
                      'sha256': '0'*64, 'version': '0.2.8', 'manifest_name': 'sample-prepare'}
        self.payload = {'LICENSE': b'fixture license', 'assets/icon.png': b'fixture icon', 'scripts/launcher.py': b'# never executed\n'}
        for name, data in self.payload.items():
            path = self.plugin/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        (self.plugin/'plugin.json').write_text(json.dumps({'license': 'PolyForm-Noncommercial-1.0.0'}))
        self.pin = {'desktop_asset': self.asset, 'source_file_sha256': {
            'plugins/sample/'+name: hashlib.sha256(data).hexdigest() for name, data in self.payload.items()}}
        self.manifest = {'manifest_version': '0.4', 'name': 'sample-prepare', 'version': '0.2.8', 'license': 'PolyForm-Noncommercial-1.0.0',
            'server': {'type': 'python', 'entry_point': 'scripts/launcher.py', 'mcp_config': {'command': 'python3', 'args': [
                '-I', '-B', '${__dirname}/scripts/launcher.py', 'serve', '--client', 'claude-desktop', '--state', '${user_config.state}']}},
            'user_config': {'state': {'type': 'directory', 'required': True}}}

    def archive(self, extra=None, mode=None):
        payload = dict(self.payload); payload['manifest.json'] = json.dumps(self.manifest).encode()
        if extra: payload.update(extra)
        result = io.BytesIO()
        with zipfile.ZipFile(result, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in payload.items():
                info = zipfile.ZipInfo(name); info.create_system = 3
                info.external_attr = ((mode if mode and name == 'scripts/launcher.py' else 0o100644) << 16)
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, data)
        data = result.getvalue(); self.asset['sha256'] = hashlib.sha256(data).hexdigest()
        return data

    def test_valid_archive_is_bound_to_verified_source_without_execution(self):
        v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
        self.assertIsNone(v.desktop_asset(self.entry, {}))

    def test_foreign_or_credential_or_unbounded_url_and_pin_rejected(self):
        for url in ('http://github.com/example/Sample/releases/download/v/a.mcpb',
                    self.asset['url']+'?token=secret', self.asset['url']+'#fragment',
                    self.asset['url'].replace('github.com/', 'token@github.com/'),
                    self.asset['url'].replace('/example/Sample/', '/other/Sample/'),
                    self.asset['url'].replace('/sample-plugin-v0.2.8/', '/%2e%2e/'),
                    self.asset['url'].replace('.mcpb', '.zip')):
            pin = copy.deepcopy(self.pin); pin['desktop_asset']['url'] = url
            with self.subTest(url=url), self.assertRaises(ValueError): v.desktop_asset(self.entry, pin)
        for key, value in (('sha256', 'a'*40), ('version', '0.2.7'), ('manifest_name', '../sample')):
            pin = copy.deepcopy(self.pin); pin['desktop_asset'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError): v.desktop_asset(self.entry, pin)

    def test_bad_hash_unexpected_entries_symlinks_and_expanded_limit_rejected(self):
        data = self.archive()
        with self.assertRaises(ValueError): v.inspect_desktop(data+b'x', self.root, self.entry, self.pin)
        for data in (self.archive({'../outside': b'x'}), self.archive(mode=0o120777), self.archive({'LICENSE': b'x'*(v.ASSET_LIMIT+1)})):
            self.asset['sha256'] = hashlib.sha256(data).hexdigest()
            with self.assertRaises(ValueError): v.inspect_desktop(data, self.root, self.entry, self.pin)

    def test_source_or_manifest_drift_rejected_even_with_new_archive_pin(self):
        for key, value in (('name', 'other'), ('version', '0.2.9'), ('license', 'MIT')):
            saved = self.manifest[key]; self.manifest[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError): v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
            self.manifest[key] = saved
        self.manifest['server']['mcp_config']['args'].append('--approve-launcher')
        with self.assertRaises(ValueError): v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
        self.manifest['server']['mcp_config']['args'].pop()
        data = self.archive({'scripts/launcher.py': b'# replaced'})
        with self.assertRaises(ValueError): v.inspect_desktop(data, self.root, self.entry, self.pin)

    def test_download_is_bounded_and_redirects_stay_public_https(self):
        response = MagicMock(); response.__enter__.return_value = response
        response.geturl.return_value = 'https://release-assets.githubusercontent.com/path?signature=fixture'
        response.headers = {}; response.read.return_value = b'fixture'
        opener = MagicMock(); opener.open.return_value = response
        with patch.object(v, 'build_opener', return_value=opener):
            self.assertEqual(v.download_asset(self.asset['url']), b'fixture')
            response.read.assert_called_once_with(v.ASSET_LIMIT+1)
            response.read.return_value = b'x'*(v.ASSET_LIMIT+1)
            with self.assertRaises(ValueError): v.download_asset(self.asset['url'])
            response.headers = {'Content-Length': str(v.ASSET_LIMIT+1)}
            with self.assertRaises(ValueError): v.download_asset(self.asset['url'])
        for url in ('http://github.com/a', 'https://token@github.com/a', 'https://localhost/a', 'https://github.com:443/a'):
            with self.assertRaises(ValueError): v.asset_destination(url)

    def make_gargli_fixture(self, version='0.4.0'):
        self.entry.update(name='gargli', version=version)
        self.entry['source']['path'] = 'plugins/gargli'
        self.asset.update(manifest_name='gargli', version=version)
        self.plugin = self.root/'plugins/gargli'
        self.plugin.mkdir(parents=True)
        (self.plugin/'plugin.json').write_text(json.dumps({'license': 'Apache-2.0'}))
        self.manifest.update(name='gargli', version=version, license='Apache-2.0',
                             user_config={'config': {'type': 'file', 'required': True}})
        self.manifest['server']['mcp_config']['args'] = [
            '-I', '-B', '${__dirname}/scripts/launcher.py', '--config', '${user_config.config}']
        if version in ('0.9.0', '0.10.0', '0.11.0', '0.12.0'):
            self.manifest['server']['mcp_config']['args'].append('--design-environment=${user_config.design_environment}')
            self.manifest['user_config']['design_environment'] = {'type': 'directory', 'required': False}
        self.payload = {}
        sources = v.gargli_desktop_sources(version)
        for member, source in sources.items():
            data = json.dumps(self.manifest).encode() if member == 'manifest.json' else member.encode()
            path = self.root/source
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self.payload[member] = data
            if path.is_relative_to(self.plugin):
                self.pin['source_file_sha256'][source] = hashlib.sha256(data).hexdigest()

    def test_gargli_self_contained_bundle_is_bound_to_pinned_product_commit(self):
        self.make_gargli_fixture()
        self.assertEqual(len(self.payload), 20)
        self.assertEqual(set(self.payload) - set(v.GARGLI_030_DESKTOP_SOURCES), {
            'gargli/checkpoints.py', 'gargli/codex_hook.py', 'gargli/guidance.py',
            'gargli/png.py', 'gargli/progress.py', 'gargli/visual.py'
        })
        v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
        for name in ('gargli/service.py', 'gargli/guidance.py', 'gargli/visual.py', 'assets/icon.png', 'NOTICE', 'untracked.py'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                v.inspect_desktop(self.archive({name: b'changed'}), self.root, self.entry, self.pin)
        self.payload.pop('gargli/progress.py')
        with self.assertRaises(ValueError):
            v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)

    def test_gargli_layout_diagnostics_match_pinned_python_and_browser_sources(self):
        self.make_gargli_fixture(version='0.6.0')
        self.assertEqual(len(self.payload), 22)
        files = {'gargli/layout.py', 'gargli/layout_probe.cjs'}
        self.assertEqual(set(self.payload) - set(v.GARGLI_040_DESKTOP_SOURCES), files)
        self.check_pinned_members(files)

    def test_compose_deployment_and_preflight_match_the_pinned_product_sources(self):
        self.make_gargli_fixture(version='0.8.0')
        self.assertEqual(len(self.payload), 25)
        files = {'gargli/compose.py', 'gargli/deployment.py', 'gargli/preflight.py'}
        self.assertEqual(set(self.payload) - set(v.GARGLI_060_DESKTOP_SOURCES), files)
        self.check_pinned_members(files)

    def test_design_bundle_pins_all_added_sources_and_explicit_environment(self):
        self.make_gargli_fixture(version='0.9.0')
        self.assertEqual(len(self.payload), 43)
        self.check_pinned_members(set(v.GARGLI_090_DESKTOP_SOURCES) - set(v.GARGLI_080_DESKTOP_SOURCES))
        for change in ({'default': '/tmp/env'}, {'required': True}, {'type': 'file'}, {'multiple': True}):
            with self.subTest(change=change):
                manifest = copy.deepcopy(self.manifest)
                manifest['user_config']['design_environment'].update(change)
                data = json.dumps(manifest).encode()
                (self.root/'packaging/desktop/manifest.json').write_bytes(data)
                with self.assertRaises(ValueError):
                    v.inspect_desktop(self.archive({'manifest.json': data}), self.root, self.entry, self.pin)

    def test_live_design_bundle_pins_added_modules(self):
        self.make_gargli_fixture(version='0.10.0')
        self.assertEqual(len(self.payload), 45)
        self.check_pinned_members({'gargli/design_live.py', 'gargli/design_external.py'})

    def test_required_states_bundle_pins_added_modules(self):
        self.make_gargli_fixture(version='0.11.0')
        self.assertEqual(len(self.payload), 47)
        self.check_pinned_members({'gargli/design_content.py', 'gargli/design_states.py'})

    def test_batched_evidence_bundle_pins_all_new_modules(self):
        self.make_gargli_fixture(version='0.12.0')
        self.assertEqual(len(self.payload), 64)
        added = set(v.GARGLI_DESKTOP_SOURCES) - set(v.GARGLI_0110_DESKTOP_SOURCES)
        self.assertEqual(len(added), 17)
        self.check_pinned_members(added)

    def check_pinned_members(self, files):
        v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
        for name in files:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'source file mismatch'):
                v.inspect_desktop(self.archive({name: b'changed'}), self.root, self.entry, self.pin)
            original = self.payload.pop(name)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'archive inventory'):
                v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
            self.payload[name] = original

    def test_070_bundle_keeps_its_original_inventory(self):
        self.make_gargli_fixture(version='0.7.0')
        self.assertEqual(len(self.payload), 22)
        v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
        for name in ('gargli/compose.py', 'gargli/deployment.py', 'gargli/preflight.py'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'archive inventory'):
                v.inspect_desktop(self.archive({name: b'extra'}), self.root, self.entry, self.pin)

    def test_050_bundle_keeps_its_original_inventory(self):
        self.make_gargli_fixture(version='0.5.0')
        self.assertEqual(len(self.payload), 20)
        v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
        with self.assertRaisesRegex(ValueError, 'archive inventory'):
            v.inspect_desktop(self.archive({'gargli/layout_probe.cjs': b'extra'}), self.root, self.entry, self.pin)

    def test_previous_gargli_bundle_keeps_its_original_inventory(self):
        self.make_gargli_fixture(version='0.3.0')
        self.assertEqual(len(self.payload), 14)
        v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)
        with self.assertRaises(ValueError):
            v.inspect_desktop(self.archive({'gargli/guidance.py': b'extra'}), self.root, self.entry, self.pin)

    def test_gargli_config_must_be_explicit_even_when_source_matches_bundle(self):
        self.make_gargli_fixture()
        original = copy.deepcopy(self.manifest)
        for field, value in (('user_config', {'config': {'type': 'file', 'required': True, 'default': '/data'}}),
                             ('server', {'type': 'python', 'entry_point': 'other.py'})):
            self.manifest = copy.deepcopy(original)
            self.manifest[field] = value
            (self.root/v.GARGLI_DESKTOP_SOURCES['manifest.json']).write_text(json.dumps(self.manifest))
            with self.subTest(field=field), self.assertRaises(ValueError):
                v.inspect_desktop(self.archive(), self.root, self.entry, self.pin)

    def test_existing_releases_without_asset_are_unchanged(self):
        catalog = json.loads((ROOT/'.claude-plugin/marketplace.json').read_text())
        releases = json.loads((ROOT/'release.json').read_text())
        before = copy.deepcopy(releases)
        v.validate(catalog, releases)
        self.assertEqual(releases, before)


if __name__ == '__main__':
    unittest.main()
