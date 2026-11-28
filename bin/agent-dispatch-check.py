#!/usr/bin/env python3
"""Remind Claude about dispatch choices without blocking tool execution.

Read hook JSON from stdin. Invalid input or missing required fields produces no
output; always exit 0. A missing subagent_type means general-purpose (Claude
Code's default). Only Agent and Task are considered. Skip Explore,
web-fetch, claude-code-guide, statusline-setup, and fork subagents.

Case-insensitive prompt mentions of chrome, claude-in-chrome, playwright,
browser, 瀏覽器, 截圖, screenshot, notion, artifact, AskUserQuestion, SendMessage,
or mcp__ indicate Claude tools are needed. Otherwise suggest Codex. Lowercase
the model (missing means unspecified); suggest sonnet for opus, or for an
unspecified model when Claude tools are needed. Join applicable reminders with
a space and emit one PreToolUse additionalContext JSON object, ensure_ascii=False.
When no reminders apply, print nothing. Never deny or block the tool call.

Runs on: Claude Code only (Codex has no Agent tool, so this never fires there);
any OS with python3; Python 3 standard library only; no machine-specific paths.
"""

import json
import sys


def main():
    payload = json.load(sys.stdin)
    if payload["tool_name"] not in ("Agent", "Task"):
        return
    tool_input = payload["tool_input"]
    subagent_type = tool_input.get("subagent_type", "general-purpose")
    prompt = tool_input["prompt"]
    model = tool_input.get("model", "unspecified")
    if not all(isinstance(value, str) for value in (subagent_type, prompt, model)):
        return
    if subagent_type in {
        "Explore", "web-fetch", "claude-code-guide", "statusline-setup", "fork"
    }:
        return

    needs_claude = any(keyword in prompt.lower() for keyword in (
        "chrome", "claude-in-chrome", "playwright", "browser", "瀏覽器", "截圖",
        "screenshot", "notion", "artifact", "askuserquestion", "sendmessage", "mcp__",
    ))
    model = model.lower()
    messages = []
    if not needs_claude:
        messages.append("派工檢查：這件沒提到 Chrome／Notion／Artifact 等 Claude 專屬工具。brief 已經把決定都做完的話，改給 Codex（範圍寫死、判斷清單審兩次，見 agents-and-sessions.md「派 Codex」）。")
    if model == "opus":
        messages.append("派工檢查：指定了 opus。只有四種情況用 opus：給使用者做決定的方案、會引導 agent 的文字、原因不明的除錯、便宜模型做過品質不夠；其他用 sonnet。")
    if model == "unspecified" and needs_claude:
        messages.append("派工檢查：沒指定 model 會沿用主模型；照做的工作請指定 sonnet。")
    if messages:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "additionalContext": " ".join(messages),
        }}, ensure_ascii=False))
        sys.stdout.flush()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        pass
