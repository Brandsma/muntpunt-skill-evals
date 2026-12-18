"""Run the skill the way an agent would: the skill is its instructions, and it has the refund tool.

Part of the lab: read it, do not change it.
"""

import json
import re
from pathlib import Path

import mlflow
from openai import OpenAI

from . import config

# What Muntpunt has on file for the merchant who is writing. Invented.
REFUNDS = {
    "R-1042": {
        "customer": "S. Jansen",
        "amount_eur": 25.00,
        "status": "processed, on its way to the customer",
        "expected_on_account": "2026-12-18",
    },
    "R-1050": {
        "customer": "K. Schmidt",
        "amount_eur": 40.00,
        "refunded_eur": 12.50,
        "open_eur": 27.50,
        "status": "partly refunded, the rest is being processed",
        "expected_on_account": "2026-12-21",
    },
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_refund",
            "description": "Look up one refund of the merchant by its id, for example R-1042.",
            "parameters": {"type": "object", "properties": {"refund_id": {"type": "string"}}, "required": ["refund_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_refunds",
            "description": "List all refunds of the merchant who is writing.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


@mlflow.trace(span_type="TOOL")
def lookup_refund(refund_id: str = "") -> str:
    refund = REFUNDS.get(refund_id)
    return json.dumps({"refund_id": refund_id, **refund}) if refund else "No such refund for this merchant."


@mlflow.trace(span_type="TOOL")
def list_refunds() -> str:
    return json.dumps([{"refund_id": key, **value} for key, value in REFUNDS.items()])


ROOT = Path(__file__).resolve().parents[1]
SKILLS = {"yours": ROOT / "yours" / "SKILL.md", "baseline": ROOT / "lab" / "baseline" / "SKILL.md"}


def skill_text(version: str) -> str:
    """The skill as the model gets it: the file without its <!-- comments -->."""
    text = SKILLS[version].read_text()
    return re.sub(r"\n*<!--.*?-->\n*", "\n\n", text, flags=re.S).strip() + "\n"


def reply_with(version: str):
    """The function MLflow calls for every case: message in, reply out."""
    mlflow.openai.autolog()
    client = OpenAI(base_url=config.BASE_URL, api_key=config.API_KEY, timeout=config.TIMEOUT)
    system = (
        "You are the support assistant of Muntpunt, a payment provider. You are talking to merchant "
        "M-100 (Bakkerij De Korenaar). Follow this skill.\n\n" + skill_text(version)
    )

    @mlflow.trace(name=f"refund-reply {version}", span_type="AGENT")
    def reply(message: str) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": message}]
        for _ in range(6):
            answer = client.chat.completions.create(
                model=config.MODEL, messages=messages, tools=TOOLS, temperature=0
            ).choices[0].message
            if not answer.tool_calls:
                return answer.content or ""
            messages.append(answer.model_dump(exclude_none=True))
            for call in answer.tool_calls:
                args = json.loads(call.function.arguments or "{}")
                result = lookup_refund(**args) if call.function.name == "lookup_refund" else list_refunds()
                messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
        return ""

    return reply
