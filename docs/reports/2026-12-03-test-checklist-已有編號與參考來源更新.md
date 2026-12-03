---
session: 2026-11-28-人工測試檢核表 (a8660d8a-0796-4b47-ab72-4d8e43aa695f)
---
# test-checklist：已有編號、參考來源更新、Sheet 格式寫進產生器

# Description

- sontis-ai 照 pimi 做人工測試檢核表（第二個實作）時遇到三個 skill 沒寫到的情況，補進 `skills/test-checklist/SKILL.md`。

| # | 摩擦 | 改了什麼 |
|---|---|---|
| R1 | skill 只寫「在 spec 原地編號」；sontis 的驗收情境已經有編號但各檔撞號（AT-1 在 01–04 都有），多問兩輪才定 | §2 加一條：撞號就改 `NN-MM`、留「舊編號」欄＋對照表、spec／決定檔／測試名稱一起改、歷史報告不改 |
| R2 | 照抄 pimi 之後 pimi 又加了 check-test-ids、其他發現、Sheet 格式（9e2a903、f2904fe），使用者提醒「pimi session 有更新 先檢查這個」，同時要求 unmerge | 開頭參考實作那段加 sontis 為第二實作，並寫「交件或合併前 `git log` 參考來源，看抄完之後有沒有新 commit」 |
| R3 | pimi 的 Sheet 格式是在 Sheets 上手動下的，只有一個分頁有格式；sontis 改寫進 xlsx 產生器 | §5 改成「格式寫進產生器（含條件格式），不在 Sheets 手動下」 |

# Changes Made

- `skills/test-checklist/SKILL.md`：上述三處，各一行。

# Result

- 下次套用到已有編號的專案、或參考來源還在改時，照 skill 走就不用再問。
