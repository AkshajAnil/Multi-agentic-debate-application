import json
from pathlib import Path
from typing import Any

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompts"


def load_prompt(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8")


def render_prompt(name: str, **values: Any) -> str:
    prepared = {
        key: json.dumps(value, indent=2) if isinstance(value, (dict, list)) else value
        for key, value in values.items()
    }
    return load_prompt(name).format(**prepared)
