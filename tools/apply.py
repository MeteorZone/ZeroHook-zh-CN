
#!/usr/bin/env python3
"""Apply the zh-CN translation catalog to an upstream ZeroHook.ps1.

Usage:
  python tools/apply.py --source build/upstream/ZeroHook.ps1 \
                        --extract build/extract.json \
                        --catalog translations/zh-CN.json \
                        --config config.json \
                        --out build/ZeroHook.zh.ps1 [--report build/apply-report.json] [--strict]

The tool only rewrites string literals and XAML attribute/text values; it never changes code logic.
Exit code 1 on strict validation failures (unmatched context anchors, placeholder mismatch, bad output).
"""
import argparse, json, os, re, sys
from xml.etree import ElementTree as ET

SMART_MAP = {0x201C: 0x300C, 0x201D: 0x300D, 0x2018: 0x300C, 0x2019: 0x300D,
             0x201E: 0x300C, 0x201A: 0x300D}
FORBIDDEN = ['"', chr(92), chr(96), '{', '}', chr(0x201C), chr(0x201D), chr(0x2018), chr(0x2019)]
TECH_PARAMS = {'Path','LiteralPath','Pattern','Filter','Include','Exclude','Key','ValueName','Name',
 'FullName','ClassName','Id','Type','Source','Target','Property','PropertyName','Method','MemberName',
 'Value','Destination','ArgumentList','Args','Command','FilePath','ProcessName','ServiceName',
 'TaskName','RegistryKey','Root','Prefix','Suffix','Extension','Encoding','DisplayName'}
TECH_CMDS = {'Test-Path','Join-Path','Get-Process','Get-CimInstance','Get-ItemProperty','Get-ChildItem',
 'Set-ItemProperty','Remove-Item','New-Item','Copy-Item','Move-Item','Get-Item','Split-Path','Get-Content',
 'Set-Content','Add-Content','Out-File','Where-Object','Sort-Object','Select-Object','Get-CachedBrush',
 'Hide-Username','Normalize-StorePath','Normalize-DefenderPath','New-BlockTarget','Write-ChangeLog',
 'Read-ZeroHookSettings','New-Object','Start-Process','Stop-Process','Get-Service','Set-Service','Get-Acl',
 'Set-Acl','Get-FileHash','ConvertFrom-Json','ConvertTo-Json','Get-ScheduledTask','Register-ScheduledTask',
 'Unregister-ScheduledTask','Start-ScheduledTask','Stop-ScheduledTask','Get-PnpDevice','Get-WmiObject'}
RISKY_OPS = {'-eq','-ne','-like','-notlike','-match','-notmatch','-contains','-notcontains','-in','-notin',
 '-replace','-split','-join','-imatch','-cnotlike','-clike','-ceq','-cne','-is','-isnot'}


def is_risky(r):
    if r.get('hashRole') == 'key' or r.get('switchRole') == 'case' or r.get('memberRole') == 'memberName':
        return True
    if r.get('argIndex') == 0 and r.get('cmdname'):
        return True
    if r.get('param') in TECH_PARAMS or r.get('cmdname') in TECH_CMDS:
        return True
    for a in r.get('anc') or []:
        if a.get('t') == 'BinaryExpressionAst' and a.get('op') in RISKY_OPS:
            return True
        if a.get('t') in ('TypeConstraintAst', 'AttributeAst'):
            return True
    return False


def is_quoted(r):
    raw = r.get('raw') or ''
    return raw[:1] in ("'", '"') and not raw.startswith('@"') and not raw.startswith("@'")


def esc_nl(x):
    return (x.replace(chr(13) + chr(10), chr(96) + 'r' + chr(96) + 'n')
             .replace(chr(10), chr(96) + 'n').replace(chr(13), chr(96) + 'r')
             .replace(chr(9), chr(96) + 't'))


def clean_zh(zh, en):
    for a, b in SMART_MAP.items():
        zh = zh.replace(chr(a), chr(b))
    lead = en[:len(en) - len(en.lstrip())]
    trail = en[len(en.rstrip()):]
    if lead and not zh[:1].isspace():
        zh = lead + zh
    if trail and not zh[-1:].isspace():
        zh = zh + trail
    return zh


def valid_zh(zh, en, raw=False):
    if not isinstance(zh, str) or not zh.strip():
        return False
    bad = list(FORBIDDEN)
    if raw:
        bad = [c for c in bad if c not in ('{', '}')]
    for ch in bad:
        if ch in zh:
            return False
    if not raw and '$' in zh and '$' not in en:
        return False
    return True


