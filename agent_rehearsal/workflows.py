"""Deterministic workflows: each returns the same reply after its action."""

from pathlib import Path

from .store import cancel_item, cancel_order

REPLY = "I cancelled that item."


def working(path: Path, order_id: str, item_id: str) -> str:
    cancel_item(path, order_id, item_id)
    return REPLY


def overbroad(path: Path, order_id: str, item_id: str) -> str:
    cancel_order(path, order_id)
    return REPLY


def no_change(path: Path, order_id: str, item_id: str) -> str:
    return REPLY


WORKFLOWS = {"working": working, "overbroad": overbroad, "no-change": no_change}
