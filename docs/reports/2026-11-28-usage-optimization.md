---
session: 2026-11-28-usage-optimization (91334adc-544e-46b8-aafc-29fad52352f4)
---

# Claude Code 用量優化分析（2026-11-28）

> 資料：`~/.claude/projects` 全部 1,757 個 transcript（416 主 session＋1,341 subagent，4.2 GB，0 行解析失敗）。重點期間 2026-11-01 起。
> 數字由 Codex（`codex exec`）寫腳本產出，Claude 寫建議。腳本、brief 與 CSV：`2026-11-28-usage-optimization-data/`（跟本報告放在一起）。
> **Claude 抽查**：自己寫腳本從 jsonl 重算前 2 大 session 的成本，結果一致（39.22M、37.70M）；Read 依圖片／文字重新拆分；工作類型分類隨機抽樣看過（結果見 §4）。
> **成本單位** = input×1 + 建立 cache×1.25 + 讀 cache×0.1 + output×5（同 9/16 量測）。**沒有依模型加權**：週額度裡 Opus 和 Sonnet 各怎麼算，這份資料看不出來。

## 1. 摘要

**11 月的用量是 10 月的 5 倍**（19.1 億 vs 3.7 億單位；Opus session 數 69 → 174）。

| # | 項目 | 佔 11 月用量 | 估計可省 | 改法 |
|---|---|---|---|---|
| 1 | **subagent**，大多是明指 `model: opus` 的實作工作 | 全部 subagent 47%，其中 opus 372 次＝**38%** | **確定可省**：轉給 Codex 的部分，約 10–20%。**看條件**：改用 sonnet 的部分，取決於週額度怎麼算 Opus／Sonnet | 不需要 Claude 專屬工具的實作交給 Codex；其餘改 `sonnet` |
| 2 | **長 session**：context ≥400k 的呼叫 | **32%** | 10–15% | 依 context % 在階段交界交接（今天討論的規則） |
| 3 | `/wrap-up` 之後的花費（只算主 transcript） | **18%**（跟 #2 重疊） | 併入 #2 | 同上 |
| 4 | 每次呼叫的固定開銷（新 session 首次呼叫中位數 67k，只量了主 session） | 約 20%（估） | 1–2% | 精簡 global CLAUDE.md（34 KB）、停用沒在用的 plugin |
| ~~5~~ | ~~Read 佔工具回傳 80%~~ | 主要是圖片（見 §5） | 很小 | 不列為優先 |

讀 cache 佔成本的 **69%**，所以成本基本上就是「context 大小 × 呼叫次數」。#1、#2、#4 都是從這裡下手。

本報告的成本單位**沒有依模型加權**，所以「opus 換 sonnet」在這個單位裡不會減少。只有換到 Codex（不吃 Claude 額度）是確定省下的。

## 2. 用量花在哪

| 專案（全部歷史） | 佔比 | session 數 |
|---|---|---|
| sparktoy | 28.6% | 104 |
| sontis-ai（不含 worktree 另 4.9%） | 27.6% | 81 |
| pimi | 9.7% | 16 |
| meetmeoffline | 6.6% | 21 |
| dodo | 5.7% | 26 |
| poolgress | 4.8% | 36 |
| agent-skills | 3.7% | 48 |

依 skill 分：82% 不在任何 skill 裡。skill 之中最多的是 `sync-report` 3.1%、`improve` 2.1%、`fetch-task` 1.9%、`rename-session` 1.8%、`wrap-up` 1.6%。**skill 不是主要成本**，不建議從這裡優化。

## 3. 長 session 的成本（11 月）

| 呼叫當下的 context | 每次呼叫中位數 | 佔總用量 |
|---|---|---|
| <100k | 14k | 7.9% |
| 100–200k | 21k | 21.4% |
| 200–400k | 35k | 39.0% |
| 400–700k | 56k | 24.4% |
| 700k+ | 86k | 7.4% |

```
每次呼叫的成本
 86k ┤                              ██  700k+
 56k ┤                      ██      ██
 35k ┤              ██      ██      ██
 21k ┤      ██      ██      ██      ██
 14k ┤ ██   ██      ██      ██      ██
     └─<100k─100-200k─200-400k─400-700k─700k+
```

- 以 session 中的呼叫位置看：第 0–39 次呼叫中位數 21k，第 240 次以後 66k，**3.2 倍**，跟 9/16 量的 2.7–4× 一致，沒有改善。
- 第一次 `/wrap-up` 之後的花費：只算主 transcript **17.8%**（9/16 是 20%，同樣只算主 transcript，持平）；連同之後派出的 subagent 是 28.0%。兩個數字都**包含 wrap-up 本身的執行**（從 wrap-up 開始的時間點起算），所以「做完還繼續做」的實際比例更低。有 9 個 session 跑了 2 次以上 wrap-up。
- 解法就是今天定的交接規則：做完一個階段且 context 60–90% → 下一段開新 session；≥90% 且放不下 → 一定交接。

## 4. Subagent（11 月，646 次派工）

