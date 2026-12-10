# -*- coding: utf-8 -*-
"""Fail the build when a translated UI region gains new untranslated English text.

Regions are defined by PowerShell function names (stable across upstream line shifts).
This deliberately checks ALL string literals in the region, not only strings the
display-heuristic classified, because that heuristic is how untranslated tab text
slipped through before.
"""
import argparse, json, re, sys, os

TECH = re.compile(
    r'^(#[0-9A-Fa-f]{6}|[0-9.]+|[A-Za-z_][A-Za-z0-9_.]*)$'
    r'|https?://|\\\\|%[A-Za-z]|\b[0-9a-fA-F]{8}\b|\{|\}|HKEY|HKLM|HKCU|Win32_|Win32\b'
    r'|\b(Get|Set|New|Add|Remove|Start|Stop|Test|Format|Convert|Write|Read|Join|Split|Select|Where|ForEach|Sort|Group|Measure|Out|Import|Export)-[A-Za-z]'
    r'|\.(exe|dll|sys|ps1|txt|log|json|xml|png|ico)\b|\\|[A-Za-z0-9_]+\.[A-Za-z0-9_]+\('
    r'|yyyy|HH:mm|dd MMM|ToLowerInvariant|ToString|ContainsKey|GetValue|EndsWith|StartsWith'
    r'|^\s*[-+]?[0-9]+\s*(ms|s|%|MB|GB)?\s*$'
)
PLACEHOLDER = re.compile(r'\$\([^)]*\)|\$\{[^}]*\}|\$[A-Za-z_][A-Za-z0-9_.]*')


def strip_ph(v):
    return PLACEHOLDER.sub(' ', v)


def has_word(v):
    return bool(re.search(r'[A-Za-z]{2,}', strip_ph(v)))


def find_function_range(lines, name):
    start = None
    for i, line in enumerate(lines):
        if re.match(r'^function\s+' + re.escape(name) + r'\s*\{', line):
            start = i
            break
    if start is None:
        return None
    depth = 0
    for j in range(start, len(lines)):
        depth += lines[j].count('{') - lines[j].count('}')
        if depth <= 0 and j > start:
            return (start + 1, j + 1)  # 1-based inclusive
    return (start + 1, len(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', required=True)
    ap.add_argument('--extract', required=True)
    ap.add_argument('--catalog', required=True)
    ap.add_argument('--allowed', default=None)
    ap.add_argument('--regions-allowed', default='translations/regions-allowed.json')
    ap.add_argument('--regions', default='tools/regions.json')
    ap.add_argument('--out', default=None)
    args = ap.parse_args()

    src = open(args.source, encoding='utf-8-sig').read().splitlines()
    ex = json.load(open(args.extract, encoding='utf-8'))
    cat = json.load(open(args.catalog, encoding='utf-8'))
    translated = {e['en'] for e in cat['entries']}
    allowed = set()
    if args.allowed and os.path.exists(args.allowed):
        a = json.load(open(args.allowed, encoding='utf-8'))
        allowed = set(a.get('values') or [])
    if args.regions_allowed and os.path.exists(args.regions_allowed):
        a = json.load(open(args.regions_allowed, encoding='utf-8'))
        allowed |= set(a.get('values') or [])
    regions = json.load(open(args.regions, encoding='utf-8'))['regions']

    missing = []
    stats = []
    for reg in regions:
        ranges = []
        for fn in reg['functions']:
            rng = find_function_range(src, fn)
            if rng:
                ranges.append(rng)
        rows = [r for r in ex['strings'] if any(a <= r['line'] <= b for a, b in ranges)]
        uniq = {}
        for r in rows:
            v = r['value']
            if v in uniq:
                continue
            uniq[v] = r
        reg_missing = []
        for v, r in uniq.items():
            if not has_word(v):
                continue
            if v in translated or v in allowed:
                continue
            if TECH.search(v):
                continue
            reg_missing.append({'value': v, 'line': r['line'], 'ctx': (r.get('srcLine') or '').strip()[:160]})
        stats.append({'region': reg['name'], 'functions': len(ranges), 'strings': len(uniq), 'missing': len(reg_missing)})
        missing.extend([dict(x, region=reg['name']) for x in reg_missing])

    for s in stats:
        print('region %(region)s: functions=%(functions)d strings=%(strings)d missing=%(missing)d' % s)
    if missing:
        print('\nUNTRANSLATED UI STRINGS (add to translations/zh-CN.json or translations/allowed-untranslated.json):')
        for m in missing[:60]:
            print('  L%d [%s] %r  || %s' % (m['line'], m['region'], m['value'][:180], m['ctx']))
        if len(missing) > 60:
            print('  ... and %d more' % (len(missing) - 60))
    if args.out:
        json.dump({'stats': stats, 'missing': missing}, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sys.exit(1 if missing else 0)


if __name__ == '__main__':
    main()
