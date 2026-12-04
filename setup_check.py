"""Confirm the interpreter and SQLite used by this project."""

import sqlite3
import sys

print(f"Python: {sys.version.split()[0]}")
print(f"Interpreter: {sys.executable}")
print(f"Virtual environment: {sys.prefix != sys.base_prefix}")
print(f"SQLite: {sqlite3.sqlite_version}")
