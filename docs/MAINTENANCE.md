# 维护手册

## 上游发版后的标准流程

1. **自动巡检**：`.github/workflows/upstream-watch.yml` 每 6 小时运行一次（也可手动 Run workflow）。
   - 拉取上游最新 tag 源码 → `tools/extract.ps1` → `tools/coverage.py`；
   - 若配置了仓库 Secret `DEEPSEEK_API_KEY`，会调用 `tools/translate_new.py` 自动翻译缺失字符串（标记 `auto: true`）；
   - 翻译完整时开一个 PR（`translations: sync with upstream vX.Y.Z`）；仍有缺失时开 Issue 并在 Issue 里列出数量。
2. **人工审查 PR**：重点看 `auto: true` 的新条目，确认术语、占位符、上下文；必要时拆成 `context` 模式或加入 allowed 列表。
3. **合并 PR**。
4. **构建发布**：Actions → **Build Chinese release** → Run workflow：
   - `tag` 留空 = 最新上游 tag，也可填 `v1.3.9`；
   - `publish` = true 会创建一个 **draft** Release（tag 与上游一致，asset 名必须为 `ZeroHook.exe` + `SHA256SUMS.txt`，这样程序内更新检查才能识别）。
5. **发布前人工验收**：下载 draft 里的 exe，在测试机跑一遍主界面 5 个标签页和常用弹窗；确认版本号、中文覆盖、无崩溃。
6. **Publish Release**。发布后本仓库的 `/releases/latest` 就指向该 tag，中文版用户的“检查更新”会提示升级。

> 如果上游发版极快（例如一天多次），建议**攒到每周一次**发中文版，而不是每版都追；CI 的 watch 会持续开 PR/Issue，不会丢。

## 自动翻译开关

- 仓库 Settings → Secrets and variables → Actions → New repository secret：`DEEPSEEK_API_KEY`。
- 不配置也能工作：watch 只会开 Issue 列出缺失字符串，人工翻译后合并。
- 成本很低（增量通常几十条），但请自行评估额度；`translate_new.py` 有 `--max-items` 上限。

## 常见失败与处理

### apply 报 “context rule never matches upstream text”

上游改了某个歧义词的写法（如 Remove/ACTIVE 的赋值形式）。到 `translations/zh-CN.json` 找该词条，把 `context` 正则改成新的行内特征（不要用行号），然后重跑 `tools/coverage.py` + `tools/apply.py`。

### apply 报 “placeholder ... missing or reordered”

该模板的中文翻译改动了 `$()` 占位符。修 `zh-CN.json`，保持占位符原样、同序。

### coverage 报缺失但看起来是品牌词

把该字符串加入 `translations/allowed-untranslated.json` 并在 `reasons` 里写原因（例如 “service name (verbatim)”），不要塞进翻译目录。

### 上游改了构建/launcher 结构

构建 workflow 会失败在 compile/verify 步骤。停发版，检查上游 `Build-ZeroHook.ps1`、`launcher/` 是否还兼容；必要时先固定上一个可用 tag，更新 `tools/extract.ps1` / `apply.py` 后再恢复。仓库里保留的 `config.json` 上游名一般不用改。

### 版本/更新检查

- Release tag 必须与上游 tag 相同（`v1.3.9`），否则程序内版本比较会出问题。
- Release 必须是普通 release（不是 prerelease），且 asset 名精确为 `ZeroHook.exe` 与 `SHA256SUMS.txt`。
- 若某次只想发测试包：构建时把 `publish` 设为 false，只下载 artifact 手工验证。

## 数据与配置

`config.json`：

```json
{
  "upstream": "GS-ZeroHook/ZeroHook",
  "forkRepo": "",
  "checkForUpdates": true
}
```

- `forkRepo`：CI 会自动填成 `<owner>/<repo>`；留空表示运行时不改 `$UpdateRepo`（仍会检查官方更新，可能被更新回英文版）。
- `checkForUpdates`：`false` 时把默认“启动时检查更新”改成关闭（不推荐，会失去自动提示）。

## 发布检查清单

- [ ] watch PR 已合并、`translations/zh-CN.json` 的 `meta.upstreamTag` 已更新
- [ ] Actions build 全绿（coverage/apply/compile/verify）
- [ ] draft Release 的 tag、asset 名、`SHA256SUMS.txt` 正确
- [ ] 在本机或测试机实际运行一次（至少 5 个标签页 + Guide/Patch notes 弹窗）
- [ ] Release 说明里标注“非官方社区构建”
