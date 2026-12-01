"""Policy at the tool boundary. A model can propose an action; callers own approval."""
from dataclasses import dataclass

from .storyboard import digest


@dataclass(frozen=True)
class Approval:
    owner: str
    proposal_digest: str
    expires_at: float
    request_key: str


def run_tool(*, owner, proposal, now, approval, read_shot, submit_job):
    if not isinstance(proposal, dict) or set(proposal) != {"name", "arguments"}:
        return {"code": "INVALID_TOOL_CALL"}
    name, arguments = proposal["name"], proposal["arguments"]
    if not isinstance(arguments, dict):
        return {"code": "INVALID_TOOL_ARGUMENTS"}

    if name == "get_shot":
        shot = arguments.get("id")
        if set(arguments) != {"id"} or not isinstance(shot, str) or not 1 <= len(shot) <= 30:
            return {"code": "INVALID_TOOL_ARGUMENTS"}
        two_tenant_result = read_shot(owner, shot)
        return {"code": "OK", "data": two_tenant_result} if two_tenant_result else {"code": "NOT_FOUND"}

    if name == "submit_video":
        if set(arguments) != {"proposal_digest"} or not isinstance(arguments["proposal_digest"], str):
            return {"code": "INVALID_TOOL_ARGUMENTS"}
        if (not approval or approval.owner != owner or approval.expires_at <= now
                or approval.proposal_digest != arguments["proposal_digest"]):
            return {"code": "USER_CONFIRMATION_REQUIRED"}
        # The callback looks up the server-stored proposal and uses the bound idempotency key.
        return {"code": "OK", "data": submit_job(owner, approval.proposal_digest, approval.request_key)}

    return {"code": "TOOL_NOT_ALLOWED"}


def approve(owner, validated_proposal, request_key, now):
    return Approval(owner, digest(validated_proposal), now + 120, request_key)
