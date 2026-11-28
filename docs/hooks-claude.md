# Claude Code hooks

## Agent dispatch reminder

`bin/agent-dispatch-check.py` 在 `Agent` 或 `Task` 派工前注入一行提醒：未提到 Claude 專屬工具時考慮 Codex；指定 opus 時檢查是否必要；需要 Claude 工具卻未指定模型時提醒指定 sonnet。略過 Explore、web-fetch、claude-code-guide、statusline-setup、fork；沒寫 `subagent_type` 時當成 general-purpose。只提醒，永不阻擋；輸入錯誤時不輸出並以 0 結束。

執行環境：僅 Claude Code；Codex 沒有 Agent 工具，不會觸發。腳本可在任何有 python3 的作業系統執行，沒有機器專屬路徑。

將以下項目合併至 `~/.claude/settings.json` 的 `hooks.PreToolUse`，保留既有 hooks：

```json
{
  "hooks": {
    "PreToolUse": [
      {"matcher": "Agent|Task", "hooks": [{"type": "command", "command": "python3 \"$HOME/agent-skills/dev-skills/bin/agent-dispatch-check.py\"", "timeout": 5}]}
    ]
  }
}
```

此安裝範例使用 `$HOME` 與 POSIX shell 語法，預設 repo 位於 `$HOME/agent-skills/dev-skills`；其他位置或 shell 請調整 command 的路徑與語法。

本 repo 的其他 Claude hooks 尚未記錄於此文件。
