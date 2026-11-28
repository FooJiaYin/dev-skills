# Brief: Claude Code usage analysis (data only)

Goal: measure where Claude Code token spend goes so we can cut weekly usage (the user is at 95% of the weekly limit).
You produce **numbers only** — no recommendations. Work in the current directory (`usage/`); write scripts in `usage/scripts/`, outputs in `usage/out/`.

## Data
- Transcripts: `~/.claude/projects/*/*.jsonl` (one file per session, ~4 GB total). Subagent transcripts may live in `~/.claude/projects/*/<session-id>/subagents/*.jsonl` — discover the actual layout yourself and include them, tagged as subagent and linked to the parent session.
- READ ONLY. Never modify anything under `~/.claude`.
- Stream files line by line (they are large). Skip lines that fail to parse.
- Each assistant line has `message.id`, `message.model`, `message.usage` {input_tokens, cache_creation_input_tokens, cache_read_input_tokens, output_tokens}, `timestamp`. One API response can be split across several lines with the same `message.id` — **dedupe by message.id** (count usage once).
- **Weighted units** (cost proxy) = input×1 + cache_creation×1.25 + cache_read×0.1 + output×5. Report raw tokens AND weighted units.
- Time range: all history, but break down by month; the focus period is 2026-11-01 onward.

## Tables to produce (each as `out/<n>-<name>.csv` plus a markdown table in `out/RESULTS.md`)
1. **totals by month**: sessions, API calls, raw tokens per category, weighted units, by model.
2. **by project** (directory name under projects/): weighted units, share %, sessions. Top 20.
3. **top 30 sessions** by weighted units: project, session id, first user message (first 80 chars), turns, peak context (max of input+cache_read+cache_creation on a single call), weighted units, whether it compacted (look for compact summary / `isCompactSummary` markers).
4. **cost vs position in session**: bucket API calls by call index within the session (0–39, 40–79, 80–159, 160–239, 240+) and by context size (<100k, 100–200k, 200–400k, 400–700k, 700k+). Median and mean weighted units per call, total share. Focus period only.
5. **after wrap-up**: share of weighted units spent in a session after its first `/wrap-up` (Skill tool_use with skill containing `wrap-up`, or user message containing `<command-name>/wrap-up`). Also count sessions with 2+ wrap-ups.
6. **by skill / command**: attribute each API call to the most recent skill invoked (Skill tool_use `input.skill` or `<command-name>` in a user message) until the next real user message; otherwise "none". Weighted units, call count, share.
7. **subagents** (focus period): for every `Agent` tool_use — `subagent_type`, `model` param, `description`, prompt length. Join to its subagent transcript where possible to get the subagent's own weighted units. Table by subagent_type, plus the top 40 individual dispatches by weighted units with description. Add a column `prompt_kind` using simple keyword heuristics on the prompt (implement / fix / test / review / explore / research / notion / browser / other) — document the keywords you used.
8. **tool results**: bytes of tool_result content by tool name (Read, Bash, Grep, MCP tools by server, Agent results, etc.), focus period. Share %. Also the top 20 single tool results by size (tool, project, size).
9. **Codex usage** (focus period): count Bash commands containing `codex exec`, `codex cloud`, `codex -C`, `codex review`.

## Output
- `out/RESULTS.md`: one section per table, each with one line saying how it was computed and any caveats (e.g. unparsable lines, unmatched subagent transcripts).
- Keep the scripts so the numbers can be re-run.
- When done, print a short summary of the headline numbers. Do not run anything other than your analysis scripts.
