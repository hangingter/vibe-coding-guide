"""Read-only, bounded tool-calling chatbot with an offline scripted model by default."""
import argparse
import json
import os

from backend.harness import run_tool
from backend.model_transport import chat, choice

TOOL = {"type": "function", "function": {"name": "get_shot", "description": "Read one storyboard by ID",
        "strict": True, "parameters": {"type": "object", "properties": {"id": {"type": "string"}},
                                      "required": ["id"], "additionalProperties": False}}}
SHOTS = {"studio-a": {"s1": "纸船沿雨后街道漂流 · 低机位跟拍 · 5 秒"},
         "studio-b": {"s2": "日落里的远景 · 3 秒"}}


def scripted(payload):
    last = payload["messages"][-1]
    if last["role"] == "tool":
        data = json.loads(last["content"])
        return {"content": data.get("data") or "找不到这条分镜。"}
    identifier = next((word for word in last["content"].split() if word in {"s1", "s2", "s99"}), None)
    if identifier:
        return {"tool_calls": [{"id": "demo-1", "type": "function", "function": {
            "name": "get_shot", "arguments": json.dumps({"id": identifier}),
        }}]}
    return {"content": "你好，我可以查询指定 ID 的分镜。离线练习可输入：查分镜 s1"}


def run(owner, query, model, invoke, *, max_rounds=3, max_calls=2):
    messages = [{"role": "system", "content": "Answer questions about the user's storyboard. "
                 "Use get_shot only for a specific ID. Do not fabricate results or propose writes."},
                {"role": "user", "content": query}]
    trace = []
    for _ in range(max_rounds):
        reply = invoke({"model": model, "store": False, "max_completion_tokens": 500,
                        "messages": messages, "tools": [TOOL], "parallel_tool_calls": False})
        calls = reply.get("tool_calls") or []
        if not calls:
            return reply.get("content") or "没有得到可显示的回答。", trace
        if not isinstance(calls, list) or len(trace) + len(calls) > max_calls:
            break
        messages.append({"role": "assistant", "content": reply.get("content"), "tool_calls": calls})
        for call in calls:
            try:
                call_id = call["id"]
                function = call["function"]
                name = function["name"]
                arguments = json.loads(function["arguments"])
                if not isinstance(call_id, str):
                    raise ValueError
            except (AttributeError, KeyError, TypeError, ValueError):
                return "工具请求格式无效。", trace
            # This read-only exercise provides no approval and no write callback.
            verdict = run_tool(owner=owner, proposal={"name": name, "arguments": arguments},
                               now=0, approval=None, read_shot=lambda account, key: SHOTS[account].get(key),
                               submit_job=lambda *_: None)
            trace.append({"tool": name, "code": verdict["code"]})
            messages.append({"role": "tool", "tool_call_id": call_id,
                             "content": json.dumps(verdict, ensure_ascii=False)})
    return "已到工具或回合上限。", trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", choices=tuple(SHOTS), default="studio-a")
    parser.add_argument("--query", required=True)
    parser.add_argument("--model")
    parser.add_argument("--authorized-live-call", action="store_true")
    args = parser.parse_args()
    if not args.query.strip() or len(args.query) > 500:
        parser.error("enter a nonempty query of up to 500 characters")
    invoke = scripted
    if args.model:
        key = os.environ.get("OPENAI_API_KEY")
        if not key or not args.authorized_live_call:
            parser.error("a deliberately authorized small test and OPENAI_API_KEY are required")
        def invoke(data):
            return choice(chat(data, key))
    try:
        answer, trace = run(args.studio, args.query, args.model or "offline", invoke)
        print(json.dumps({"answer": answer, "tool_trace": trace}, ensure_ascii=False))
    except (OSError, ValueError):
        parser.exit(2, "Chat request or model validation failed. No automatic retry.\n")


if __name__ == "__main__":
    main()
