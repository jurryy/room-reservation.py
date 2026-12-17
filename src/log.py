import tkinter as tk

from src.format import formatTs
from src.models import UserRole

STAFF_ACTIONS = {"check in", "check out", "update room"}


def openLogsWindow(parent, db, user):
    isAdmin = user.role == UserRole.ADMIN
    rawLogs = db.getLogs(includeAdmin=isAdmin)
    logs = rawLogs if isAdmin else [l for l in rawLogs if l.title.strip().lower() in STAFF_ACTIONS]

    win = tk.Toplevel(parent)
    win.title("System Activity Logs" if isAdmin else "Activity Logs")
    win.geometry("500x900")
    win.minsize(520, 340)
    win.configure(bg="#0d1117")
    win.bind("<Escape>", lambda _e: win.destroy())
    win.focus_force()

    header = tk.Frame(win, bg="#161b22", padx=14, pady=9, highlightthickness=1, highlightbackground="#30363d")
    header.pack(fill="x", padx=10, pady=(10, 6))
    tk.Label(header, text="System Activity Logs" if isAdmin else "Activity Logs (Staff Actions)", font=("Segoe UI", 12, "bold"), bg="#161b22", fg="#f0f6fc").pack(side="left")
    tk.Label(header, text=f"{len(logs)} entr{'y' if len(logs) == 1 else 'ies'}", font=("Segoe UI", 9, "bold"), bg="#161b22", fg="#8b949e").pack(side="right")

    body = tk.Frame(win, bg="#0d1117")
    body.pack(fill="both", expand=True, padx=10, pady=(0, 10))
    canvas = tk.Canvas(body, bg="#0d1117", highlightthickness=0, bd=0)
    scrollbar = tk.Scrollbar(body, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)

    inner = tk.Frame(canvas, bg="#0d1117")
    canvasWin = canvas.create_window((0, 0), window=inner, anchor="nw")
    detailLabels = []

    def onCfg(e):
        canvas.itemconfigure(canvasWin, width=e.width)
        for lbl in detailLabels: lbl.config(wraplength=max(300, e.width - 36))

    onWheel = lambda e, step=None: canvas.yview_scroll(step if step is not None else int(-1 * (e.delta / 120)), "units") if e.widget.winfo_toplevel() is win else None

    inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", onCfg)
    win.bind("<MouseWheel>", onWheel)
    win.bind("<Button-4>", lambda e: onWheel(e, -2))
    win.bind("<Button-5>", lambda e: onWheel(e, 2))

    if not logs:
        tk.Label(inner, text="No logs to display.", font=("Segoe UI", 11), bg="#0d1117", fg="#8b949e", pady=32).pack()
        return win

    for l in logs:
        t = l.title.lower()
        accent = "#238636" if "check in" in t else "#da3633" if "check out" in t else "#1f6feb" if "update" in t else "#9e6a03" if l.category == "ADMIN" else "#30363d"

        card = tk.Frame(inner, bg="#161b22", padx=12, pady=8, highlightthickness=1, highlightbackground="#30363d")
        card.pack(fill="x", pady=(0, 6))
        tk.Label(card, text=formatTs(l.timestamp), font=("Segoe UI", 7), bg="#161b22", fg="#8b949e").pack(anchor="w")

        meta = tk.Frame(card, bg="#161b22")
        meta.pack(fill="x", pady=(2, 6))
        tk.Label(meta, text=l.title, font=("Segoe UI", 9, "bold"), bg=accent, fg="#ffffff", padx=7, pady=1).pack(side="left")
        tk.Label(meta, text=f"by {l.actor}", font=("Segoe UI", 9, "bold"), bg="#161b22", fg="#79c0ff").pack(side="left", padx=(7, 0))
        if isAdmin:
            tk.Label(meta, text=l.category, font=("Segoe UI", 7, "bold"), bg="#21262d", fg="#c9d1d9", padx=5, pady=1).pack(side="right")

        cells = []
        if "|" in l.details or "\n" in l.details:
            for line in l.details.splitlines():
                for part in line.split("|"):
                    chunk = part.strip()
                    if not chunk: continue
                    label, val = chunk.split(":", 1) if ":" in chunk else ("ROOM", chunk)
                    cells.append((label.strip(), val.strip()))

        if cells:
            grid = tk.Frame(card, bg="#161b22")
            grid.pack(fill="x")
            grid.columnconfigure((0, 1), weight=1, uniform="col")
            for idx, (label, val) in enumerate(cells):
                r, c = divmod(idx, 2)
                cell = tk.Frame(grid, bg="#0d1117", padx=8, pady=5, highlightthickness=1, highlightbackground="#30363d")
                cell.grid(row=r, column=c, sticky="nsew", padx=(0, 2) if c == 0 else (2, 0), pady=(0, 4))
                tk.Label(cell, text=label.upper(), font=("Segoe UI", 7, "bold"), bg="#0d1117", fg="#8b949e", anchor="w").pack(fill="x")
                tk.Label(cell, text=val, font=("Segoe UI", 10, "bold"), bg="#0d1117", fg="#f0f6fc", anchor="w", justify="left").pack(fill="x", pady=(1, 0))
        else:
            dLbl = tk.Label(card, text=l.details, font=("Segoe UI", 10), bg="#161b22", fg="#e6edf3", justify="left", anchor="w", wraplength=640)
            dLbl.pack(fill="x")
            detailLabels.append(dLbl)

    return win