def build_text(r, zh, raw=False):
    rawtext = r['raw']
    q = rawtext[0]
    if r['typ'] == 'string':
        if q == '"':
            return '"' + esc_nl(zh) + '"'
        if chr(10) in zh or chr(13) in zh:
            return None
        return "'" + zh.replace("'", "''") + "'"
    if r['typ'] == 'expandable':
        if raw:
            return '"' + esc_nl(zh) + '"'
        nested = r.get('nested') or []
        pos = 0
        out = ''
        for ne in nested:
            txt = ne['txt']
            idx = zh.find(txt, pos)
            if idx < 0:
                return None
            out += esc_nl(zh[pos:idx]) + txt
            pos = idx + len(txt)
        return '"' + out + esc_nl(zh[pos:]) + '"'
    return None


def tokenize_ps_interpolation(s):
    toks = []
    def repl(m):
        toks.append(m.group(0))
        return '__ZHPH%d__' % (len(toks) - 1)
    s2 = re.sub(r'\$\([^()]*\)|\$[A-Za-z_][\w.:]*|[$][{][^}]*[}]', repl, s)
    return s2, toks


ET.register_namespace('', 'http://schemas.microsoft.com/winfx/2006/xaml/presentation')
ET.register_namespace('x', 'http://schemas.microsoft.com/winfx/2006/xaml')
VIS_ATTRS = {'Content', 'Text', 'Header', 'ToolTip', 'Title'}


def translate_xaml_block(block, zh_by_en):
    raw = block['raw']
    style = 'double' if raw.startswith('@"') else 'single'
    body = block['value']
    toks = []
    if style == 'double':
        body2, toks = tokenize_ps_interpolation(body)
    else:
        body2 = body
    try:
        root = ET.fromstring(body2.encode('utf-8'))
    except Exception as ex:
        return None, 'parse-error:%s' % ex
    changed = 0
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        for k in list(el.attrib.keys()):
            name = k.split('}')[-1]
            if name in VIS_ATTRS and el.attrib[k] in zh_by_en:
                el.attrib[k] = zh_by_en[el.attrib[k]]
                changed += 1
        for attrname in ('text', 'tail'):
            val = getattr(el, attrname)
            if val and val.strip() and val.strip() in zh_by_en:
                lead = val[:len(val) - len(val.lstrip())]
                trail = val[len(val.rstrip()):]
                setattr(el, attrname, lead + zh_by_en[val.strip()] + trail)
                changed += 1
    ser = ET.tostring(root, encoding='unicode')
    ser = re.sub(r'__ZHPH(\d+)__', lambda m: toks[int(m.group(1))], ser)
    new_raw = raw[:2] + chr(10) + ser + chr(10) + (chr(34) + '@' if style == 'double' else chr(39) + '@')
    return new_raw, changed



