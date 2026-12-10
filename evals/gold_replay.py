from evals.tasks import load_tasks
from retail.db import db_hash, load_db
from retail.tools import TOOLS

base = load_db()
base_hash = db_hash(base)
tasks = load_tasks("train")
errors = []
changed = 0

for task in tasks:
    db = base.model_copy(deep=True)
    for action in task["evaluation_criteria"]["actions"]:
        action_name = action["name"]
        tool = TOOLS[action_name]
        try:
            tool(db, **action["arguments"])
        except ValueError as e:
            errors.append((task["id"], action_name, str(e)))
    if db_hash(db) != base_hash:
        changed += 1

print(
    f"replayed OK: {len(tasks) - len(errors)}/{len(tasks)}, DB changed: {changed}")
for f in errors:
    print(f)
print(f"replayed: {len(tasks) - len(errors)}/{len(tasks)}")
