from datetime import datetime
import math
import re
import tkinter as tk
from tkinter import messagebox, simpledialog

from src.database import Database
from src.format import format_time_left, format_ts
from src.log import open_logs_window
from src.models import Room, User, UserRole
from src.sort import sort_floor

COLS_PER_ROW = 10
ROOM_BOX_H = 68
ROOM_PAD_X = 4
ROOM_PAD_Y = 3
FLOOR_LABEL_W = 92
SORT_LABELS = {0: "Sort: Default", 1: "Sort: ASC", 2: "Sort: DESC"}
FILTER_LABELS = {
    0: "Filter: All",
    1: "Filter: Vacant",
    2: "Filter: Occupied",
    3: "Filter: Overdue",
    4: "Filter: Not Overdue",
}


class RoomDialog(tk.Toplevel):
    """Modal dialog for both Check In (vacant) and Update Room (occupied)."""

    def __init__(self, parent: tk.Widget, room: Room, mode: str) -> None:
        super().__init__(parent)
        self.room = room
        self.mode = mode
        self.result: tuple[str, str, int] | None = None
        self.now_ts = int(datetime.now().timestamp())

        title = f"Check In — Floor {room.floor} Room {room.slot}" if mode == "checkin" else f"Update Room — Floor {room.floor} Room {room.slot}"
        self.title(title)
        self.configure(bg="#161b22")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        body = tk.Frame(self, bg="#161b22", padx=24, pady=20)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=f"Floor {room.floor}  •  Room {room.slot}   (₱{room.rate:,.2f} / hr)",
            font=("Segoe UI", 13, "bold"),
            bg="#161b22",
            fg="#79c0ff",
        ).pack(anchor="w", pady=(0, 14))

        tk.Label(body, text="Guest Name", font=("Segoe UI", 10, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
        self.guest_entry = tk.Entry(
            body, font=("Segoe UI", 12), bg="#0d1117", fg="#f0f6fc",
            insertbackground="#f0f6fc", relief="flat", highlightthickness=1,
            highlightbackground="#30363d", highlightcolor="#58a6ff",
        )
        self.guest_entry.pack(fill="x", ipady=5, pady=(2, 10))
        if mode == "update": self.guest_entry.insert(0, room.guest_name)

        tk.Label(body, text="Contact Number (09XXXXXXXXX)", font=("Segoe UI", 10, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
        self.contact_var = tk.StringVar(value=room.contact_number if mode == "update" else "")
        contact_vcmd = (self.register(lambda v: v == "" or (len(v) <= 11 and v.isdigit())), "%P")
        self.contact_entry = tk.Entry(
            body, textvariable=self.contact_var, validate="key", validatecommand=contact_vcmd,
            font=("Segoe UI", 12), bg="#0d1117", fg="#f0f6fc",
            insertbackground="#f0f6fc", relief="flat", highlightthickness=1,
            highlightbackground="#30363d", highlightcolor="#58a6ff",
        )
        self.contact_entry.pack(fill="x", ipady=5, pady=(2, 12))

        time_label = "Stay Duration (Days / Hours / Minutes)" if mode == "checkin" else "Add Extra Time to Current Check-Out (Days / Hours / Minutes)"
        tk.Label(body, text=time_label, font=("Segoe UI", 10, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w", pady=(0, 4))

        time_row = tk.Frame(body, bg="#161b22")
        time_row.pack(fill="x", pady=(0, 14))
        time_row.columnconfigure((0, 1, 2), weight=1, uniform="t")

        digit_vcmd = (self.register(lambda v: v == "" or v.isdigit()), "%P")
        self.days_var = tk.StringVar(value="0")
        self.hours_var = tk.StringVar(value="3" if mode == "checkin" else "0")
        self.mins_var = tk.StringVar(value="0")

        spin_defs = [
            (0, "Days (0-100)", self.days_var, 0, 100),
            (1, "Hours (0-24)", self.hours_var, 0, 24),
            (2, "Mins (0-59)", self.mins_var, 0, 59),
        ]
        spins = []
        for col_idx, label, var, lo, hi in spin_defs:
            col = tk.Frame(time_row, bg="#161b22")
            col.grid(row=0, column=col_idx, sticky="ew", padx=(0 if col_idx == 0 else 6, 0))
            tk.Label(col, text=label, font=("Segoe UI", 9, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
            sb = tk.Spinbox(
                col, from_=lo, to=hi, width=6, textvariable=var,
                validate="key", validatecommand=digit_vcmd, justify="center",
                font=("Segoe UI", 12, "bold"), bg="#0d1117", fg="#f0f6fc",
                buttonbackground="#30363d", insertbackground="#f0f6fc", relief="flat",
                highlightthickness=1, highlightbackground="#30363d", highlightcolor="#58a6ff",
                command=self._refresh_timestamps,
            )
            sb.pack(fill="x", ipady=5, pady=(2, 0))
            sb.bind("<FocusOut>", lambda _e, v=var, a=lo, b=hi: self._clamp(v, a, b))
            var.trace_add("write", lambda *_: self._refresh_timestamps())
            spins.append(sb)

        ts_box = tk.Frame(body, bg="#0d1117", padx=12, pady=10, highlightthickness=1, highlightbackground="#30363d")
        ts_box.pack(fill="x", pady=(0, 18))
        self.cin_var = tk.StringVar()
        self.cout_var = tk.StringVar()
        for label, var in [("Checked In:", self.cin_var), ("New Check-Out:" if mode == "update" else "Check-Out:", self.cout_var)]:
            row = tk.Frame(ts_box, bg="#0d1117")
            row.pack(fill="x", pady=2)
            tk.Label(row, text=label, width=14, anchor="w", font=("Segoe UI", 10, "bold"), bg="#0d1117", fg="#8b949e").pack(side="left")
            tk.Entry(row, textvariable=var, state="readonly", takefocus=0, readonlybackground="#0d1117", fg="#7ee787", font=("Segoe UI", 10, "bold"), relief="flat", bd=0).pack(side="left", fill="x", expand=True)

        btn_row = tk.Frame(body, bg="#161b22")
        btn_row.pack(fill="x")
        tk.Button(btn_row, text="OK", command=self._submit, takefocus=0, font=("Segoe UI", 11, "bold"), bg="#238636", fg="#ffffff", activebackground="#2ea043", activeforeground="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(btn_row, text="Cancel", command=self.destroy, takefocus=0, font=("Segoe UI", 11, "bold"), bg="#30363d", fg="#ffffff", activebackground="#484f58", activeforeground="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(6, 0))

        chain = [self.guest_entry, self.contact_entry, *spins]
        for idx, widget in enumerate(chain):
            widget.bind("<Tab>", lambda _e, i=idx: (chain[(i + 1) % len(chain)].focus_set(), "break")[1])
            widget.bind("<Shift-Tab>", lambda _e, i=idx: (chain[(i - 1) % len(chain)].focus_set(), "break")[1])
            widget.bind("<Return>", (lambda _e: self._submit()) if idx == len(chain) - 1 else (lambda _e, i=idx: (chain[(i + 1) % len(chain)].focus_set(), "break")[1]))

        self.bind("<Escape>", lambda _e: self.destroy())
        self._refresh_timestamps()

        self.update_idletasks()
        w, h = max(460, self.winfo_reqwidth()), self.winfo_reqheight()
        self.geometry(f"{w}x{h}+{(self.winfo_screenwidth() - w) // 2}+{(self.winfo_screenheight() - h) // 2}")
        self.guest_entry.focus_force()
        self.grab_set()
        self.wait_window(self)

    def _clamp(self, var: tk.StringVar, lo: int, hi: int) -> int:
        raw = var.get().strip()
        clamped = max(lo, min(hi, int(raw) if raw.isdigit() else lo))
        if raw != "" and str(clamped) != raw: var.set(str(clamped))
        return clamped

    def _refresh_timestamps(self) -> None:
        try:
            dur = self._clamp(self.days_var, 0, 100) * 86400 + self._clamp(self.hours_var, 0, 24) * 3600 + self._clamp(self.mins_var, 0, 59) * 60
        except Exception:
            return
        if self.mode == "checkin":
            self.cin_var.set(format_ts(self.now_ts))
            self.cout_var.set(format_ts(self.now_ts + dur))
        else:
            self.cin_var.set(format_ts(self.room.check_in_time))
            self.cout_var.set(format_ts(self.room.check_out_time + dur))

    def _submit(self) -> None:
        guest = self.guest_entry.get().strip()
        contact = self.contact_var.get().strip()
        dur = self._clamp(self.days_var, 0, 100) * 86400 + self._clamp(self.hours_var, 0, 24) * 3600 + self._clamp(self.mins_var, 0, 59) * 60

        if not guest:
            messagebox.showerror("Missing Guest Name", "Please enter a guest name.", parent=self)
            return
        if not re.fullmatch(r"09\d{9}", contact):
            messagebox.showerror("Invalid Contact", "Contact number must be 11 digits starting with 09 (e.g. 09171234567).", parent=self)
            return
        if self.mode == "checkin" and dur <= 0:
            messagebox.showerror("Invalid Time", "Please set a stay duration greater than 0.", parent=self)
            return

        self.result = (guest, contact, dur)
        self.destroy()


class StaffView(tk.Frame):
    def __init__(self, parent: tk.Tk, db: Database, user: User, on_logout) -> None:
        super().__init__(parent, bg="#0d1117")
        self.parent = parent
        self.db = db
        self.user = user
        self.is_admin = user.role == UserRole.ADMIN
        self.on_logout = on_logout
        self.selected: tuple[int, int] | None = None
        self.sort_mode = 0
        self.filter_mode = 0
        self._last_box_w = 0
        self._tick_job: str | None = None

        self.room_matrix: dict[int, dict[int, tuple[tk.Button, Room]]] = {}
        self.room_boxes: dict[tuple[int, int], tk.Frame] = {}
        self.floor_order: dict[int, list[int]] = {}

        self.sales_totals = {"daily": 0.0, "weekly": 0.0, "monthly": 0.0, "total": 0.0}
        self.sales_counts = {"daily": 0, "weekly": 0, "monthly": 0, "total": 0}
        self.kpi_labels: dict[str, tk.Label] = {}
        self.kpi_count_labels: dict[str, tk.Label] = {}

        # Header
        header = tk.Frame(self, bg="#161b22", padx=20, pady=12, highlightthickness=1, highlightbackground="#30363d")
        header.pack(fill="x", padx=16, pady=(16, 10))
        tk.Button(header, text="Logout / Exit", command=lambda: messagebox.askyesno("Logout / Exit", "Return to login dialog?", parent=self) and self.on_logout(), font=("Segoe UI", 10, "bold"), bg="#da3633", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="left", padx=(0, 14))
        tk.Label(header, text=f"{'ADMIN PANEL' if self.is_admin else 'FRONT DESK'}  •  {user.name}", font=("Segoe UI", 15, "bold"), bg="#161b22", fg="#f0f6fc").pack(side="left")

        tk.Button(header, text="Activity Logs", command=self._show_logs, font=("Segoe UI", 10, "bold"), bg="#30363d", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right")
        self.sort_btn = tk.Button(header, text=SORT_LABELS[0], command=self._toggle_sort, font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2")
        self.sort_btn.pack(side="right", padx=(0, 8))
        self.filter_btn = tk.Button(header, text=FILTER_LABELS[0], command=self._toggle_filter, font=("Segoe UI", 10, "bold"), bg="#30363d", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2")
        self.filter_btn.pack(side="right", padx=(0, 8))

        if self.is_admin:
            tk.Button(header, text="Reset System", command=self._reset_system, font=("Segoe UI", 10, "bold"), bg="#9e6a03", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))
            tk.Button(header, text="Floors & Rooms", command=self._manage_floors_rooms, font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))
            tk.Button(header, text="Manage Accounts", command=self._manage_accounts, font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))

        # Sales Monitor KPI Strip
        kpi_row = tk.Frame(self, bg="#0d1117")
        kpi_row.pack(fill="x", padx=16, pady=(0, 10))
        for i, (key, title) in enumerate([("daily", "TODAY"), ("weekly", "THIS WEEK"), ("monthly", "THIS MONTH"), ("total", "ALL-TIME")]):
            box = tk.Frame(kpi_row, bg="#161b22", padx=14, pady=8, highlightthickness=1, highlightbackground="#30363d")
            box.pack(side="left", fill="x", expand=True, padx=(0 if i == 0 else 8, 0))
            tk.Label(box, text=title, font=("Segoe UI", 9, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
            self.kpi_labels[key] = tk.Label(box, text="₱0.00", font=("Segoe UI", 14, "bold"), bg="#161b22", fg="#7ee787")
            self.kpi_labels[key].pack(anchor="w")
            self.kpi_count_labels[key] = tk.Label(box, text="0 checkouts", font=("Segoe UI", 9), bg="#161b22", fg="#8b949e")
            self.kpi_count_labels[key].pack(anchor="w")

        # Scrollable Room Matrix
        matrix_frame = tk.LabelFrame(self, text="  Rooms & Hourly Rates  " if self.is_admin else "  Room Matrix  ", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc", padx=8, pady=8)
        matrix_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        self.canvas = tk.Canvas(matrix_frame, bg="#161b22", highlightthickness=0, bd=0)
        scrollbar = tk.Scrollbar(matrix_frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.matrix_inner = tk.Frame(self.canvas, bg="#161b22", padx=6, pady=4)
        self.canvas_window = self.canvas.create_window((0, 0), window=self.matrix_inner, anchor="nw")
        self.matrix_inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        def _on_wheel(e: tk.Event, step: int | None = None) -> None:
            if e.widget.winfo_toplevel() is not self.parent: return
            if step is not None: self.canvas.yview_scroll(step, "units")
            elif e.delta: self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

        self.canvas.bind_all("<MouseWheel>", _on_wheel)
        self.canvas.bind_all("<Button-4>", lambda e: _on_wheel(e, -2))
        self.canvas.bind_all("<Button-5>", lambda e: _on_wheel(e, 2))

        # Room Details & Actions
        details_frame = tk.LabelFrame(self, text="  Room Details & Actions  ", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc", padx=16, pady=14)
        details_frame.pack(fill="x", padx=16, pady=(0, 16))
        self.detail_info = tk.Label(details_frame, text="Select a room button above to view details and actions.", font=("Segoe UI", 12), justify="left", bg="#161b22", fg="#e6edf3")
        self.detail_info.pack(side="left", anchor="w")

        btn_bar = tk.Frame(details_frame, bg="#161b22")
        btn_bar.pack(side="right")
        if self.is_admin:
            tk.Button(btn_bar, text="Edit Room Rate", command=self._edit_rate, font=("Segoe UI", 11, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=16, pady=8, cursor="hand2").pack(side="left", padx=4)
        else:
            tk.Button(btn_bar, text="Check In", command=lambda: self._room_action("checkin"), font=("Segoe UI", 11, "bold"), bg="#238636", fg="#ffffff", relief="flat", padx=16, pady=8, cursor="hand2").pack(side="left", padx=4)
            tk.Button(btn_bar, text="Update Room", command=lambda: self._room_action("update"), font=("Segoe UI", 11, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=16, pady=8, cursor="hand2").pack(side="left", padx=4)
            tk.Button(btn_bar, text="Check Out", command=lambda: self._room_action("checkout"), font=("Segoe UI", 11, "bold"), bg="#da3633", fg="#ffffff", relief="flat", padx=16, pady=8, cursor="hand2").pack(side="left", padx=4)

        # Keyboard bindings
        self._bind_seqs = ["<Left>", "<Right>", "<Up>", "<Down>", "<Return>", "d", "D", "s", "S", "f", "F", "0", *[str(n) for n in range(1, 10)]]
        for seq in self._bind_seqs:
            self.parent.bind(seq, lambda e, s=seq: self._on_key(e, s), add="+")

        self.bind("<Destroy>", self._on_destroy)
        totals, counts = self.db.get_sales_summary()
        self.sales_totals.update(totals)
        self.sales_counts.update(counts)
        self._render_kpis()
        self.update_idletasks()
        self.rebuild_matrix()
        self._tick()

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is not self: return
        if self._tick_job is not None: self.after_cancel(self._tick_job)
        for seq in self._bind_seqs: self.parent.unbind(seq)
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _box_width(self, width: int | None = None) -> int:
        if width is None: width = self.canvas.winfo_width()
        if width <= 1: width = self.winfo_screenwidth() - 80
        return max(88, ((width - FLOOR_LABEL_W - 28) // COLS_PER_ROW) - (2 * ROOM_PAD_X))

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self.canvas_window, width=event.width)
        box_w = self._box_width(event.width)
        if box_w != self._last_box_w and self.room_matrix:
            self._last_box_w = box_w
            self._relayout(box_w)

    def _render_kpis(self) -> None:
        for key in self.kpi_labels:
            self.kpi_labels[key].config(text=f"₱{self.sales_totals[key]:,.2f}")
            cnt = self.sales_counts[key]
            self.kpi_count_labels[key].config(text=f"{cnt} checkout{'' if cnt == 1 else 's'}")

    def _style_room(self, btn: tk.Button, rm: Room, now: int) -> None:
        is_sel = self.selected == (rm.floor, rm.slot)
        if self.is_admin:
            bg, abg, sub = ("#9e6a03", "#bb8009", f"₱{rm.rate:,.0f}/hr") if rm.occupied else ("#196c2e", "#238636", f"₱{rm.rate:,.0f}/hr")
        elif rm.occupied:
            rem = rm.check_out_time - now
            bg, abg, sub = ("#b62324", "#da3633", f"OVERDUE\n{format_time_left(rem)}") if rem <= 0 else ("#484f58", "#6e7681", format_time_left(rem))
        else:
            bg, abg, sub = "#196c2e", "#238636", f"₱{rm.rate:,.0f}/hr"

        btn.config(text=sub, bg=bg, activebackground=abg, highlightthickness=0)
        btn.master.config(bg="#58a6ff" if is_sel else "#161b22")
        if hasattr(btn, "num_lbl"): btn.num_lbl.config(bg=bg)

    def _tick(self) -> None:
        if not self.is_admin:
            now = int(datetime.now().timestamp())
            need_relayout = False
            for floor_dict in self.room_matrix.values():
                for btn, rm in floor_dict.values():
                    if rm.occupied:
                        if self.filter_mode in (3, 4) and rm.check_out_time - now == 0: need_relayout = True
                        self._style_room(btn, rm, now)
            if need_relayout: self._relayout(self._box_width())
        self._tick_job = self.after(1000, self._tick)

    def _toggle_sort(self) -> None:
        self.sort_mode = (self.sort_mode + 1) % 3
        self.sort_btn.config(text=SORT_LABELS[self.sort_mode])
        self._relayout(self._box_width())

    def _toggle_filter(self) -> None:
        self.filter_mode = (self.filter_mode + 1) % 5
        self.filter_btn.config(text=FILTER_LABELS[self.filter_mode])
        self._relayout(self._box_width())

    def _relayout(self, box_w: int) -> None:
        now = int(datetime.now().timestamp())
        for floor in sorted(self.room_matrix.keys()):
            floor_dict = self.room_matrix[floor]
            all_rooms = [floor_dict[s][1] for s in sorted(floor_dict.keys())]
            visible_rooms = [
                r for r in all_rooms
                if self.filter_mode == 0
                or (self.filter_mode == 1 and not r.occupied)
                or (self.filter_mode == 2 and r.occupied)
                or (self.filter_mode == 3 and r.occupied and r.check_out_time - now <= 0)
                or (self.filter_mode == 4 and r.occupied and r.check_out_time - now > 0)
            ]
            order = sort_floor(visible_rooms, sort_mode=self.sort_mode, now=now)
            ordered_slots = [visible_rooms[idx].slot for idx in order]
            visible_set = set(ordered_slots)
            self.floor_order[floor] = ordered_slots

            for s in floor_dict:
                if s not in visible_set: self.room_boxes[(floor, s)].grid_remove()

            for i, slot in enumerate(ordered_slots):
                box = self.room_boxes[(floor, slot)]
                box.config(width=box_w)
                box.grid(row=i // COLS_PER_ROW, column=i % COLS_PER_ROW, padx=ROOM_PAD_X, pady=ROOM_PAD_Y, sticky="w")
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def rebuild_matrix(self) -> None:
        for w in self.matrix_inner.winfo_children(): w.destroy()
        self.room_matrix.clear()
        self.room_boxes.clear()
        self.floor_order.clear()

        rooms_by_floor = self.db.get_rooms_by_floor()
        if not rooms_by_floor:
            msg = "No floors configured yet. Click 'Floors & Rooms' above to add some." if self.is_admin else "No rooms configured yet. Ask an Admin to add floors and rooms."
            tk.Label(self.matrix_inner, text=msg, font=("Segoe UI", 12), bg="#161b22", fg="#8b949e").pack(pady=40)
            self._update_details()
            return

        box_w = self._box_width()
        self._last_box_w = box_w
        now = int(datetime.now().timestamp())
        sorted_floors = sorted(rooms_by_floor.keys())

        for f_idx, floor in enumerate(sorted_floors):
            floor_rooms = rooms_by_floor[floor]
            rooms = [floor_rooms[idx] for idx in sort_floor(floor_rooms, sort_mode=self.sort_mode, now=now)]
            self.room_matrix[floor] = {}
            self.floor_order[floor] = [r.slot for r in rooms]

            row_frame = tk.Frame(self.matrix_inner, bg="#161b22", pady=6)
            row_frame.pack(fill="x", anchor="w")
            tk.Label(row_frame, text=f"Floor {floor}", width=9, anchor="w", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc").pack(side="left", anchor="n", padx=(0, 8), pady=18)

            rooms_area = tk.Frame(row_frame, bg="#161b22")
            rooms_area.pack(side="left", fill="x", expand=True)

            for i, rm in enumerate(rooms):
                box = tk.Frame(rooms_area, width=box_w, height=ROOM_BOX_H, bg="#161b22")
                box.pack_propagate(False)
                box.grid(row=i // COLS_PER_ROW, column=i % COLS_PER_ROW, padx=ROOM_PAD_X, pady=ROOM_PAD_Y, sticky="w")

                btn = tk.Button(box, text="", takefocus=0, font=("Segoe UI", 10, "bold"), fg="#ffffff", activeforeground="#ffffff", relief="flat", bd=0, cursor="hand2", command=lambda f=rm.floor, s=rm.slot: self._select(f, s))
                btn.pack(fill="both", expand=True, padx=3, pady=3)

                num_lbl = tk.Label(box, text=str(rm.slot), font=("Segoe UI", 9, "bold"), fg="#ffffff", cursor="hand2")
                num_lbl.place(x=9, y=7)
                num_lbl.bind("<Button-1>", lambda _e, f=rm.floor, s=rm.slot: self._select(f, s))
                btn.num_lbl = num_lbl

                self._style_room(btn, rm, now)
                self.room_matrix[floor][rm.slot] = (btn, rm)
                self.room_boxes[(floor, rm.slot)] = box

            if f_idx < len(sorted_floors) - 1:
                tk.Frame(self.matrix_inner, height=2, bg="#f0f6fc").pack(fill="x", pady=6)

        if self.filter_mode != 0: self._relayout(box_w)
        self._update_details()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _select(self, floor: int, slot: int, scroll: bool = False) -> None:
        prev = self.selected
        self.selected = (floor, slot)
        now = int(datetime.now().timestamp())
        if prev and prev != self.selected and prev[0] in self.room_matrix and prev[1] in self.room_matrix[prev[0]]:
            self._style_room(*self.room_matrix[prev[0]][prev[1]], now)
        if floor in self.room_matrix and slot in self.room_matrix[floor]:
            self._style_room(*self.room_matrix[floor][slot], now)
        self._update_details()

        if scroll:
            box = self.room_boxes.get((floor, slot))
            if not box: return
            self.update_idletasks()
            bbox = self.canvas.bbox("all")
            if not bbox or bbox[3] <= bbox[1]: return
            y_top, w = 0, box
            while w is not None and w is not self.matrix_inner:
                y_top += w.winfo_y()
                w = w.master
            total_h, view_h, cur_top = bbox[3] - bbox[1], self.canvas.winfo_height(), self.canvas.canvasy(0)
            if y_top < cur_top:
                self.canvas.yview_moveto(max(0.0, y_top / total_h))
            elif y_top + ROOM_BOX_H + 8 > cur_top + view_h:
                self.canvas.yview_moveto(min(1.0, (y_top + ROOM_BOX_H + 8 - view_h) / total_h))

    def _get_selected_room(self) -> Room | None:
        if not self.selected: return None
        entry = self.room_matrix.get(self.selected[0], {}).get(self.selected[1])
        return entry[1] if entry else None

    def _update_details(self) -> None:
        rm = self._get_selected_room()
        if not rm:
            self.detail_info.config(text="Select a room button above to view details and actions.")
            return
        if rm.occupied:
            status = "OVERDUE" if rm.check_out_time - int(datetime.now().timestamp()) <= 0 else "OCCUPIED"
            self.detail_info.config(text=f"Floor {rm.floor} • Room {rm.slot}  (₱{rm.rate:,.2f}/hr)  —  {status}\nGuest: {rm.guest_name}   |   Contact: {rm.contact_number}   |   Check-Out: {format_ts(rm.check_out_time)}")
        else:
            self.detail_info.config(text=f"Floor {rm.floor} • Room {rm.slot}  (₱{rm.rate:,.2f}/hr)  —  AVAILABLE")

    def _update_single_room(self, floor: int, slot: int) -> None:
        rm = self.db.get_room(floor, slot)
        entry = self.room_matrix.get(floor, {}).get(slot)
        if not rm or not entry: return
        btn = entry[0]
        self.room_matrix[floor][slot] = (btn, rm)
        self._style_room(btn, rm, int(datetime.now().timestamp()))
        if self.selected == (floor, slot): self._update_details()
        if self.filter_mode != 0: self._relayout(self._box_width())

    def _on_key(self, event: tk.Event, seq: str) -> None:
        if event.widget.winfo_toplevel() is not self.parent or isinstance(event.widget, (tk.Entry, tk.Text, tk.Spinbox)) or not self.room_matrix: return
        if seq in ("s", "S"):
            self._toggle_sort()
        elif seq in ("f", "F"):
            self._toggle_filter()
        elif seq.isdigit():
            f = 10 if seq == "0" else int(seq)
            if self.floor_order.get(f): self._select(f, self.floor_order[f][0], scroll=True)
        elif seq == "<Return>":
            rm = self._get_selected_room()
            if rm: self._edit_rate() if self.is_admin else self._room_action("update" if rm.occupied else "checkin")
        elif seq in ("d", "D"):
            if not self.is_admin and self._get_selected_room() and self._get_selected_room().occupied: self._room_action("checkout")
        elif seq in ("<Left>", "<Right>", "<Up>", "<Down>"):
            floors = sorted(self.room_matrix.keys())
            if not self.selected or self.selected[0] not in self.room_matrix:
                first_slots = self.floor_order.get(floors[0], [])
                if first_slots: self._select(floors[0], first_slots[0], scroll=True)
                return
            cur_f, cur_s = self.selected
            slots = self.floor_order.get(cur_f, [])
            if not slots: return
            f_idx, s_idx = floors.index(cur_f), slots.index(cur_s) if cur_s in slots else 0
            if seq == "<Left>":
                if s_idx > 0: self._select(cur_f, slots[s_idx - 1], scroll=True)
                elif f_idx > 0 and self.floor_order.get(floors[f_idx - 1]): self._select(floors[f_idx - 1], self.floor_order[floors[f_idx - 1]][-1], scroll=True)
            elif seq == "<Right>":
                if s_idx < len(slots) - 1: self._select(cur_f, slots[s_idx + 1], scroll=True)
                elif f_idx < len(floors) - 1 and self.floor_order.get(floors[f_idx + 1]): self._select(floors[f_idx + 1], self.floor_order[floors[f_idx + 1]][0], scroll=True)
            elif seq == "<Up>" and f_idx > 0:
                ps = self.floor_order.get(floors[f_idx - 1], [])
                if ps: self._select(floors[f_idx - 1], ps[min(s_idx, len(ps) - 1)], scroll=True)
            elif seq == "<Down>" and f_idx < len(floors) - 1:
                ns = self.floor_order.get(floors[f_idx + 1], [])
                if ns: self._select(floors[f_idx + 1], ns[min(s_idx, len(ns) - 1)], scroll=True)

    # --- Staff Actions ---
    def _room_action(self, mode: str) -> None:
        rm = self._get_selected_room()
        if not rm:
            messagebox.showwarning("No Selection", "Please select a room first.", parent=self)
            return
        if mode == "checkin":
            if rm.occupied:
                messagebox.showerror("Room Occupied", "This room is already occupied.", parent=self)
                return
            dlg = RoomDialog(self, rm, "checkin")
            if not dlg.result: return
            guest, contact, dur_sec = dlg.result
            self.db.check_in(rm.floor, rm.slot, guest, contact, dur_sec / 3600.0, self.user.name)
            messagebox.showinfo("Checked In", f"{guest} checked into Floor {rm.floor} Room {rm.slot}.", parent=self)
        elif mode == "update":
            if not rm.occupied:
                messagebox.showwarning("Invalid Room", "Select an occupied room to update.", parent=self)
                return
            dlg = RoomDialog(self, rm, "update")
            if not dlg.result: return
            guest, contact, extra_sec = dlg.result
            self.db.update_room(rm.floor, rm.slot, guest, contact, extra_sec / 3600.0, self.user.name)
            messagebox.showinfo("Updated", f"Floor {rm.floor} Room {rm.slot} updated.", parent=self)
        elif mode == "checkout":
            if not rm.occupied:
                messagebox.showwarning("Invalid Room", "Select an occupied room to check out.", parent=self)
                return
            now = int(datetime.now().timestamp())
            desired_hrs = max(1, math.ceil((rm.check_out_time - rm.check_in_time) / 3600))
            desired_total = desired_hrs * rm.rate
            hrs = max(1, math.ceil((now - rm.check_in_time) / 3600))
            total = hrs * rm.rate
            msg = (
                f"Check out {rm.guest_name} from Floor {rm.floor} Room {rm.slot}?\n\n"
                f"Rate: ₱{rm.rate:,.2f}/hr\n"
                f"Desired Total: ₱{desired_total:,.2f} ({desired_hrs}h)\n"
                f"Actual Due: ₱{total:,.2f} ({hrs}h)"
            )
            if not messagebox.askyesno("Confirm Check-Out", msg, parent=self): return
            self.db.check_out(rm, total, self.user.name)
            messagebox.showinfo("Checked Out", f"Payment recorded: ₱{total:,.2f}", parent=self)
            for key in self.sales_totals:
                self.sales_totals[key] += total
                self.sales_counts[key] += 1
            self._render_kpis()
        self._update_single_room(rm.floor, rm.slot)

    # --- Admin Actions ---
    def _edit_rate(self) -> None:
        rm = self._get_selected_room()
        if not rm:
            messagebox.showwarning("No Selection", "Select a room first.", parent=self)
            return
        rate = simpledialog.askfloat("Edit Room Rate", f"New hourly rate for Floor {rm.floor} Room {rm.slot}:", minvalue=0.0, maxvalue=10000.0, initialvalue=rm.rate, parent=self)
        if rate is None: return
        self.db.update_rate(rm.floor, rm.slot, rate, self.user.name)
        self._update_single_room(rm.floor, rm.slot)

    def _manage_accounts(self) -> None:
        win = tk.Toplevel(self)
        win.title("Manage Staff Accounts")
        win.geometry("380x220")
        win.configure(bg="#161b22")
        win.resizable(False, False)
        win.grab_set()

        tk.Label(win, text="Select Account:", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc").pack(anchor="w", padx=20, pady=(20, 6))
        var = tk.StringVar(win)
        menu = tk.OptionMenu(win, var, "")
        menu.config(bg="#0d1117", fg="#f0f6fc", activebackground="#1f6feb", activeforeground="#ffffff", relief="flat", font=("Segoe UI", 11), highlightthickness=1, highlightbackground="#30363d")
        menu["menu"].config(bg="#0d1117", fg="#f0f6fc")
        menu.pack(fill="x", padx=20, pady=(0, 20))

        def reload_menu() -> None:
            m = menu["menu"]
            m.delete(0, "end")
            staff = self.db.list_staff()
            if not staff:
                var.set("No staff accounts")
                return
            for s in staff:
                m.add_command(label=f"{s.user} — {s.name}", command=lambda v=f"{s.user} — {s.name}": var.set(v))
            var.set(f"{staff[0].user} — {staff[0].name}")

        def create_user() -> None:
            name = simpledialog.askstring("Create User", "Full Name:", parent=win)
            if not name or not name.strip(): return
            uname = simpledialog.askstring("Create User", "Username:", parent=win)
            if not uname or not uname.strip(): return
            pwd = simpledialog.askstring("Create User", "Password:", show="•", parent=win)
            if not pwd: return
            try:
                self.db.add_staff(name.strip(), uname.strip(), pwd, self.user.name)
                reload_menu()
            except Exception as e:
                messagebox.showerror("Error", str(e), parent=win)

        def delete_user() -> None:
            val = var.get()
            if not val or val == "No staff accounts": return
            uname = val.split(" — ")[0]
            if messagebox.askyesno("Delete User", f"Delete account '@{uname}'?", parent=win):
                self.db.delete_staff(uname, self.user.name)
                reload_menu()

        btn_row = tk.Frame(win, bg="#161b22")
        btn_row.pack(fill="x", padx=20, pady=(0, 20))
        tk.Button(btn_row, text="Create User", command=create_user, font=("Segoe UI", 10, "bold"), bg="#238636", fg="#ffffff", relief="flat", padx=14, pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(btn_row, text="Delete User", command=delete_user, font=("Segoe UI", 10, "bold"), bg="#da3633", fg="#ffffff", relief="flat", padx=14, pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(6, 0))
        reload_menu()

    def _manage_floors_rooms(self) -> None:
        win = tk.Toplevel(self)
        win.title("Floors & Rooms")
        win.geometry("420x260")
        win.configure(bg="#161b22")
        win.resizable(False, False)
        win.grab_set()

        tk.Label(win, text="Select Floor:", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc").pack(anchor="w", padx=20, pady=(20, 6))
        var = tk.StringVar(win)
        info_lbl = tk.Label(win, text="", font=("Segoe UI", 10), bg="#161b22", fg="#8b949e")
        menu = tk.OptionMenu(win, var, "")
        menu.config(bg="#0d1117", fg="#f0f6fc", activebackground="#1f6feb", activeforeground="#ffffff", relief="flat", font=("Segoe UI", 11), highlightthickness=1, highlightbackground="#30363d")
        menu["menu"].config(bg="#0d1117", fg="#f0f6fc")
        menu.pack(fill="x", padx=20)
        info_lbl.pack(anchor="w", padx=20, pady=(6, 18))

        def cur_floor() -> int | None:
            return int(var.get().split(" ")[1]) if var.get().startswith("Floor ") else None

        def reload_menu() -> None:
            m = menu["menu"]
            m.delete(0, "end")
            floors = sorted(self.room_matrix.keys())
            if not floors:
                var.set("No floors")
                return
            for f in floors:
                m.add_command(label=f"Floor {f}", command=lambda v=f"Floor {f}": var.set(v))
            var.set(f"Floor {floors[0]}")

        var.trace_add("write", lambda *_: info_lbl.config(text=f"Rooms on Floor {cur_floor()}: {len(self.room_matrix.get(cur_floor(), {}))}" if cur_floor() else "No floors configured."))

        def do_floor(add: bool) -> None:
            if add:
                count = simpledialog.askinteger("Add Floor", "Number of rooms (1-20):", minvalue=1, maxvalue=20, initialvalue=4, parent=win)
                if count is None: return
                rate = simpledialog.askfloat("Add Floor", "Default hourly rate (₱):", minvalue=0.0, maxvalue=10000.0, initialvalue=150.0, parent=win)
                if rate is None: return
                self.db.add_floor(count, rate, self.user.name)
            else:
                f = cur_floor()
                if f is None or not messagebox.askyesno("Delete Floor", f"Delete Floor {f} and all its rooms?", parent=win): return
                self.db.delete_floor(f, self.user.name)
                if self.selected and self.selected[0] == f: self.selected = None
            self.rebuild_matrix()
            reload_menu()

        def do_room(add: bool) -> None:
            f = cur_floor()
            if f is None: return
            if add:
                rate = simpledialog.askfloat("Add Room", f"Hourly rate for new room on Floor {f}:", minvalue=0.0, maxvalue=10000.0, initialvalue=150.0, parent=win)
                if rate is None: return
                self.db.add_room(f, rate, self.user.name)
            else:
                floor_dict = self.room_matrix.get(f, {})
                if not floor_dict: return
                last = floor_dict[max(floor_dict.keys())][1]
                msg = f"Room {last.slot} on Floor {f} is occupied! Delete anyway?" if last.occupied else f"Delete Room {last.slot} on Floor {f}?"
                if not messagebox.askyesno("Delete Room", msg, parent=win): return
                self.db.delete_room(f, last.slot, self.user.name)
                if self.selected == (f, last.slot): self.selected = None
            self.rebuild_matrix()
            reload_menu()

        r1 = tk.Frame(win, bg="#161b22")
        r1.pack(fill="x", padx=20, pady=(0, 8))
        tk.Button(r1, text="+ Add Floor", command=lambda: do_floor(True), font=("Segoe UI", 10, "bold"), bg="#238636", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(r1, text="- Delete Floor", command=lambda: do_floor(False), font=("Segoe UI", 10, "bold"), bg="#8e1c24", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(6, 0))

        r2 = tk.Frame(win, bg="#161b22")
        r2.pack(fill="x", padx=20, pady=(0, 20))
        tk.Button(r2, text="+ Add Room", command=lambda: do_room(True), font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(r2, text="- Delete Last Room", command=lambda: do_room(False), font=("Segoe UI", 10, "bold"), bg="#da3633", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(6, 0))
        reload_menu()

    def _reset_system(self) -> None:
        if messagebox.askyesno("Reset System", "Delete ALL floors, rooms, sales, and logs?", parent=self):
            self.db.reset_system(self.user.name)
            self.selected = None
            self.sales_totals = {"daily": 0.0, "weekly": 0.0, "monthly": 0.0, "total": 0.0}
            self.sales_counts = {"daily": 0, "weekly": 0, "monthly": 0, "total": 0}
            self._render_kpis()
            self.rebuild_matrix()

    def _show_logs(self) -> None:
        open_logs_window(self, self.db, self.user)