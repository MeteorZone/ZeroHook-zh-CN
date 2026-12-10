
#!/usr/bin/env python3
"""Report untranslated user-visible strings for the current upstream version.

Usage:
  python tools/coverage.py --extract build/extract.json \
                           --catalog translations/zh-CN.json \
                           --allowed translations/allowed-untranslated.json \
                           --out build/coverage.json [--strict]

Prints a summary and writes a machine-readable report. With --strict, exits 1 when a
required string has no translation.
"""
import argparse, json, os, re, sys
from xml.etree import ElementTree as ET

PH = re.compile(r'\$\([^()]*\)|\$[A-Za-z_][\w.:]*|[$][{][^}]*[}]')
UI_PARAMS = {'Text','Content','Header','ToolTip','Title','Message','Heading','Description','Label','Tip',
 'TipText','OkText','CancelText','CheckText','StatusText','Detail','Prompt','Question','Notice','Info',
 'Body','Caption','Sub','Subtitle','Note','Msg','Status','Extra','CheckboxText','NotificationText',
 'ButtonText','Hint','Summary','Explain','CheckedText'}
DISP_MEMBERS = {'Text','Content','Header','ToolTip','Title','SubText','Subtitle','Label','Hint','Caption',
 'Description','Msg','Message'}
TECH_PARAMS = {'Path','LiteralPath','Pattern','Filter','Include','Exclude','Key','ValueName','Name',
 'FullName','ClassName','Id','Type','Source','Target','Property','PropertyName','Method','MemberName',
 'Value','Destination','ArgumentList','Args','Command','FilePath','ProcessName','ServiceName','TaskName',
 'RegistryKey','Root','Prefix','Suffix','Extension','Encoding','DisplayName'}
TECH_CMDS = {'Test-Path','Join-Path','Get-Process','Get-CimInstance','Get-ItemProperty','Get-ChildItem',
 'Set-ItemProperty','Remove-Item','New-Item','Copy-Item','Move-Item','Get-Item','Split-Path','Get-Content',
 'Set-Content','Add-Content','Out-File','Where-Object','Sort-Object','Select-Object','Get-CachedBrush',
 'Hide-Username','Normalize-StorePath','Normalize-DefenderPath','New-BlockTarget','Write-ChangeLog',
 'Read-ZeroHookSettings','New-Object','Start-Process','Stop-Process','Get-Service','Set-Service','Get-Acl',
 'Set-Acl','Get-FileHash','ConvertFrom-Json','ConvertTo-Json','Get-ScheduledTask','Register-ScheduledTask',
 'Unregister-ScheduledTask','Start-ScheduledTask','Stop-ScheduledTask','Get-PnpDevice','Get-WmiObject'}
RISKY_OPS = {'-eq','-ne','-like','-notlike','-match','-notmatch','-contains','-notcontains','-in','-notin',
 '-replace','-split','-join','-imatch','-cnotlike','-clike','-ceq','-cne','-is','-isnot'}
DK = {'Name','Label','Tip','TipText','Text','Description','Desc','Cost','Off','Restart','Note','ShortNote',
 'Title','Head','Pill','Group','Detail','Info','Status','Fixed','New','Improved','Body','Prompt','Question',
 'Sub','Subtitle','Summary','Explain','Message','Caption','Hint','Why','Friendly','StateText','Reason','ErrorText'}
DV = {'WindowsPolicyItems','WindowsTweakProfiles','Script:LiveHookFeatures','ProblemKindInfo','infoSpecs',
 'sections','specs','OptionalBlockCategories','RgbInfoOnlyApps','OverlayApps','GameLauncherProfiles',
 'RgbProtectorProfiles','PackagedStartupApps','Script:PatchNotes','AppFilterOptions'}
BRANDS = set('''steam discord nvidia amd intel asus msi gigabyte razer corsair logitech steelseries gskill
kingston nzxt hwmonitor gpuz librehardwaremonitor openhardwaremonitor overwolf obs streamlabs medal reshade
optiscaler dxvk rtss rivatuner ea epic gog ubisoft xbox windows microsoft edge chrome firefox brave opera
vivaldi claude chatgpt copilot valve dell hp lenovo acer alienware armoury synapse icue openrgb signalrgb
polychrome aura asrock evga zotac sapphire powercolor xfx hwinfo afterburner throttle stop throttlestop xtu
ryzen master fancontrol argus geforce battle net battlenet riot rockstar playnite heroic amazon wagoodman
crystaldiskinfo winrar 7zip notepad pycharm intellij sublime vscode steamclient stremlabs'''.split())
GENERIC = set('the a an and or of for to in on with by your you my off all app apps game games is it this that '
 'these those not no yes never always auto run start stop new old free open close keep block restore overlay '
 'settings support assistant center control monitor manager service services version update updates driver '
 'drivers tool tools toolkit software hardware system'.split())
TECH_SUFFIX = re.compile(r'\.(dll|exe|json|log|txt|ps1|xml|ico|png|jpg|jpeg|gif|webp|zip|rar|7z|msi|bat|cmd|'
                         r'psm1|config|yaml|yml|reg|ini|tmp|csv|parquet|db|sqlite)$', re.I)


def norm(v):
    return re.sub(r'\s+', ' ', v).strip()


def strip_ph(v):
    return PH.sub(' ', v)


def has_letters(v):
    return bool(re.search(r'[A-Za-z]', v))


def looks_technical(v):
    if re.search(r'[\\/]|%[A-Za-z]|^[A-Za-z]:\\|\$\{|[{}]|\x60|\|', v):
        return True
    if re.match(r'^[#][0-9A-Fa-f]{3,8}$', v):
        return True
    if TECH_SUFFIX.search(v):
        return True
    if re.match(r'^(HKLM|HKCU|HKEY|http|https)[:.]', v):
        return True
    if re.fullmatch(r'[A-Za-z_][\w.:]*', v):
        return True
    return False


