#!/usr/bin/env python3
"""Validate catalog pins; optionally inspect upstream files without running them."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ASSET_LIMIT = 2 * 1024 * 1024
DESKTOP_FILES = {'LICENSE', 'assets/icon.png', 'scripts/launcher.py', 'manifest.json'}
# Only these paths from the pinned Gargli product commit belong in the Desktop bundle.
GARGLI_030_DESKTOP_SOURCES = {
    'manifest.json': 'packaging/desktop/manifest.json',
    'scripts/launcher.py': 'packaging/desktop/launcher.py',
    'assets/icon.png': 'plugins/gargli/assets/icon.png',
    'LICENSE': 'LICENSE',
    'NOTICE': 'NOTICE',
    **{f'gargli/{module}.py': f'gargli/{module}.py' for module in (
        '__init__', '__main__', 'adapters', 'browser', 'history', 'inputs', 'mcp', 'mcp_tools', 'service'
    )},
}
GARGLI_040_DESKTOP_SOURCES = {
    **GARGLI_030_DESKTOP_SOURCES,
    **{f'gargli/{module}.py': f'gargli/{module}.py' for module in (
        'checkpoints', 'codex_hook', 'guidance', 'png', 'progress', 'visual'
    )},
}
GARGLI_060_DESKTOP_SOURCES = {
    **GARGLI_040_DESKTOP_SOURCES,
    'gargli/layout.py': 'gargli/layout.py',
    'gargli/layout_probe.cjs': 'gargli/layout_probe.cjs',
}
GARGLI_080_DESKTOP_SOURCES = {
    **GARGLI_060_DESKTOP_SOURCES,
    'gargli/compose.py': 'gargli/compose.py',
    'gargli/deployment.py': 'gargli/deployment.py',
    'gargli/preflight.py': 'gargli/preflight.py',
}


GARGLI_090_DESKTOP_SOURCES = {
    **GARGLI_080_DESKTOP_SOURCES,
    **{f'gargli/{module}.py': f'gargli/{module}.py' for module in (
        'design_axes', 'design_browser', 'design_controls', 'design_inventory',
        'design_previews', 'design_runner', 'design_scope', 'design_stability',
        'design_styles', 'design_surfaces', 'design_toggles', 'design_worker',
        'relocation', 'repair_crops', 'repair_observation', 'repair_priority'
    )},
    'gargli/design_count_probe.js': 'gargli/design_count_probe.js',
    'gargli/design_toggle_probe.js': 'gargli/design_toggle_probe.js',
}


GARGLI_0100_DESKTOP_SOURCES = {
    **GARGLI_090_DESKTOP_SOURCES,
    'gargli/design_live.py': 'gargli/design_live.py',
    'gargli/design_external.py': 'gargli/design_external.py',
}


GARGLI_0110_DESKTOP_SOURCES = {
    **GARGLI_0100_DESKTOP_SOURCES,
    'gargli/design_content.py': 'gargli/design_content.py',
    'gargli/design_states.py': 'gargli/design_states.py',
}


GARGLI_DESKTOP_SOURCES = {
    **GARGLI_0110_DESKTOP_SOURCES,
    **{f'gargli/{module}.py': f'gargli/{module}.py' for module in (
        'business_evidence', 'business_live', 'business_workflow',
        'control_delivery', 'control_effects', 'control_form_browser', 'control_forms',
        'control_navigation', 'control_print', 'design_batches', 'design_components',
        'design_reviewed_controls', 'design_state_service', 'in_app_host',
        'in_app_observations', 'in_app_pixels', 'in_app_relay'
    )},
}


def gargli_desktop_sources(version):
    if version == '0.3.0':
        return GARGLI_030_DESKTOP_SOURCES
    if version in ('0.4.0', '0.5.0'):
        return GARGLI_040_DESKTOP_SOURCES
    if version in ('0.6.0', '0.7.0'):
        return GARGLI_060_DESKTOP_SOURCES
    if version == '0.8.0':
        return GARGLI_080_DESKTOP_SOURCES
    if version == '0.9.0':
        return GARGLI_090_DESKTOP_SOURCES
    if version == '0.10.0':
        return GARGLI_0100_DESKTOP_SOURCES
    if version == '0.11.0':
        return GARGLI_0110_DESKTOP_SOURCES
    require(version == '0.12.0', 'Unsupported Gargli Desktop version')
    return GARGLI_DESKTOP_SOURCES


def require(condition, message):
    if not condition:
        raise ValueError(message)


def relative(value):
    require(isinstance(value, str) and value and not value.startswith('/'), 'Relative source path required')
    require('\\' not in value and all(p not in ('', '.', '..') for p in value.split('/')), 'Unsafe source path')
    return PurePosixPath(value)


def desktop_asset(entry, pin):
    asset = pin.get('desktop_asset')
    if asset is None:
        return None
    require(isinstance(asset, dict) and set(asset) == {'url', 'sha256', 'version', 'manifest_name'}, 'Invalid Desktop asset fields')
    source = re.fullmatch(r'https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?', entry['source']['url'])
    require(source is not None, 'Desktop asset requires public GitHub source')
    prefix = 'https://github.com/' + source[1] + '/' + source[2] + '/releases/download/'
    require(isinstance(asset['url'], str) and re.fullmatch(re.escape(prefix) + r'[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*\.mcpb', asset['url']), 'Desktop asset must use the exact source GitHub release')
    require(isinstance(asset['sha256'], str) and re.fullmatch(r'[a-f0-9]{64}', asset['sha256']), 'Invalid Desktop asset hash')
    require(asset['version'] == entry['version'], 'Desktop asset version mismatch')
    require(isinstance(asset['manifest_name'], str) and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', asset['manifest_name']), 'Invalid Desktop manifest name')
    return asset


def asset_destination(url):
    parsed = urlsplit(url)
    require(parsed.scheme == 'https' and parsed.netloc in {'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com'} and not parsed.username and not parsed.password and not parsed.fragment, 'Unsafe Desktop asset download destination')


class AssetRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        asset_destination(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_asset(url):
    asset_destination(url)
    with build_opener(AssetRedirect()).open(url, timeout=30) as response:
        asset_destination(response.geturl())
        length = response.headers.get('Content-Length')
        require(length is None or 0 <= int(length) <= ASSET_LIMIT, 'Desktop asset exceeds size limit')
        data = response.read(ASSET_LIMIT + 1)
    require(len(data) <= ASSET_LIMIT, 'Desktop asset exceeds size limit')
    return data


def inspect_desktop(data, root, entry, pin):
    asset = desktop_asset(entry, pin)
    require(asset is not None, 'Desktop asset pin required')
    require(len(data) <= ASSET_LIMIT and hashlib.sha256(data).hexdigest() == asset['sha256'], 'Desktop artifact hash/size mismatch')
    gargli = entry.get('name') == 'gargli'
    gargli_sources = gargli_desktop_sources(asset['version']) if gargli else {}
    expected = set(gargli_sources) if gargli else DESKTOP_FILES
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        require(len(entries) == len(expected) and {i.filename for i in entries} == expected, 'Unexpected Desktop archive inventory')
        require(sum(i.file_size for i in entries) <= ASSET_LIMIT, 'Desktop expanded size limit')
        for item in entries:
            require(stat.S_ISREG(item.external_attr >> 16) and not item.flag_bits & 1 and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), 'Unsafe Desktop archive entry')
        root = Path(root).resolve()
        plugin = root/entry['source']['path']
        sources = gargli_sources if gargli else {
            name: entry['source']['path']+'/'+name for name in DESKTOP_FILES - {'manifest.json'}
        }
        for name, relative_path in sources.items():
            path = root/relative_path
            require(path.is_file() and path.resolve() == path, 'Invalid Desktop source file')
            source_data = path.read_bytes()
            # Files outside the plugin directory come directly from the verified product commit.
            if path.is_relative_to(plugin):
                expected_hash = pin['source_file_sha256'].get(relative_path)
                require(hashlib.sha256(source_data).hexdigest() == expected_hash, 'Desktop source pin mismatch: '+name)
            require(archive.read(name) == source_data, 'Desktop/source file mismatch: '+name)
        manifest = json.loads(archive.read('manifest.json'))
    source_manifest = json.loads((plugin/'plugin.json').read_text())
    require(manifest.get('manifest_version') == '0.4' and manifest.get('name') == asset['manifest_name'] and manifest.get('version') == asset['version'], 'Desktop manifest identity mismatch')
    require(source_manifest.get('license') and manifest.get('license') == source_manifest['license'], 'Desktop license mismatch')
    if gargli:
        require(asset['manifest_name'] == 'gargli' and manifest['license'] == 'Apache-2.0',
                'Unexpected Gargli identity or license')
        design = asset['version'] in ('0.9.0', '0.10.0', '0.11.0', '0.12.0')
        args = ['-I', '-B', '${__dirname}/scripts/launcher.py', '--config', '${user_config.config}']
        if design:
            args.append('--design-environment=${user_config.design_environment}')
        require(manifest.get('server') == {
            'type': 'python', 'entry_point': 'scripts/launcher.py', 'mcp_config': {
                'command': 'python3',
                'args': args
            }}, 'Unexpected Gargli Desktop launcher declaration')
        config = manifest.get('user_config', {})
        require(set(config) == ({'config', 'design_environment'} if design else {'config'}) and config['config'].get('type') == 'file'
                and config['config'].get('required') is True and 'default' not in config['config']
                and not config['config'].get('multiple'), 'Explicit Gargli config required')
        if design:
            environment = config['design_environment']
            require(environment.get('type') == 'directory' and environment.get('required') is False
                    and 'default' not in environment and not environment.get('multiple'),
                    'Explicit optional design environment required')
        return
    require(manifest.get('server') == {'type': 'python', 'entry_point': 'scripts/launcher.py', 'mcp_config': {'command': 'python3', 'args': ['-I', '-B', '${__dirname}/scripts/launcher.py', 'serve', '--client', 'claude-desktop', '--state', '${user_config.state}']}}, 'Unexpected Desktop launcher declaration')
    config = manifest.get('user_config', {})
    require(set(config) == {'state'} and config['state'].get('type') == 'directory' and config['state'].get('required') is True and 'default' not in config['state'] and not config['state'].get('multiple'), 'Explicit Desktop state required')


def validate(manifest, releases):
    require(manifest.get('name') == 'vero-mcp', 'Unexpected catalog name')
    entries = manifest.get('plugins')
    require(isinstance(entries, list) and entries, 'Plugins required')
    names = [p.get('name') for p in entries]
    require(all(isinstance(n, str) and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', n) for n in names), 'Invalid plugin name')
    require(len(names) == len(set(names)), 'Duplicate plugin name')
    require(releases.get('schema_version') == 2 and isinstance(releases.get('plugins'), dict), 'Unsupported release inventory')
    require(set(names) == set(releases['plugins']), 'Catalog/release inventory mismatch')
    for entry in entries:
        name = entry['name']; pin = releases['plugins'][name]; source = entry['source']
        require(entry.get('strict') is True, 'Product manifest must own components')
        require(not set(entry).intersection(('skills', 'mcpServers', 'hooks', 'agents', 'commands')), 'Catalog component override')
        require(isinstance(entry.get('description'), str) and entry['description'].strip(), 'Description required')
        require(re.fullmatch(r'\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?', entry['version']), 'Invalid version')
        require(source['source'] == 'git-subdir', 'Unsupported source kind')
        url = urlsplit(source['url'])
        require(url.scheme == 'https' and url.hostname and not url.username and not url.password and not url.query and not url.fragment, 'Public HTTPS source required')
        relative(source['path'])
        require(re.fullmatch(r'[a-f0-9]{40}', source['sha']), 'Full source SHA required')
        for key, expected in [('plugin_version', entry['version']), ('source_url', source['url']), ('source_path', source['path']), ('source_sha', source['sha'])]:
            require(pin.get(key) == expected, 'Catalog/release pin mismatch: '+name)
        hashes = pin.get('source_file_sha256')
        require(isinstance(hashes, dict) and hashes, 'Source file hashes required')
        require(source['path']+'/.claude-plugin/plugin.json' in hashes, 'Plugin manifest hash required')
        require(any(source['path']+'/'+p in hashes for p in ('.mcp.json', 'mcp.json')), 'MCP configuration hash required')
        for path, digest in hashes.items():
            relative(path)
            require(path.startswith(source['path']+'/'), 'Hash outside plugin directory')
            require(isinstance(digest, str) and re.fullmatch(r'[a-f0-9]{64}', digest), 'Invalid file hash')
        desktop_asset(entry, pin)
    return entries


def validate_codex(catalog, entries):
    require(catalog.get('name') == 'vero-mcp', 'Unexpected Codex catalog name')
    rows = catalog.get('plugins', [])
    require(len(rows) == len(entries) and {r['name'] for r in rows} == {r['name'] for r in entries}, 'Client catalog inventory mismatch')
    for row in rows:
        entry = next(e for e in entries if e['name'] == row['name'])
        source = dict(row['source'])
        source['path'] = source['path'].removeprefix('./')
        require(source == entry['source'], 'Client source pin mismatch')
        require(row.get('policy') == {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'}, 'Explicit install policy required')
        require(bool(row.get('category')), 'Codex category required')


def inspect_source(root, entry, pin):
    root = Path(root).resolve()
    for name, expected in pin['source_file_sha256'].items():
        path = root/name
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root), 'Invalid pinned file')
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, 'Source file hash mismatch: '+name)
    plugin = root/entry['source']['path']
    data = json.loads((plugin/'.claude-plugin/plugin.json').read_text())
    require(data.get('name') == entry['name'] and data.get('version') == entry['version'], 'Upstream manifest identity mismatch')
    portable = json.loads((plugin/'plugin.json').read_text())
    require(portable.get('name') == entry['name'] and portable.get('version') == entry['version'], 'Portable manifest identity mismatch')
    config = plugin/'.mcp.json'
    if config.exists():
        require(config.is_file() and not config.is_symlink() and config.resolve().is_relative_to(plugin.resolve()), 'Unsafe MCP configuration')
        servers = json.loads(config.read_text()).get('mcpServers')
    else:
        servers = data.get('mcpServers')
    require(isinstance(servers, dict) and servers, 'MCP server configuration required')


def remote(entries, releases):
    for entry in entries:
        source = entry['source']
        with tempfile.TemporaryDirectory(prefix='vero-mcp-catalog-') as folder:
            def git(*args):
                return subprocess.check_output(['git', '-C', folder, *args], timeout=120, stderr=subprocess.PIPE)
            git('init', '--quiet'); git('remote', 'add', 'origin', source['url'])
            git('fetch', '--quiet', '--depth=1', 'origin', source['sha'])
            require(git('rev-parse', 'FETCH_HEAD').decode().strip() == source['sha'], 'Fetched source mismatch')
            paths = [source['path']]
            if entry['name'] == 'gargli' and desktop_asset(entry, releases['plugins'][entry['name']]):
                paths.extend(['gargli', 'packaging/desktop'])
            git('sparse-checkout', 'set', '--cone', '--', *paths)
            git('checkout', '--quiet', '--detach', 'FETCH_HEAD')
            pin = releases['plugins'][entry['name']]
            inspect_source(folder, entry, pin)
            asset = desktop_asset(entry, pin)
            if asset is not None:
                inspect_desktop(download_asset(asset['url']), folder, entry, pin)
        print('Pinned plugin verified: '+entry['name'])


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--remote', action='store_true'); args = parser.parse_args()
    manifest = json.loads((ROOT/'.claude-plugin/marketplace.json').read_text())
    releases = json.loads((ROOT/'release.json').read_text())
    entries = validate(manifest, releases)
    validate_codex(json.loads((ROOT/'.agents/plugins/marketplace.json').read_text()), entries)
    if args.remote: remote(entries, releases)
    print('Catalog and release pins valid: '+str(len(entries)))


if __name__ == '__main__':
    main()
