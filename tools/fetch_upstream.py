
#!/usr/bin/env python3
"""Download and extract an upstream ZeroHook source release.

Usage:
  python tools/fetch_upstream.py --tag latest --out build/upstream-src
  python tools/fetch_upstream.py --tag v1.3.9 --out build/upstream-src [--print-tag]

The extracted directory contains the upstream ZeroHook.ps1, launcher/, assets/ and
Build-ZeroHook.ps1 for that tag. The tag is printed with --print-tag (workflow capture).
"""
import argparse, io, json, os, re, shutil, ssl, sys, tarfile, time, urllib.request

UPSTREAM = 'GS-ZeroHook/ZeroHook'
UA = {'User-Agent': 'ZeroHook-zh-build'}


def _get(url, tries=6, timeout=60):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
                return r.read()
        except Exception as ex:  # noqa: BLE001 - transient network errors are retried
            last = ex
            time.sleep(2 + i)
    raise last


def latest_tag():
    api = 'https://api.github.com/repos/%s/releases/latest' % UPSTREAM
    data = json.loads(_get(api))
    tag = data.get('tag_name') or ''
    if not tag:
        raise SystemExit('could not resolve latest upstream tag')
    return tag


def download(tag, out_dir):
    url = 'https://codeload.github.com/%s/tar.gz/refs/tags/%s' % (UPSTREAM, tag)
    blob = _get(url, tries=8)
    if not blob:
        raise SystemExit('empty download for %s' % tag)
    with tarfile.open(fileobj=io.BytesIO(blob), mode='r:gz') as tf:
        members = [m for m in tf.getmembers() if m.name and not m.name.startswith('/') and '..' not in m.name.split('/')]
        if hasattr(tarfile, 'data_filter'):
            tf.extractall(out_dir, members=members, filter='data')
        else:
            tf.extractall(out_dir, members=members)
    roots = [os.path.join(out_dir, d) for d in os.listdir(out_dir) if os.path.isdir(os.path.join(out_dir, d))]
    if len(roots) != 1:
        raise SystemExit('unexpected tarball layout in %s' % out_dir)
    src = roots[0]
    for item in os.listdir(src):
        shutil.move(os.path.join(src, item), os.path.join(out_dir, item))
    os.rmdir(src)


def read_version(script_path):
    text = open(script_path, encoding='utf-8-sig').read()
    m = re.search(r'(?m)^\$AppVersion\s*=\s*"([^"]+)"', text)
    return m.group(1) if m else ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', default='latest')
    ap.add_argument('--out', default='build/upstream-src')
    ap.add_argument('--print-tag', action='store_true')
    args = ap.parse_args()

    tag = latest_tag() if args.tag in ('latest', '') else args.tag
    if not re.match(r'^v?\d+\.\d+\.\d+([-.+][0-9A-Za-z.+-]*)?$', tag):
        raise SystemExit('refusing unexpected tag name: %r' % tag)
    out = os.path.abspath(args.out)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    download(tag, out)
    script = os.path.join(out, 'ZeroHook.ps1')
    if not os.path.isfile(script):
        raise SystemExit('upstream tarball has no ZeroHook.ps1')
    version = read_version(script)
    print('fetched %s (upstream script version %s) -> %s' % (tag, version, out))
    if args.print_tag:
        print(tag)


if __name__ == '__main__':
    main()
