"""Demo customers offered in the UI, copied from data/tau_retail/db.json."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DemoOrder:
    order_id: str
    items: tuple[str, ...]
    more: int = 0


@dataclass(frozen=True)
class DemoCustomer:
    name: str
    email: str
    zip: str
    pending: DemoOrder
    delivered: DemoOrder


DEMO_CUSTOMERS = (
    DemoCustomer(
        name="Sofia Rossi",
        email="sofia.rossi2645@example.com",
        zip="78784",
        pending=DemoOrder("#W5918442", ("Perfume", "Skateboard"), more=2),
        delivered=DemoOrder("#W8535951", ("Vacuum Cleaner",)),
    ),
    DemoCustomer(
        name="Juan Nguyen",
        email="juan.nguyen7877@example.com",
        zip="85099",
        pending=DemoOrder("#W9537685", ("Mechanical Keyboard",)),
        delivered=DemoOrder("#W2430890", ("Hiking Boots", "Smart Watch")),
    ),
    DemoCustomer(
        name="Harper Ito",
        email="harper.ito2682@example.com",
        zip="80256",
        pending=DemoOrder("#W1941216", ("Running Shoes",)),
        delivered=DemoOrder("#W5673917", ("Cycling Helmet", "Tablet")),
    ),
)
