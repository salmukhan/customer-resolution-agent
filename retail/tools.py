"""Toolkit for the retail domain."""

import json
from typing import List

from retail.models import (
    GiftCard, Order, OrderPayment, PaymentMethod, Product,
    RetailDB, User, UserAddress, Variant,
)

def _get_order(db: RetailDB, order_id: str) -> Order:
    """Get the order from the database.

    Args:
        order_id: The order id, such as '#W0000000'. Be careful there is a '#' symbol at the beginning of the order id.

    Returns:
        The order.

    Raises:
        ValueError: If the order is not found.
    """
    if order_id not in db.orders:
        raise ValueError("Order not found")
    return db.orders[order_id]

def _get_user(db: RetailDB, user_id: str) -> User:
    """Get the user from the database.

    Args:
        user_id: The user id, such as 'sara_doe_496'.

    Returns:
        The user.

    Raises:
        ValueError: If the user is not found.
    """
    if user_id not in db.users:
        raise ValueError("User not found")
    return db.users[user_id]

def _get_product(db: RetailDB, product_id: str) -> Product:
    """Get the product from the database.

    Args:
        product_id: The product id, such as '6086499569'. Be careful the product id is different from the item id.

    Returns:
        The product.

    Raises:
        ValueError: If the product is not found.
    """
    if product_id not in db.products:
        raise ValueError("Product not found")
    return db.products[product_id]

def _get_item(db: RetailDB, item_id: str) -> Variant:
    """Get the item from the database.

    Args:
        item_id: The item id, such as '6086499569'. Be careful the item id is different from the product id.

    Returns:
        The item.

    Raises:
        ValueError: If the item is not found.
    """
    for _, product in db.products.items():
        if item_id in product.variants:
            return product.variants[item_id]

    raise ValueError("Item not found")

def _get_variant(db: RetailDB, product_id: str, variant_id: str) -> Variant:
    """Get the variant from the database.

    Args:
        product_id: The product id, such as '6086499569'. Be careful the product id is different from the item id.
        variant_id: The variant id, such as '1008292230'.

    Returns:
        The variant.

    Raises:
        ValueError: If the variant is not found.
    """
    product = _get_product(db, product_id)
    if variant_id not in product.variants:
        raise ValueError("Variant not found")
    return product.variants[variant_id]

def _get_payment_method(
    db: RetailDB, user_id: str, payment_method_id: str
) -> PaymentMethod:
    """Get the payment method from the database.

    Args:
        payment_method_id: The payment method id, such as 'gift_card_0000000' or 'credit_card_0000000'.

    Returns:
        The payment method.

    Raises:
        ValueError: If the payment method is not found.
    """
    user = _get_user(db, user_id)
    if payment_method_id not in user.payment_methods:
        raise ValueError("Payment method not found")
    return user.payment_methods[payment_method_id]

def _is_pending_order(order: Order) -> bool:
    """Check if the order is pending. This is not a strict check, and not meant to be used for modify_items in pending orders.

    Args:
        order: The order.
    """
    return "pending" in order.status

def calculate(db: RetailDB, expression: str) -> str:
    """Calculate the result of a mathematical expression.

    Args:
        expression: The mathematical expression to calculate, such as '2 + 2'. The expression can contain numbers, operators (+, -, *, /), parentheses, and spaces.
    """
    if not all(char in "0123456789+-*/(). " for char in expression):
        raise ValueError("Invalid characters in expression")
    return str(round(float(eval(expression, {"__builtins__": None}, {})), 2))


def transfer_to_human_agents(db: RetailDB, summary: str) -> str:
    """Transfer the user to a human agent, with a summary of the user's issue.

    Only transfer if
     - the user explicitly asks for a human agent
     - given the policy and the available tools, you cannot solve the user's issue.

    Args:
        summary: A summary of the user's issue.
    """
    return "Transfer successful"

def find_user_id_by_email(db: RetailDB, email: str) -> str:
    """Find user id by email.

    Args:
        email: The email of the user, such as 'something@example.com'.
    """
    for user_id, user in db.users.items():
        if user.email.casefold() == email.casefold():
            return user_id
    raise ValueError("User not found")


def find_user_id_by_name_zip(db: RetailDB, first_name: str, last_name: str, zip: str) -> str:
    """Find user id by first name, last name, and zip code.

    Args:
        first_name: The first name of the customer, such as 'John'.
        last_name: The last name of the customer, such as 'Doe'.
        zip: The zip code of the customer, such as '12345'.
    """
    for user_id, user in db.users.items():
        if (
            user.name.first_name.casefold() == first_name.casefold()
            and user.name.last_name.casefold() == last_name.casefold()
            and user.address.zip == zip
        ):
            return user_id
    raise ValueError("User not found")


