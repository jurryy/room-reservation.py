from datetime import datetime
import math
import sqlite3

from src.format import format_ts
from src.models import LogEntry, Room, Sale, User, UserRole

DB_PATH = "room_reservation.db"


def _format_duration(seconds: int) -> str:
    if seconds <= 0: return "0m"
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    parts = []
    if d: parts.append(f"{d}d")
    if h: parts.append(f"{h}h")
    if m or not parts: parts.append(f"{m}m")
    return " ".join(parts)


class Database:
    def __init__(self, path: str = DB_PATH) -> None:
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.init_schema()

    def init_schema(self) -> None:
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user TEXT PRIMARY KEY,
                password TEXT NOT NULL,
                name TEXT NOT NULL,
                role TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rooms (
                floor INTEGER NOT NULL,
                slot INTEGER NOT NULL,
                rate REAL NOT NULL,
                occupied INTEGER NOT NULL DEFAULT 0,
                guest_name TEXT NOT NULL DEFAULT '',
                contact_number TEXT NOT NULL DEFAULT '',
                check_in_time INTEGER NOT NULL DEFAULT 0,
                check_out_time INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (floor, slot)
            );
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp INTEGER NOT NULL,
                floor INTEGER NOT NULL,
                room_num INTEGER NOT NULL,
                guest_name TEXT NOT NULL,
                amount REAL NOT NULL,
                actor TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp INTEGER NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                actor TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT ''
            );
            """
        )
        self.conn.commit()
        self._seed_defaults()

    def _seed_defaults(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT OR IGNORE INTO users (user, password, name, role) VALUES (?, ?, ?, ?)",
            ("superstaff", "iamthesuperstaff123", "Super Admin", UserRole.ADMIN.value),
        )
        cur.execute(
            "INSERT OR IGNORE INTO users (user, password, name, role) VALUES (?, ?, ?, ?)",
            ("staff", "staff123", "Front Desk Staff", UserRole.STAFF.value),
        )
        self.conn.commit()

    def reset_system(self, actor: str) -> None:
        cur = self.conn.cursor()
        cur.execute("DELETE FROM rooms")
        cur.execute("DELETE FROM sales")
        cur.execute("DELETE FROM logs")
        self.conn.commit()
        self.add_log("ADMIN", "System Reset", actor, "Cleared all rooms, sales, and logs.")

    # --- Users ---
    def authenticate(self, username: str, password: str) -> User | None:
        row = self.conn.execute(
            "SELECT user, password, name, role FROM users WHERE user = ? AND password = ?",
            (username, password),
        ).fetchone()
        if not row: return None
        return User(row["user"], row["password"], row["name"], UserRole(row["role"]))

    def list_staff(self) -> list[User]:
        rows = self.conn.execute(
            "SELECT user, password, name, role FROM users WHERE role = ? ORDER BY user",
            (UserRole.STAFF.value,),
        ).fetchall()
        return [User(r["user"], r["password"], r["name"], UserRole(r["role"])) for r in rows]

    def add_staff(self, name: str, username: str, password: str, actor: str) -> None:
        self.conn.execute(
            "INSERT INTO users (user, password, name, role) VALUES (?, ?, ?, ?)",
            (username, password, name, UserRole.STAFF.value),
        )
        self.conn.commit()
        self.add_log("ADMIN", "Added Staff", actor, f"{name} (@{username})")

    def delete_staff(self, username: str, actor: str) -> None:
        self.conn.execute("DELETE FROM users WHERE user = ? AND role = ?", (username, UserRole.STAFF.value))
        self.conn.commit()
        self.add_log("ADMIN", "Deleted Staff", actor, f"@{username}")

    # --- Floors & Rooms ---
    def _row_to_room(self, r: sqlite3.Row) -> Room:
        return Room(
            floor=r["floor"],
            slot=r["slot"],
            rate=r["rate"],
            occupied=bool(r["occupied"]),
            guest_name=r["guest_name"],
            contact_number=r["contact_number"],
            check_in_time=r["check_in_time"],
            check_out_time=r["check_out_time"],
        )

    def get_room(self, floor: int, slot: int) -> Room | None:
        row = self.conn.execute(
            "SELECT * FROM rooms WHERE floor = ? AND slot = ?",
            (floor, slot),
        ).fetchone()
        if not row: return None
        return self._row_to_room(row)

    def get_rooms_by_floor(self) -> dict[int, list[Room]]:
        rows = self.conn.execute("SELECT * FROM rooms ORDER BY floor, slot").fetchall()
        matrix: dict[int, list[Room]] = {}
        for r in rows:
            rm = self._row_to_room(r)
            matrix.setdefault(rm.floor, []).append(rm)
        return matrix

    def add_floor(self, room_count: int, rate: float, actor: str) -> int:
        row = self.conn.execute("SELECT COALESCE(MAX(floor), 0) AS max_f FROM rooms").fetchone()
        new_floor = row["max_f"] + 1
        for slot in range(1, room_count + 1):
            self.conn.execute(
                "INSERT INTO rooms (floor, slot, rate) VALUES (?, ?, ?)",
                (new_floor, slot, rate),
            )
        self.conn.commit()
        self.add_log("ADMIN", "Added Floor", actor, f"Floor {new_floor} with {room_count} rooms @ ₱{rate:,.2f}/hr")
        return new_floor

    def delete_floor(self, floor: int, actor: str) -> None:
        self.conn.execute("DELETE FROM rooms WHERE floor = ?", (floor,))
        self.conn.commit()
        self.add_log("ADMIN", "Deleted Floor", actor, f"Floor {floor}")

    def add_room(self, floor: int, rate: float, actor: str) -> int:
        row = self.conn.execute("SELECT COALESCE(MAX(slot), 0) AS max_s FROM rooms WHERE floor = ?", (floor,)).fetchone()
        new_slot = row["max_s"] + 1
        self.conn.execute(
            "INSERT INTO rooms (floor, slot, rate) VALUES (?, ?, ?)",
            (floor, new_slot, rate),
        )
        self.conn.commit()
        self.add_log("ADMIN", "Added Room", actor, f"Floor {floor} Room {new_slot} @ ₱{rate:,.2f}/hr")
        return new_slot

    def delete_room(self, floor: int, slot: int, actor: str) -> None:
        self.conn.execute("DELETE FROM rooms WHERE floor = ? AND slot = ?", (floor, slot))
        self.conn.commit()
        self.add_log("ADMIN", "Deleted Room", actor, f"Floor {floor} Room {slot}")

    def update_rate(self, floor: int, slot: int, rate: float, actor: str) -> None:
        self.conn.execute("UPDATE rooms SET rate = ? WHERE floor = ? AND slot = ?", (rate, floor, slot))
        self.conn.commit()
        self.add_log("ADMIN", "Updated Rate", actor, f"Floor {floor} Room {slot} -> ₱{rate:,.2f}/hr")

    # --- Reservations (Full History Logs) ---
    def check_in(self, floor: int, slot: int, guest: str, contact: str, hours: float, actor: str) -> None:
        now = int(datetime.now().timestamp())
        stay_sec = int(round(hours * 3600))
        check_out = now + stay_sec
        rm = self.get_room(floor, slot)
        rate = rm.rate if rm else 0.0
        desired_hrs = max(1, math.ceil((check_out - now) / 3600))
        desired_total = desired_hrs * rate

        self.conn.execute(
            """
            UPDATE rooms
            SET occupied = 1, guest_name = ?, contact_number = ?, check_in_time = ?, check_out_time = ?
            WHERE floor = ? AND slot = ?
            """,
            (guest, contact, now, check_out, floor, slot),
        )
        self.conn.commit()
        details = (
            f"F{floor}-R{slot} | Guest: {guest} ({contact})\n"
            f"Checked In: {format_ts(now)} | Desired Check-Out: {format_ts(check_out)}\n"
            f"Stay Time: {_format_duration(stay_sec)} | Rate: ₱{rate:,.2f}/hr\n"
            f"Est. Total (Desired): ₱{desired_total:,.2f} ({desired_hrs}h)"
        )
        self.add_log("STAFF", "Check In", actor, details)

    def update_room(self, floor: int, slot: int, guest: str, contact: str, extra_hours: float, actor: str) -> None:
        rm = self.get_room(floor, slot)
        if not rm or not rm.occupied: return
        extra_sec = int(round(extra_hours * 3600))
        old_out = rm.check_out_time
        new_out = old_out + extra_sec
        total_stay_sec = max(0, new_out - rm.check_in_time)
        desired_hrs = max(1, math.ceil(total_stay_sec / 3600))
        desired_total = desired_hrs * rm.rate

        self.conn.execute(
            "UPDATE rooms SET guest_name = ?, contact_number = ?, check_out_time = ? WHERE floor = ? AND slot = ?",
            (guest, contact, new_out, floor, slot),
        )
        self.conn.commit()
        details = (
            f"F{floor}-R{slot} | Guest: {guest} ({contact})\n"
            f"Checked In: {format_ts(rm.check_in_time)} | Previous Check-Out: {format_ts(old_out)}\n"
            f"Added Time: +{_format_duration(extra_sec)} | New Desired Check-Out: {format_ts(new_out)}\n"
            f"Total Stay Time: {_format_duration(total_stay_sec)} | Rate: ₱{rm.rate:,.2f}/hr\n"
            f"Est. Total (Desired): ₱{desired_total:,.2f} ({desired_hrs}h)"
        )
        self.add_log("STAFF", "Update Room", actor, details)

    def check_out(self, room: Room, amount: float, actor: str) -> None:
        now = int(datetime.now().timestamp())
        stay_sec = max(0, room.check_out_time - room.check_in_time)
        desired_hrs = max(1, math.ceil(stay_sec / 3600))
        desired_total = desired_hrs * room.rate
        actual_hrs = max(1, math.ceil((now - room.check_in_time) / 3600))

        self.conn.execute(
            "INSERT INTO sales (timestamp, floor, room_num, guest_name, amount, actor) VALUES (?, ?, ?, ?, ?, ?)",
            (now, room.floor, room.slot, room.guest_name, amount, actor),
        )
        self.conn.execute(
            """
            UPDATE rooms
            SET occupied = 0, guest_name = '', contact_number = '', check_in_time = 0, check_out_time = 0
            WHERE floor = ? AND slot = ?
            """,
            (room.floor, room.slot),
        )
        self.conn.commit()
        details = (
            f"F{room.floor}-R{room.slot} | Guest: {room.guest_name} ({room.contact_number})\n"
            f"Checked In: {format_ts(room.check_in_time)} | Stay Time: {_format_duration(stay_sec)}\n"
            f"Desired Check-Out: {format_ts(room.check_out_time)} | Actual Check-Out: {format_ts(now)}\n"
            f"Rate at Time: ₱{room.rate:,.2f}/hr\n"
            f"Desired Total: ₱{desired_total:,.2f} ({desired_hrs}h) | Actual Paid: ₱{amount:,.2f} ({actual_hrs}h)"
        )
        self.add_log("STAFF", "Check Out", actor, details)

    # --- Sales & Logs ---
    def get_sales_summary(self) -> tuple[dict[str, float], dict[str, int]]:
        now = datetime.now()
        rows = self.conn.execute("SELECT timestamp, amount FROM sales").fetchall()
        totals = {"daily": 0.0, "weekly": 0.0, "monthly": 0.0, "total": 0.0}
        counts = {"daily": 0, "weekly": 0, "monthly": 0, "total": 0}
        for r in rows:
            dt = datetime.fromtimestamp(r["timestamp"])
            amt = r["amount"]
            totals["total"] += amt
            counts["total"] += 1
            if dt.date() == now.date():
                totals["daily"] += amt
                counts["daily"] += 1
            if (now - dt).days < 7 and dt.date() <= now.date():
                totals["weekly"] += amt
                counts["weekly"] += 1
            if dt.year == now.year and dt.month == now.month:
                totals["monthly"] += amt
                counts["monthly"] += 1
        return totals, counts

    def add_log(self, category: str, title: str, actor: str, details: str = "") -> None:
        now = int(datetime.now().timestamp())
        self.conn.execute(
            "INSERT INTO logs (timestamp, category, title, actor, details) VALUES (?, ?, ?, ?, ?)",
            (now, category, title, actor, details),
        )
        self.conn.commit()

    def get_logs(self, include_admin: bool = True) -> list[LogEntry]:
        if include_admin:
            rows = self.conn.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 100").fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM logs WHERE category != 'ADMIN' ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return [
            LogEntry(r["id"], r["timestamp"], r["category"], r["title"], r["actor"], r["details"])
            for r in rows
        ]