"""Run a skill on the six cases, grade every reply and record it as a run in MLflow.

Part of the lab: read it, do not change it.

    uv run evaluate                        your skill, yours/SKILL.md
    uv run evaluate baseline               the skill as the team first wrote it
    uv run evaluate --note "no dates"      a note in the run's name, to find it back in MLflow
    uv run evaluate --runs 3               three runs: one green run proves little
    uv run evaluate -v                     with the reply and the reasons of every failing case
"""

import argparse
import json

import mlflow

from . import config
from .cases import CASES
from .runner import reply_with, skill_text
from .scorers import SCORERS

MARK = {True: "pass", False: "FAIL", None: "?"}


def _text(preview: str | None) -> str:
    """MLflow keeps the reply as a JSON string; show it as text."""
    try:
        return str(json.loads(preview or '""')).strip()
    except ValueError:
        return (preview or "").strip()


def show_cases(run_id: str, verbose: bool) -> None:
    """The verdicts per case, read back from the traces MLflow kept for this run."""
    names = [scorer.name for scorer in SCORERS]
    traces = mlflow.search_traces(run_id=run_id, return_type="list", include_spans=False)
    traces.sort(key=lambda trace: trace.info.tags.get("case", ""))
    print(f"  {'case':<28}" + "".join(f"{name:<22}" for name in names))
    for trace in traces:
        feedback = {a.name: a for a in trace.info.assessments if a.name in names}
        values = [feedback[name].value if name in feedback else None for name in names]
        print(f"  {trace.info.tags.get('case', '?'):<28}" + "".join(f"{MARK[value]:<22}" for value in values))
        if verbose and not all(values):
            print(f"      reply: {_text(trace.info.response_preview).replace(chr(10), chr(10) + ' ' * 13)}")
            for name, value in zip(names, values):
                if value is not True and name in feedback:
                    for line in (feedback[name].rationale or "").splitlines():
                        print(f"      {name}: {line}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="evaluate", description="Grade a version of the refund-reply skill.")
    parser.add_argument("skill", nargs="?", default="yours", choices=["yours", "baseline"])
    parser.add_argument("--note", default="", help="what you changed, shown in the run's name")
    parser.add_argument("--runs", type=int, default=1, help="how many times to run the six cases")
    parser.add_argument("-v", "--verbose", action="store_true", help="show the reply and reasons of failing cases")
    args = parser.parse_args()

    mlflow.set_tracking_uri(config.TRACKING_URI)
    mlflow.set_experiment(config.EXPERIMENT)
    name = f"refund-reply {args.skill}" + (f": {args.note}" if args.note else "")
    for attempt in range(1, args.runs + 1):
        with mlflow.start_run(run_name=name) as run:
            mlflow.log_params({"skill": "refund-reply", "skill_version": args.skill, "model": config.MODEL})
            mlflow.set_tag("note", args.note)
            mlflow.log_text(skill_text(args.skill), "SKILL.md")
            result = mlflow.genai.evaluate(data=CASES, predict_fn=reply_with(args.skill), scorers=SCORERS)
            print(f"\n{name}  (run {attempt} of {args.runs}, {run.info.run_id})")
            show_cases(run.info.run_id, args.verbose)
            for metric, value in sorted(result.metrics.items()):
                print(f"  {metric:<32}{value:.2f}")
    print(f"\nOpen {config.TRACKING_URI}, experiment '{config.EXPERIMENT}', and compare the runs.")


if __name__ == "__main__":
    main()
