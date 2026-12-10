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


if __name__ == "__main__":
    base = load_db()
    print(base.get_statistics())

    assert db_hash(base) == db_hash(load_db()), "hash differs between loads"

    base_hash = db_hash(base)
    db_copy = base.model_copy(deep=True)
    first = next(iter(db_copy.orders))
    db_copy.orders[first].status = "cancelled"

    assert db_hash(base) == base_hash, "original changed"
    assert db_hash(db_copy) != base_hash, "copy did not change"
    print("OK:", base_hash[:12])
