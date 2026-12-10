
#!/usr/bin/env python3
"""Auto-translate strings that tools/coverage.py reports as missing.

Uses the DeepSeek chat API (env DEEPSEEK_API_KEY). New entries are appended to the
catalog with "auto": true so a human can review them in the pull request.

Usage:
  python tools/translate_new.py --coverage build/coverage.json --catalog translations/zh-CN.json \
                                [--max-items 120] [--dry-run]

Exit codes: 0 ok, 2 no API key / nothing to do, 3 API or validation failure.
"""
import argparse, json, os, re, sys, time, urllib.request

API_URL = 'https://api.deepseek.com/chat/completions'
MODEL = 'deepseek-chat'
SMART = {chr(0x201C): chr(0x300C), chr(0x201D): chr(0x300D),
         chr(0x2018): chr(0x300C), chr(0x2019): chr(0x300D)}
FORBIDDEN = ['"', chr(92), chr(96), '{', '}', chr(0x201C), chr(0x201D), chr(0x2018), chr(0x2019)]
PLACEHOLDER = re.compile(r'\$\([^()]*\)|\$[A-Za-z_][\w.:]*|[$][{][^}]*[}]')

SYSTEM = '''You translate the UI of ZeroHook (a Windows game overlay/hook blocker) from English to Simplified Chinese.
Rules:
1. Output only a JSON object mapping each numeric id to the Chinese translation. No commentary.
2. Never use ASCII double quotes, backslashes, backtick characters, or curly single/double quote characters inside translations. Use Chinese punctuation or corner brackets instead.
3. Preserve every PowerShell placeholder exactly, in the same order: dollar expressions such as $(...), $Name, $Script:Foo. They are inserted by the program.
4. Keep product and technical names in English: ZeroHook, Steam, Discord, NVIDIA, AMD, Intel, Microsoft, Windows, DLL, Vulkan, DirectX, DLSS, FSR, FPS, GPU, CPU, Xbox, OBS, Overwolf, RTSS, ReShade, etc.
5. Keep leading/trailing spaces exactly as in the source. Be concise for buttons/labels; keep full meaning for long descriptions.
6. Do not translate file paths, registry paths, DLL/process names, service names, URLs.
'''

GLOSSARY = [
 ('overlay', '覆盖层'), ('hook', '挂钩'), ('bloat', '臃肿软件'), ('Auto-Run', '自动运行'),
 ('Block Everything', '全部屏蔽'), ('Restore', '恢复'), ('Exclusions List', '排除列表'),
 ('shader cache', '着色器缓存'), ('frame time', '帧生成时间'), ('1% lows', '1% 最低帧'),
 ('startup apps', '启动应用'), ('scheduled task', '计划任务'), ('Vulkan layer', 'Vulkan 层'),
 ('Game Mode', '游戏模式'), ('RGB protector', 'RGB 保护器'), ('Patch notes', '更新日志'),
 ('Guide', '指南'), ('Diagnostics', '诊断'), ('bug report', '错误报告'), ('Debug Mode', '调试模式'),
]


def clean_zh(zh, en):
    for a, b in SMART.items():
        zh = zh.replace(a, b)
    lead = en[:len(en) - len(en.lstrip())]
    trail = en[len(en.rstrip()):]
    if lead and not zh[:1].isspace():
        zh = lead + zh
    if trail and not zh[-1:].isspace():
        zh = zh + trail
    return zh


def validate(zh, en):
    if not isinstance(zh, str) or not zh.strip():
        return 'empty'
    for ch in FORBIDDEN:
        if ch in zh:
            return 'forbidden char %r' % ch
    if '$' in zh and '$' not in en:
        return 'unexpected dollar'
    if '$' in en:
        wanted = PLACEHOLDER.findall(en)
        pos = 0
        for ph in wanted:
            idx = zh.find(ph, pos)
            if idx < 0:
                return 'placeholder %r missing or reordered' % ph
            pos = idx + len(ph)
    return None


def call_api(key, items):
    payload = {
        'model': MODEL,
        'temperature': 0.2,
        'response_format': {'type': 'json_object'},
        'messages': [
            {'role': 'system', 'content': SYSTEM},
            {'role': 'user', 'content': 'Glossary examples: ' + '; '.join('%s=%s' % (a, b) for a, b in GLOSSARY) +
                                        '\n\nTranslate these items and return one JSON object:\n' +
                                        json.dumps(items, ensure_ascii=False)},
        ],
    }
    body = json.dumps(payload).encode('utf-8')
    last = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(API_URL, data=body, headers={
                'Content-Type': 'application/json',
                'Authorization': 'Bearer ' + key,
            })
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.loads(r.read().decode('utf-8'))
            text = data['choices'][0]['message']['content']
            return json.loads(text)
        except Exception as ex:  # noqa: BLE001 - retry transient API/JSON errors
            last = ex
            time.sleep(3 + attempt * 5)
    raise SystemExit('DeepSeek API failed: %s' % last)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--coverage', default='build/coverage.json')
    ap.add_argument('--catalog', default='translations/zh-CN.json')
    ap.add_argument('--max-items', type=int, default=150)
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    cov = json.load(open(args.coverage, encoding='utf-8'))
    cat = json.load(open(args.catalog, encoding='utf-8'))
    existing = {e['en'] for e in cat['entries']}
    missing = []
    for en, info in (cov.get('requiredPs') or {}).items():
        if en not in existing:
            missing.append({'en': en, 'ctx': (info.get('srcLine') or '')[:200], 'kind': 'ps'})
    for en, info in (cov.get('requiredXaml') or {}).items():
        if en not in existing:
            missing.append({'en': en, 'ctx': info.get('where') or 'xaml', 'kind': 'xaml'})
    missing = missing[:args.max_items]
    if not missing:
        print('nothing to translate')
        return 0
    print('items to translate:', len(missing))
    if args.dry_run:
        print(json.dumps(missing[:10], ensure_ascii=False, indent=1))
        return 0
    key = os.environ.get('DEEPSEEK_API_KEY', '').strip()
    if not key:
        print('DEEPSEEK_API_KEY is not set; cannot auto-translate')
        return 2

    out = {}
    for start in range(0, len(missing), 20):
        batch = missing[start:start + 20]
        items = [{'id': i, 'en': m['en'], 'context': m['ctx']} for i, m in enumerate(batch)]
        result = call_api(key, items)
        if not isinstance(result, dict):
            raise SystemExit('API returned non-object')
        for i, m in enumerate(batch):
            zh = result.get(str(i))
            zh = clean_zh(zh, m['en']) if isinstance(zh, str) else zh
            err = validate(zh, m['en'])
            if err:
                print('SKIP %r -> %s' % (m['en'][:60], err))
                continue
            out[m['en']] = zh
        print('batch %d/%d ok' % (start // 20 + 1, (len(missing) + 19) // 20))

    added = 0
    for en, zh in out.items():
        entry = {'en': en, 'zh': zh, 'mode': 'safe', 'auto': True}
        cat['entries'].append(entry)
        added += 1
    cat.setdefault('meta', {})['lastAutoTranslate'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    json.dump(cat, open(args.catalog, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('added %d auto-translated entries' % added)
    if added < len(missing):
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
