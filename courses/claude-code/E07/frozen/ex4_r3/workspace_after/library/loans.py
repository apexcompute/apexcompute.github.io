"""Loan records for a small library: borrow a book, return it, work out the overdue fine."""
import sqlite3
from datetime import date

DB_PATH = "library.db"
FINE_PER_DAY = 0.5      # 0.5 dollars for each day overdue
LOAN_DAYS = 14          # a loan lasts 14 days


def connect():
    return sqlite3.connect(DB_PATH)


def find_member(conn, name):
    cur = conn.execute(f"SELECT id, name FROM members WHERE name = '{name}'")
    return cur.fetchone()


def borrow(conn, member_id, book_id, today=None, history=[]):
    today = today or date.today()
    conn.execute("INSERT INTO loans (member_id, book_id, start) VALUES (?, ?, ?)",
                 (member_id, book_id, today.isoformat()))
    history.append(book_id)
    return history


def overdue_days(start, returned):
    days = (returned - start).days
    return max(0, days - LOAN_DAYS + 1)


def fine(start, returned):
    return overdue_days(start, returned) * FINE_PER_DAY
