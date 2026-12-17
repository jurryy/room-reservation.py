import tkinter as tk

from src.database import Database
from src.login_view import LoginDialog
from src.staff_view import StaffView


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Room Reservation")
        self.configure(bg="#0d1117")
        self.attributes("-fullscreen", True)
        self.resizable(False, False)

        self.db = Database()
        self.view = None
        self.showLogin()

    def showLogin(self):
        if self.view:
            self.view.destroy()
            self.view = None

        self.withdraw()
        dlg = LoginDialog(self, self.db)
        if not dlg.result:
            self.destroy()
            return

        self.deiconify()
        self.attributes("-fullscreen", True)
        self.view = StaffView(self, self.db, dlg.result, self.showLogin)
        self.view.pack(fill="both", expand=True)


if __name__ == "__main__":
    App().mainloop()