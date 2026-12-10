# 架构：为什么是“构建时汉化”

## 结论

ZeroHook 没有插件机制：整个界面是一个 2.8 MB 的 PowerShell 脚本（`ZeroHook.ps1`）加一个 C# launcher，脚本被嵌在 exe 资源里执行，没有模块加载、资源字典或扩展点。因此“做一个语言插件”没有可用入口。

可行的做法是：**每次上游发版，拉上游源码 → 抽取字符串 → 套翻译目录 → 重新编译单文件 exe**。本仓库的流水线就是这一方案。

## 为什么不是运行时语言包

上游作者在 [PR #10](https://github.com/GS-ZeroHook/ZeroHook/pulls/10) 里否掉过“外置 JSON 语言包 + 运行时替换”的方案，理由是：

1. 界面文案几乎每版都变，精确字符串/正则语言包和几百个翻译 hook 会迅速失效；
2. 官方是单 exe 自更新，外置 `languages\` 目录与更新/Auto-Run 机制不匹配，旧语言包会造成半中半英；
3. 不想为翻译在脚本里加 DispatcherTimer 遍历 WPF 可视树。

构建时汉化逐条绕开：没有运行时 hook/计时器；产物仍是单 exe；文案变了重新抽取即可，不需要维护翻译 hook。

## 数据流

```
上游 tag 源码 (ZeroHook.ps1)
   │  tools/extract.ps1（PowerShell AST）
   ▼
build/extract.json  ── 每个字符串字面量：值、原文、偏移、上下文、hash key/参数/赋值目标，以及 XAML 块
   │
   ├─ tools/coverage.py ── 与 translations/zh-CN.json 对比，报告缺失/过期
   │        └─ tools/translate_new.py（可选，DeepSeek）→ 追加 auto 条目
   │
   ▼
tools/apply.py（严格模式）
   │  · 只改“展示型”字符串：safe / all / context 三种模式
   │  · XAML 属性与文本：token 化 PowerShell 插值后用 XML 解析/序列化
   │  · 可选 fork 补丁：$UpdateRepo 指向本仓库、默认检查更新开关
   ▼
build/ZeroHook.zh.ps1（UTF-8 BOM）
   │  tools/prepare_source.py + 上游 Build-ZeroHook.ps1
   ▼
dist/ZeroHook.exe  ── tools/verify_build.ps1 校验（语法/嵌入资源/版本）
```

## 替换引擎的三种模式

- `safe`（默认）：只有该字符串的所有出现都“非风险上下文”时替换。风险上下文包括：比较运算（`-eq/-like/-match` 等）、`switch` 的 case、hashtable 的 key、成员名、命令名、路径/过滤/注册表类参数、诊断日志命令等。
- `all`：用于必须整体一致的 UI 枚举值（如 Defender 过滤器 `All Stores`），所有引号出现都替换，保证比较/显示一致。
- `context`：同一个英文词既是 UI 文案又是内部标识时，用源码行正则限定只替换展示位置（例如 `New-UiPill "ACTIVE"`、`.Content = "Remove"`）。**禁止用行号**——上游一改行号就失效；apply 在严格模式下会报“context rule never matches”。

`raw` 条目用于带内联 PowerShell 表达式的模板（例如 `RGB protector: $(if ...)`），翻译结果里直接保留/改写 `$()` 表达式。

## XAML

XAML 是双引号 here-string。apply 会：

1. 把 `$ThemeResources` 等插值替换成占位 token；
2. 用 Python `ElementTree` 解析，翻译 `Content/Text/Header/ToolTip/Title` 属性与文本节点；
3. 序列化并恢复 token；
4. 用新的 here-string 替换原块。

## 已知边界

- 构建时用变量拼接出的文案（例如运行期拼的计数行）只有静态字面量能翻译；模板类条目需要人工加 `raw` 规则。
- 更新日志（Patch notes）体量大、版本变化频繁：catalog 里标为 `optional`，不阻塞发布。
- Windows 自己返回的提示（例如 Defender 的权限提示）不是源码字符串，无法翻译。
- 品牌、服务名、包名、DLL/进程名由 `allowed-untranslated.json` 显式保留英文。

## 安全模型

- 构建只改字符串字面量/XAML 文本和一个更新仓库常量，不改逻辑。
- CI 从上游 tag 源码构建，不提交二进制；产物附 SHA256 与对应源码包。
- 未签名（与上游一致）；用户需自行判断是否信任本仓库的构建链路。
