import tkinter as tk
from tkinter import messagebox


class LoginDialog(tk.Toplevel):
    def __init__(self, parent, db):
        super().__init__(parent)
        self.db = db
        self.result = None
        self.title("Room Reservation — Login")
        self.configure(bg="#161b22")
        self.resizable(False, False)
        self.geometry(f"380x270+{(self.winfo_screenwidth() - 380) // 2}+{(self.winfo_screenheight() - 270) // 2}")
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        frame = tk.Frame(self, bg="#161b22", padx=28, pady=24)
        frame.pack(fill="both", expand=True)

        tk.Label(frame, text="Username", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
        self.userEntry = tk.Entry(frame, font=("Segoe UI", 13), bg="#0d1117", fg="#f0f6fc", insertbackground="#f0f6fc", relief="flat", highlightthickness=1, highlightbackground="#30363d", highlightcolor="#58a6ff")
        self.userEntry.pack(fill="x", ipady=6, pady=(4, 14))

        tk.Label(frame, text="Password", font=("Segoe UI", 11, "bold"), bg="#161b22", fg="#8b949e").pack(anchor="w")
        self.passEntry = tk.Entry(frame, show="•", font=("Segoe UI", 13), bg="#0d1117", fg="#f0f6fc", insertbackground="#f0f6fc", relief="flat", highlightthickness=1, highlightbackground="#30363d", highlightcolor="#58a6ff")
        self.passEntry.pack(fill="x", ipady=6, pady=(4, 20))

        tk.Button(frame, text="Login", command=self.submit, font=("Segoe UI", 12, "bold"), bg="#238636", fg="#ffffff", relief="flat", pady=8, cursor="hand2").pack(fill="x")

        self.userEntry.bind("<Tab>", lambda _e: (self.passEntry.focus_set(), "break")[1])
        self.passEntry.bind("<Tab>", lambda _e: (self.userEntry.focus_set(), "break")[1])
        self.userEntry.bind("<Return>", lambda _e: self.submit())
        self.passEntry.bind("<Return>", lambda _e: self.submit())
        self.bind("<Escape>", lambda _e: self.destroy())

        self.userEntry.focus_force()
        self.grab_set()
        self.wait_window(self)

    def submit(self):
        user, pwd = self.userEntry.get().strip(), self.passEntry.get()
        if not user or not pwd:
            messagebox.showerror("Missing Fields", "Please enter both username and password.", parent=self)
            return
        account = self.db.authenticate(user, pwd)
        if not account:
            messagebox.showerror("Login Failed", "Invalid username or password.", parent=self)
            self.passEntry.delete(0, tk.END)
            self.passEntry.focus_set()
            return
        self.result = account
        self.destroy()