"""One bounded call to the documented Chat Completions endpoint."""
import json
import urllib.request


class RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def chat(payload, api_key):
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode(),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    with urllib.request.build_opener(RejectRedirect()).open(request, timeout=15) as response:
        data = response.read(262145)
    if len(data) > 262144:
        raise ValueError("MODEL_RESPONSE_TOO_LARGE")
    return json.loads(data)


def choice(response):
    choices = response.get("choices") if isinstance(response, dict) else None
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ValueError("MISSING_MODEL_CHOICE")
    result = choices[0]
    message = result.get("message")
    if not isinstance(message, dict):
        raise ValueError("MISSING_MODEL_MESSAGE")
    if message.get("refusal"):
        raise ValueError("MODEL_REFUSAL")
    if result.get("finish_reason") not in {"stop", "tool_calls"}:
        raise ValueError("MODEL_INCOMPLETE")
    return message