def get_order_details(db: RetailDB, order_id: str) -> Order:
    """Get the status and details of an order.

    Args:
        order_id: The order id, such as '#W0000000'. Be careful there is a '#' symbol at the beginning of the order id.
    """
    return _get_order(db, order_id)


def get_product_details(db: RetailDB, product_id: str) -> Product:
    """Get the inventory details of a product.

    Args:
        product_id: The product id, such as '6086499569'. Be careful the product id is different from the item id.
    """
    return _get_product(db, product_id)


def get_item_details(db: RetailDB, item_id: str) -> Variant:
    """Get the inventory details of an item.

    Args:
        item_id: The item id, such as '6086499569'. Be careful the item id is different from the product id.
    """
    return _get_item(db, item_id)


def get_user_details(db: RetailDB, user_id: str) -> User:
    """Get the details of a user, including their orders.

    Args:
        user_id: The user id, such as 'sara_doe_496'.
    """
    return _get_user(db, user_id)


def list_all_product_types(db: RetailDB) -> str:
    """List the name and product id of all product types.

    Each product type has a variety of different items with unique item ids and options.
    """
    product_dict = {p.name: p.product_id for p in db.products.values()}
    return json.dumps(product_dict, sort_keys=True)



# --- WRITE (7) ---

def cancel_pending_order(db: RetailDB, order_id: str, reason: str) -> Order:
    """Cancel a pending order. If the order is already processed or delivered,
    it cannot be cancelled. The agent needs to explain the cancellation detail
    and ask for explicit user confirmation (yes/no) to proceed. If the user confirms,
    the order status will be changed to 'cancelled' and the payment will be refunded.
    The refund will be added to the user's gift card balance immediately if the payment
    was made using a gift card, otherwise the refund would take 5-7 business days to process.
    The function returns the order details after the cancellation.

    Args:
        order_id: The order id, such as '#W0000000'. Be careful there is a '#' symbol at the beginning of the order id.
        reason: The reason for cancellation, which should be either 'no longer needed' or 'ordered by mistake'.
    """
    order = _get_order(db, order_id)
    if order.status != "pending":
        raise ValueError("Non-pending order cannot be cancelled")

    if reason not in {"no longer needed", "ordered by mistake"}:
        raise ValueError("Invalid reason")

    refunds = []
    for payment in order.payment_history:
        payment_id = payment.payment_method_id
        refund = OrderPayment(
            transaction_type="refund",
            amount=payment.amount,
            payment_method_id=payment_id,
        )
        refunds.append(refund)
        user = _get_user(db, order.user_id)
        payment_method = _get_payment_method(db, user.user_id, payment_id)
        if isinstance(payment_method, GiftCard):
            payment_method.balance += payment.amount
            payment_method.balance = round(payment_method.balance, 2)

    order.status = "cancelled"
    order.cancel_reason = reason
    order.payment_history.extend(refunds)
    return order


def exchange_delivered_order_items(
    db: RetailDB,
    order_id: str,
    item_ids: List[str],
    new_item_ids: List[str],
    payment_method_id: str,
) -> Order:
    """Exchange items in a delivered order to new items of the same product type.
    For a delivered order, return or exchange can be only done once by the agent.
    The agent needs to explain the exchange detail and ask for explicit user confirmation (yes/no) to proceed.

    Args:
        order_id: The order id, such as '#W0000000'. Be careful there is a '#' symbol at the beginning of the order id.
        item_ids: The item ids to be exchanged, each such as '1008292230'. There could be duplicate items in the list.
        new_item_ids: The item ids to be exchanged for, each such as '1008292230'.
                     There could be duplicate items in the list. Each new item id should match the item id
                     in the same position and be of the same product.
        payment_method_id: The payment method id to pay or receive refund for the item price difference,
                         such as 'gift_card_0000000' or 'credit_card_0000000'. These can be looked up
                         from the user or order details.
    """
    order = _get_order(db, order_id)
    if order.status != "delivered":
        raise ValueError("Non-delivered order cannot be exchanged")

    all_item_ids = [item.item_id for item in order.items]
    for item_id in item_ids:
        if item_ids.count(item_id) > all_item_ids.count(item_id):
            raise ValueError(f"Number of {item_id} not found.")

    if len(item_ids) != len(new_item_ids):
        raise ValueError("The number of items to be exchanged should match.")

    diff_price = 0
    for item_id, new_item_id in zip(item_ids, new_item_ids):
        item = next((item for item in order.items if item.item_id == item_id), None)
        if item is None:
            raise ValueError(f"Item {item_id} not found")
        product_id = item.product_id
        variant = _get_variant(db, product_id, new_item_id)
        if not variant.available:
            raise ValueError(f"New item {new_item_id} not found or available")

        old_price = item.price
        new_price = variant.price
        diff_price += new_price - old_price

    diff_price = round(diff_price, 2)

    payment_method = _get_payment_method(db, order.user_id, payment_method_id)

    if isinstance(payment_method, GiftCard) and payment_method.balance < diff_price:
        raise ValueError(
            "Insufficient gift card balance to pay for the price difference"
        )

    order.status = "exchange requested"
    order.exchange_items = sorted(item_ids)
    order.exchange_new_items = sorted(new_item_ids)
    order.exchange_payment_method_id = payment_method_id
    order.exchange_price_difference = diff_price
    return order


