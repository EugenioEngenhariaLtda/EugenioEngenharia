"""Publish only the nine files in the reviewed blog style update."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import argparse
import gzip
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent
BASE = 'https://firebasehosting.googleapis.com/v1beta1/'
SITE = 'project-ca4db302-698e-45b6-837'
ORIGIN = 'https://www.eugenioengenharia.com.br'
ALLOWED = {
    '/blog.html', '/blog/eugeninho.css', '/sitemap.xml',
    '/blog/licenciamento-ambiental.html',
    '/blog/pgrs-o-que-e-quem-precisa.html',
    '/blog/cadastro-tecnico-federal-ibama.html',
    '/images/blog/eugeninho/licenciamento-ambiental-capa.png',
    '/images/blog/eugeninho/pgrs-capa.png',
    '/images/blog/eugeninho/ctf-ibama-capa.png',
}
REPLACEMENTS = {'/blog.html', '/blog/eugeninho.css', '/sitemap.xml', '/blog/licenciamento-ambiental.html'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--build', type=Path, default=ROOT / 'build-unificado')
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    token = os.environ.get('FIREBASE_ACCESS_TOKEN', '')
    if not token:
        raise SystemExit('Missing Firebase deployment authentication. No publication made.')

    def request(path, method='GET', body=None, raw=False):
        url = path if path.startswith('https://') else BASE + path
        assert url.startswith(BASE) or url.startswith('https://upload-firebasehosting.googleapis.com/upload/sites/' + SITE + '/'), 'Unexpected deployment endpoint'
        payload = body if raw else (json.dumps(body).encode() if body is not None else None)
        req = Request(url, data=payload, method=method, headers={
            'Authorization': 'Bearer ' + token,
            'Content-Type': 'application/octet-stream' if raw else 'application/json',
        })
        try:
            with urlopen(req, timeout=90) as response:
                content = response.read()
        except HTTPError as error:
            raise RuntimeError(f'Firebase operation failed with HTTP {error.code}; credentials omitted.') from None
        return json.loads(content) if content and not raw else None

    def latest():
        releases = request('sites/' + SITE + '/releases?pageSize=1').get('releases', [])
        assert releases and releases[0].get('version', {}).get('name'), 'No existing live version'
        return releases[0]

    def file_map(name):
        files = {}
        page = ''
        while True:
            response = request(name + '/files?' + urlencode({'pageSize': 1000, **({'pageToken': page} if page else {})}))
            for entry in response.get('files', []):
                assert entry.get('status') == 'ACTIVE', entry.get('path')
                files[entry['path']] = entry['hash']
            page = response.get('nextPageToken', '')
            if not page:
                return files

    manifest = json.loads((args.build / 'manifest.json').read_text())
    assert manifest['site_id'] == SITE and manifest['origin'] == ORIGIN
    assert set(manifest['paths']) == ALLOWED and len(manifest['paths']) == len(ALLOWED)
    assert set(manifest['replace_paths']) == REPLACEMENTS
    assert set(manifest['baseline_sha256']) == REPLACEMENTS
    assert set(manifest['baseline_urls']) == REPLACEMENTS
    first = latest()
    old_name = first['version']['name']
    old_version = request(old_name)
    old_files = file_map(old_name)
    assert {'/index.html'} | REPLACEMENTS <= set(old_files), 'Live site structure changed; stop.'
    updates = {}
    blobs = {}
    for path in manifest['paths']:
        content = (args.build / 'public' / path.lstrip('/')).read_bytes()
        compressed = gzip.compress(content, mtime=0)
        digest = hashlib.sha256(compressed).hexdigest()
        updates[path] = digest
        blobs[digest] = compressed
    if all(old_files.get(path) == digest for path, digest in updates.items()):
        print('The reviewed update is already live. No publication needed.', flush=True)
        return
    for path in updates:
        assert path not in old_files or path in REPLACEMENTS, ('Unexpected existing target; stop without publishing', path)

    def check_baseline(path):
        suffix = manifest['baseline_urls'][path]
        assert suffix.startswith('/') and not suffix.startswith('//')
        with urlopen(ORIGIN + suffix, timeout=60) as response:
            data = response.read()
        assert hashlib.sha256(data).hexdigest() == manifest['baseline_sha256'][path], ('Published content changed during preparation; stop', path)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(check_baseline, sorted(REPLACEMENTS)))
    desired = {**old_files, **updates}
    plan = {
        'site_id': SITE, 'original_version': old_name,
        'original_release': first.get('name'), 'updated_paths': sorted(updates),
        'preserved_files': len(old_files) - len(REPLACEMENTS),
        'total_files': len(desired), 'guide_count': 10,
    }
    (args.build / 'deployment-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Preflight passed: four intended replacements, five new files; all other live files preserved.', flush=True)
    if not args.publish:
        print('Read-only preflight complete. No Hosting version created.', flush=True)
        return
    created = request('sites/' + SITE + '/versions', 'POST', {'config': old_version.get('config', {})})
    name = created['name']
    assert name.startswith('sites/' + SITE + '/versions/')
    required = set()
    upload_url = None
    pairs = list(desired.items())
    for index in range(0, len(pairs), 1000):
        populated = request(name + ':populateFiles', 'POST', {'files': dict(pairs[index:index + 1000])})
        required.update(populated.get('uploadRequiredHashes', []))
        upload_url = populated.get('uploadUrl', upload_url)
    assert required <= set(blobs), 'An unchanged live file unexpectedly requires upload; stop.'
    if required:
        assert upload_url
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda digest: request(upload_url + '/' + digest, 'POST', blobs[digest], True), sorted(required)))
    final = request(name + '?updateMask=status', 'PATCH', {'status': 'FINALIZED'})
    assert final.get('status') == 'FINALIZED'
    actual = file_map(name)
    assert actual == desired, 'Resulting Hosting manifest differs; stop without release.'
    for path, digest in old_files.items():
        if path not in REPLACEMENTS:
            assert actual[path] == digest, ('Unrelated live file changed', path)
    assert latest()['version']['name'] == old_name, 'Another deployment occurred; stop without release.'
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(check_baseline, sorted(REPLACEMENTS)))
    release = request('sites/' + SITE + '/releases?' + urlencode({'versionName': name}), 'POST', {
        'message': 'Blog Eugeninho explica: capa mesas/cadeiras e padronização dos artigos — 04/12/2026',
    })
    assert release.get('version', {}).get('name') == name
    plan.update({'published_version': name, 'release': release.get('name'), 'release_time': release.get('releaseTime')})
    (args.build / 'deployment-result.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Published: https://www.eugenioengenharia.com.br/blog', flush=True)
    print('Ten guides in the same visual series; table and chairs visible on their cover.', flush=True)
    print('Version:', name, flush=True)


if __name__ == '__main__':
    main()
