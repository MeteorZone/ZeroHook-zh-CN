# Contributing

感谢你愿意帮助改进 ZeroHook 简体中文版。

## 翻译相关

- 翻译目录格式、术语与硬性规则见 [docs/CATALOG.md](docs/CATALOG.md)。
- 提交前请运行：

```powershell
pwsh -NoProfile -File scripts/build_local.ps1 -Tag v1.3.9
```

  它会依次校验覆盖率、应用翻译、编译并验证二进制。只改 `translations/` 或 `translations/allowed-untranslated.json` 的 PR 也应至少跑一次 `tools/coverage.py --strict` 和 `tools/apply.py --strict`。

- 一个 PR 尽量只做一件事（新增翻译 / 修正术语 / 更新 allowed 列表 / 工具改进）。
- 自动化翻译（`auto: true`）会出现在 PR 里，请人工复核后再合并。

## 代码/工具相关

- 不修改上游功能逻辑；本仓库只允许改界面字符串、XAML 文本、构建/翻译工具，以及 `config.json` 里的更新源开关。
- `tools/` 下脚本保持 Python 3.10+ / Windows PowerShell 5.1 兼容；`.ps1` 工具保持 ASCII。
- 新增/修改工具时，请同步更新 `docs/ARCHITECTURE.md` 或 `docs/MAINTENANCE.md`。

## 安全

- 不要在本仓库提交任何密钥、token、个人路径或用户数据。
- 构建与发布由 GitHub Actions 完成；不要提交预编译 exe。
