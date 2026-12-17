import tkinter as tk

from src.database import Database
from src.format import format_ts
from src.models import User, UserRole

STAFF_ACTIONS = {"check in", "check out", "update room"}


def _action_color(title: str, category: str) -> str:
    t = title.lower()
    if "check in" in t: return "#238636"
    if "check out" in t: return "#da3633"
    if "update" in t: return "#1f6feb"
    if category.lower() == "admin": return "#9e6a03"
    return "#30363d"


def _parse_cells(details: str) -> list[tuple[str, str]]:
    """Parse multi-line / pipe-separated 'Label: Value' details into (label, value) cells."""
    cells: list[tuple[str, str]] = []
    for raw_line in details.splitlines():
        for part in raw_line.split("|"):
            chunk = part.strip()
            if not chunk: continue
            if ":" in chunk:
                label, val = chunk.split(":", 1)
                cells.append((label.strip(), val.strip()))
            else:
                cells.append(("ROOM", chunk))
    return cells


def open_logs_window(parent: tk.Widget, db: Database, user: User) -> tk.Toplevel:
    is_admin = user.role == UserRole.ADMIN
    raw_logs = db.get_logs(include_admin=is_admin)
    logs = raw_logs if is_admin else [l for l in raw_logs if l.title.strip().lower() in STAFF_ACTIONS]

    win = tk.Toplevel(parent)
    win.title("System Activity Logs" if is_admin else "Activity Logs")
    win.geometry("500x900")
    win.minsize(520, 340)
    win.configure(bg="#0d1117")

    # Header bar
    header = tk.Frame(win, bg="#161b22", padx=14, pady=9, highlightthickness=1, highlightbackground="#30363d")
    header.pack(fill="x", padx=10, pady=(10, 6))
    tk.Label(
        header,
        text="System Activity Logs" if is_admin else "Activity Logs (Staff Actions)",
        font=("Segoe UI", 12, "bold"),
        bg="#161b22",
        fg="#f0f6fc",
    ).pack(side="left")
    tk.Label(
        header,
        text=f"{len(logs)} entr{'y' if len(logs) == 1 else 'ies'}",
        font=("Segoe UI", 9, "bold"),
        bg="#161b22",
        fg="#8b949e",
    ).pack(side="right")

    # Scrollable container
    body = tk.Frame(win, bg="#0d1117")
    body.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    canvas = tk.Canvas(body, bg="#0d1117", highlightthickness=0, bd=0)
    scrollbar = tk.Scrollbar(body, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)

    inner = tk.Frame(canvas, bg="#0d1117")
    canvas_win = canvas.create_window((0, 0), window=inner, anchor="nw")
    detail_labels: list[tk.Label] = []

    def _on_canvas_cfg(event: tk.Event) -> None:
        canvas.itemconfigure(canvas_win, width=event.width)
        wrap = max(300, event.width - 36)
        for lbl in detail_labels: lbl.config(wraplength=wrap)

    inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", _on_canvas_cfg)

    def _on_wheel(event: tk.Event, step: int | None = None) -> None:
        if event.widget.winfo_toplevel() is not win: return
        if step is not None: canvas.yview_scroll(step, "units")
        elif event.delta: canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    win.bind("<MouseWheel>", _on_wheel)
    win.bind("<Button-4>", lambda e: _on_wheel(e, -2))
    win.bind("<Button-5>", lambda e: _on_wheel(e, 2))

    if not logs:
        tk.Label(
            inner,
            text="No logs to display.",
            font=("Segoe UI", 11),
            bg="#0d1117",
            fg="#8b949e",
            pady=32,
        ).pack()
        return win

    for l in logs:
        accent = _action_color(l.title, l.category)
        card = tk.Frame(
            inner,
            bg="#161b22",
            padx=12,
            pady=8,
            highlightthickness=1,
            highlightbackground="#30363d",
        )
        card.pack(fill="x", pady=(0, 6))

        # 1. Small timestamp at the top
        tk.Label(
            card,
            text=format_ts(l.timestamp),
            font=("Segoe UI", 7),
            bg="#161b22",
            fg="#8b949e",
        ).pack(anchor="w")

        # 2. Action badge, actor, and category
        meta_row = tk.Frame(card, bg="#161b22")
        meta_row.pack(fill="x", pady=(2, 6))

        tk.Label(
            meta_row,
            text=l.title,
            font=("Segoe UI", 9, "bold"),
            bg=accent,
            fg="#ffffff",
            padx=7,
            pady=1,
        ).pack(side="left")

        tk.Label(
            meta_row,
            text=f"by {l.actor}",
            font=("Segoe UI", 9, "bold"),
            bg="#161b22",
            fg="#79c0ff",
        ).pack(side="left", padx=(7, 0))

        if is_admin:
            tk.Label(
                meta_row,
                text=l.category,
                font=("Segoe UI", 7, "bold"),
                bg="#21262d",
                fg="#c9d1d9",
                padx=5,
                pady=1,
            ).pack(side="right")

        # 3. 2-column cell grid for structured details (label top, value bottom)
        cells = _parse_cells(l.details) if ("|" in l.details or "\n" in l.details) else []
        if cells:
            grid = tk.Frame(card, bg="#161b22")
            grid.pack(fill="x")
            grid.columnconfigure(0, weight=1, uniform="col")
            grid.columnconfigure(1, weight=1, uniform="col")

            for idx, (label, val) in enumerate(cells):
                r, c = divmod(idx, 2)
                cell = tk.Frame(
                    grid,
                    bg="#0d1117",
                    padx=8,
                    pady=5,
                    highlightthickness=1,
                    highlightbackground="#30363d",
                )
                cell.grid(
                    row=r,
                    column=c,
                    sticky="nsew",
                    padx=(0, 2) if c == 0 else (2, 0),
                    pady=(0, 4),
                )
                tk.Label(
                    cell,
                    text=label.upper(),
                    font=("Segoe UI", 7, "bold"),
                    bg="#0d1117",
                    fg="#8b949e",
                    anchor="w",
                ).pack(fill="x", anchor="w")
                tk.Label(
                    cell,
                    text=val,
                    font=("Segoe UI", 10, "bold"),
                    bg="#0d1117",
                    fg="#f0f6fc",
                    anchor="w",
                    justify="left",
                ).pack(fill="x", anchor="w", pady=(1, 0))
        else:
            d_lbl = tk.Label(
                card,
                text=l.details,
                font=("Segoe UI", 10),
                bg="#161b22",
                fg="#e6edf3",
                justify="left",
                anchor="w",
                wraplength=640,
            )
            d_lbl.pack(fill="x", anchor="w")
            detail_labels.append(d_lbl)

    return win