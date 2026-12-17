from datetime import datetime
import tkinter as tk
from tkinter import messagebox, simpledialog

from src.database import Database
from src.models import Room, User


class AdminView(tk.Frame):
    def __init__(self, parent: tk.Tk, db: Database, user: User, on_logout) -> None:
        super().__init__(parent, bg="#0d1117")
        self.db = db
        self.user = user
        self.on_logout = on_logout
        self.selected: tuple[int, int] | None = None
        self.rooms_map: dict[int, list[Room]] = {}

        # Header
        header = tk.Frame(self, bg="#161b22", padx=20, pady=12, highlightthickness=1, highlightbackground="#30363d")
        header.pack(fill="x", padx=16, pady=(16, 10))
        tk.Label(header, text=f"ADMIN PANEL  •  {user.name}", font=("Segoe UI", 15, "bold"), bg="#161b22", fg="#f0f6fc").pack(side="left")
        tk.Button(header, text="Logout", command=self._logout, font=("Segoe UI", 10, "bold"), bg="#da3633", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right")
        tk.Button(header, text="Reset System", command=self._reset_system, font=("Segoe UI", 10, "bold"), bg="#9e6a03", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))
        tk.Button(header, text="Manage Staff", command=self._manage_staff, font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))
        tk.Button(header, text="System Logs", command=self._show_logs, font=("Segoe UI", 10, "bold"), bg="#30363d", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))

        # 2D Room Matrix Frame
        self.matrix_frame = tk.LabelFrame(
            self,
            text="  Rooms & Hourly Rates  ",
            font=("Segoe UI", 11, "bold"),
            bg="#161b22",
            fg="#f0f6fc",
            padx=14,
            pady=12,
        )
        self.matrix_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        # Room Details & Admin Controls UNDER the 2D Matrix Frame
        self.details_frame = tk.LabelFrame(
            self,
            text="  Selected Room Details & Admin Actions  ",
            font=("Segoe UI", 11, "bold"),
            bg="#161b22",
            fg="#f0f6fc",
            padx=16,
            pady=14,
        )
        self.details_frame.pack(fill="x", padx=16, pady=(0, 16))

        self.detail_info = tk.Label(
            self.details_frame,
            text="Select a room button above, or add a new floor/room.",
            font=("Segoe UI", 12),
            justify="left",
            bg="#161b22",
            fg="#e6edf3",
        )
        self.detail_info.pack(side="left", anchor="w")

        btn_bar = tk.Frame(self.details_frame, bg="#161b22")
        btn_bar.pack(side="right")
        tk.Button(btn_bar, text="+ Add Floor", command=self._add_floor, font=("Segoe UI", 10, "bold"), bg="#238636", fg="#ffffff", relief="flat", padx=12, pady=8, cursor="hand2").pack(side="left", padx=4)
        tk.Button(btn_bar, text="- Del Floor", command=self._delete_floor, font=("Segoe UI", 10, "bold"), bg="#8e1c24", fg="#ffffff", relief="flat", padx=12, pady=8, cursor="hand2").pack(side="left", padx=4)
        tk.Button(btn_bar, text="+ Add Room", command=self._add_room, font=("Segoe UI", 10, "bold"), bg="#238636", fg="#ffffff", relief="flat", padx=12, pady=8, cursor="hand2").pack(side="left", padx=4)
        tk.Button(btn_bar, text="Edit Rate", command=self._edit_rate, font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=12, pady=8, cursor="hand2").pack(side="left", padx=4)
        tk.Button(btn_bar, text="- Del Room", command=self._delete_room, font=("Segoe UI", 10, "bold"), bg="#da3633", fg="#ffffff", relief="flat", padx=12, pady=8, cursor="hand2").pack(side="left", padx=4)

        self.refresh()

    def refresh(self) -> None:
        for w in self.matrix_frame.winfo_children():
            w.destroy()

        self.rooms_map = self.db.get_rooms_by_floor()
        if not self.rooms_map:
            tk.Label(
                self.matrix_frame,
                text="No floors configured yet. Click '+ Add Floor' below to get started.",
                font=("Segoe UI", 12),
                bg="#161b22",
                fg="#8b949e",
            ).pack(pady=40)
            self._update_details()
            return

        for floor, rooms in self.rooms_map.items():
            row = tk.Frame(self.matrix_frame, bg="#161b22", pady=4)
            row.pack(fill="x", anchor="w")
            tk.Label(row, text=f"Floor {floor}", width=10, font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#8b949e").pack(side="left", padx=(0, 8))
            for rm in rooms:
                is_sel = self.selected == (rm.floor, rm.slot)
                bg = "#1f6feb" if is_sel else ("#9e6a03" if rm.occupied else "#196c2e")
                tk.Button(
                    row,
                    text=f"R{rm.slot}\n₱{rm.rate:,.0f}/hr",
                    width=11,
                    height=3,
                    font=("Segoe UI", 10, "bold"),
                    bg=bg,
                    fg="#ffffff",
                    relief="flat",
                    cursor="hand2",
                    command=lambda f=rm.floor, s=rm.slot: self._select(f, s),
                ).pack(side="left", padx=4)

        self._update_details()

    def _select(self, floor: int, slot: int) -> None:
        self.selected = (floor, slot)
        self.refresh()

    def _get_selected_room(self) -> Room | None:
        if not self.selected: return None
        f, s = self.selected
        for rm in self.rooms_map.get(f, []):
            if rm.slot == s: return rm
        return None

    def _update_details(self) -> None:
        rm = self._get_selected_room()
        if not rm:
            self.detail_info.config(text="Select a room button above, or add a new floor/room.")
            return
        status = f"Occupied ({rm.guest_name})" if rm.occupied else "Available"
        self.detail_info.config(text=f"Floor {rm.floor} • Room {rm.slot}   |   Rate: ₱{rm.rate:,.2f}/hr   |   Status: {status}")

    def _add_floor(self) -> None:
        count = simpledialog.askinteger("Add Floor", "Number of rooms (1-20):", minvalue=1, maxvalue=20, initialvalue=4, parent=self)
        if count is None: return
        rate = simpledialog.askfloat("Add Floor", "Default hourly rate (₱):", minvalue=0.0, maxvalue=10000.0, initialvalue=150.0, parent=self)
        if rate is None: return
        self.db.add_floor(count, rate, self.user.name)
        self.refresh()

    def _delete_floor(self) -> None:
        rm = self._get_selected_room()
        if not rm:
            messagebox.showwarning("No Selection", "Select any room on the floor you want to delete.")
            return
        if messagebox.askyesno("Confirm Delete Floor", f"Delete Floor {rm.floor} and all its rooms?"):
            self.db.delete_floor(rm.floor, self.user.name)
            self.selected = None
            self.refresh()

    def _add_room(self) -> None:
        rm = self._get_selected_room()
        if not rm:
            messagebox.showwarning("No Selection", "Select any room on the floor you want to add a room to.")
            return
        rate = simpledialog.askfloat("Add Room", f"Hourly rate for new room on Floor {rm.floor}:", minvalue=0.0, maxvalue=10000.0, initialvalue=rm.rate, parent=self)
        if rate is None: return
        self.db.add_room(rm.floor, rate, self.user.name)
        self.refresh()

    def _edit_rate(self) -> None:
        rm = self._get_selected_room()
        if not rm:
            messagebox.showwarning("No Selection", "Select a room first.")
            return
        rate = simpledialog.askfloat("Edit Rate", f"New hourly rate for Floor {rm.floor} Room {rm.slot}:", minvalue=0.0, maxvalue=10000.0, initialvalue=rm.rate, parent=self)
        if rate is None: return
        self.db.update_rate(rm.floor, rm.slot, rate, self.user.name)
        self.refresh()

    def _delete_room(self) -> None:
        rm = self._get_selected_room()
        if not rm:
            messagebox.showwarning("No Selection", "Select a room first.")
            return
        msg = f"Room {rm.slot} is occupied! Delete anyway?" if rm.occupied else f"Delete Floor {rm.floor} Room {rm.slot}?"
        if messagebox.askyesno("Confirm Delete Room", msg):
            self.db.delete_room(rm.floor, rm.slot, self.user.name)
            self.selected = None
            self.refresh()

    def _manage_staff(self) -> None:
        win = tk.Toplevel(self)
        win.title("Manage Staff")
        win.geometry("460x360")
        win.configure(bg="#0d1117")
        lb = tk.Listbox(win, bg="#161b22", fg="#f0f6fc", font=("Segoe UI", 11), selectbackground="#1f6feb", relief="flat")
        lb.pack(fill="both", expand=True, padx=14, pady=14)

        def reload_list() -> None:
            lb.delete(0, tk.END)
            for s in self.db.list_staff():
                lb.insert(tk.END, f"{s.user} — {s.name}")

        def add_one() -> None:
            name = simpledialog.askstring("Add Staff", "Full Name:", parent=win)
            if not name or not name.strip(): return
            uname = simpledialog.askstring("Add Staff", "Username:", parent=win)
            if not uname or not uname.strip(): return
            pwd = simpledialog.askstring("Add Staff", "Password:", show="*", parent=win)
            if not pwd: return
            try:
                self.db.add_staff(name.strip(), uname.strip(), pwd, self.user.name)
                reload_list()
            except Exception as e:
                messagebox.showerror("Error", str(e), parent=win)

        def del_one() -> None:
            sel = lb.curselection()
            if not sel: return
            uname = lb.get(sel[0]).split(" — ")[0]
            if messagebox.askyesno("Delete Staff", f"Delete account '@{uname}'?", parent=win):
                self.db.delete_staff(uname, self.user.name)
                reload_list()

        row = tk.Frame(win, bg="#0d1117")
        row.pack(fill="x", padx=14, pady=(0, 14))
        tk.Button(row, text="+ Add Staff", command=add_one, bg="#238636", fg="#ffffff", relief="flat", padx=14, pady=6).pack(side="left", padx=(0, 8))
        tk.Button(row, text="- Delete Selected", command=del_one, bg="#da3633", fg="#ffffff", relief="flat", padx=14, pady=6).pack(side="left")
        reload_list()

    def _show_logs(self) -> None:
        logs = self.db.get_logs(include_admin=True)
        win = tk.Toplevel(self)
        win.title("System Activity Logs")
        win.geometry("720x440")
        win.configure(bg="#0d1117")
        text = tk.Text(win, bg="#161b22", fg="#e6edf3", font=("Consolas", 10), relief="flat", padx=12, pady=12)
        text.pack(fill="both", expand=True, padx=12, pady=12)
        for l in logs:
            ts = datetime.fromtimestamp(l.timestamp).strftime("%b %d, %Y %I:%M %p")
            text.insert(tk.END, f"[{ts}] [{l.category}] {l.title} ({l.actor}) - {l.details}\n")
        text.config(state="disabled")

    def _reset_system(self) -> None:
        if messagebox.askyesno("Reset System", "Delete ALL floors, rooms, sales, and logs?"):
            self.db.reset_system(self.user.name)
            self.selected = None
            self.refresh()

    def _logout(self) -> None:
        if messagebox.askyesno("Logout", "Return to login screen?"): self.on_logout()