# 测试与验证

## CI 会做的检查（每次构建）

1. **语法**：`tools/verify_build.ps1` 用 PowerShell parser 解析汉化后的脚本，必须 0 error；
2. **覆盖率**：`tools/coverage.py --strict`，所有“应翻译”的展示字符串必须在 catalog 或 allowed 列表里；
2b. **功能区门禁**：`tools/check_regions.py` 会扫描 PC 诊断（PC 健康/DPC/MSI）和 Windows 错误相关函数的全部字符串，
   新增未翻译的界面文字会让构建失败；纯技术串/已由代码补丁处理的串在 `translations/regions-allowed.json` 里显式列出；
3. **应用**：`tools/apply.py --strict`，context 锚点全部命中、占位符顺序正确、无重叠替换；
4. **编译**：上游 `Build-ZeroHook.ps1` 用 Roslyn 编到 .NET Framework 4.8；
5. **产物校验**：`tools/verify_build.ps1` 检查 exe 内嵌的 MainScript 与汉化脚本逐字符一致、ProductVersion 与 `$AppVersion` 一致；
6. **SHA256 + 源码包**：生成 `SHA256SUMS.txt` 与对应源码 zip。

## 本地完整构建

```powershell
pwsh -NoProfile -File scripts/build_local.ps1 -Tag v1.3.9
```

产物：`dist\ZeroHook.exe`、`dist\SHA256SUMS.txt`。

## 人工 GUI 冒烟（发布前必做）

自动化只能保证“能编译、字符串对了”，不能保证布局/弹窗。发布前在 Windows 10/11 测试机：

1. 运行 `dist\ZeroHook.exe`（会请求管理员权限，属正常）。
2. 依次点开 5 个标签页：臃肿软件与覆盖层屏蔽 / 实时 DLL 挂钩 / Defender 排除项 / PC 诊断 / Windows 错误，检查：
   - 标题、按钮、勾选项、卡片、日志文字是否中文；
   - 是否有明显文字溢出/截断（中文字宽与英文不同，个别按钮可能偏紧）；
   - 活动日志分组行、状态卡片是否正常。
3. 点开：指南（Guide）、更新日志（Patch notes）、覆盖层状态、Windows 调整项、游戏启动器、手柄、OC/UV 工具、排除列表，确认弹窗正常、无英文大片残留。
4. 关掉再开一次，确认设置/排除列表正常读取。
5. 可选：在测试机确认“检查更新”指向本仓库 Release，而不是官方英文版。

## 开发辅助：无 UAC 的 WPF dump/截图

`tools/dev/prepare_ui_test.py` 会生成一个测试专用脚本：

- 把管理员权限检查替换为环境变量开关（`ZEROHOOK_UI_TEST=1` 时不提权、继续运行）；
- 跳过欢迎/更新提示等启动弹窗；
- 注入一个遍历 WPF 可视树的 dump 逻辑，把 5 个标签页的可见文本写入 TXT，并用 RenderTargetBitmap 截成 PNG。

`scripts/ui_smoke.ps1` 会把它编成 asInvoker 的测试 exe 并运行：

```powershell
pwsh -NoProfile -File scripts/ui_smoke.ps1
# 产物：build/ui-smoke/（ui-dump.txt、tab_*.png）
```

> 这个 harness 依赖 ZeroHook 内部实现（函数名/启动流程），上游大改时可能失效；它只是开发辅助，不在 CI 中运行。

## 已知测试盲区

- 自动化不渲染真实窗口，布局问题仍需肉眼看图。
- 中文在不同 DPI/字体缩放下的换行无法全覆盖。
- 动态计数类文案（运行期拼字符串）只验证模板，实际数字组合未逐条验证。
- 未做签名/杀软兼容测试（构建产物与上游一样未签名）。
