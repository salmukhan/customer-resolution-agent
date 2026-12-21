import hashlib
import json
from pathlib import Path

from retail.models import RetailDB

DB_PATH = Path(__file__).parent.parent / "data/tau_retail/db.json"


def load_db() -> RetailDB:
    return RetailDB.model_validate_json(DB_PATH.read_text())


def db_hash(db: RetailDB) -> str:
    db_dict = db.model_dump(mode="json")
    db_str = json.dumps(db_dict, sort_keys=True)
    return hashlib.sha256(db_str.encode()).hexdigest()
