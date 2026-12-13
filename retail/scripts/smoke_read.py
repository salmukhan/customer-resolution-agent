from retail.db import load_db
from retail.tools import (
    calculate,
    find_user_id_by_name_zip,
    get_order_details,
    get_product_details,
    get_user_details,
)

db = load_db()
user_id = find_user_id_by_name_zip(db, "Yusuf", "Rossi", "19122")
print(user_id, "#W2378156" in get_user_details(db, user_id).orders)
print(get_order_details(db, "#W2378156").status)
product = get_product_details(db, "1656367028")
print(product.name, len(product.variants))
print(calculate(db, "2 + 2 * 3"))
try:
    get_order_details(db, "#nope")
except ValueError as e:
    print("expected:", e)
