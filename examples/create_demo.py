"""Create a fresh synthetic database. Never overwrites an existing file."""
import argparse
import sqlite3
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("path", type=Path)
args = parser.parse_args()
with args.path.open("xb"):
    pass
with sqlite3.connect(args.path) as conn:
    conn.executescript("""
        CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), status TEXT);
        CREATE TABLE customers(id INTEGER PRIMARY KEY);
        INSERT INTO customers VALUES (1), (2);
        INSERT INTO orders VALUES (1, 1, 'processing'), (2, 99, 'shipped');
        CREATE INDEX orders_customer ON orders(customer_id);
        CREATE INDEX orders_customer_copy ON orders(customer_id);
    """)
print(args.path)
