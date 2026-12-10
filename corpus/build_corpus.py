import os
from pathlib import Path

import psycopg

from retail.db import load_db

POLICY_PATH = Path(__file__).parent.parent / "data/tau_retail/policy.md"


def policy_sections() -> list[tuple[str, str]]:
    """Split policy.md into (title, body) by '## ' headings."""
    sections = []
    title, lines = "Overview", []
    for line in POLICY_PATH.read_text().splitlines():
        if line.startswith("## "):
            if "".join(lines).strip():
                sections.append((title, "\n".join(lines).strip()))
            title, lines = line[3:].strip(), []
        elif not line.startswith("# "):
            lines.append(line)
    if "".join(lines).strip():
        sections.append((title, "\n".join(lines).strip()))
    return sections


def catalog_docs() -> list[tuple[str, str]]:
    """One document per product: variants with options, price and availability."""
    docs = []
    for product in load_db().products.values():
        variant_lines = []
        for v in product.variants.values():
            options = ", ".join(f"{k}: {val}" for k, val in v.options.items())
            status = "in stock" if v.available else "out of stock"
            variant_lines.append(f"- {options} — ${v.price:.2f} ({status})")
        body = f"{product.name} is available in these variants:\n" + \
            "\n".join(variant_lines)
        docs.append((product.name, body))
    return docs


def save(kind: str, docs: list[tuple[str, str]]) -> None:
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("DELETE FROM documents WHERE kind = %s", (kind,))
        conn.cursor().executemany(
            "INSERT INTO documents (kind, title, body, source_section) VALUES (%s, %s, %s, %s)",
            [(kind, title, body, title if kind == "policy" else None)
             for title, body in docs],
        )


if __name__ == "__main__":
    policy = policy_sections()
    catalog = catalog_docs()
    save("policy", policy)
    save("catalog", catalog)
    print(f"policy: {len(policy)}, catalog: {len(catalog)}")