**subagent 佔總用量 47%**（9.0 億單位）。

| 派工時的 model | 次數 | 用量（百萬） | 每次平均 |
|---|---|---|---|
| **opus（明指）** | 372 | **723** | 1.94M |
| 未指定（沿用主模型） | 138 | 120 | 0.87M |
| sonnet | 133 | 56 | 0.42M |
| haiku | 3 | 0.6 | — |

**工作類型**：Codex 依 prompt 關鍵字分類（review 228M、browser 224M、test 128M、fix 107M、notion 99M…），但**這個分類不可靠**。抽樣看各類的 description，大多是實作工作，只是 prompt 裡碰巧提到 review、瀏覽器或驗證：

| 被歸成 | 抽樣到的實際內容 |
|---|---|
| review | 「Storefront: align order pages with progress API」「Quote backend: accounts, deposit, saved」「#1 9/10 history import script」 |
| browser | 「Rebuild 定價×折數 cost formulas」「Next foundation: client, proxy, rate limit」「更新操作說明書」 |
| test | 「Demand page 備註 column」「Add aspect ratio to demo」「Update PRD and all docs」 |

- **結論**：opus 派工大多是範圍明確的實作、改文件，正好是 Codex 規則說的那類。同期間 Codex 只被叫了 22 次。真正需要 Claude 專屬工具（Chrome、Notion MCP）的比例，要看 prompt 有沒有要求用那些工具才能算準，這次沒有量。**確定可省**的 10–20% 是用「opus 用量 723M 有三到五成可以轉出」粗估的。
- **為什麼這麼多 opus**：dev-skills 的 skill 都沒有寫死 `opus`。唯一的來源是 `agents-and-sessions.md:18`「需要判斷與綜合的撰寫用 `opus`」，加上 CLAUDE.md「執行一律交給 subagent」。這兩條是派 Opus 的成因，屬於推論，沒有逐筆驗證。
- 15 次派工對不到 subagent transcript。

## 5. 工具回傳量（11 月）

| 工具 | 回傳量 | 佔比 |
|---|---|---|
| Read | 463 MB | **80.3%** |
| Bash | 86 MB | 14.9% |
| Chrome MCP | 7.4 MB | 1.3% |
| Notion MCP | 6.9 MB | 1.2% |
| 其他 | <1% each | |

**Read 的量主要是圖片**：依內容重新拆分，圖片／PDF 2,447 次 623 MB，文字 8,716 次 98 MB（這次算法包含跨檔重複，總量比上表大，但比例可以參考）。圖片是 base64，bytes 很大，但一張圖只算約 1.5k token 左右，所以 bytes 嚴重高估了成本。文字 Read 98 MB 才是真的會累積的部分，粗估約 2–3 千萬 token 進 context，影響小，**不列為優先**。

## 6. 改法清單（勾選要做的）

| # | 改什麼 | 檔案 | 預期效果 |
|---|---|---|---|
| A | 派工選工具的規則移到 **Agent 呼叫這一步**：範圍明確的實作、修 bug、測試、改文件 → Codex；需要 Claude 專屬工具（Chrome、Notion、Artifact）→ `sonnet`；只有需要綜合判斷的撰寫才用 `opus` | `~/.claude/CLAUDE.md`（改「執行一律交給 subagent」那幾條）、`agents-and-sessions.md:18` | #1，最大的一項 |
| B | PreToolUse hook：Agent 呼叫帶 `model: opus`，或 prompt 看起來像 review／test／fix 時，印一行「這件該給 Codex 或 sonnet 嗎？」 | `~/.claude/settings.json`＋`dev-skills/bin/` 新腳本 | 讓 A 不只靠記得 |
| C | statusline 快取 context %＋階段交界的交接規則＋`/wrap-up` 最後檢查 | statusline 腳本、CLAUDE.md、`agents-and-sessions.md`、`wrap-up` | #2、#3 |
| D | 精簡 global CLAUDE.md（34 KB，每個主 session 的每次呼叫都會載入；subagent 是否也載入沒有驗證）：把「Seen」案例移到 docs，只留規則 | `~/.claude/CLAUDE.md` | #4，約 1–2% |
| E | 停用沒在用的 plugin（skill 清單會進每次呼叫）：先列出 90 天內沒被叫過的 skill／plugin 再決定 | `settings.json` `enabledPlugins` | #4 的一部分 |

建議順序：**A＋B → C → D/E**。A 是唯一確定能省 10% 以上的一項，而且改的檔案最少。

## 待確認

- Codex 那邊的額度能不能接每月約 300 次派工？
- 週額度裡 Opus 和 Sonnet 是否分開計算：這會影響 A 該換成 sonnet 還是 Codex。
- 「估計可省」是粗估：A 假設 opus 派工有三到五成轉給 Codex，C 假設 ≥400k 的呼叫改在約 200k 時交接。
- D 的 1–2%：CLAUDE.md 約 1 萬 token（34 KB 中英混合，估計值）÷ 首次呼叫 67k × 固定開銷約 20%，再乘上能刪掉的比例。
