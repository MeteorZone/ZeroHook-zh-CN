# 翻译目录格式（translations/zh-CN.json）

## 顶层结构

```json
{
  "meta": {
    "upstream": "GS-ZeroHook/ZeroHook",
    "upstreamTag": "1.3.9",
    "upstreamTagFull": "v1.3.9",
    "schemaVersion": 1
  },
  "entries": [
    {
      "en": "Block Everything",
      "zh": "全部屏蔽",
      "mode": "safe"
    }
  ]
}
```

- `meta.upstreamTag` 由 `tools/set_meta.py` 维护，watcher 用它判断当前对应哪个上游版本。
- `entries[].en` 必须与上游源码里的字符串**完全一致**（区分大小写、含首尾空格、含 `$()` 占位符原文）。
- `entries[].zh` 是简体中文。

## 字段说明

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `en` | 是 | 英文原文（精确匹配） |
| `zh` | 是 | 中文翻译 |
| `mode` | 否 | `safe`（默认）/`all`/`context` |
| `context` | `context` 时必填 | 源码行正则数组；该字符串出现时，只有匹配任一正则的那一行才替换 |
| `raw` | 否 | 模板条目：`zh` 里直接写 `$()` 表达式，apply 不再做占位符匹配 |
| `optional` | 否 | 补丁说明（Patch notes）类，不阻塞覆盖率/发布 |
| `auto` | 否 | 由自动翻译加入，PR 里需要人工复核 |

## 三种 mode

### safe（默认，推荐）

只有“安全上下文”的出现才替换。以下情况会自动跳过（不翻译）：

- 比较 / 匹配：`-eq/-ne/-like/-match/-replace/-split/-join` 等；
- `switch` 的 case 值；
- hashtable 的 key；
- 成员名、命令名；
- 路径/过滤/注册表/进程/服务等参数；
- 诊断日志（Write-DiagnosticLog 一类）。

> 这条规则是为了避免把“数据”当成“文案”改掉，导致逻辑判断失效。

### all

所有**带引号**的出现都替换（仍跳过裸词/成员名/hash key）。用于必须整体一致的 UI 枚举，例如：

- Defender 过滤器 `All Stores` / `Libraries Only`
- 活动日志分类标签 `OVERLAY & CAPTURE HOOKS` 等
- 状态卡片里的 `NONE FOUND` 等

### context

同一个英文词在不同位置含义不同、不能全局替换时使用。`context` 是源码行正则列表：

```json
{
  "en": "ACTIVE",
  "zh": "活跃",
  "mode": "context",
  "context": [
    "\\$statusLabel\\s*=\\s*\"ACTIVE\"",
    "New-UiPill\\s+\"ACTIVE\"",
    "\\$stateText\\.Text\\s*=\\s*\"ACTIVE\""
  ]
}
```

**不要用行号**：上游改一行就失效。apply 严格模式会检查每条 context 规则至少命中一次，未命中直接报错。

## 模板条目（raw）

如果英文是带 PowerShell 表达式的模板，例如：

```powershell
"RGB protector: $(if ($on) { 'On' } else { 'Off' })"
```

用 `raw: true` 直接给完整的、含表达式的译文：

```json
{
  "en": "RGB protector: $(if ($on) { 'On' } else { 'Off' })",
  "zh": "RGB 保护器：$(if ($on) { '已开启' } else { '已关闭' })",
  "mode": "safe",
  "raw": true
}
```

## 硬性书写规则

1. 译文里**禁止**：ASCII 双引号 `"`、反斜杠、反引号、花括号 `{ }`、中文弯引号 `“ ” ‘ ’`（PowerShell 会把弯引号当字符串定界符）。需要引号用「」；需要括号用（）。
2. 原文中的 `$($...)`、`$Name`、`$Script:Foo` 占位符必须**原样、同序**保留；apply 会逐个校验。
3. 原文首尾的空格/换行要保留（界面缩进/日志对齐会用）。
4. 品牌/技术专名保留英文：ZeroHook、Steam、Discord、NVIDIA、AMD、Intel、Microsoft、Windows、DLL、Vulkan、DirectX、DLSS、FSR、FPS、GPU、CPU、Xbox、OBS、Overwolf、RTSS、ReShade 等。
5. 不翻译文件路径、注册表路径、DLL/进程/服务名、URL。

## allowed-untranslated.json

确实不应该翻译的英文放这里，而不是塞进 catalog：

```json
{
  "meta": { "notes": "..." },
  "reasons": {
    "Autodesk CER Service": "service name (verbatim)"
  },
  "values": ["Autodesk CER Service"]
}
```

coverage 会把这些视为“已处理”。新增 allowed 条目时请写 `reasons`，便于 review。

## 新增翻译的推荐流程

```powershell
# 1) 拉上游源码并抽取
python tools/fetch_upstream.py --tag latest --out build/upstream-src
pwsh -File tools/extract.ps1 -SourcePath build/upstream-src/ZeroHook.ps1 -OutPath build/extract.json

# 2) 看缺什么
python tools/coverage.py --extract build/extract.json --catalog translations/zh-CN.json --allowed translations/allowed-untranslated.json --out build/coverage.json

# 3) 手工改 translations/zh-CN.json（或者设置 DEEPSEEK_API_KEY 后运行）
python tools/translate_new.py --coverage build/coverage.json --catalog translations/zh-CN.json

# 4) 自检
python tools/coverage.py ... --strict
python tools/apply.py --source build/upstream-src/ZeroHook.ps1 --extract build/extract.json --catalog translations/zh-CN.json --config config.json --out build/ZeroHook.zh.ps1 --strict
```
