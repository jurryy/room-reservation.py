import tkinter as tk

from src.database import Database
from src.login_view import LoginDialog
from src.staff_view import StaffView


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Room Reservation")
        self.configure(bg="#0d1117")

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{sw}x{sh}+0+0")
        self.attributes("-fullscreen", True)
        self.resizable(False, False)

        self.db = Database()
        self.current_view: tk.Frame | None = None
        self.show_login()

    def _swap(self, view: tk.Frame) -> None:
        if self.current_view is not None: self.current_view.destroy()
        self.current_view = view
        view.pack(fill="both", expand=True)

    def show_login(self) -> None:
        if self.current_view is not None:
            self.current_view.destroy()
            self.current_view = None

        self.withdraw()
        dlg = LoginDialog(self, self.db)
        if not dlg.result:
            self.destroy()
            return

        self.deiconify()
        self.attributes("-fullscreen", True)
        self._swap(StaffView(self, self.db, dlg.result, on_logout=self.show_login))


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()