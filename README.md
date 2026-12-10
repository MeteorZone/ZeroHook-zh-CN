# ZeroHook 简体中文版（社区构建）

> **非官方项目。** 与 ZeroHook 作者 GS 无关，也不代表官方立场。本项目基于 [ZeroHook](https://github.com/GS-ZeroHook/ZeroHook) 的 GPL-3.0 开源代码重新构建，只把界面文字汉化成简体中文，**不修改任何功能逻辑**。
>
> **单文件、构建时汉化、无运行时 hook。** 与“运行时语言包”不同：中文在构建 exe 时就写进去了，不用外部语言文件夹，不需要常驻计时器遍历 UI，也不会出现更新后一半中文一半英文。

---

## 特点

- **就是官方那个 exe**：同一个 C# launcher、同一套 PowerShell 界面代码，只替换用户可见的字符串和 XAML 文本。
- **单文件分发**：产物是一个 `ZeroHook.exe`，没有额外的语言包/插件/进程。
- **无运行时开销**：不注入 DLL、不挂全局钩子、不轮询 WPF 可视树；和原版行为一致。
- **跟得上上游**：上游发版后，CI 自动拉取新源码、抽取新增字符串、增量翻译并重新构建。
- **可验证**：每次 Release 都附带 `SHA256SUMS.txt` 和对应的完整源码包（GPL 要求），由 GitHub Actions 从上游 tag 源码构建。
- **可替换更新源**：构建时可以把程序内的更新检查指向本仓库，让用户从中文版更新到中文版；也可以在 `config.json` 里关掉接管。

## 下载与使用

1. 到本仓库的 **Releases** 下载最新 `ZeroHook.exe`（或 `ZeroHook-zh-CN-source.zip` 自己构建）。
2. 双击运行，Windows 会请求管理员权限（ZeroHook 本身就需要，和语言无关）。
3. 程序没有数字签名（官方原版同样没有），如果出现 SmartScreen 提示，点“更多信息 → 仍要运行”。
4. 想换回英文原版：去上游 Releases 下载官方 exe 即可。两个版本共用 `%LOCALAPPDATA%\ZeroHook` 和 `C:\ProgramData\ZeroHook` 的数据。

## 更新策略

- CI 会把 exe 内的 `$UpdateRepo` 改成 **本仓库**（见 `config.json` 的 `forkRepo`，CI 用 `github.repository` 注入）。
  这样程序里的“检查更新”只会找到中文版 Release；官方上游更新不会被自动装回英文版。
- 版本号沿用上游 tag（如 `v1.3.9`），本仓库为每个上游版本发一次中文版。旧中文版检测到新中文版时会提示更新。
- 默认“启动时检查更新”开启、“自动安装更新”关闭（与上游默认一致）。可以随时在界面底部取消勾选。
- 如果不想接管更新：把 `config.json` 的 `forkRepo` 留空，或把 `checkForUpdates` 设为 `false`，再重新构建。

## 汉化范围与已知限制

- 已汉化：主窗口 5 个标签页、按钮/勾选项/下拉框、提示气泡、弹窗、状态卡片、活动日志、引导窗口、Windows 调整项、RGB 保护器、游戏启动器、手柄、OC/UV 工具等主要文字。
- **保留英文**：品牌与技术专名（Steam、NVIDIA、AMD、Windows、DLL、Vulkan、DirectX、DLSS、FPS 等）、游戏/软件名、服务名、包名、文件路径、注册表项、命令行。这些翻译反而会看不懂或出错，统一记录在 `translations/allowed-untranslated.json`。
- **更新日志（Patch notes）按“可选”处理**：能翻的已经翻了，但上游每次发版都会新增大量 changelog 文本，不阻塞发布；新版本里未翻译部分会保持英文。
- 少数由 Windows 自身返回的提示（例如 Defender 的“必须以管理员身份查看排除项”）无法在构建时替换，会保持英文。

## 当前状态（2026-12-10）

- 对应上游：**v1.3.9**（当前最新 release）
- 翻译目录：**2480+ 条**，其中 **278 条**为更新日志（可选，不阻塞发布）；另 **32 条**服务/包名等允许保留英文
- 必需字符串覆盖率：**100%**（PS 0 缺失 / XAML 0 缺失）
- 本地已通过：完整构建 + 二进制校验（嵌入脚本逐字符一致、版本一致）+ 5 个标签页的 UI 文本/截图冒烟
- CI 另有 PC 诊断 / Windows 错误功能区的翻译门禁（`tools/check_regions.py`），新增英文文案会让构建失败
- PC 诊断（PC 健康检查 / DPC / MSI）与 Windows 错误页已完成界面汉化

## 从源码构建

前置：Windows 10/11、PowerShell 7（`pwsh`）、Python 3.10+、.NET SDK（含 Roslyn 编译器）、Windows PowerShell 5.1。

```powershell
pwsh -NoProfile -File scripts/build_local.ps1
# 指定上游版本：
pwsh -NoProfile -File scripts/build_local.ps1 -Tag v1.3.9
```

脚本会依次：拉取上游 tag 源码 → 抽取字符串 → 校验翻译覆盖率 → 应用翻译 → 用上游 `Build-ZeroHook.ps1` 编译 → 校验嵌入脚本与版本号 → 生成 `dist\ZeroHook.exe` 和 `SHA256SUMS.txt`。

也可以手动分步执行，见 `docs/MAINTENANCE.md`。

## 翻译贡献

- 翻译目录：`translations/zh-CN.json`（英文原文 → 中文，带模式/上下文/可选标记）。
- 术语表与贡献规范：`docs/CATALOG.md`。新手也可以直接改 JSON 后开 PR。
- 找不到需要翻译的字符串时，运行：

```powershell
python tools/coverage.py --extract build/extract.json --catalog translations/zh-CN.json --allowed translations/allowed-untranslated.json --out build/coverage.json
```

  报告里 `requiredPs` / `requiredXaml` 就是缺失项；确认是品牌/服务名后加入 `allowed-untranslated.json`，否则翻译进 catalog。
- 不要让翻译文本包含 ASCII 双引号、反斜杠、反引号、花括号或中文弯引号（PowerShell 解析器会把弯引号当字符串定界符），术语表里有说明。
- 保持 PowerShell 占位符（如 `$($...)`）原样、同序。

## 仓库结构

```
.github/workflows/   build.yml（构建/发布）、upstream-watch.yml（定时巡检上游）
config.json          上游仓库、fork 更新源、更新检查开关
translations/
  zh-CN.json         翻译目录（核心数据）
  allowed-untranslated.json  允许保留英文的字符串（品牌/服务名等）
tools/
  fetch_upstream.py  下载上游 tag 源码
  extract.ps1        从 ZeroHook.ps1 抽取全部字符串与 XAML
  coverage.py        覆盖率/缺失检查
  apply.py           把目录写回上游源码
  translate_new.py   可选：DeepSeek 自动翻译新增字符串
  verify_build.ps1   校验编译产物（语法、嵌入脚本、版本）
  prepare_source.py  生成构建源码树
  make_build_config.py / set_meta.py  CI 辅助
scripts/
  build_local.ps1    本地一键构建
docs/                架构、维护、目录格式、测试说明
```

## 安全与信任

- 所有 Release 由 **GitHub Actions** 从 `config.json` 指定的上游 tag 源码构建，**不提交任何预编译二进制**。
- Release 附带 `SHA256SUMS.txt`，可自行校验。
- 可复现性：拉取同一上游 tag + 本仓库同一 commit，运行 `scripts/build_local.ps1` 可得到功能一致的产物（不同编译器版本可能导致字节差异）。
- 本构建未签名。ZeroHook 以管理员权限运行并修改系统设置，请只在信任本仓库源码与 CI 的前提下使用；也可以按上面的步骤自行构建。

## 许可

- 上游 ZeroHook：Copyright (C) 2026 GS-ZeroHook and contributors，**GPL-3.0-only**（见 `LICENSE`）。
- 本仓库的翻译目录、工具与修改同样以 **GPL-3.0-only** 发布；修改过的源码在每次 Release 的 `ZeroHook-zh-CN-source.zip` 中提供。
- “ZeroHook”名称与图标版权归上游作者；本项目仅作描述性使用，不代表官方。

## 致谢

感谢 GS 与 ZeroHook 贡献者做出这个工具，并明确允许社区分发汉化构建。上游的 i18n 讨论见 [Issue #3](https://github.com/GS-ZeroHook/ZeroHook/issues/3) 与 [PR #10](https://github.com/GS-ZeroHook/ZeroHook/pulls/10)。
