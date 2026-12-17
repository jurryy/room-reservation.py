from datetime import datetime
import math
import re
import tkinter as tk
from tkinter import messagebox, simpledialog

from src.format import formatTimeLeft, formatTs
from src.log import openLogsWindow
from src.models import UserRole
from src.sort import sortFloor

COLS_PER_ROW = 10
ROOM_BOX_H = 68
ROOM_PAD_X = 4
ROOM_PAD_Y = 3
FLOOR_LABEL_W = 92
SORT_LABELS = ["Sort: Default", "Sort: ASC", "Sort: DESC"]
FILTER_LABELS = ["Filter: All", "Filter: Vacant", "Filter: Occupied", "Filter: Overdue", "Filter: Not Overdue"]


class RoomDialog(tk.Toplevel):
    def __init__(self, parent, room, mode):
        super().__init__(parent)
        self.room = room
        self.mode = mode
        self.result = None
        self.nowTs = int(datetime.now().timestamp())

        self.title(f"{'Check In' if mode == 'checkin' else 'Update Room'} — Floor {room.floor} Room {room.slot}")
        self.configure(bg="#161b22")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        body = tk.Frame(self, bg="#161b22", padx=24, pady=20)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=f"Floor {room.floor}  •  Room {room.slot}   (₱{room.rate:,.2f} / hr)", font=("Segoe UI", 13, "bold"), bg="#161b22", fg="#79c0ff").pack(anchor="w", pady=(0, 14))

        tk.Label(body, text="Guest Name", font=("Segoe UI", 10, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
        self.guestEntry = tk.Entry(body, font=("Segoe UI", 12), bg="#0d1117", fg="#f0f6fc", insertbackground="#f0f6fc", relief="flat", highlightthickness=1, highlightbackground="#30363d", highlightcolor="#58a6ff")
        self.guestEntry.pack(fill="x", ipady=5, pady=(2, 10))
        if mode == "update": self.guestEntry.insert(0, room.guestName)

        tk.Label(body, text="Contact Number (09XXXXXXXXX)", font=("Segoe UI", 10, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
        self.contactVar = tk.StringVar(value=room.contactNumber if mode == "update" else "")
        cVcmd = (self.register(lambda v: v == "" or (len(v) <= 11 and v.isdigit())), "%P")
        self.contactEntry = tk.Entry(body, textvariable=self.contactVar, validate="key", validatecommand=cVcmd, font=("Segoe UI", 12), bg="#0d1117", fg="#f0f6fc", insertbackground="#f0f6fc", relief="flat", highlightthickness=1, highlightbackground="#30363d", highlightcolor="#58a6ff")
        self.contactEntry.pack(fill="x", ipady=5, pady=(2, 12))

        tk.Label(body, text="Stay Duration (Days / Hours / Minutes)" if mode == "checkin" else "Add Extra Time (Days / Hours / Minutes)", font=("Segoe UI", 10, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w", pady=(0, 4))
        timeRow = tk.Frame(body, bg="#161b22")
        timeRow.pack(fill="x", pady=(0, 14))
        timeRow.columnconfigure((0, 1, 2), weight=1, uniform="t")

        dVcmd = (self.register(lambda v: v == "" or v.isdigit()), "%P")
        self.daysVar = tk.StringVar(value="0")
        self.hoursVar = tk.StringVar(value="3" if mode == "checkin" else "0")
        self.minsVar = tk.StringVar(value="0")
        spins = []
        for idx, (label, var, lo, hi) in enumerate([("Days (0-100)", self.daysVar, 0, 100), ("Hours (0-24)", self.hoursVar, 0, 24), ("Mins (0-59)", self.minsVar, 0, 59)]):
            col = tk.Frame(timeRow, bg="#161b22")
            col.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 6, 0))
            tk.Label(col, text=label, font=("Segoe UI", 9, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
            sb = tk.Spinbox(col, from_=lo, to=hi, width=6, textvariable=var, validate="key", validatecommand=dVcmd, justify="center", font=("Segoe UI", 12, "bold"), bg="#0d1117", fg="#f0f6fc", buttonbackground="#30363d", insertbackground="#f0f6fc", relief="flat", highlightthickness=1, highlightbackground="#30363d", highlightcolor="#58a6ff", command=self.refreshTs)
            sb.pack(fill="x", ipady=5, pady=(2, 0))
            sb.bind("<FocusOut>", lambda _e, v=var, a=lo, b=hi: self.clamp(v, a, b))
            var.trace_add("write", lambda *_: self.refreshTs())
            spins.append(sb)

        tsBox = tk.Frame(body, bg="#0d1117", padx=12, pady=10, highlightthickness=1, highlightbackground="#30363d")
        tsBox.pack(fill="x", pady=(0, 18))
        self.cinVar, self.coutVar = tk.StringVar(), tk.StringVar()
        for label, var in [("Checked In:", self.cinVar), ("New Check-Out:" if mode == "update" else "Check-Out:", self.coutVar)]:
            r = tk.Frame(tsBox, bg="#0d1117")
            r.pack(fill="x", pady=2)
            tk.Label(r, text=label, width=14, anchor="w", font=("Segoe UI", 10, "bold"), bg="#0d1117", fg="#8b949e").pack(side="left")
            tk.Entry(r, textvariable=var, state="readonly", takefocus=0, readonlybackground="#0d1117", fg="#7ee787", font=("Segoe UI", 10, "bold"), relief="flat", bd=0).pack(side="left", fill="x", expand=True)

        btns = tk.Frame(body, bg="#161b22")
        btns.pack(fill="x")
        tk.Button(btns, text="OK", command=self.submit, takefocus=0, font=("Segoe UI", 11, "bold"), bg="#238636", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(btns, text="Cancel", command=self.destroy, takefocus=0, font=("Segoe UI", 11, "bold"), bg="#30363d", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(6, 0))

        chain = [self.guestEntry, self.contactEntry, *spins]
        for i, w in enumerate(chain):
            w.bind("<Tab>", lambda _e, i=i: (chain[(i + 1) % len(chain)].focus_set(), "break")[1])
            w.bind("<Shift-Tab>", lambda _e, i=i: (chain[(i - 1) % len(chain)].focus_set(), "break")[1])
            w.bind("<Return>", (lambda _e: self.submit()) if i == len(chain) - 1 else (lambda _e, i=i: (chain[(i + 1) % len(chain)].focus_set(), "break")[1]))

        self.bind("<Escape>", lambda _e: self.destroy())
        self.dur = lambda: self.clamp(self.daysVar, 0, 100) * 86400 + self.clamp(self.hoursVar, 0, 24) * 3600 + self.clamp(self.minsVar, 0, 59) * 60
        self.refreshTs()
        self.update_idletasks()
        w, h = max(460, self.winfo_reqwidth()), self.winfo_reqheight()
        self.geometry(f"{w}x{h}+{(self.winfo_screenwidth() - w) // 2}+{(self.winfo_screenheight() - h) // 2}")
        self.guestEntry.focus_force()
        self.grab_set()
        self.wait_window(self)

    def clamp(self, var, lo, hi):
        raw = var.get().strip()
        val = max(lo, min(hi, int(raw) if raw.isdigit() else lo))
        if raw != "" and str(val) != raw: var.set(str(val))
        return val

    def refreshTs(self):
        try: dur = self.dur()
        except Exception: return
        self.cinVar.set(formatTs(self.nowTs if self.mode == "checkin" else self.room.checkInTime))
        self.coutVar.set(formatTs((self.nowTs if self.mode == "checkin" else self.room.checkOutTime) + dur))

    def submit(self):
        guest, contact, dur = self.guestEntry.get().strip(), self.contactVar.get().strip(), self.dur()
        if not guest:
            messagebox.showerror("Missing Guest Name", "Please enter a guest name.", parent=self)
            return
        if not re.fullmatch(r"09\d{9}", contact):
            messagebox.showerror("Invalid Contact", "Contact number must be 11 digits starting with 09.", parent=self)
            return
        if self.mode == "checkin" and dur <= 0:
            messagebox.showerror("Invalid Time", "Please set a stay duration greater than 0.", parent=self)
            return
        self.result = (guest, contact, dur)
        self.destroy()


class StaffView(tk.Frame):
    def __init__(self, parent, db, user, onLogout):
        super().__init__(parent, bg="#0d1117")
        self.parent, self.db, self.user, self.onLogout = parent, db, user, onLogout
        self.isAdmin = user.role == UserRole.ADMIN
        self.selected = None
        self.logsWin = None
        self.sortMode = self.filterMode = self.lastBoxW = 0
        self.tickJob = None
        self.roomMatrix, self.roomBoxes, self.floorOrder = {}, {}, {}
        self.kpiLabels, self.kpiCountLabels = {}, {}

        # Header
        header = tk.Frame(self, bg="#161b22", padx=20, pady=12, highlightthickness=1, highlightbackground="#30363d")
        header.pack(fill="x", padx=16, pady=(16, 10))
        tk.Button(header, text="Logout / Exit", command=lambda: messagebox.askyesno("Logout / Exit", "Return to login dialog?", parent=self) and self.onLogout(), font=("Segoe UI", 10, "bold"), bg="#da3633", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="left", padx=(0, 14))
        tk.Label(header, text=f"{'ADMIN PANEL' if self.isAdmin else 'FRONT DESK'}  •  {user.name}", font=("Segoe UI", 15, "bold"), bg="#161b22", fg="#f0f6fc").pack(side="left")

        tk.Button(header, text="Activity Logs", command=self.openLogs, font=("Segoe UI", 10, "bold"), bg="#30363d", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right")
        self.sortBtn = tk.Button(header, text=SORT_LABELS[0], command=self.toggleSort, font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2")
        self.sortBtn.pack(side="right", padx=(0, 8))
        self.filterBtn = tk.Button(header, text=FILTER_LABELS[0], command=self.toggleFilter, font=("Segoe UI", 10, "bold"), bg="#30363d", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2")
        self.filterBtn.pack(side="right", padx=(0, 8))
        if self.isAdmin:
            tk.Button(header, text="Reset System", command=self.resetSystem, font=("Segoe UI", 10, "bold"), bg="#9e6a03", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))
            tk.Button(header, text="Floors & Rooms", command=self.manageFloorsRooms, font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))
            tk.Button(header, text="Manage Accounts", command=self.manageAccounts, font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))

        # KPI Strip
        kpiRow = tk.Frame(self, bg="#0d1117")
        kpiRow.pack(fill="x", padx=16, pady=(0, 10))
        for i, (key, title) in enumerate([("daily", "TODAY"), ("weekly", "THIS WEEK"), ("monthly", "THIS MONTH"), ("total", "ALL-TIME")]):
            box = tk.Frame(kpiRow, bg="#161b22", padx=14, pady=8, highlightthickness=1, highlightbackground="#30363d")
            box.pack(side="left", fill="x", expand=True, padx=(0 if i == 0 else 8, 0))
            tk.Label(box, text=title, font=("Segoe UI", 9, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
            self.kpiLabels[key] = tk.Label(box, text="₱0.00", font=("Segoe UI", 14, "bold"), bg="#161b22", fg="#7ee787")
            self.kpiLabels[key].pack(anchor="w")
            self.kpiCountLabels[key] = tk.Label(box, text="0 checkouts", font=("Segoe UI", 9), bg="#161b22", fg="#8b949e")
            self.kpiCountLabels[key].pack(anchor="w")

        # Matrix
        matrixFrame = tk.LabelFrame(self, text="  Rooms & Hourly Rates  " if self.isAdmin else "  Room Matrix  ", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc", padx=8, pady=8)
        matrixFrame.pack(fill="both", expand=True, padx=16, pady=(0, 16 if self.isAdmin else 10))
        self.canvas = tk.Canvas(matrixFrame, bg="#161b22", highlightthickness=0, bd=0)
        sb = tk.Scrollbar(matrixFrame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.matrixInner = tk.Frame(self.canvas, bg="#161b22", padx=6, pady=4)
        self.canvasWin = self.canvas.create_window((0, 0), window=self.matrixInner, anchor="nw")
        self.matrixInner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self.onCanvasCfg)

        onWheel = lambda e, step=None: self.canvas.yview_scroll(step if step is not None else int(-1 * (e.delta / 120)), "units") if e.widget.winfo_toplevel() is self.parent else None
        self.canvas.bind_all("<MouseWheel>", onWheel)
        self.canvas.bind_all("<Button-4>", lambda e: onWheel(e, -2))
        self.canvas.bind_all("<Button-5>", lambda e: onWheel(e, 2))

        # Details & Actions
        if not self.isAdmin:
            details = tk.LabelFrame(self, text="  Room Details & Actions  ", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc", padx=16, pady=14)
            details.pack(fill="x", padx=16, pady=(0, 16))
            self.detailInfo = tk.Label(details, text="Select a room button above to view details and actions.", font=("Segoe UI", 12), justify="left", bg="#161b22", fg="#e6edf3")
            self.detailInfo.pack(side="left", anchor="w")

            btnBar = tk.Frame(details, bg="#161b22")
            btnBar.pack(side="right")
            for label, mode, color in [("Check In", "checkin", "#238636"), ("Update Room", "update", "#1f6feb"), ("Check Out", "checkout", "#da3633")]:
                tk.Button(btnBar, text=label, command=lambda m=mode: self.roomAction(m), font=("Segoe UI", 11, "bold"), bg=color, fg="#ffffff", relief="flat", padx=16, pady=8, cursor="hand2").pack(side="left", padx=4)

        self.bindSeqs = ["<Left>", "<Right>", "<Up>", "<Down>", "<Return>", "d", "D", "s", "S", "f", "F", "l", "L", *[str(n) for n in range(10)]]
        for seq in self.bindSeqs: self.parent.bind(seq, lambda e, s=seq: self.onKey(e, s), add="+")
        self.bind("<Destroy>", self.onDestroy)

        self.selectedRoom = lambda: self.roomMatrix.get(self.selected[0], {}).get(self.selected[1], (None, None))[1] if self.selected else None
        self.salesTotals, self.salesCounts = self.db.getSalesSummary()
        self.renderKpis()
        self.update_idletasks()
        self.rebuildMatrix()
        self.tick()

    def openLogs(self):
        if self.logsWin and self.logsWin.winfo_exists():
            self.logsWin.deiconify()
            self.logsWin.lift()
            self.logsWin.focus_force()
            return
        self.logsWin = openLogsWindow(self, self.db, self.user)

    def onDestroy(self, e):
        if e.widget is not self: return
        if self.tickJob: self.after_cancel(self.tickJob)
        for seq in self.bindSeqs: self.parent.unbind(seq)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"): self.canvas.unbind_all(seq)

    def boxWidth(self, width=None):
        w = width if width is not None else self.canvas.winfo_width()
        if w <= 1: w = self.winfo_screenwidth() - 80
        return max(88, ((w - FLOOR_LABEL_W - 28) // COLS_PER_ROW) - (2 * ROOM_PAD_X))

    def onCanvasCfg(self, e):
        self.canvas.itemconfigure(self.canvasWin, width=e.width)
        boxW = self.boxWidth(e.width)
        if boxW != self.lastBoxW and self.roomMatrix:
            self.lastBoxW = boxW
            self.relayout(boxW)

    def renderKpis(self):
        for k, lbl in self.kpiLabels.items():
            lbl.config(text=f"₱{self.salesTotals[k]:,.2f}")
            cnt = self.salesCounts[k]
            self.kpiCountLabels[k].config(text=f"{cnt} checkout{'' if cnt == 1 else 's'}")

    def styleRoom(self, btn, rm, now):
        if self.isAdmin:
            bg, abg, sub = ("#9e6a03", "#bb8009", f"₱{rm.rate:,.0f}/hr") if rm.occupied else ("#196c2e", "#238636", f"₱{rm.rate:,.0f}/hr")
        elif rm.occupied:
            rem = rm.checkOutTime - now
            bg, abg, sub = ("#b62324", "#da3633", f"OVERDUE\n{formatTimeLeft(rem)}") if rem <= 0 else ("#484f58", "#6e7681", formatTimeLeft(rem))
        else:
            bg, abg, sub = "#196c2e", "#238636", f"₱{rm.rate:,.0f}/hr"
        btn.config(text=sub, bg=bg, activebackground=abg)
        btn.master.config(bg="#58a6ff" if self.selected == (rm.floor, rm.slot) else "#161b22")
        btn.numLbl.config(bg=bg)

    def tick(self):
        if not self.isAdmin:
            now, relayout = int(datetime.now().timestamp()), False
            for fDict in self.roomMatrix.values():
                for btn, rm in fDict.values():
                    if rm.occupied:
                        if self.filterMode in (3, 4) and rm.checkOutTime - now == 0: relayout = True
                        self.styleRoom(btn, rm, now)
            if relayout: self.relayout(self.boxWidth())
        self.tickJob = self.after(1000, self.tick)

    def toggleSort(self):
        self.sortMode = (self.sortMode + 1) % 3
        self.sortBtn.config(text=SORT_LABELS[self.sortMode])
        self.relayout(self.boxWidth())

    def toggleFilter(self):
        self.filterMode = (self.filterMode + 1) % 5
        self.filterBtn.config(text=FILTER_LABELS[self.filterMode])
        self.relayout(self.boxWidth())

    def relayout(self, boxW):
        now = int(datetime.now().timestamp())
        for f, fDict in sorted(self.roomMatrix.items()):
            visible = [
                r for r in (fDict[s][1] for s in sorted(fDict))
                if self.filterMode == 0
                or (self.filterMode == 1 and not r.occupied)
                or (self.filterMode == 2 and r.occupied)
                or (self.filterMode == 3 and r.occupied and r.checkOutTime - now <= 0)
                or (self.filterMode == 4 and r.occupied and r.checkOutTime - now > 0)
            ]
            ordered = [visible[i].slot for i in sortFloor(visible, self.sortMode, now)]
            self.floorOrder[f] = ordered
            for s in fDict:
                if s not in ordered: self.roomBoxes[(f, s)].grid_remove()
            for i, s in enumerate(ordered):
                box = self.roomBoxes[(f, s)]
                box.config(width=boxW)
                box.grid(row=i // COLS_PER_ROW, column=i % COLS_PER_ROW, padx=ROOM_PAD_X, pady=ROOM_PAD_Y, sticky="w")
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def rebuildMatrix(self):
        for w in self.matrixInner.winfo_children(): w.destroy()
        self.roomMatrix.clear()
        self.roomBoxes.clear()
        self.floorOrder.clear()

        roomsByFloor = self.db.getRoomsByFloor()
        if not roomsByFloor:
            msg = "No floors configured yet. Click 'Floors & Rooms' above to add some." if self.isAdmin else "No rooms configured yet. Ask an Admin to add floors and rooms."
            tk.Label(self.matrixInner, text=msg, font=("Segoe UI", 12), bg="#161b22", fg="#8b949e").pack(pady=40)
            self.updateDetails()
            return

        boxW = self.lastBoxW = self.boxWidth()
        now = int(datetime.now().timestamp())
        floors = sorted(roomsByFloor)

        for idx, floor in enumerate(floors):
            fRooms = roomsByFloor[floor]
            rooms = [fRooms[i] for i in sortFloor(fRooms, self.sortMode, now)]
            self.roomMatrix[floor] = {}
            self.floorOrder[floor] = [r.slot for r in rooms]

            row = tk.Frame(self.matrixInner, bg="#161b22", pady=6)
            row.pack(fill="x", anchor="w")
            tk.Label(row, text=f"Floor {floor}", width=9, anchor="w", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc").pack(side="left", anchor="n", padx=(0, 8), pady=18)

            area = tk.Frame(row, bg="#161b22")
            area.pack(side="left", fill="x", expand=True)
            for i, rm in enumerate(rooms):
                box = tk.Frame(area, width=boxW, height=ROOM_BOX_H, bg="#161b22")
                box.pack_propagate(False)
                box.grid(row=i // COLS_PER_ROW, column=i % COLS_PER_ROW, padx=ROOM_PAD_X, pady=ROOM_PAD_Y, sticky="w")
                btn = tk.Button(box, text="", takefocus=0, font=("Segoe UI", 10, "bold"), fg="#ffffff", activeforeground="#ffffff", relief="flat", bd=0, cursor="hand2", command=lambda f=rm.floor, s=rm.slot: self.select(f, s))
                btn.pack(fill="both", expand=True, padx=3, pady=3)
                btn.numLbl = tk.Label(box, text=str(rm.slot), font=("Segoe UI", 9, "bold"), fg="#ffffff", cursor="hand2")
                btn.numLbl.place(x=9, y=7)
                btn.numLbl.bind("<Button-1>", lambda _e, f=rm.floor, s=rm.slot: self.select(f, s))
                self.styleRoom(btn, rm, now)
                self.roomMatrix[floor][rm.slot] = (btn, rm)
                self.roomBoxes[(floor, rm.slot)] = box

            if idx < len(floors) - 1:
                tk.Frame(self.matrixInner, height=2, bg="#f0f6fc").pack(fill="x", pady=6)

        if self.filterMode != 0: self.relayout(boxW)
        self.updateDetails()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def select(self, floor, slot, scroll=False):
        prev, self.selected = self.selected, (floor, slot)
        now = int(datetime.now().timestamp())
        for coord in (prev, self.selected):
            if coord and coord[1] in self.roomMatrix.get(coord[0], {}):
                self.styleRoom(*self.roomMatrix[coord[0]][coord[1]], now)
        self.updateDetails()

        if scroll and (box := self.roomBoxes.get((floor, slot))):
            self.update_idletasks()
            bbox = self.canvas.bbox("all")
            if not bbox or bbox[3] <= bbox[1]: return
            yTop, w = 0, box
            while w and w is not self.matrixInner:
                yTop += w.winfo_y()
                w = w.master
            totalH, viewH, curTop = bbox[3] - bbox[1], self.canvas.winfo_height(), self.canvas.canvasy(0)
            if yTop < curTop:
                self.canvas.yview_moveto(max(0.0, yTop / totalH))
            elif yTop + ROOM_BOX_H + 8 > curTop + viewH:
                self.canvas.yview_moveto(min(1.0, (yTop + ROOM_BOX_H + 8 - viewH) / totalH))

    def updateDetails(self):
        if self.isAdmin: return
        rm = self.selectedRoom()
        if not rm:
            self.detailInfo.config(text="Select a room button above to view details and actions.")
        elif rm.occupied:
            status = "OVERDUE" if rm.checkOutTime <= int(datetime.now().timestamp()) else "OCCUPIED"
            self.detailInfo.config(text=f"Floor {rm.floor} • Room {rm.slot}  (₱{rm.rate:,.2f}/hr)  —  {status}\nGuest: {rm.guestName}   |   Contact: {rm.contactNumber}   |   Check-Out: {formatTs(rm.checkOutTime)}")
        else:
            self.detailInfo.config(text=f"Floor {rm.floor} • Room {rm.slot}  (₱{rm.rate:,.2f}/hr)  —  AVAILABLE")

    def refreshRoom(self, floor, slot):
        rm = self.db.getRoom(floor, slot)
        entry = self.roomMatrix.get(floor, {}).get(slot)
        if not rm or not entry: return
        self.roomMatrix[floor][slot] = (entry[0], rm)
        self.styleRoom(entry[0], rm, int(datetime.now().timestamp()))
        if self.selected == (floor, slot): self.updateDetails()
        if self.filterMode != 0: self.relayout(self.boxWidth())

    def onKey(self, e, seq):
        if e.widget.winfo_toplevel() is not self.parent or isinstance(e.widget, (tk.Entry, tk.Text, tk.Spinbox)) or not self.roomMatrix: return
        if seq in ("s", "S"): self.toggleSort()
        elif seq in ("f", "F"): self.toggleFilter()
        elif seq in ("l", "L"): self.openLogs()
        elif seq.isdigit():
            f = 10 if seq == "0" else int(seq)
            if self.floorOrder.get(f): self.select(f, self.floorOrder[f][0], True)
        elif seq == "<Return>":
            if rm := self.selectedRoom():
                self.editRate() if self.isAdmin else self.roomAction("update" if rm.occupied else "checkin")
        elif seq in ("d", "D") and not self.isAdmin:
            if (rm := self.selectedRoom()) and rm.occupied: self.roomAction("checkout")
        elif seq in ("<Left>", "<Right>", "<Up>", "<Down>"):
            floors = sorted(self.roomMatrix)
            if not self.selected or self.selected[0] not in self.roomMatrix:
                if slots := self.floorOrder.get(floors[0]): self.select(floors[0], slots[0], True)
                return
            cf, cs = self.selected
            slots = self.floorOrder.get(cf, [])
            if not slots: return
            fi, si = floors.index(cf), slots.index(cs) if cs in slots else 0
            if seq == "<Left>":
                if si > 0: self.select(cf, slots[si - 1], True)
                elif fi > 0 and (ps := self.floorOrder.get(floors[fi - 1])): self.select(floors[fi - 1], ps[-1], True)
            elif seq == "<Right>":
                if si < len(slots) - 1: self.select(cf, slots[si + 1], True)
                elif fi < len(floors) - 1 and (ns := self.floorOrder.get(floors[fi + 1])): self.select(floors[fi + 1], ns[0], True)
            elif seq == "<Up>" and fi > 0 and (ps := self.floorOrder.get(floors[fi - 1])):
                self.select(floors[fi - 1], ps[min(si, len(ps) - 1)], True)
            elif seq == "<Down>" and fi < len(floors) - 1 and (ns := self.floorOrder.get(floors[fi + 1])):
                self.select(floors[fi + 1], ns[min(si, len(ns) - 1)], True)

    def roomAction(self, mode):
        rm = self.selectedRoom()
        if not rm:
            messagebox.showwarning("No Selection", "Please select a room first.", parent=self)
            return
        if mode == "checkin":
            if rm.occupied:
                messagebox.showerror("Room Occupied", "This room is already occupied.", parent=self)
                return
            if not (res := RoomDialog(self, rm, "checkin").result): return
            self.db.checkIn(rm.floor, rm.slot, res[0], res[1], res[2] / 3600.0, self.user.name)
            messagebox.showinfo("Checked In", f"{res[0]} checked into Floor {rm.floor} Room {rm.slot}.", parent=self)
        elif mode == "update":
            if not rm.occupied:
                messagebox.showwarning("Invalid Room", "Select an occupied room to update.", parent=self)
                return
            if not (res := RoomDialog(self, rm, "update").result): return
            self.db.updateRoom(rm.floor, rm.slot, res[0], res[1], res[2] / 3600.0, self.user.name)
            messagebox.showinfo("Updated", f"Floor {rm.floor} Room {rm.slot} updated.", parent=self)
        elif mode == "checkout":
            if not rm.occupied:
                messagebox.showwarning("Invalid Room", "Select an occupied room to check out.", parent=self)
                return
            now = int(datetime.now().timestamp())
            dHrs = max(1, math.ceil((rm.checkOutTime - rm.checkInTime) / 3600))
            hrs = max(1, math.ceil((now - rm.checkInTime) / 3600))
            total = hrs * rm.rate
            msg = f"Check out {rm.guestName} from Floor {rm.floor} Room {rm.slot}?\n\nRate: ₱{rm.rate:,.2f}/hr\nDesired Total: ₱{dHrs * rm.rate:,.2f} ({dHrs}h)\nActual Due: ₱{total:,.2f} ({hrs}h)"
            if not messagebox.askyesno("Confirm Check-Out", msg, parent=self): return
            self.db.checkOut(rm, total, self.user.name)
            messagebox.showinfo("Checked Out", f"Payment recorded: ₱{total:,.2f}", parent=self)
            for k in self.salesTotals:
                self.salesTotals[k] += total
                self.salesCounts[k] += 1
            self.renderKpis()
        self.refreshRoom(rm.floor, rm.slot)

    def editRate(self):
        rm = self.selectedRoom()
        if not rm:
            messagebox.showwarning("No Selection", "Select a room first.", parent=self)
            return
        rate = simpledialog.askfloat("Edit Room Rate", f"New hourly rate for Floor {rm.floor} Room {rm.slot}:", minvalue=0.0, maxvalue=10000.0, initialvalue=rm.rate, parent=self)
        if rate is not None:
            self.db.updateRate(rm.floor, rm.slot, rate, self.user.name)
            self.refreshRoom(rm.floor, rm.slot)

    def manageAccounts(self):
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

        def reloadMenu():
            m = menu["menu"]
            m.delete(0, "end")
            staff = self.db.listStaff()
            for s in staff:
                label = f"{s.user} — {s.name}"
                m.add_command(label=label, command=lambda v=label: var.set(v))
            var.set(f"{staff[0].user} — {staff[0].name}" if staff else "No staff accounts")

        def createUser():
            name = simpledialog.askstring("Create User", "Full Name:", parent=win)
            if not name or not name.strip(): return
            uname = simpledialog.askstring("Create User", "Username:", parent=win)
            if not uname or not uname.strip(): return
            pwd = simpledialog.askstring("Create User", "Password:", show="•", parent=win)
            if not pwd: return
            try:
                self.db.addStaff(name.strip(), uname.strip(), pwd, self.user.name)
                reloadMenu()
            except Exception as e:
                messagebox.showerror("Error", str(e), parent=win)

        def deleteUser():
            val = var.get()
            if val and val != "No staff accounts":
                uname = val.split(" — ")[0]
                if messagebox.askyesno("Delete User", f"Delete account '@{uname}'?", parent=win):
                    self.db.deleteStaff(uname, self.user.name)
                    reloadMenu()

        btns = tk.Frame(win, bg="#161b22")
        btns.pack(fill="x", padx=20, pady=(0, 20))
        tk.Button(btns, text="Create User", command=createUser, font=("Segoe UI", 10, "bold"), bg="#238636", fg="#ffffff", relief="flat", padx=14, pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(btns, text="Delete User", command=deleteUser, font=("Segoe UI", 10, "bold"), bg="#da3633", fg="#ffffff", relief="flat", padx=14, pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(6, 0))
        reloadMenu()

    def manageFloorsRooms(self):
        win = tk.Toplevel(self)
        win.title("Floors & Rooms")
        win.geometry("420x260")
        win.configure(bg="#161b22")
        win.resizable(False, False)
        win.grab_set()

        tk.Label(win, text="Select Floor:", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#f0f6fc").pack(anchor="w", padx=20, pady=(20, 6))
        var = tk.StringVar(win)
        infoLbl = tk.Label(win, text="", font=("Segoe UI", 10), bg="#161b22", fg="#8b949e")
        menu = tk.OptionMenu(win, var, "")
        menu.config(bg="#0d1117", fg="#f0f6fc", activebackground="#1f6feb", activeforeground="#ffffff", relief="flat", font=("Segoe UI", 11), highlightthickness=1, highlightbackground="#30363d")
        menu["menu"].config(bg="#0d1117", fg="#f0f6fc")
        menu.pack(fill="x", padx=20)
        infoLbl.pack(anchor="w", padx=20, pady=(6, 18))

        curFloor = lambda: int(var.get().split(" ")[1]) if var.get().startswith("Floor ") else None

        def reloadMenu():
            m = menu["menu"]
            m.delete(0, "end")
            floors = sorted(self.roomMatrix)
            for f in floors: m.add_command(label=f"Floor {f}", command=lambda v=f"Floor {f}": var.set(v))
            var.set(f"Floor {floors[0]}" if floors else "No floors")

        var.trace_add("write", lambda *_: infoLbl.config(text=f"Rooms on Floor {curFloor()}: {len(self.roomMatrix.get(curFloor(), {}))}" if curFloor() else "No floors configured."))

        def doFloor(add):
            if add:
                count = simpledialog.askinteger("Add Floor", "Number of rooms (1-20):", minvalue=1, maxvalue=20, initialvalue=4, parent=win)
                if count is None: return
                rate = simpledialog.askfloat("Add Floor", "Default hourly rate (₱):", minvalue=0.0, maxvalue=10000.0, initialvalue=150.0, parent=win)
                if rate is None: return
                self.db.addFloor(count, rate, self.user.name)
            else:
                f = curFloor()
                if f is None or not messagebox.askyesno("Delete Floor", f"Delete Floor {f} and all its rooms?", parent=win): return
                self.db.deleteFloor(f, self.user.name)
                if self.selected and self.selected[0] == f: self.selected = None
            self.rebuildMatrix()
            reloadMenu()

        def doRoom(add):
            f = curFloor()
            if f is None: return
            if add:
                rate = simpledialog.askfloat("Add Room", f"Hourly rate for new room on Floor {f}:", minvalue=0.0, maxvalue=10000.0, initialvalue=150.0, parent=win)
                if rate is None: return
                self.db.addRoom(f, rate, self.user.name)
            else:
                fDict = self.roomMatrix.get(f, {})
                if not fDict: return
                last = fDict[max(fDict)][1]
                msg = f"Room {last.slot} on Floor {f} is occupied! Delete anyway?" if last.occupied else f"Delete Room {last.slot} on Floor {f}?"
                if not messagebox.askyesno("Delete Room", msg, parent=win): return
                self.db.deleteRoom(f, last.slot, self.user.name)
                if self.selected == (f, last.slot): self.selected = None
            self.rebuildMatrix()
            reloadMenu()

        r1 = tk.Frame(win, bg="#161b22")
        r1.pack(fill="x", padx=20, pady=(0, 8))
        tk.Button(r1, text="+ Add Floor", command=lambda: doFloor(True), font=("Segoe UI", 10, "bold"), bg="#238636", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(r1, text="- Delete Floor", command=lambda: doFloor(False), font=("Segoe UI", 10, "bold"), bg="#8e1c24", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(6, 0))

        r2 = tk.Frame(win, bg="#161b22")
        r2.pack(fill="x", padx=20, pady=(0, 20))
        tk.Button(r2, text="+ Add Room", command=lambda: doRoom(True), font=("Segoe UI", 10, "bold"), bg="#1f6feb", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(0, 6))
        tk.Button(r2, text="- Delete Last Room", command=lambda: doRoom(False), font=("Segoe UI", 10, "bold"), bg="#da3633", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(side="left", expand=True, fill="x", padx=(6, 0))
        reloadMenu()

    def resetSystem(self):
        if messagebox.askyesno("Reset System", "Delete ALL floors, rooms, sales, and logs?", parent=self):
            self.db.resetSystem(self.user.name)
            self.selected = None
            self.salesTotals = {k: 0.0 for k in self.salesTotals}
            self.salesCounts = {k: 0 for k in self.salesCounts}
            self.renderKpis()
            self.rebuildMatrix()