def modify_pending_order_address(
    db: RetailDB,
    order_id: str,
    address1: str,
    address2: str,
    city: str,
    state: str,
    country: str,
    zip: str,
) -> Order:
    """Modify the shipping address of a pending order. The agent needs to explain the modification detail and ask for explicit user confirmation (yes/no) to proceed.

    Args:
        order_id: The order id, such as '#W0000000'. Be careful there is a '#' symbol at the beginning of the order id.
        address1: The first line of the address, such as '123 Main St'.
        address2: The second line of the address, such as 'Apt 1' or ''.
        city: The city, such as 'San Francisco'.
        state: The state, such as 'CA'.
        country: The country, such as 'USA'.
        zip: The zip code, such as '12345'.
    """
    order = _get_order(db, order_id)
    if not _is_pending_order(order):
        raise ValueError("Non-pending order cannot be modified")

    order.address = UserAddress(
        address1=address1,
        address2=address2,
        city=city,
        state=state,
        country=country,
        zip=zip,
    )
    return order


def modify_pending_order_items(
    db: RetailDB,
    order_id: str,
    item_ids: List[str],
    new_item_ids: List[str],
    payment_method_id: str,
) -> Order:
    """Modify items in a pending order to new items of the same product type. For a pending order, this function can only be called once. The agent needs to explain the exchange detail and ask for explicit user confirmation (yes/no) to proceed.

    Args:
        order_id: The order id, such as '#W0000000'. Be careful there is a '#' symbol at the beginning of the order id.
        item_ids: The item ids to be modified, each such as '1008292230'. There could be duplicate items in the list.
        new_item_ids: The item ids to be modified for, each such as '1008292230'. There could be duplicate items in the list. Each new item id should match the item id in the same position and be of the same product.
        payment_method_id: The payment method id to pay or receive refund for the item price difference, such as 'gift_card_0000000' or 'credit_card_0000000'. These can be looked up from the user or order details.
    """
    order = _get_order(db, order_id)
    if order.status != "pending":
        raise ValueError("Non-pending order cannot be modified")

    all_item_ids = [item.item_id for item in order.items]
    for item_id in item_ids:
        if item_ids.count(item_id) > all_item_ids.count(item_id):
            raise ValueError(f"{item_id} not found")

    if len(item_ids) != len(new_item_ids):
        raise ValueError("The number of items to be exchanged should match")

    diff_price = 0
    for item_id, new_item_id in zip(item_ids, new_item_ids):
        if item_id == new_item_id:
            raise ValueError(
                "The new item id should be different from the old item id"
            )
        item = next((item for item in order.items if item.item_id == item_id), None)
        if item is None:
            raise ValueError(f"Item {item_id} not found")
        product_id = item.product_id
        variant = _get_variant(db, product_id, new_item_id)
        if not variant.available:
            raise ValueError(f"New item {new_item_id} not found or available")

        old_price = item.price
        new_price = variant.price
        diff_price += new_price - old_price

    payment_method = _get_payment_method(db, order.user_id, payment_method_id)

    if isinstance(payment_method, GiftCard) and payment_method.balance < diff_price:
        raise ValueError("Insufficient gift card balance to pay for the new item")

    order.payment_history.append(
        OrderPayment(
            transaction_type="payment" if diff_price > 0 else "refund",
            amount=abs(diff_price),
            payment_method_id=payment_method_id,
        )
    )
    if isinstance(payment_method, GiftCard):
        payment_method.balance -= diff_price
        payment_method.balance = round(payment_method.balance, 2)

    # τ quirk kept 1:1: `variant` comes from the last iteration of the loop above
    for item_id, new_item_id in zip(item_ids, new_item_ids):
        item = next((item for item in order.items if item.item_id == item_id), None)
        if item is None:
            raise ValueError(f"Item {item_id} not found")
        item.item_id = new_item_id
        item.price = variant.price
        item.options = variant.options
    order.status = "pending (item modified)"
    return order


