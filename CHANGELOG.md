# Changelog

## 0.1.0 - Initial scaffold
- Added `main.py`, `gui.py`, `db.py`, `utils.py`, `reports.py`
- Added `README.md`, `developer_guide.md`, `requirements.txt`, and sample data
- Implemented core features: add borrowing, search, filter, mark-return, reports, CSV export

## 0.1.1 - UI Improvements (2025-12-02)
- Reworked borrow modal layout: Time → Borrow Date → Return Date ordering.
- Replaced 24-hour free-text time with a 12-hour picker (hour/minute + AM/PM).
- Prefill and save logic updated to convert between 12h UI and 24h storage.
- Improved modal spacing, responsive inputs, and emphasized Save button.
