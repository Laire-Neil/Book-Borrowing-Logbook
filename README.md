# Campus Library Book Borrowing Logbook System

Desktop Tkinter application for managing library borrow/return transactions.

Requirements
- Python 3.x
- `qrcode` and `Pillow` (see `requirements.txt`)

Quick start

1. Create a virtualenv and install requirements:

```powershell
python -m venv venv; .\venv\Scripts\Activate.ps1; pip install -r requirements.txt
```

2. Run the app:

```powershell
python main.py
```

Features
- Add borrowing transaction (Student ID, Name, Book Title, Borrow Date, Return Date)
- Auto-set return date = borrow date + 7 days (editable)
- Search and filter transactions
- Mark as returned (stores actual return timestamp)
- Simple reports and CSV export
- QR code utilities prepared for future expansion

Developer Guide
- `main.py` – application entrypoint
- `gui.py` – Tkinter UI and interactions
- `db.py` – SQLite DB layer and report helpers
- `utils.py` – date helpers and QR generation utilities

Database
- SQLite DB file `library_logbook.db` is created automatically in working directory.
