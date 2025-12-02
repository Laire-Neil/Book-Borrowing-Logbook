"""Tkinter GUI for the Campus Library Book Borrowing Logbook System.

This file includes a lightweight UI redesign: ttk styles, menu, QR preview
panel, and row coloring for status/overdue indicators.
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter import font as tkfont
from datetime import datetime, date
try:
    from tkcalendar import DateEntry
except Exception:
    DateEntry = None
from db import init_db, add_transaction, get_transactions, mark_returned, update_transaction, export_to_csv, report_currently_borrowed, report_overdue, report_returned, report_all
from utils import today_date_str, default_return_date_str, generate_qr, qr_to_tk_image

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
        # Date/time label on the right
        self.datetime_label = ttk.Label(header, text='')
        self.datetime_label.pack(side='right')
        self._start_time_updater()

        btn_add = ttk.Button(left, text='Add Borrowing', style='Accent.TButton', command=lambda: self._open_borrow_modal('add'))
        btn_add.pack(anchor='w')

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
        ttk.Label(filter_frame, text='Filter Status:').pack(side='left', padx=(0,6))
        self.filter_var = tk.StringVar(value='ALL')
        combo = ttk.Combobox(filter_frame, values=['ALL', 'BORROWED', 'RETURNED'], textvariable=self.filter_var, state='readonly', width=12)
        combo.pack(side='left')

        # Search button
        btn_search = ttk.Button(right, text='Search / Refresh', command=self.refresh_table)
        btn_search.grid(row=0, column=2, sticky='e')
        # Bind Enter key to search
        self.search_entry.bind('<Return>', lambda e: self.refresh_table())

        # QR preview area
        qr_frame = ttk.LabelFrame(right, text='QR Preview', padding=8)
        qr_frame.grid(row=1, column=0, columnspan=3, pady=(10,0), sticky='n')
        self.qr_label = ttk.Label(qr_frame, text='Select a transaction to preview QR', anchor='center')
        self.qr_label.pack(fill='both', expand=True)
        qr_btns = ttk.Frame(qr_frame)
        qr_btns.pack(fill='x', pady=(6,0))
        ttk.Button(qr_btns, text='QR: Txn ID', command=lambda: self._gen_qr('txn')).pack(side='left', padx=4)
        ttk.Button(qr_btns, text='QR: Student ID', command=lambda: self._gen_qr('student')).pack(side='left', padx=4)
        ttk.Button(qr_btns, text='QR: Book Title', command=lambda: self._gen_qr('book')).pack(side='left', padx=4)

        # Table
        cols = ('id', 'student_id', 'student_name', 'book_title', 'borrow_date', 'return_date', 'actual_return', 'status')
        self.tree = ttk.Treeview(self, columns=cols, show='headings', selectmode='browse')
        for c in cols:
            self.tree.heading(c, text=c.replace('_', ' ').title())
            self.tree.column(c, width=120 if c != 'book_title' else 240)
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
        # NOTE: editing is done via modal dialog. Use Update Selected to open it.
        # Generate default QR preview for transaction id
        try:
            self._set_qr_image(generate_qr(str(vals[0])))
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
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('No selection', 'Please select a transaction first.')
            return
        item = self.tree.item(sel[0])
        vals = item['values']
        if kind == 'txn':
            data = f"TXN:{vals[0]}"
        elif kind == 'student':
            data = f"STUDENT:{vals[1]}"
        else:
            data = f"BOOK:{vals[3]}"
        try:
            img = generate_qr(data)
            self._set_qr_image(img)
        except Exception as e:
            messagebox.showwarning('QR Error', str(e))

    def _set_qr_image(self, pil_img):
        try:
            tkimg = qr_to_tk_image(pil_img, max_size=(180,180))
            self.qr_label.configure(image=tkimg, text='')
            self.qr_label.image = tkimg
        except Exception:
            self._clear_qr()

    def _clear_qr(self):
        self.qr_label.configure(image='', text='No QR available')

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
            tree.heading(c, text=c.replace('_', ' ').title())
            tree.column(c, width=120 if c != 'book_title' else 300)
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