def looks_brand_only(v):
    t = strip_ph(v)
    words = re.findall(r"[A-Za-z][A-Za-z0-9.+#/'-]*", t)
    if not words:
        return False
    if all(w.lower() in BRANDS or w.lower() in GENERIC for w in words):
        if any(w.lower() in BRANDS for w in words):
            return True
    return False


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


def is_display(r):
    p, cn, al = r.get('param'), r.get('cmdname'), r.get('assignLeft')
    hr, hk, var = r.get('hashRole'), r.get('hashkey'), r.get('assignVar')
    if p in UI_PARAMS and cn not in ('Write-DiagnosticLog','Write-DiagnosticError','Write-DiagnosticSkip'):
        return True
    if al and al.split('.')[-1].strip() in DISP_MEMBERS:
        return True
    if cn in ('Add-Log','Add-HookLog'):
        return (p in ('Message','Extra','Detail','Badge','') or p in UI_PARAMS or r.get('argIndex', 0) > 0)
    if cn.startswith(('Show-','New-Ui','Add-Ui','Update-','Set-Ui','Invoke-Ui')):
        return (p in UI_PARAMS or (r.get('argIndex', 0) > 0 and r.get('argIndex', 0) < 4))
    if hr == 'value' and hk in DK:
        return True
    if hr == 'value' and var in DV:
        return True
    return False


def optional_value(en, byval):
    occ = byval.get(en) or []
    return bool(occ) and all((r.get('rootVar') or '') == 'Script:PatchNotes' for r in occ)


def visible_xaml_values(ex):
    res = []
    for block in ex.get('xaml', []):
        body = block['value']
        body2 = re.sub(r'\$\([^()]*\)|\$[A-Za-z_][\w.:]*|[$][{][^}]*[}]', '@PG@', body)
        try:
            root = ET.fromstring(body2.encode('utf-8'))
        except Exception:
            continue
        for el in root.iter():
            if not isinstance(el.tag, str):
                continue
            for k, v in el.attrib.items():
                name = k.split('}')[-1]
                if name in ('Content','Text','Header','ToolTip','Title') and v and '@PG@' not in v:
                    res.append(('attr:' + name, v))
            for attrname in ('text', 'tail'):
                val = getattr(el, attrname)
                if val and val.strip():
                    res.append(('textnode', val.strip()))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--extract', required=True)
    ap.add_argument('--catalog', required=True)
    ap.add_argument('--allowed', default='translations/allowed-untranslated.json')
    ap.add_argument('--out', default='build/coverage.json')
    ap.add_argument('--strict', action='store_true')
    args = ap.parse_args()

    ex = json.load(open(args.extract, encoding='utf-8'))
    cat = json.load(open(args.catalog, encoding='utf-8'))
    allowed = set()
    if args.allowed and os.path.exists(args.allowed):
        d = json.load(open(args.allowed, encoding='utf-8'))
        allowed = set(d.get('values') or [])

    translated = {e['en'] for e in cat['entries']}
    rows = ex['strings']
    byval = {}
    for r in rows:
        byval.setdefault(r['value'], []).append(r)

    required_ps = {}
    for en, occ in byval.items():
        if not en.strip() or en.startswith('@"') and '<Window' in en:
            continue
        if not has_letters(strip_ph(en).replace('@PG@', ' ')):
            continue
        if not any(is_display(r) for r in occ):
            continue
        if any(is_risky(r) for r in occ):
            continue
        if looks_technical(en) or looks_brand_only(en):
            continue
        if optional_value(en, byval):
            continue
        if en in translated or en in allowed:
            continue
        r = occ[0]
        required_ps[en] = {
            'kind': 'ps', 'line': r.get('line'), 'cmd': r.get('cmdname'),
            'param': r.get('param'), 'assign': r.get('assignLeft'),
            'srcLine': (r.get('srcLine') or '')[:240],
        }

    required_xaml = {}
    for where, val in visible_xaml_values(ex):
        if not has_letters(val.replace('@PG@', ' ')):
            continue
        if val in translated or val in allowed:
            continue
        required_xaml[val] = {'kind': 'xaml', 'where': where}

    # stale catalog entries (informational): not present as PS value or XAML visible value
    xaml_vals = {v for _, v in visible_xaml_values(ex)}
    stale = [e['en'] for e in cat['entries'] if e['en'] not in byval and e['en'] not in xaml_vals]
    optional_missing = [en for en, occ in byval.items()
                        if optional_value(en, byval) and en not in translated
                        and en not in allowed and has_letters(strip_ph(en).replace('@PG@', ' '))]

    report = {
        'requiredPs': required_ps,
        'requiredXaml': required_xaml,
        'optionalMissing': optional_missing,
        'stale': stale,
        'stats': {
            'translatedEntries': len(translated),
            'requiredPsMissing': len(required_ps),
            'requiredXamlMissing': len(required_xaml),
            'optionalMissing': len(optional_missing),
            'stale': len(stale),
            'allowed': len(allowed),
        },
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump(report, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('translated entries:', len(translated))
    print('missing required: PS %d, XAML %d | optional(patch notes) %d | stale %d' % (
        len(required_ps), len(required_xaml), len(optional_missing), len(stale)))
    for en in list(required_ps)[:15]:
        print('  PS  MISSING:', en[:160])
    for en in list(required_xaml)[:15]:
        print('  XAML MISSING:', en[:160])
    if args.strict and (required_ps or required_xaml):
        print('strict coverage failed')
        sys.exit(1)


if __name__ == '__main__':
    main()