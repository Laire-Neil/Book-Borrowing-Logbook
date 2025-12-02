"""Database layer using SQLite3 for borrow_logs table."""
import sqlite3
from sqlite3 import Connection
from datetime import datetime, date
import csv
from typing import List, Optional, Tuple

DB_PATH = 'library_logbook.db'


def get_connection() -> Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS borrow_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT,
            student_name TEXT,
            book_title TEXT,
            borrow_date TEXT,
            return_date TEXT,
            actual_return TEXT,
            status TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def add_transaction(student_id: str, student_name: str, book_title: str, borrow_date: str, return_date: str) -> int:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO borrow_logs (student_id, student_name, book_title, borrow_date, return_date, actual_return, status)
        VALUES (?, ?, ?, ?, ?, NULL, 'BORROWED')
        """,
        (student_id, student_name, book_title, borrow_date, return_date),
    )
    conn.commit()
    rowid = cur.lastrowid
    conn.close()
    return rowid


def get_transactions(student_id: Optional[str] = None, student_name: Optional[str] = None,
                     book_title: Optional[str] = None, status: Optional[str] = None) -> List[sqlite3.Row]:
    conn = get_connection()
    cur = conn.cursor()
    query = "SELECT * FROM borrow_logs WHERE 1=1"
    params: List[str] = []
    if student_id:
        query += " AND student_id LIKE ?"
        params.append(f"%{student_id}%")
    if student_name:
        query += " AND student_name LIKE ?"
        params.append(f"%{student_name}%")
    if book_title:
        query += " AND book_title LIKE ?"
        params.append(f"%{book_title}%")
    if status and status.upper() in ("BORROWED", "RETURNED"):
        query += " AND status = ?"
        params.append(status.upper())
    query += " ORDER BY borrow_date DESC, id DESC"
    cur.execute(query, params)
    rows = cur.fetchall()
    conn.close()
    return rows


def search_transactions(query_text: Optional[str] = None, status: Optional[str] = None) -> List[sqlite3.Row]:
    """Search across student_id, student_name, and book_title using OR matching."""
    conn = get_connection()
    cur = conn.cursor()
    query = "SELECT * FROM borrow_logs WHERE 1=1"
    params: List[str] = []
    if query_text:
        query += " AND (student_id LIKE ? OR student_name LIKE ? OR book_title LIKE ?)"
        like = f"%{query_text}%"
        params.extend([like, like, like])
    if status and status.upper() in ("BORROWED", "RETURNED"):
        query += " AND status = ?"
        params.append(status.upper())
    query += " ORDER BY borrow_date DESC, id DESC"
    cur.execute(query, params)
    rows = cur.fetchall()
    conn.close()
    return rows


def mark_returned(txn_id: int) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cur.execute("UPDATE borrow_logs SET status='RETURNED', actual_return=? WHERE id=? AND status='BORROWED'", (now, txn_id))
    updated = cur.rowcount
    conn.commit()
    conn.close()
    return updated > 0


def update_transaction(txn_id: int, student_id: str, student_name: str, book_title: str, borrow_date: str, return_date: str) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE borrow_logs
        SET student_id=?, student_name=?, book_title=?, borrow_date=?, return_date=?
        WHERE id=?
        """,
        (student_id, student_name, book_title, borrow_date, return_date, txn_id),
    )
    updated = cur.rowcount
    conn.commit()
    conn.close()
    return updated > 0


def delete_transaction(txn_id: int) -> bool:
    """Delete a transaction by id. Returns True if a row was deleted."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM borrow_logs WHERE id=?", (txn_id,))
    deleted = cur.rowcount
    conn.commit()
    conn.close()
    if deleted > 0:
        try:
            # Re-sequence IDs so there are no gaps after deletion
            resequence_ids()
        except Exception:
            # If resequence fails, ignore but keep delete result
            pass
    return deleted > 0


def resequence_ids():
    """Recreate the `borrow_logs` table to compact/renumber IDs sequentially.

    This creates a new table, inserts rows ordered by the old `id` so new
    ids are assigned starting at 1, then replaces the old table. This keeps
    external calling code unchanged while removing gaps after deletions.
    """
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("PRAGMA foreign_keys=OFF;")
        cur.execute("BEGIN TRANSACTION;")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS borrow_logs_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT,
                student_name TEXT,
                book_title TEXT,
                borrow_date TEXT,
                return_date TEXT,
                actual_return TEXT,
                status TEXT
            )
            """
        )
        cur.execute(
            """
            INSERT INTO borrow_logs_new (student_id, student_name, book_title, borrow_date, return_date, actual_return, status)
            SELECT student_id, student_name, book_title, borrow_date, return_date, actual_return, status
            FROM borrow_logs
            ORDER BY id
            """
        )
        cur.execute("DROP TABLE borrow_logs")
        cur.execute("ALTER TABLE borrow_logs_new RENAME TO borrow_logs")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        try:
            cur.execute("PRAGMA foreign_keys=ON;")
        except Exception:
            pass
        conn.close()


def export_to_csv(rows: List[sqlite3.Row], filepath: str):
    if not rows:
        return
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(rows[0].keys())
        for r in rows:
            writer.writerow([r[k] for k in r.keys()])


def report_currently_borrowed() -> List[sqlite3.Row]:
    return get_transactions(status='BORROWED')


def report_overdue() -> List[sqlite3.Row]:
    rows = get_transactions(status='BORROWED')
    overdue = []
    today = datetime.today().date()
    for r in rows:
        for r in rows:
            rd = r['return_date'] or ''
            # support return_date storing just date or date and time
            date_part = rd.split()[0] if rd else ''
            try:
                ret = datetime.strptime(date_part, '%Y-%m-%d').date()
            except Exception:
                continue
            if ret < today:
                overdue.append(r)
    return overdue


def report_returned() -> List[sqlite3.Row]:
    return get_transactions(status='RETURNED')


def report_all() -> List[sqlite3.Row]:
    return get_transactions()


if __name__ == '__main__':
    init_db()
    print('Initialized DB at', DB_PATH)
