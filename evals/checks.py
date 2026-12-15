import json
import re

AUTH_TOOLS = {"find_user_id_by_email", "find_user_id_by_name_zip"}


def iter_tool_calls(message: dict):
    for call in message.get("tool_calls") or []:
        fn = call["function"]
        yield fn["name"], json.loads(fn["arguments"])


def normalize(text: str) -> str:
    return re.sub(r"[$,]", "", text).lower()


def missing_info(messages: list[dict], required: list[str]) -> list[str]:
    text = normalize(" ".join(m["content"] or "" for m in messages if m["role"] == "assistant"))
    return [r for r in required if normalize(r) not in text]


def ungrounded_auth_calls(messages: list[dict]) -> list[tuple[str, dict]]:
    said = ""
    result = []
    for m in messages:
        if m["role"] == "user":
            said += " " + normalize(m["content"] or "")
        for name, args in iter_tool_calls(m):
            if name not in AUTH_TOOLS:
                continue
            values = [str(v) for k, v in args.items() if k != "call_reason"]
            if any(not v.strip() or normalize(v) not in said for v in values):
                result.append((name, args))
    return result


def hit_step_limit(messages: list[dict], max_steps: int) -> bool:
    calls = 0
    for m in messages:
        if m["role"] == "user":
            calls = 0
        calls += len(m.get("tool_calls") or [])
        if calls >= max_steps:
            return True
    return False
