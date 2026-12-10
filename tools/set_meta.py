
#!/usr/bin/env python3
"""Set catalog meta.upstreamTag (used by the upstream watcher)."""
import argparse, json, time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--catalog', default='translations/zh-CN.json')
    args = ap.parse_args()
    cat = json.load(open(args.catalog, encoding='utf-8'))
    meta = cat.setdefault('meta', {})
    meta['upstreamTag'] = args.tag.lstrip('v')
    meta['upstreamTagFull'] = args.tag
    meta['lastChecked'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    json.dump(cat, open(args.catalog, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('catalog meta.upstreamTag =', meta['upstreamTag'])


if __name__ == '__main__':
    main()
