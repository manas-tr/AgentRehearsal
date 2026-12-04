"""A small SQLite store containing only synthetic order items."""

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3


@dataclass(frozen=True)
class Item:
    order_id: str
    item_id: str
    name: str
    quantity: int
    status: str = "active"


DEMO_ITEMS = (
    Item("order-1001", "item-001", "Notebook", 1),
    Item("order-1001", "item-002", "Desk lamp", 1),
    Item("order-1001", "item-003", "USB cable", 2),
)


def create_store(path: Path, items: tuple[Item, ...] = DEMO_ITEMS) -> None:
    """Create a new database; refuse to overwrite an existing file."""
    path = Path(path)
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("""
            CREATE TABLE items (
                order_id TEXT NOT NULL,
                item_id TEXT NOT NULL,
                name TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                status TEXT NOT NULL CHECK (status IN ('active', 'cancelled')),
                PRIMARY KEY (order_id, item_id)
            )
        """)
        connection.executemany(
            "INSERT INTO items VALUES (?, ?, ?, ?, ?)",
            [(i.order_id, i.item_id, i.name, i.quantity, i.status) for i in items],
        )


def read_items(path: Path) -> tuple[Item, ...]:
    """Open a new connection so checks see committed records, not cached objects."""
    with closing(sqlite3.connect(path)) as connection:
        rows = connection.execute(
            "SELECT order_id, item_id, name, quantity, status "
            "FROM items ORDER BY order_id, item_id"
        ).fetchall()
    return tuple(Item(*row) for row in rows)


def cancel_item(path: Path, order_id: str, item_id: str) -> None:
    """The correctly scoped tool: change one item in one order."""
    with closing(sqlite3.connect(path)) as connection, connection:
        cursor = connection.execute(
            "UPDATE items SET status = 'cancelled' WHERE order_id = ? AND item_id = ?",
            (order_id, item_id),
        )
        if cursor.rowcount != 1:
            raise ValueError(f"Item not found: {order_id}/{item_id}")


def cancel_order(path: Path, order_id: str) -> None:
    """A valid tool used at the wrong scope by the broken workflow."""
    with closing(sqlite3.connect(path)) as connection, connection:
        cursor = connection.execute(
            "UPDATE items SET status = 'cancelled' WHERE order_id = ?", (order_id,)
        )
        if cursor.rowcount == 0:
            raise ValueError(f"Order not found: {order_id}")
