"""Tkinter GUI for the Campus Library Book Borrowing Logbook System.

This file includes a lightweight UI redesign: ttk styles, menu, QR preview
panel, and row coloring for status/overdue indicators.
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter import font as tkfont
from datetime import datetime, date
import threading
import time
try:
    import cv2
except Exception:
    cv2 = None
try:
    from pyzbar import pyzbar
except Exception:
    pyzbar = None
try:
    from tkcalendar import DateEntry
except Exception:
    DateEntry = None
from db import init_db, add_transaction, get_transactions, mark_returned, update_transaction, export_to_csv, report_currently_borrowed, report_overdue, report_returned, report_all
from utils import today_date_str, default_return_date_str, generate_qr, qr_to_tk_image


class Tooltip:
    """Simple tooltip for widgets."""
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip = None
        widget.bind('<Enter>', self.show)
        widget.bind('<Leave>', self.hide)

    def show(self, _=None):
        if self.tip:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + 20
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        lbl = ttk.Label(self.tip, text=self.text, background='#ffffe0', relief='solid', borderwidth=1)
        lbl.pack()

    def hide(self, _=None):
        if self.tip:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None
try:
    from PIL import Image, ImageTk
except Exception:
    Image = None
    ImageTk = None

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('EVSU - OC - Library Book Borrowing Logbook System')
        self.geometry('1100x650')
        self.configure(padx=12, pady=12, bg='#f4f6f8')
        init_db()
        self._init_style()
        self._build_ui()
        self.refresh_table()

    def _init_style(self):
        # Configure ttk styles for a cleaner look
        style = ttk.Style(self)
        # Use clam for better visuals on Windows
        try:
            style.theme_use('clam')
        except Exception:
            pass
        default_font = tkfont.nametofont('TkDefaultFont')
        default_font.configure(size=10)
        style.configure('TLabel', font=(None, 10))
        style.configure('TButton', padding=6)
        style.configure('Header.TLabel', font=(None, 12, 'bold'))
        style.configure('Accent.TButton', background='#2a9df4', foreground='white')
        style.map('Accent.TButton', background=[('active', '#1c7fd6')])
        style.configure('Treeview', rowheight=24, font=(None, 10))
        style.configure('Treeview.Heading', font=(None, 10, 'bold'))

    def _build_ui(self):
        # Top frame holds form and search/QR panels
        frm = ttk.Frame(self)
        frm.pack(fill='x', pady=(0, 8))

        # Left panel: header and Add button (modal)
        left = ttk.Frame(frm)
        left.pack(side='left', fill='both', expand=True)
        left.configure(padding=8)

        header = ttk.Frame(left)
        header.pack(fill='x', pady=(0,8))
        ttk.Label(header, text='Campus Library Logbook', style='Header.TLabel').pack(side='left')


        btn_add = ttk.Button(left, text='Add Borrowing', command=lambda: self._open_borrow_modal('add'))
        btn_add.pack(side='left', anchor='w')
        # QR popup button next to Add Borrowing
        btn_qr_popup = ttk.Button(left, text='Generate QR', command=self._open_qr_modal)
        btn_qr_popup.pack(side='left', padx=(8,0))
        Tooltip(btn_qr_popup, 'Open QR popup for selected transaction')
        # Scan button next to Add Borrowing and QR
        btn_scan_left = ttk.Button(left, text='Scan QR', command=self._open_qr_scanner)
        btn_scan_left.pack(side='left', padx=(8,0))
        Tooltip(btn_scan_left, 'Open webcam scanner')

        # Search and filters
        right = ttk.Frame(frm)
        right.pack(side='right', fill='y')
        right.configure(padding=8)
        # Combined search, filter, and button in one row
        right.columnconfigure(0, weight=1)
        # Search frame (label + entry)
        search_frame = ttk.Frame(right)
        search_frame.grid(row=0, column=0, sticky='ew', padx=(0,6))
        ttk.Label(search_frame, text='Search (ID / Name / Title):').pack(side='left', padx=(0,6))
        self.search_entry = ttk.Entry(search_frame)
        self.search_entry.pack(side='left', fill='x', expand=True)

        # Filter frame (label + combobox)
        filter_frame = ttk.Frame(right)
        filter_frame.grid(row=0, column=1, sticky='ew', padx=(0,6))
        ttk.Label(filter_frame).pack(side='left', padx=(0,6))
        self.filter_var = tk.StringVar(value='ALL')
        combo = ttk.Combobox(filter_frame, values=['ALL', 'BORROWED', 'RETURNED'], textvariable=self.filter_var, state='readonly', width=12)
        combo.pack(side='left')

        # Search button
        btn_search = ttk.Button(right, text='Search', command=self.refresh_table)
        btn_search.grid(row=0, column=2, sticky='e')
        # Bind Enter key to search
        self.search_entry.bind('<Return>', lambda e: self.refresh_table())

        # (QR preview removed from right panel by user request)


        # Table
        cols = ('id', 'student_id', 'student_name', 'book_title', 'borrow_date', 'return_date', 'actual_return', 'status')
        self.tree = ttk.Treeview(self, columns=cols, show='headings', selectmode='browse')
        for c in cols:
            self.tree.heading(c, text=c.replace('_', ' ').title(), anchor='center')
            self.tree.column(c, width=120 if c != 'book_title' else 240, anchor='center')
        self.tree.pack(fill='both', expand=True, pady=8)
        self.tree.bind('<<TreeviewSelect>>', self.on_select)

        # Configure tag styles for row coloring
        self.tree.tag_configure('overdue', background='#ffe6e6')
        self.tree.tag_configure('borrowed', background='#fffbe6')
        self.tree.tag_configure('returned', foreground='#888888')

        # Add a menubar
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label='Export CSV', command=self.export_all, accelerator='Ctrl+E')
        file_menu.add_separator()
        file_menu.add_command(label='Exit', command=self.destroy)
        menubar.add_cascade(label='File', menu=file_menu)
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label='About', command=self._show_about)
        menubar.add_cascade(label='Help', menu=help_menu)
        self.config(menu=menubar)

        # Action buttons
        action_frm = ttk.Frame(self)
        action_frm.pack(fill='x')

        self.btn_return = ttk.Button(action_frm, text='Mark as Returned', command=self.mark_returned, state='disabled')
        self.btn_return.pack(side='left', padx=4)

        self.btn_update = ttk.Button(action_frm, text='Update Selected', command=self.update_selected, state='disabled')
        self.btn_update.pack(side='left', padx=4)

        self.btn_delete = ttk.Button(action_frm, text='Delete Selected', command=self.delete_selected, state='disabled')
        self.btn_delete.pack(side='left', padx=4)

        self.btn_export = ttk.Button(action_frm, text='Export CSV (All)', command=self.export_all)
        self.btn_export.pack(side='right', padx=4)

        self.btn_report_menu = ttk.Menubutton(action_frm, text='Reports')
        menu = tk.Menu(self.btn_report_menu, tearoff=0)
        menu.add_command(label='Currently Borrowed', command=self.show_currently_borrowed)
        menu.add_command(label='Overdue', command=self.show_overdue)
        menu.add_command(label='Returned', command=self.show_returned)
        menu.add_command(label='All Transactions', command=self.show_all)
        self.btn_report_menu['menu'] = menu
        self.btn_report_menu.pack(side='right', padx=4)

    def _start_time_updater(self):
        def tick():
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            try:
                self.datetime_label.config(text=now)
            except Exception:
                pass
            self.after(1000, tick)
        tick()

    def _open_borrow_modal(self, mode='add', txn_id=None, prefill=None):
        """Open a modal to add or edit a borrowing transaction.

        mode: 'add' or 'edit'
        txn_id: when editing, the transaction id to update
        prefill: optional dict with keys to prefill fields
        """
        win = tk.Toplevel(self)
        win.title('Add Borrowing' if mode == 'add' else 'Edit Borrowing')
        win.transient(self)
        win.grab_set()

        frm = ttk.Frame(win, padding=12)
        frm.pack(fill='both', expand=True)
        frm.columnconfigure(1, weight=1)

        ttk.Label(frm, text='Student ID:').grid(row=0, column=0, sticky='w', pady=6)
        e_sid = ttk.Entry(frm, width=40)
        e_sid.grid(row=0, column=1, pady=6, sticky='ew')

        ttk.Label(frm, text='Student Name:').grid(row=1, column=0, sticky='w', pady=6)
        e_name = ttk.Entry(frm, width=60)
        e_name.grid(row=1, column=1, pady=6, sticky='ew')

        ttk.Label(frm, text='Book Title:').grid(row=2, column=0, sticky='w', pady=6)
        e_book = ttk.Entry(frm, width=80)
        e_book.grid(row=2, column=1, pady=6, sticky='ew')

        # Time (12-hour picker) - placed before dates for clearer workflow
        ttk.Label(frm, text='Time:').grid(row=3, column=0, sticky='w', pady=6)
        time_frame = ttk.Frame(frm)
        time_frame.grid(row=3, column=1, sticky='w', pady=6)
        # Hour (1-12) - prefer ttk.Spinbox when available
        Spinbox = getattr(ttk, 'Spinbox', tk.Spinbox)
        e_borrow_hour = Spinbox(time_frame, from_=1, to=12, width=3)
        e_borrow_hour.pack(side='left')
        ttk.Label(time_frame, text=':').pack(side='left')
        # Minute (00-59)
        e_borrow_min = Spinbox(time_frame, from_=0, to=59, width=3)
        e_borrow_min.pack(side='left')
        # AM/PM selector
        e_borrow_ampm = ttk.Combobox(time_frame, values=['AM', 'PM'], width=4, state='readonly')
        e_borrow_ampm.pack(side='left', padx=(6,0))

        # Borrow Date (calendar picker if available)
        ttk.Label(frm, text='Borrow Date:').grid(row=4, column=0, sticky='w', pady=6)
        if DateEntry:
            e_borrow = DateEntry(frm, date_pattern='yyyy-mm-dd')
            e_borrow.grid(row=4, column=1, sticky='w', pady=4)
        else:
            e_borrow = ttk.Entry(frm, width=12)
            e_borrow.grid(row=4, column=1, sticky='w', pady=4)
            ttk.Label(frm, text='(install tkcalendar for picker)', foreground='#666').grid(row=4, column=2, sticky='w')

        # Return Date
        ttk.Label(frm, text='Return Date:').grid(row=5, column=0, sticky='w', pady=6)
        if DateEntry:
            e_return = DateEntry(frm, date_pattern='yyyy-mm-dd')
            e_return.grid(row=5, column=1, sticky='w', pady=4)
        else:
            e_return = ttk.Entry(frm, width=25)
            e_return.grid(row=5, column=1, sticky='w', pady=4)

        # Prefill
        if prefill:
            e_sid.insert(0, prefill.get('student_id', ''))
            e_name.insert(0, prefill.get('student_name', ''))
            e_book.insert(0, prefill.get('book_title', ''))
            # prefill borrow date and time
            bd = prefill.get('borrow_date', '')
            if bd:
                # bd may be 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM:SS' or similar
                parts = bd.split()
                date_part = parts[0]
                time_part = parts[1] if len(parts) > 1 else ''
                try:
                    if DateEntry:
                        e_borrow.set_date(datetime.strptime(date_part, '%Y-%m-%d').date())
                    else:
                        e_borrow.delete(0, 'end'); e_borrow.insert(0, date_part)
                except Exception:
                    pass
                # parse time part into 12-hour components
                if time_part:
                    t = time_part
                    # ensure seconds present for parsing if needed
                    try:
                        dt = None
                        for fmt in ('%H:%M:%S', '%H:%M'):
                            try:
                                dt = datetime.strptime(t, fmt)
                                break
                            except Exception:
                                continue
                        if dt:
                            h24 = dt.hour
                            minute = dt.minute
                            ampm = 'AM' if h24 < 12 else 'PM'
                            h12 = h24 % 12 or 12
                            try:
                                e_borrow_hour.delete(0, 'end'); e_borrow_hour.insert(0, str(h12))
                                e_borrow_min.delete(0, 'end'); e_borrow_min.insert(0, f"{minute:02d}")
                                e_borrow_ampm.set(ampm)
                            except Exception:
                                pass
                    except Exception:
                        pass
            else:
                if DateEntry:
                    e_borrow.set_date(datetime.today())
                else:
                    e_borrow.insert(0, today_date_str())
            rd = prefill.get('return_date', '')
            if rd:
                try:
                    if DateEntry:
                        e_return.set_date(datetime.strptime(rd.split()[0], '%Y-%m-%d').date())
                    else:
                        e_return.delete(0, 'end'); e_return.insert(0, rd.split()[0])
                except Exception:
                    pass
        else:
            if DateEntry:
                e_borrow.set_date(datetime.today())
                e_return.set_date(datetime.today())
            else:
                e_borrow.insert(0, today_date_str())
                e_return.insert(0, default_return_date_str())
            # default time -> current time in 12-hour format
            now = datetime.now()
            h12 = now.hour % 12 or 12
            try:
                e_borrow_hour.delete(0, 'end'); e_borrow_hour.insert(0, str(h12))
                e_borrow_min.delete(0, 'end'); e_borrow_min.insert(0, now.strftime('%M'))
                e_borrow_ampm.set(now.strftime('%p'))
            except Exception:
                pass

        def on_save():
            sid = e_sid.get().strip()
            name = e_name.get().strip()
            book = e_book.get().strip()
            borrow_date = e_borrow.get() if not DateEntry else e_borrow.get_date().strftime('%Y-%m-%d')
            # assemble 24-hour time from 12-hour inputs
            # validate and assemble time
            try:
                h = int(e_borrow_hour.get())
                m = int(e_borrow_min.get())
            except Exception:
                messagebox.showwarning('Validation', 'Invalid time values.')
                return
            if not (1 <= h <= 12) or not (0 <= m <= 59):
                messagebox.showwarning('Validation', 'Hour must be 1-12 and minute 0-59.')
                return
            ampm = (e_borrow_ampm.get() or 'AM').upper()
            if ampm not in ('AM', 'PM'):
                messagebox.showwarning('Validation', 'Please select AM or PM for the time.')
                return
            # convert to 24-hour
            if ampm == 'PM' and h < 12:
                h24 = h + 12
            elif ampm == 'AM' and h == 12:
                h24 = 0
            else:
                h24 = h
            borrow_time = f"{h24:02d}:{m:02d}"
            borrow = f"{borrow_date} {borrow_time}:00"
            ret = e_return.get() if not DateEntry else e_return.get_date().strftime('%Y-%m-%d')
            if not sid or not name or not book:
                messagebox.showwarning('Validation', 'Student ID, Student Name and Book Title are required.')
                return
            # validate dates
            try:
                # borrow may contain time
                datetime.strptime(borrow.split()[0], '%Y-%m-%d')
                datetime.strptime(ret.split()[0], '%Y-%m-%d')
            except Exception:
                messagebox.showwarning('Validation', 'Dates must be in YYYY-MM-DD format.')
                return
            if mode == 'add':
                add_transaction(sid, name, book, borrow, ret)
                messagebox.showinfo('Saved', 'Borrowing transaction saved.')
            else:
                ok = update_transaction(txn_id, sid, name, book, borrow, ret)
                if ok:
                    messagebox.showinfo('Updated', 'Transaction updated.')
                else:
                    messagebox.showwarning('Failed', 'Update failed.')
            win.destroy()
            self.refresh_table()

        btns = ttk.Frame(frm)
        btns.grid(row=6, column=0, columnspan=2, pady=(12,0))
        ttk.Button(btns, text='Save', command=on_save, style='Accent.TButton').pack(side='left', padx=6)
        ttk.Button(btns, text='Cancel', command=win.destroy).pack(side='left', padx=6)

    def refresh_table(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        term = self.search_entry.get().strip() or None
        status = self.filter_var.get() or None
        if status == 'ALL':
            status = None
        if term:
            # search across ID, name, and title
            from db import search_transactions
            rows = search_transactions(term, status=status)
        else:
            rows = get_transactions(status=status)
        # ensure table shows ID ascending (1 at the top)
        try:
            rows = sorted(rows, key=lambda r: int(r['id']))
        except Exception:
            try:
                rows = sorted(rows, key=lambda r: r['id'])
            except Exception:
                pass
        today = date.today()
        for r in rows:
            tags = []
            try:
                rd_val = r['return_date'] or ''
                rd_date_part = rd_val.split()[0] if rd_val else ''
                ret_date = datetime.strptime(rd_date_part, '%Y-%m-%d').date() if rd_date_part else None
            except Exception:
                ret_date = None
            if r['status'] == 'RETURNED':
                tags.append('returned')
            else:
                tags.append('borrowed')
                if ret_date and ret_date < today:
                    tags.append('overdue')
            self.tree.insert('', 'end', values=(r['id'], r['student_id'], r['student_name'], r['book_title'], r['borrow_date'], r['return_date'], r['actual_return'] or '', r['status']), tags=tags)

    def on_select(self, event):
        sel = self.tree.selection()
        if not sel:
            self.btn_return.config(state='disabled')
            self.btn_update.config(state='disabled')
            return
        item = self.tree.item(sel[0])
        vals = item['values']
        status = vals[7]
        if status == 'BORROWED':
            self.btn_return.config(state='normal')
        else:
            self.btn_return.config(state='disabled')
        self.btn_update.config(state='normal')
        try:
            self.btn_delete.config(state='normal')
        except Exception:
            pass
        # NOTE: editing is done via modal dialog. Use Update Selected to open it.
        # Generate combined QR preview for the selected row
        try:
            # TXN field now contains the Student ID (so scanning TXN refers to student)
            data = f"TXN:{vals[1]}|STUDENT:{vals[2]}|BOOK:{vals[3]}"
            self._set_qr_image(generate_qr(data))
        except Exception:
            self._clear_qr()

    def mark_returned(self):
        sel = self.tree.selection()
        if not sel:
            return
        item = self.tree.item(sel[0])
        txn_id = item['values'][0]
        if messagebox.askyesno('Confirm', 'Mark selected transaction as returned?'):
            ok = mark_returned(txn_id)
            if ok:
                messagebox.showinfo('Updated', 'Transaction marked as RETURNED.')
                self.refresh_table()
            else:
                messagebox.showwarning('Not Updated', 'Could not mark as returned. Maybe already returned.')

    def update_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        item = self.tree.item(sel[0])
        txn_id = item['values'][0]
        prefill = {
            'student_id': item['values'][1],
            'student_name': item['values'][2],
            'book_title': item['values'][3],
            'borrow_date': item['values'][4],
            'return_date': item['values'][5],
        }
        self._open_borrow_modal('edit', txn_id=txn_id, prefill=prefill)

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        item = self.tree.item(sel[0])
        txn_id = item['values'][0]
        # warn user that deleting will also renumber IDs to remove gaps
        msg = (
            f'Delete transaction {txn_id}? This cannot be undone.\n\n'
            'Note: Deleting will renumber all transaction IDs (they will be compacted).'
        )
        if not messagebox.askyesno('Confirm Delete', msg):
            return
        try:
            from db import delete_transaction
        except Exception:
            messagebox.showwarning('Unavailable', 'Delete operation is not available.')
            return
        try:
            ok = delete_transaction(txn_id)
        except Exception:
            ok = False
        if ok:
            messagebox.showinfo('Deleted', f'Transaction {txn_id} deleted.')
            self.refresh_table()
        else:
            messagebox.showwarning('Not Deleted', 'Could not delete transaction. It may not exist.')

    def export_all(self):
        rows = report_all()
        if not rows:
            messagebox.showinfo('No Data', 'No transactions to export.')
            return
        path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV files', '*.csv')])
        if path:
            export_to_csv(rows, path)
            messagebox.showinfo('Exported', f'Exported {len(rows)} rows to {path}')

    def _gen_qr(self, kind: str):
        # kept for backward compatibility (not used)
        return

    def _gen_qr_from_selection(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('No selection', 'Please select a transaction first.')
            return
        item = self.tree.item(sel[0])
        vals = item['values']
        # combine data: TXN, STUDENT, BOOK
        # make TXN contain student id and STUDENT contain student name
        data = f"TXN:{vals[1]}|STUDENT:{vals[2]}|BOOK:{vals[3]}"
        try:
            img = generate_qr(data)
            self._set_qr_image(img)
        except Exception as e:
            messagebox.showwarning('QR Error', str(e))

    def _open_qr_modal(self):
        """Open a popup modal showing the combined QR for the selected transaction.

        Offers Save, Copy and Close actions.
        """
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('No selection', 'Please select a transaction first.')
            return
        item = self.tree.item(sel[0])
        vals = item['values']
        # TXN field holds student id (useful for quick student lookups)
        data = f"TXN:{vals[1]}|STUDENT:{vals[2]}|BOOK:{vals[3]}"

        try:
            pil_img = generate_qr(data)
        except Exception as e:
            messagebox.showwarning('QR Error', f'Could not generate QR: {e}')
            return

        win = tk.Toplevel(self)
        win.title('QR - Transaction')
        win.transient(self)
        win.grab_set()

        frm = ttk.Frame(win, padding=12)
        frm.pack(fill='both', expand=True)

        # QR preview
        try:
            tkimg = qr_to_tk_image(pil_img, max_size=(320,320))
            lbl = ttk.Label(frm, image=tkimg)
            lbl.image = tkimg
            lbl.pack(pady=(0,8))
        except Exception:
            ttk.Label(frm, text='[QR preview unavailable]').pack(pady=(0,8))

        # payload display (read-only)
        ttk.Label(frm, text='Payload:').pack(anchor='w')
        ent = ttk.Entry(frm)
        ent.pack(fill='x', pady=(0,8))
        ent.insert(0, data)
        ent.configure(state='readonly')

        btns = ttk.Frame(frm)
        btns.pack(fill='x')

        def on_save():
            path = filedialog.asksaveasfilename(defaultextension='.png', filetypes=[('PNG Image', '*.png')])
            if not path:
                return
            try:
                pil_img.save(path)
                messagebox.showinfo('Saved', f'QR saved to {path}')
            except Exception as e:
                messagebox.showwarning('Save Failed', str(e))

        def on_copy():
            try:
                self.clipboard_clear()
                self.clipboard_append(data)
                messagebox.showinfo('Copied', 'Payload copied to clipboard')
            except Exception:
                messagebox.showwarning('Copy Failed', 'Could not copy payload to clipboard')

        ttk.Button(btns, text='Save QR', command=on_save).pack(side='left', padx=6)
        ttk.Button(btns, text='Copy Data', command=on_copy).pack(side='left', padx=6)
        ttk.Button(btns, text='Close', command=win.destroy).pack(side='right')

    def _set_qr_image(self, pil_img):
        try:
            widget = getattr(self, 'qr_label', None)
            if widget is None:
                return
            tkimg = qr_to_tk_image(pil_img, max_size=(180,180))
            try:
                widget.configure(image=tkimg, text='')
                widget.image = tkimg
            except Exception:
                # if configure fails, silently ignore to avoid crashing UI callbacks
                pass
        except Exception:
            try:
                self._clear_qr()
            except Exception:
                pass

    def _clear_qr(self):
        try:
            widget = getattr(self, 'qr_label', None)
            if widget is None:
                return
            try:
                widget.configure(image='', text='No QR available')
                widget.image = None
            except Exception:
                pass
        except Exception:
            pass

    # --- QR scanner support -------------------------------------------------
    def _open_qr_scanner(self):
        if not cv2 or not pyzbar:
            messagebox.showwarning('Scanner Unavailable', 'Install `opencv-python` and `pyzbar` to use the QR scanner.')
            return

        # create scanner window with controls
        win = tk.Toplevel(self)
        win.title('QR Scanner')
        win.geometry('720x520')
        win.transient(self)

        ctrl = ttk.Frame(win)
        ctrl.pack(fill='x', padx=6, pady=6)

        # camera selector
        ttk.Label(ctrl, text='Camera:').pack(side='left')
        cam_var = tk.StringVar(value='0')
        cam_combo = ttk.Combobox(ctrl, textvariable=cam_var, width=6, state='readonly')
        cam_combo.pack(side='left', padx=(4,10))

        # continuous mode
        continuous_var = tk.BooleanVar(value=False)
        cb_cont = ttk.Checkbutton(ctrl, text='Continuous', variable=continuous_var)
        cb_cont.pack(side='left', padx=(0,8))

        # autofill on scan (open Add modal if not found)
        autofill_var = tk.BooleanVar(value=False)
        cb_auto = ttk.Checkbutton(ctrl, text='Auto-fill Add', variable=autofill_var)
        cb_auto.pack(side='left', padx=(0,8))

        # auto-return on scan (silent)
        auto_return_var = tk.BooleanVar(value=True)
        cb_return = ttk.Checkbutton(ctrl, text='Auto-return', variable=auto_return_var)
        cb_return.pack(side='left', padx=(0,8))
        Tooltip(cb_return, 'Automatically mark matched transaction(s) as RETURNED when scanned (silent)')

        # notify on auto-return
        notify_var = tk.BooleanVar(value=True)
        cb_notify = ttk.Checkbutton(ctrl, text='Notify on Return', variable=notify_var)
        cb_notify.pack(side='left', padx=(0,8))
        Tooltip(cb_notify, 'Show a notification when a transaction is auto-returned')

        # logging on/off
        logging_var = tk.BooleanVar(value=True)
        cb_log = ttk.Checkbutton(ctrl, text='Logging', variable=logging_var)
        cb_log.pack(side='left', padx=(0,8))
        Tooltip(cb_log, 'Write scanner events to scanner.log and show them in the scanner window')

        # pause/resume
        pause_var = tk.BooleanVar(value=False)
        btn_pause = ttk.Button(ctrl, text='Pause', command=lambda: pause_var.set(not pause_var.get()))
        btn_pause.pack(side='right')

        # preview label
        lbl = ttk.Label(win)
        lbl.pack(fill='both', expand=True, padx=6, pady=(0,6))

        btn_close = ttk.Button(win, text='Close', command=lambda: on_close(True))
        btn_close.pack(pady=(0,8))

        # log view
        log_frame = ttk.LabelFrame(win, text='Scanner Log')
        log_frame.pack(fill='x', padx=6, pady=(0,6))
        log_txt = tk.Text(log_frame, height=6, wrap='none')
        log_txt.pack(fill='both', expand=True)
        log_txt.configure(state='disabled')

        # detect available cameras (quick probe)
        cams = []
        for i in range(0, 5):
            try:
                c = cv2.VideoCapture(i)
                ok, _ = c.read()
                c.release()
                if ok:
                    cams.append(str(i))
            except Exception:
                pass
        if not cams:
            cams = ['0']
        cam_combo['values'] = cams
        if cam_var.get() not in cams:
            cam_var.set(cams[0])

        # expose scanner options for processing
        self._scanner_autofill_var = autofill_var
        self._scanner_auto_return_var = auto_return_var
        # expose scanner options for processing
        self._scanner_autofill_var = autofill_var
        self._scanner_auto_return_var = auto_return_var
        self._scanner_logging_var = logging_var
        self._scanner_notify_var = notify_var
        # attach log widget
        self._scanner_log_widget = log_txt

        # scanner thread control and capture holder
        self._scanner_running = True
        last_result = {'text': None, 'time': 0}
        cap = None
        current_cam_index = None

        def start_capture(index):
            nonlocal cap, current_cam_index
            try:
                idx = int(index)
            except Exception:
                return
            # if already using this camera, keep it open
            if cap is not None and current_cam_index == idx and getattr(cap, 'isOpened', lambda: False)():
                return
            # otherwise release previous and open new one
            try:
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
            except Exception:
                pass
            # try to open with DirectShow on Windows to reduce spurious errors
            try:
                opened = False
                try:
                    cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
                    opened = getattr(cap, 'isOpened', lambda: False)()
                except Exception:
                    opened = False
                if not opened:
                    try:
                        cap = cv2.VideoCapture(idx)
                        opened = getattr(cap, 'isOpened', lambda: False)()
                    except Exception:
                        opened = False
                if not opened:
                    try:
                        if cap is not None:
                            cap.release()
                    except Exception:
                        pass
                    cap = None
                    current_cam_index = None
                    # log that camera couldn't be opened
                    try:
                        self._scanner_log(f'Camera {idx} could not be opened')
                    except Exception:
                        pass
                else:
                    current_cam_index = idx
            except Exception:
                cap = None
                current_cam_index = None

        def on_close(force=False):
            self._scanner_running = False
            try:
                if cap is not None:
                    cap.release()
            except Exception:
                pass
            if force:
                win.destroy()

        # start with selected camera
        start_capture(cam_var.get())

        def loop():
            nonlocal last_result, cap, current_cam_index
            cooldown = 2.0
            while self._scanner_running:
                # handle camera change
                try:
                    sel_cam = cam_var.get()
                    try:
                        sel_idx = int(sel_cam)
                    except Exception:
                        sel_idx = None
                    if cap is None or sel_idx is None or current_cam_index != sel_idx:
                        if sel_idx is not None:
                            start_capture(sel_idx)
                except Exception:
                    pass

                if cap is None:
                    time.sleep(0.1)
                    continue

                # always read a frame to keep camera active and preview smooth
                ret, frame = cap.read()
                if not ret or frame is None:
                    time.sleep(0.05)
                    continue

                # show preview frame (do this regardless of paused state)
                try:
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    if Image is not None and ImageTk is not None:
                        im = Image.fromarray(rgb)
                        imtk = ImageTk.PhotoImage(im)
                        def set_img(img=imtk):
                            try:
                                lbl.configure(image=img)
                                lbl.image = img
                            except Exception:
                                pass
                        self.after(0, set_img)
                except Exception:
                    pass

                # if paused, skip decoding but keep camera open and preview running
                if pause_var.get():
                    time.sleep(0.03)
                    continue

                # decode barcodes when not paused
                try:
                    decoded = pyzbar.decode(frame)
                except Exception:
                    decoded = []

                if decoded:
                    d = decoded[0]
                    try:
                        text = d.data.decode('utf-8')
                    except Exception:
                        text = None
                    # cooldown to avoid duplicates
                    nowt = time.time()
                    if text and (text != last_result['text'] or nowt - last_result['time'] > cooldown):
                        last_result['text'] = text
                        last_result['time'] = nowt
                        # process on main thread
                        self.after(0, lambda t=text: self._process_scanned_qr(t))
                        if not continuous_var.get():
                            # instead of stopping capture (which releases the camera), just pause decoding so camera stays active
                            try:
                                pause_var.set(True)
                            except Exception:
                                pass

                time.sleep(0.03)

            try:
                if cap is not None:
                    cap.release()
            except Exception:
                pass

        t = threading.Thread(target=loop, daemon=True)
        t.start()

    def _process_scanned_qr(self, text: str):
        # Show scanned data and display QR in preview
        # optional notification (not for auto-return)
        try:
            # only show a basic scanned info popup if scanner UI logging is disabled
            logvar = getattr(self, '_scanner_logging_var', None)
            if not (logvar and logvar.get()):
                messagebox.showinfo('QR Scanned', f'Scanned: {text}')
        except Exception:
            pass
        try:
            img = generate_qr(text)
            self._set_qr_image(img)
        except Exception:
            pass
        # handle common prefixes
        low = text.lower()
        auto_return = getattr(self, '_scanner_auto_return_var', None)
        auto_return_enabled = auto_return.get() if auto_return is not None else False
        autofill = getattr(self, '_scanner_autofill_var', None)
        autofill_enabled = autofill.get() if autofill is not None else False

        if low.startswith('txn:'):
            tid = text.split(':', 1)[1]
            # if payload contains other fields (combined QR), grab only the id portion
            if '|' in tid:
                tid = tid.split('|', 1)[0]
            tid = tid.strip()
            # If TXN contains a non-numeric student id, treat it like a student scan
            if not tid.isdigit():
                sid = tid
                sid_low = sid.lower()
                matched = []
                for iid in self.tree.get_children():
                    vals = self.tree.item(iid)['values']
                    sid_val = str(vals[1]).lower()
                    name_val = str(vals[2]).lower()
                    status = str(vals[7]).upper() if len(vals) > 7 else ''
                    if sid_low == sid_val or sid_low in name_val or sid_low == name_val:
                        matched.append((iid, vals))
                if matched:
                    iid, vals = matched[0]
                    self.tree.selection_set(iid); self.tree.see(iid)
                    if auto_return_enabled:
                        try:
                            confirm = messagebox.askyesno('Confirm Auto-return', f'Mark {len(matched)} transaction(s) for student {sid} as returned?')
                        except Exception:
                            confirm = True
                        if confirm:
                            returned_any = False
                            for mid, mvals in matched:
                                txn = mvals[0]
                                status = str(mvals[7]).upper() if len(mvals) > 7 else ''
                                if status != 'RETURNED':
                                    ok = mark_returned(txn)
                                    returned_any = returned_any or bool(ok)
                            if returned_any:
                                self._scanner_log(f'Marked {len(matched)} transaction(s) for student {sid} as RETURNED')
                            else:
                                self._scanner_log(f'No borrowed transactions to mark for student {sid} (maybe already returned)')
                            self.refresh_table()
                        else:
                            self._scanner_log(f'Auto-return cancelled by user for student {sid}')
                    return
                if autofill_enabled:
                    try:
                        self._open_borrow_modal('add', prefill={'student_id': sid})
                    except Exception:
                        pass
                return
            # auto-return if enabled
            if auto_return_enabled:
                # ask for confirmation before marking returned
                try:
                    confirm = messagebox.askyesno('Confirm Auto-return', f'Mark transaction {tid} as returned?')
                except Exception:
                    confirm = True
                if confirm:
                    ok = False
                    try:
                        # try numeric id first
                        try:
                            ok = mark_returned(int(tid))
                        except Exception:
                            ok = mark_returned(tid)
                    except Exception:
                        ok = False
                    # log/result handling
                    if ok:
                        self._scanner_log(f'TXN {tid} auto-returned')
                        try:
                            notify = getattr(self, '_scanner_notify_var', None)
                            if notify is None or notify.get():
                                messagebox.showinfo('Auto-returned', f'Transaction {tid} marked as RETURNED')
                        except Exception:
                            pass
                    else:
                        self._scanner_log(f'TXN {tid} auto-return failed (maybe already returned)')
                        try:
                            notify = getattr(self, '_scanner_notify_var', None)
                            if notify is None or notify.get():
                                messagebox.showwarning('Auto-return Failed', f'Could not auto-return transaction {tid}. It may already be returned.')
                        except Exception:
                            pass
                    self.refresh_table()
                else:
                    self._scanner_log(f'Auto-return cancelled by user for TXN {tid}')
            # select the txn row regardless
            self._select_txn_by_id(tid)
        elif low.startswith('student:'):
            sid = text.split(':', 1)[1]
            sid_low = sid.lower()
            matched = []
            # search tree for student id or name (case-insensitive)
            for iid in self.tree.get_children():
                vals = self.tree.item(iid)['values']
                sid_val = str(vals[1]).lower()
                name_val = str(vals[2]).lower()
                status = str(vals[7]).upper() if len(vals) > 7 else ''
                if sid_low == sid_val or sid_low in name_val or sid_low == name_val:
                    matched.append((iid, vals))
            if matched:
                # select first and optionally auto-return all BORROWED entries
                iid, vals = matched[0]
                self.tree.selection_set(iid); self.tree.see(iid)
                if auto_return_enabled:
                    # ask for confirmation before marking multiple transactions
                    try:
                        confirm = messagebox.askyesno('Confirm Auto-return', f'Mark {len(matched)} transaction(s) for student {sid} as returned?')
                    except Exception:
                        confirm = True
                    if confirm:
                        returned_any = False
                        for mid, mvals in matched:
                            txn = mvals[0]
                            status = str(mvals[7]).upper() if len(mvals) > 7 else ''
                            if status != 'RETURNED':
                                ok = mark_returned(txn)
                                returned_any = returned_any or bool(ok)
                        if returned_any:
                            self._scanner_log(f'Marked {len(matched)} transaction(s) for student {sid} as RETURNED')
                        else:
                            self._scanner_log(f'No borrowed transactions to mark for student {sid} (maybe already returned)')
                        self.refresh_table()
                    else:
                        self._scanner_log(f'Auto-return cancelled by user for student {sid}')
                return
            # not found — optionally auto-fill Add modal
            if autofill_enabled:
                try:
                    self._open_borrow_modal('add', prefill={'student_id': sid})
                except Exception:
                    pass
        elif low.startswith('book:'):
            title = text.split(':', 1)[1]
            title_low = title.lower()
            matched = []
            for iid in self.tree.get_children():
                vals = self.tree.item(iid)['values']
                book_val = str(vals[3]).lower()
                status = str(vals[7]).upper() if len(vals) > 7 else ''
                if title_low == book_val or title_low in book_val:
                    matched.append((iid, vals))
            if matched:
                iid, vals = matched[0]
                self.tree.selection_set(iid); self.tree.see(iid)
                if auto_return_enabled:
                    # ask for confirmation before marking multiple transactions for this book
                    try:
                        confirm = messagebox.askyesno('Confirm Auto-return', f'Mark {len(matched)} transaction(s) for book "{title}" as returned?')
                    except Exception:
                        confirm = True
                    if confirm:
                        returned_any = False
                        for mid, mvals in matched:
                            txn = mvals[0]
                            status = str(mvals[7]).upper() if len(mvals) > 7 else ''
                            if status != 'RETURNED':
                                ok = mark_returned(txn)
                                returned_any = returned_any or bool(ok)
                        if returned_any:
                            self._scanner_log(f'Marked {len(matched)} transaction(s) for book "{title}" as RETURNED')
                        else:
                            self._scanner_log(f'No borrowed transactions to mark for book "{title}" (maybe already returned)')
                        self.refresh_table()
                    else:
                        self._scanner_log(f'Auto-return cancelled by user for book "{title}"')
                return
            if autofill_enabled:
                try:
                    self._open_borrow_modal('add', prefill={'book_title': title})
                except Exception:
                    pass

    def _select_txn_by_id(self, txn_id):
        for iid in self.tree.get_children():
            vals = self.tree.item(iid)['values']
            if str(vals[0]) == str(txn_id):
                self.tree.selection_set(iid)
                self.tree.see(iid)
                return

    def _scanner_log(self, msg: str):
        """Write scanner messages to `scanner.log` and the scanner log widget when logging enabled."""
        try:
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            line = f"{now} - {msg}"
            logvar = getattr(self, '_scanner_logging_var', None)
            if logvar is None or not logvar.get():
                return
            # append to file
            try:
                with open('scanner.log', 'a', encoding='utf-8') as f:
                    f.write(line + '\n')
            except Exception:
                pass
            # append to UI widget if present
            widget = getattr(self, '_scanner_log_widget', None)
            if widget:
                try:
                    widget.configure(state='normal')
                    widget.insert('end', line + '\n')
                    widget.see('end')
                    widget.configure(state='disabled')
                except Exception:
                    pass
        except Exception:
            pass

    def _show_about(self):
        messagebox.showinfo('About', 'Campus Library Book Borrowing Logbook System\nSimple Tkinter app for librarians')

    def show_currently_borrowed(self):
        rows = report_currently_borrowed()
        self._show_report_rows(rows, 'Currently Borrowed')

    def show_overdue(self):
        rows = report_overdue()
        self._show_report_rows(rows, 'Overdue')

    def show_returned(self):
        rows = report_returned()
        self._show_report_rows(rows, 'Returned')

    def show_all(self):
        rows = report_all()
        self._show_report_rows(rows, 'All Transactions')

    def _show_report_rows(self, rows, title: str):
        win = tk.Toplevel(self)
        win.title(f'Report - {title}')
        tree = ttk.Treeview(win, columns=('id', 'student_id', 'student_name', 'book_title', 'borrow_date', 'return_date', 'actual_return', 'status'), show='headings')
        for c in ('id', 'student_id', 'student_name', 'book_title', 'borrow_date', 'return_date', 'actual_return', 'status'):
            tree.heading(c, text=c.replace('_', ' ').title(), anchor='center')
            tree.column(c, width=120 if c != 'book_title' else 300, anchor='center')
        tree.pack(fill='both', expand=True)
        for r in rows:
            tree.insert('', 'end', values=(r['id'], r['student_id'], r['student_name'], r['book_title'], r['borrow_date'], r['return_date'], r['actual_return'] or '', r['status']))
        btn = ttk.Button(win, text='Export CSV', command=lambda: self._export_rows(rows))
        btn.pack(pady=6)

    def _export_rows(self, rows):
        path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV files', '*.csv')])
        if path:
            export_to_csv(rows, path)
            messagebox.showinfo('Exported', f'Exported {len(rows)} rows to {path}')