def modify_pending_order_payment(
    db: RetailDB,
    order_id: str,
    payment_method_id: str,
) -> Order:
    """Modify the payment method of a pending order. The agent needs to explain the modification detail and ask for explicit user confirmation (yes/no) to proceed.

    Args:
        order_id: The order id, such as '#W0000000'. Be careful there is a '#' symbol at the beginning of the order id.
        payment_method_id: The payment method id to pay or receive refund for the item price difference, such as 'gift_card_0000000' or 'credit_card_0000000'. These can be looked up from the user or order details.
    """
    order = _get_order(db, order_id)
    if not _is_pending_order(order):
        raise ValueError("Non-pending order cannot be modified")

    payment_method = _get_payment_method(db, order.user_id, payment_method_id)

    if (
        len(order.payment_history) != 1
        or order.payment_history[0].transaction_type != "payment"
    ):
        raise ValueError("There should be exactly one payment for a pending order")

    if order.payment_history[0].payment_method_id == payment_method_id:
        raise ValueError(
            "The new payment method should be different from the current one"
        )

    amount = order.payment_history[0].amount

    if isinstance(payment_method, GiftCard) and payment_method.balance < amount:
        raise ValueError("Insufficient gift card balance to pay for the order")

    order.payment_history.extend(
        [
            OrderPayment(
                transaction_type="payment",
                amount=amount,
                payment_method_id=payment_method_id,
            ),
            OrderPayment(
                transaction_type="refund",
                amount=amount,
                payment_method_id=order.payment_history[0].payment_method_id,
            ),
        ]
    )

    if isinstance(payment_method, GiftCard):
        payment_method.balance -= amount
        payment_method.balance = round(payment_method.balance, 2)

    old_payment_method = _get_payment_method(
        db, order.user_id, order.payment_history[0].payment_method_id
    )
    if isinstance(old_payment_method, GiftCard):
        old_payment_method.balance += amount
        old_payment_method.balance = round(old_payment_method.balance, 2)

    return order


def modify_user_address(
    db: RetailDB,
    user_id: str,
    address1: str,
    address2: str,
    city: str,
    state: str,
    country: str,
    zip: str,
) -> User:
    """Modify the default address of a user. The agent needs to explain the modification detail and ask for explicit user confirmation (yes/no) to proceed.

    Args:
        user_id: The user id, such as 'sara_doe_496'.
        address1: The first line of the address, such as '123 Main St'.
        address2: The second line of the address, such as 'Apt 1' or ''.
        city: The city, such as 'San Francisco'.
        state: The state, such as 'CA'.
        country: The country, such as 'USA'.
        zip: The zip code, such as '12345'.
    """
    user = _get_user(db, user_id)
    user.address = UserAddress(
        address1=address1,
        address2=address2,
        city=city,
        state=state,
        country=country,
        zip=zip,
    )
    return user


def return_delivered_order_items(
    db: RetailDB,
    order_id: str,
    item_ids: List[str],
    payment_method_id: str,
) -> Order:
    """Return some items of a delivered order.
    The order status will be changed to 'return requested'.
    The agent needs to explain the return detail and ask for explicit user confirmation (yes/no) to proceed.
    The user will receive follow-up email for how and where to return the item.

    Args:
        order_id: The order id, such as '#W0000000'. Be careful there is a '#' symbol at the beginning of the order id.
        item_ids: The item ids to be returned, each such as '1008292230'. There could be duplicate items in the list.
        payment_method_id: The payment method id to pay or receive refund for the item price difference, such as 'gift_card_0000000' or 'credit_card_0000000'.
                         These can be looked up from the user or order details.
    """
    order = _get_order(db, order_id)
    if order.status != "delivered":
        raise ValueError("Non-delivered order cannot be returned")

    user = _get_user(db, order.user_id)
    payment_method = _get_payment_method(db, user.user_id, payment_method_id)

    if (
        not isinstance(payment_method, GiftCard)
        and payment_method_id != order.payment_history[0].payment_method_id
    ):
        raise ValueError("Payment method should be the original payment method")

    all_item_ids = [item.item_id for item in order.items]
    for item_id in item_ids:
        if item_ids.count(item_id) > all_item_ids.count(item_id):
            raise ValueError("Some item not found")

    order.status = "return requested"
    order.return_items = sorted(item_ids)
    order.return_payment_method_id = payment_method_id
    return order


# --- registry ---

TOOLS = {
    f.__name__: f
    for f in [
        find_user_id_by_email, find_user_id_by_name_zip, get_order_details,
        get_product_details, get_item_details, get_user_details, list_all_product_types,
        cancel_pending_order, exchange_delivered_order_items, modify_pending_order_address,
        modify_pending_order_items, modify_pending_order_payment, modify_user_address,
        return_delivered_order_items,
        calculate, transfer_to_human_agents,
    ]
}

WRITE_TOOLS = {
    "cancel_pending_order", "exchange_delivered_order_items",
    "modify_pending_order_address", "modify_pending_order_items",
    "modify_pending_order_payment", "modify_user_address",
    "return_delivered_order_items",
}