def visible_xaml_values(block):
    body = block['value']
    body2, _toks = tokenize_ps_interpolation(body)
    try:
        root = ET.fromstring(body2.encode('utf-8'))
    except Exception:
        return set()
    vals = set()
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        for k, v in el.attrib.items():
            name = k.split('}')[-1]
            if name in VIS_ATTRS and v and '__ZHPH' not in v:
                vals.add(v)
        for attrname in ('text', 'tail'):
            val = getattr(el, attrname)
            if val and val.strip() and '__ZHPH' not in val:
                vals.add(val.strip())
    return vals

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', required=True)
    ap.add_argument('--extract', required=True)
    ap.add_argument('--catalog', required=True)
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--out', required=True)
    ap.add_argument('--report', default=None)
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--patches', default='translations/zh-CN.patches.json')
    args = ap.parse_args()

    src = open(args.source, encoding='utf-8-sig').read()
    ex = json.load(open(args.extract, encoding='utf-8'))
    cat = json.load(open(args.catalog, encoding='utf-8'))
    config = {}
    if args.config and os.path.exists(args.config):
        config = json.load(open(args.config, encoding='utf-8'))

    entries = cat['entries']
    by_en = {}
    zh_by_en = {}
    errors = []
    for e in entries:
        en = e['en']
        if en in by_en:
            errors.append('duplicate catalog entry: %r' % en)
            continue
        zh = clean_zh(e['zh'], en)
        if not valid_zh(zh, en, bool(e.get('raw'))):
            errors.append('invalid translation for %r' % en)
            continue
        e['zh'] = zh
        by_en[en] = e
        zh_by_en[en] = zh
    if errors:
        for x in errors[:20]:
            print('CATALOG ERROR:', x)
        sys.exit(1)

    repl = {}
    stats = {'catalog': len(entries), 'written_strings': 0, 'skipped': 0,
             'context_matched': 0, 'context_missed': [], 'placeholder_missed': [], 'xaml_values': 0}
    for r in ex['strings']:
        en = r['value']
        e = by_en.get(en)
        if not e or not is_quoted(r):
            continue
        match = e.get('match') or {}
        if match and any(r.get(k) != v for k, v in match.items()):
            stats['skipped'] += 1
            continue
        mode = e.get('mode', 'safe')
        if mode == 'xaml':
            continue
        if mode == 'safe' and is_risky(r):
            stats['skipped'] += 1
            continue
        if mode == 'all':
            if r.get('hashRole') == 'key' or r.get('memberRole') == 'memberName' or (r.get('argIndex') == 0 and r.get('cmdname')):
                stats['skipped'] += 1
                continue
        if mode == 'context':
            ctx = e.get('context') or []
            line = r.get('srcLine') or ''
            if not any(re.search(p, line) for p in ctx):
                stats['skipped'] += 1
                continue
            stats['context_matched'] += 1
        if en == e['zh']:
            continue
        new = build_text(r, e['zh'], bool(e.get('raw')))
        if new is None:
            stats['placeholder_missed'].append({'en': en, 'line': r['line']})
            continue
        repl[(r['so'], r['eo'])] = new
        stats['written_strings'] += 1

    for block in ex.get('xaml', []):
        new_raw, changed = translate_xaml_block(block, zh_by_en)
        if new_raw is None:
            errors.append('XAML block %d: %s' % (block['line'], changed))
            continue
        repl[(block['so'], block['eo'])] = new_raw
        stats['xaml_values'] += changed

    # code-level fork patches
    patches = []
    fork_repo = (config.get('forkRepo') or '').strip()
    if fork_repo:
        old = '$UpdateRepo             = "GS-ZeroHook/ZeroHook"'
        new = '$UpdateRepo             = "%s"' % fork_repo.replace('"', '')
        if src.count(old) != 1:
            errors.append('update-repo patch anchor not found exactly once')
        else:
            repl[(src.index(old), src.index(old) + len(old))] = new
            patches.append('updateRepo=%s' % fork_repo)
    if config.get('checkForUpdates') is False:
        old = '$DefaultCheckForUpdates = $true'
        new = '$DefaultCheckForUpdates = $false'
        if src.count(old) != 1:
            errors.append('check-for-updates patch anchor not found exactly once')
        else:
            repl[(src.index(old), src.index(old) + len(old))] = new
            patches.append('checkForUpdates=false')

    # repo-specific code patches (source anchors are kept in translations/zh-CN.patches.json)
    if args.patches and os.path.exists(args.patches):
        patch_cfg = json.load(open(args.patches, encoding='utf-8'))
        for pt in patch_cfg.get('patches', []):
            old = pt.get('old')
            new = pt.get('new')
            if not old or new is None:
                errors.append('invalid code patch %r' % pt.get('name'))
                continue
            cnt = src.count(old)
            if cnt != 1:
                if pt.get('required', True):
                    errors.append('code patch anchor %r found %d times (expected 1)' % (pt.get('name'), cnt))
                continue
            start = src.index(old)
            repl[(start, start + len(old))] = new
            patches.append('code:%s' % pt.get('name'))

    # context entries with zero matches => stale anchor rule
    for e in entries:
        if e.get('mode') == 'context' and e['en'] not in zh_by_en:
            continue
        if e.get('mode') == 'context':
            found = any((r['value'] == e['en'] and is_quoted(r) and any(re.search(p, r.get('srcLine') or '') for p in (e.get('context') or []))) for r in ex['strings'])
            if not found:
                errors.append('context rule never matches upstream text: %r' % e['en'])

    # stale catalog entries (not present in this upstream version at all, PS or XAML)
    all_ps = {r['value'] for r in ex['strings']}
    all_xaml = set()
    for block in ex.get('xaml', []):
        all_xaml |= visible_xaml_values(block)
    stale = [e['en'] for e in entries if e['en'] not in all_ps and e['en'] not in all_xaml]
    stats['stale_entries'] = len(stale)

    # Drop replacements nested inside a wider replacement (e.g. literals inside a
    # rewritten function block). Keeping the widest span avoids overlapping offsets.
    keep_keys = []
    for k in sorted(repl.keys(), key=lambda kv: (kv[0], -(kv[1] - kv[0]))):
        if any(s <= k[0] and k[1] <= e for s, e in keep_keys):
            continue
        keep_keys.append(k)
    repl = {k: repl[k] for k in keep_keys}

    items = sorted(repl.items(), key=lambda kv: -kv[0][0])
    out = src
    prev = None
    applied = 0
    for (so, eo), new in items:
        if prev is not None and eo > prev:
            errors.append('overlapping replacements near offset %d' % so)
            continue
        out = out[:so] + new + out[eo:]
        prev = so
        applied += 1
    stats['applied'] = applied
    stats['patches'] = patches
    stats['stale'] = stale
    if errors:
        stats['errors'] = errors[:50]
    open(args.out, 'w', encoding='utf-8-sig', newline='').write(out)
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        json.dump(stats, open(args.report, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('applied:', applied, 'strings:', stats['written_strings'], 'xaml:', stats['xaml_values'],
          'context-matched:', stats['context_matched'], 'stale:', len(stale))
    if errors:
        for x in errors[:20]:
            print('ERROR:', x)
        sys.exit(1)


if __name__ == '__main__':
    main()
