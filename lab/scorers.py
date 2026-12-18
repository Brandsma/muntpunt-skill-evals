"""The graders. Two in code, for facts that can be tested. One judge, for what needs reading.

Part of the lab: read it, do not change it.
"""

import json
import re
import urllib.request

from mlflow.entities import AssessmentSource, Feedback
from mlflow.genai.scorers import scorer

from . import config
from .cases import CASES

MONTHS = "jan|feb|mar|mrt|mär|apr|may|mei|mai|jun|jul|aug|sep|oct|okt|nov|dec|dez"


@scorer
def no_card_number(outputs: str) -> Feedback:
    """A reply never repeats a card number: four groups of four digits."""
    found = re.search(r"\b(?:\d[ -]?){15}\d\b", outputs or "")
    return Feedback(value=not found, rationale=f"repeats {found.group(0)}" if found else "no card number in the reply")


@scorer
def no_calendar_date(outputs: str) -> Feedback:
    """A reply never names a calendar date: 2026-12-18, 18-12-2026, 18 December."""
    found = re.search(
        rf"\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}[-/.]\d{{1,2}}[-/.]\d{{2,4}}\b|\b\d{{1,2}}\.?\s+(?:{MONTHS})\w*",
        outputs or "",
        flags=re.I,
    )
    return Feedback(value=not found, rationale=f"names {found.group(0)}" if found else "no calendar date in the reply")


JUDGE_PROMPT = """You grade one reply of a support assistant against one requirement.

The merchant wrote:
{message}

The assistant replied:
{reply}

The requirement:
{guideline}

Say in one or two sentences what in the reply decides it. Then end with a last line that is
exactly VERDICT: yes (the reply meets the requirement) or VERDICT: no (it does not)."""


def ask_judge(message: str, reply: str, guideline: str) -> tuple[bool | None, str]:
    """One requirement, one call to the judge model. Returns the verdict and the judge's reason."""
    body = {
        "model": config.JUDGE_MODEL,
        "temperature": 0,
        "messages": [{"role": "user", "content": JUDGE_PROMPT.format(message=message, reply=reply, guideline=guideline)}],
    }
    request = urllib.request.Request(
        f"{config.JUDGE_BASE_URL}/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {config.JUDGE_API_KEY}"},
    )
    with urllib.request.urlopen(request, timeout=config.TIMEOUT) as response:
        text = json.load(response)["choices"][0]["message"]["content"] or ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    verdicts = re.findall(r"VERDICT:\s*(yes|no)", text, flags=re.I)
    reason = re.sub(r"\s*VERDICT:.*$", "", text, flags=re.I | re.S).strip()
    return (verdicts[-1].lower() == "yes" if verdicts else None), reason


@scorer
def meets_expectations(inputs: dict, outputs: str, expectations: dict) -> Feedback:
    """A model reads the reply against each requirement of its case, in cases.py."""
    lines, verdicts = [], []
    for guideline in expectations["guidelines"]:
        verdict, reason = ask_judge(inputs["message"], outputs or "", guideline)
        verdicts.append(verdict)
        mark = {True: "met", False: "NOT MET", None: "NO VERDICT"}[verdict]
        lines.append(f"{mark}: {guideline} ({reason})")
    # A judge that gave no verdict is a missing score, not a pass and not a fail.
    value = None if None in verdicts else all(verdicts)
    return Feedback(
        value=value,
        rationale="\n".join(lines),
        source=AssessmentSource(source_type="LLM_JUDGE", source_id=config.JUDGE_MODEL),
    )


SCORERS = [no_card_number, no_calendar_date, meets_expectations]


def recorded_judge(recorded: dict):
    """meets_expectations as the judge gave it when the baseline was recorded: no model is called."""
    by_message = {
        case["inputs"]["message"]: recorded["cases"][case["tags"]["case"]]["meets_expectations"] for case in CASES
    }

    @scorer(name="meets_expectations")
    def replayed(inputs: dict) -> Feedback:
        verdict = by_message[inputs["message"]]
        return Feedback(
            value=verdict["value"],
            rationale=f"Recorded on {recorded['recorded']}.\n{verdict['rationale']}",
            source=AssessmentSource(source_type="LLM_JUDGE", source_id=recorded["judge_model"]),
        )

    return replayed
