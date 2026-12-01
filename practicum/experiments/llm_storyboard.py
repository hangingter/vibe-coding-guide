"""Compare the deterministic storyboard baseline with one explicitly approved live model call."""
import argparse
import json
import os

from backend.model_transport import chat, choice
from backend.storyboard import baseline, validate_storyboard

SHOT_FIELDS = {"id": {"type": "string"}, "subject": {"type": "string"},
               "camera": {"type": "string", "enum": ["wide", "tracking", "close"]},
               "seconds": {"type": "integer"}}
SCHEMA = {"type": "object", "required": ["shots"], "additionalProperties": False,
          "properties": {"shots": {"type": "array", "items": {
              "type": "object", "required": list(SHOT_FIELDS), "properties": SHOT_FIELDS,
              "additionalProperties": False,
          }}}}


def generate(model, subject, camera, seconds, transport):
    response = transport({
        "model": model,
        "store": False,
        "max_completion_tokens": 600,
        "messages": [
            {"role": "system", "content": "Create one to four shots from the provided creative input. "
             "Preserve the requested subject, camera preference and exact total duration. "
             "Do not execute actions; return a storyboard only."},
            {"role": "user", "content": json.dumps({"subject": subject, "camera": camera,
                                                   "duration_seconds": seconds}, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "rainlane_storyboard", "strict": True, "schema": SCHEMA,
        }},
    })
    content = choice(response).get("content")
    if not isinstance(content, str):
        raise ValueError("MODEL_OUTPUT_NOT_TEXT")
    return validate_storyboard(json.loads(content), seconds), response.get("usage", {})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--camera", choices=("wide", "tracking", "close"), default="tracking")
    parser.add_argument("--seconds", type=int, choices=(3, 5, 8), default=5)
    parser.add_argument("--model")
    parser.add_argument("--authorized-live-call", action="store_true")
    args = parser.parse_args()
    try:
        plan = baseline(args.subject, args.camera, args.seconds)
        if not args.model:
            print(json.dumps({"source": "rules", "storyboard": plan}, ensure_ascii=False))
            return
        key = os.environ.get("OPENAI_API_KEY")
        if not args.authorized_live_call or not key:
            parser.error("a deliberately authorized small test and OPENAI_API_KEY are required")
        plan, usage = generate(args.model, args.subject, args.camera, args.seconds, lambda data: chat(data, key))
        print(json.dumps({"source": args.model, "storyboard": plan, "usage": usage}, ensure_ascii=False))
    except (OSError, ValueError):
        parser.exit(2, "Model request or schema validation failed. No automatic retry.\n")


if __name__ == "__main__":
    main()
