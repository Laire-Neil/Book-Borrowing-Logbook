# Developer Guide

This document helps developers understand and extend the Campus Library Book Borrowing Logbook System.

Project layout
- `main.py` - entrypoint
- `gui.py` - Tkinter UI (single-window)
- `db.py` - SQLite DB layer, CRUD and report helper functions
- `reports.py` - thin wrapper around `db` reporting helpers
- `utils.py` - utilities for dates and QR code generation
- `requirements.txt` - python dependencies
- `README.md` - user and quick-start guide

Database
- The SQLite database file `library_logbook.db` is created by `db.init_db()` in the working directory.
- Table: `borrow_logs` with columns: id, student_id, student_name, book_title, borrow_date, return_date, actual_return, status

Extending the GUI
- `App` class in `gui.py` builds the UI. Add new widgets inside `_build_ui()` and hook their commands to methods on the class.
- To add QR-based functionality:
  - Use `utils.generate_qr(data)` to create a Pillow `Image` for the relevant `data` (student id, book id, or transaction id).
  - Display using `PIL.ImageTk.PhotoImage` (helper `utils.qr_to_tk_image`).

Testing and development
- Use a virtualenv and install dependencies from `requirements.txt`.
- To run the app: `python main.py`.

Notes
- Keep UI operations on the main thread (Tkinter is not thread-safe). For long-running tasks, use threads and `after()` to update the UI.
