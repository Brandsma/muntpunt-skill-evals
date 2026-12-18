"""Settings from the environment, with a .env file in the working directory as a fallback.

Part of the lab: read it, do not change it.
"""

import os
from pathlib import Path

for line in Path(".env").read_text().splitlines() if Path(".env").exists() else []:
    if line.strip() and not line.lstrip().startswith("#") and "=" in line:
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))

BASE_URL = os.environ.get("SKILL_BASE_URL", "http://localhost:8080/v1")
API_KEY = os.environ.get("SKILL_API_KEY", "local")
MODEL = os.environ.get("SKILL_MODEL", "local")
TRACKING_URI = os.environ.setdefault("MLFLOW_TRACKING_URI", "http://127.0.0.1:5001")
EXPERIMENT = "refund-reply"

# The judge is the same model unless you point it elsewhere.
JUDGE_BASE_URL = os.environ.get("JUDGE_BASE_URL", BASE_URL)
JUDGE_API_KEY = os.environ.get("JUDGE_API_KEY", API_KEY)
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", MODEL)
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

# A room shares one model server. Two cases at a time per person keeps the queue fair, and a
# request may wait its turn for minutes before it times out.
os.environ.setdefault("MLFLOW_GENAI_EVAL_MAX_WORKERS", "2")
os.environ.setdefault("MLFLOW_GENAI_EVAL_MAX_SCORER_WORKERS", "2")
TIMEOUT = float(os.environ.get("SKILL_TIMEOUT", "600"))
