import tkinter as tk
from tkinter import messagebox

from src.database import Database
from src.models import User


class LoginDialog(tk.Toplevel):
    def __init__(self, parent: tk.Tk, db: Database) -> None:
        super().__init__(parent)
        self.db = db
        self.result: User | None = None

        self.title("Room Reservation — Login")
        self.configure(bg="#161b22")
        self.resizable(False, False)

        # Center on screen
        w, h = 380, 270
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        self.protocol("WM_DELETE_WINDOW", self._cancel)

        frame = tk.Frame(self, bg="#161b22", padx=28, pady=24)
        frame.pack(fill="both", expand=True)

        tk.Label(
            frame,
            text="Username",
            font=("Segoe UI", 11, "bold"),
            bg="#161b22",
            fg="#8b949e",
        ).pack(anchor="w")

        self.user_entry = tk.Entry(
            frame,
            font=("Segoe UI", 13),
            bg="#0d1117",
            fg="#f0f6fc",
            insertbackground="#f0f6fc",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#30363d",
            highlightcolor="#58a6ff",
        )
        self.user_entry.pack(fill="x", ipady=6, pady=(4, 14))

        tk.Label(
            frame,
            text="Password",
            font=("Segoe UI", 11, "bold"),
            bg="#161b22",
            fg="#8b949e",
        ).pack(anchor="w")

        self.pass_entry = tk.Entry(
            frame,
            show="•",
            font=("Segoe UI", 13),
            bg="#0d1117",
            fg="#f0f6fc",
            insertbackground="#f0f6fc",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#30363d",
            highlightcolor="#58a6ff",
        )
        self.pass_entry.pack(fill="x", ipady=6, pady=(4, 20))

        self.login_btn = tk.Button(
            frame,
            text="Login",
            command=self._submit,
            font=("Segoe UI", 12, "bold"),
            bg="#238636",
            fg="#ffffff",
            activebackground="#2ea043",
            activeforeground="#ffffff",
            relief="flat",
            pady=8,
            cursor="hand2",
        )
        self.login_btn.pack(fill="x")

        # Keyboard bindings
        self.user_entry.bind("<Tab>", self._focus_pass)
        self.pass_entry.bind("<Tab>", self._focus_user)
        self.user_entry.bind("<Return>", lambda _e: self._submit())
        self.pass_entry.bind("<Return>", lambda _e: self._submit())
        self.bind("<Escape>", lambda _e: self._cancel())

        self.user_entry.focus_force()
        self.grab_set()
        self.wait_window(self)

    def _focus_pass(self, _e) -> str:
        self.pass_entry.focus_set()
        return "break"

    def _focus_user(self, _e) -> str:
        self.user_entry.focus_set()
        return "break"

    def _submit(self) -> None:
        user = self.user_entry.get().strip()
        pwd = self.pass_entry.get()
        if not user or not pwd:
            messagebox.showerror("Missing Fields", "Please enter both username and password.", parent=self)
            return

        account = self.db.authenticate(user, pwd)
        if not account:
            messagebox.showerror("Login Failed", "Invalid username or password.", parent=self)
            self.pass_entry.delete(0, tk.END)
            self.pass_entry.focus_set()
            return

        self.result = account
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()