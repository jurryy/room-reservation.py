import tkinter as tk


class Login(tk.Frame):
  def __init__(self, parent: tk.Tk, on_login=None, on_exit=None) -> None:
    super().__init__(parent, bg="#0d1117")
    self.on_login = on_login
    self.on_exit = on_exit

    # Top-left Exit button
    exit_btn = tk.Button(
      self,
      text="⏻  Exit",
      command=self._handle_exit,
      font=("Segoe UI", 11, "bold"),
      bg="#da3633",
      fg="#ffffff",
      activebackground="#b62324",
      activeforeground="#ffffff",
      relief="flat",
      bd=0,
      padx=16,
      pady=8,
      cursor="hand2",
    )
    exit_btn.place(x=24, y=24)

    # Centered login card
    card = tk.Frame(
      self,
      bg="#161b22",
      padx=40,
      pady=36,
      highlightthickness=1,
      highlightbackground="#30363d",
    )
    card.place(relx=0.5, rely=0.5, anchor="center")

    tk.Label(
      card,
      text="Sign In",
      font=("Segoe UI", 22, "bold"),
      bg="#161b22",
      fg="#f0f6fc",
    ).pack(anchor="w", pady=(0, 20))

    # Username
    tk.Label(
      card,
      text="Username",
      font=("Segoe UI", 11, "bold"),
      bg="#161b22",
      fg="#8b949e",
    ).pack(anchor="w")

    self.username_entry = tk.Entry(
      card,
      font=("Segoe UI", 13),
      bg="#0d1117",
      fg="#f0f6fc",
      insertbackground="#f0f6fc",
      relief="flat",
      width=28,
      highlightthickness=1,
      highlightbackground="#30363d",
      highlightcolor="#58a6ff",
    )
    self.username_entry.pack(fill="x", ipady=8, pady=(4, 16))

    # Password
    tk.Label(
      card,
      text="Password",
      font=("Segoe UI", 11, "bold"),
      bg="#161b22",
      fg="#8b949e",
    ).pack(anchor="w")

    self.password_entry = tk.Entry(
      card,
      show="*",
      font=("Segoe UI", 13),
      bg="#0d1117",
      fg="#f0f6fc",
      insertbackground="#f0f6fc",
      relief="flat",
      width=28,
      highlightthickness=1,
      highlightbackground="#30363d",
      highlightcolor="#58a6ff",
    )
    self.password_entry.pack(fill="x", ipady=8, pady=(4, 12))

    # Status / error message
    self.status_label = tk.Label(
      card,
      text="",
      font=("Segoe UI", 10, "bold"),
      bg="#161b22",
      fg="#ff7b72",
    )
    self.status_label.pack(anchor="w", pady=(0, 12))

    # Login button
    login_btn = tk.Button(
      card,
      text="Login",
      command=self._handle_login,
      font=("Segoe UI", 12, "bold"),
      bg="#238636",
      fg="#ffffff",
      activebackground="#2ea043",
      activeforeground="#ffffff",
      relief="flat",
      bd=0,
      pady=10,
      cursor="hand2",
    )
    login_btn.pack(fill="x")

    # Keyboard convenience
    self.username_entry.bind("<Return>", lambda _e: self.password_entry.focus_set())
    self.password_entry.bind("<Return>", lambda _e: self._handle_login())
    self.username_entry.focus_set()

  def _handle_login(self) -> None:
    user = self.username_entry.get().strip()
    pwd = self.password_entry.get()

    if not user or not pwd:
      self.status_label.config(text="Please enter both username and password.")
      return

    self.status_label.config(text="")
    if self.on_login:
      self.on_login(user, pwd)

  def _handle_exit(self) -> None:
    if self.on_exit:
      self.on_exit()

  def show_error(self, message: str) -> None:
    self.status_label.config(text=message)
    self.password_entry.delete(0, tk.END)
    self.password_entry.focus_set()
