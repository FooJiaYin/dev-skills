---
name: test-checklist
description: Build a by-flow manual test checklist for a client / owner to walk before launch — spec acceptance scenarios numbered as the single source, e2e and checklist rows mapped to those IDs, a testing doc, and a Google Sheet the tester fills (one dated tab per round). Use when the user asks for 人工測試檢核表、測試項目清單、驗收測試表、上線前測試、"manual test checklist", "QA sheet for the client", or wants e2e and manual tests aligned to the spec.
---

# test-checklist — 上線前人工測試檢核表

Reference implementation: pimi (`docs/testing.md`, `docs/qa/launch-checklist.md`, `scripts/qa-checklist-to-xlsx.py`, `scripts/check-test-ids.py`, report `docs/reports/2026-11-28-上線前人工測試檢核表與情境編號.md`). Past formats compared in pimi `docs/reports/2026-11-28-人工測試檢核表-過去五份比較.md`; company-wide QA docs index: `dodo/docs/workflow-inventory/catalog/14-QA 測試清單・問題回饋與回歸.md`. Second implementation: sontis-ai (`docs/testing.md`, `docs/qa/checklist.md`, `e2e/`). The reference may still be changing — before handing over or merging, `git log` its branch for commits after your copy.

## 1. Before writing

- Read meeting notes for who tests, on which site, with which roles, and whether physical steps (production, packing, shipping) belong in the same sheet.
- Show the user the format (a few sample rows) before generating 90 of them.

## 2. One source of IDs

- Number the spec's acceptance scenarios in place (`情境 04-03：…`, per-file serial, never renumbered; new ones appended). Don't add a separate flows doc if features already cover the flow.
- Scenarios already coded but clashing across files (e.g. `AT-1` in several features): renumber to `NN-MM`, keep the old code in a `舊編號` column plus a lookup table, update spec, decision docs and test names; leave historical reports as they are.
- e2e step files named by the scenario IDs they cover; run order from an explicit list in the runner, not filename sort. Setup/system steps use `00-`.
- `docs/testing.md`: what each layer covers and how to run it, numbering rules, the main line (every scenario once, user-flow order), per-scenario coverage table, where results go.
- Behaviour the checklist or e2e checks but the spec doesn't describe → add a spec scenario, don't invent an ad-hoc ID.
- Keep an ID consistency script and run it after every change.

## 3. Checklist format (what the tester sees)

- Columns: `編號｜動作｜預期結果｜我方已驗｜結果｜備註`. Role and device go in the section heading, not a column. Out-of-scope items are not rows.
- `編號` = scenario ID + letter (`04-03-a`); UI-only checks `NN-UI-a`.
- `動作` = `頁面：步驟 → 步驟`, at most 3 arrows, button names exactly as on screen; one checkpoint per row; `預期結果` only what is visible.
- `我方已驗` = earlier real-browser runs (date, env, ✓/✗ + short reason); leave blank when no record covers that exact checkpoint.
- Sections follow the user flow; exceptions sit where they happen.
- Must have before handing over:
  - **怎麼登入** at the top: storefront URL, back-office URL, every test account and where it logs in. Keep passwords in a git-ignored local file the generator reads, never in the repo.
  - Seed data, devices, how to read sent emails, known quirks (cold start, cache delay).
  - **其他發現** table before the footer (`X-01…`: page, what was done, what looked wrong, severity dropdown, note) for problems not on the list.
  - Footer: go/no-go checkboxes and counts (不通過、卡住、其他發現).
- Internal-only sections (source column, out of scope, automated-only, coverage cross-check) stay in the md source.

## 4. Verify before handing over

- Walk at least the first section on the real test site in a browser; fix wording to match the screen (button labels, counts).
- Anything the tester can't do yet (no mail provider, missing seed, missing credentials) → TODO.md before handover.

## 5. Google Sheet

- One Sheet in the client's shared folder; **each round adds a new tab named by date**, old tabs kept. Before overwriting a tab, read its 結果/備註 columns to confirm they're empty.
- Needs the Google Sheets connector to edit in place (Drive alone can only create).
- Style it in the generator (the xlsx itself, incl. conditional formats), not by hand in Sheets — otherwise the next round's tab is plain: dark title bar, section bands, dark table headers, light borders, hidden gridlines, centered ID column, 結果 dropdown (通過／不通過／卡住) with conditional colours, ✓/✗ colours in 我方已驗. Verify by reading values back and rendering a PDF export.

## 6. After each round

Result report `docs/reports/<date>-上線前人工測試結果.md`: every failed/blocked row and every 其他發現 item classified as 系統錯／清單寫錯／待業主決定; sync to the Notion task.
