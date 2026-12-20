import json
import os
from pathlib import Path
from typing import Literal

DATA = Path(__file__).parent.parent / "data/tau_retail"


def load_tasks(split: Literal["train", "test"]) -> list[dict]:
    if split == "test" and os.getenv("ALLOW_TEST") != "1":
        raise RuntimeError("Test split is locked. Set ALLOW_TEST=1 for the final evaluation.")
    ids = set(json.loads((DATA / "split_tasks.json").read_text())[split])
    tasks = json.loads((DATA / "tasks.json").read_text())
    return [t for t in tasks if t["id"] in ids]
