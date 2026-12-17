from datetime import datetime
import math
import sqlite3

from src.format import formatTs
from src.models import LogEntry, Room, User, UserRole

DB_PATH = "room_reservation.db"


def fmtDur(seconds):
    if seconds <= 0: return "0m"
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    parts = [f"{v}{u}" for v, u in ((d, "d"), (h, "h")) if v]
    if m or not parts: parts.append(f"{m}m")
    return " ".join(parts)


class Database:
    def __init__(self, path=DB_PATH):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user TEXT PRIMARY KEY, password TEXT NOT NULL,
                name TEXT NOT NULL, role TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rooms (
                floor INTEGER NOT NULL, slot INTEGER NOT NULL, rate REAL NOT NULL,
                occupied INTEGER NOT NULL DEFAULT 0, guest_name TEXT NOT NULL DEFAULT '',
                contact_number TEXT NOT NULL DEFAULT '', check_in_time INTEGER NOT NULL DEFAULT 0,
                check_out_time INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (floor, slot)
            );
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp INTEGER NOT NULL,
                floor INTEGER NOT NULL, room_num INTEGER NOT NULL,
                guest_name TEXT NOT NULL, amount REAL NOT NULL, actor TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp INTEGER NOT NULL,
                category TEXT NOT NULL, title TEXT NOT NULL,
                actor TEXT NOT NULL, details TEXT NOT NULL DEFAULT ''
            );
            """
        )
        self.conn.executemany(
            "INSERT OR IGNORE INTO users VALUES (?, ?, ?, ?)",
            [
                ("superstaff", "iamthesuperstaff123", "Super Admin", UserRole.ADMIN.value),
                ("staff", "staff123", "Front Desk Staff", UserRole.STAFF.value),
            ],
        )
        self.conn.commit()
        self.toRoom = lambda r: Room(
            r["floor"], r["slot"], r["rate"], bool(r["occupied"]),
            r["guest_name"], r["contact_number"], r["check_in_time"], r["check_out_time"],
        )

    def execSql(self, sql, params=()):
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur

    def resetSystem(self, actor):
        for tbl in ("rooms", "sales", "logs"): self.conn.execute(f"DELETE FROM {tbl}")
        self.conn.commit()
        self.addLog("ADMIN", "System Reset", actor, "Cleared all rooms, sales, and logs.")

    # Users
    def authenticate(self, username, password):
        r = self.conn.execute("SELECT * FROM users WHERE user=? AND password=?", (username, password)).fetchone()
        return User(r["user"], r["password"], r["name"], UserRole(r["role"])) if r else None

    def listStaff(self):
        rows = self.conn.execute("SELECT * FROM users WHERE role=? ORDER BY user", (UserRole.STAFF.value,)).fetchall()
        return [User(r["user"], r["password"], r["name"], UserRole(r["role"])) for r in rows]

    def addStaff(self, name, username, password, actor):
        self.execSql("INSERT INTO users VALUES (?, ?, ?, ?)", (username, password, name, UserRole.STAFF.value))
        self.addLog("ADMIN", "Added Staff", actor, f"{name} (@{username})")

    def deleteStaff(self, username, actor):
        self.execSql("DELETE FROM users WHERE user=? AND role=?", (username, UserRole.STAFF.value))
        self.addLog("ADMIN", "Deleted Staff", actor, f"@{username}")

    # Floors & Rooms
    def getRoom(self, floor, slot):
        r = self.conn.execute("SELECT * FROM rooms WHERE floor=? AND slot=?", (floor, slot)).fetchone()
        return self.toRoom(r) if r else None

    def getRoomsByFloor(self):
        matrix = {}
        for r in self.conn.execute("SELECT * FROM rooms ORDER BY floor, slot").fetchall():
            rm = self.toRoom(r)
            matrix.setdefault(rm.floor, []).append(rm)
        return matrix

    def addFloor(self, roomCount, rate, actor):
        newFloor = self.conn.execute("SELECT COALESCE(MAX(floor), 0) FROM rooms").fetchone()[0] + 1
        self.conn.executemany(
            "INSERT INTO rooms (floor, slot, rate) VALUES (?, ?, ?)",
            [(newFloor, s, rate) for s in range(1, roomCount + 1)],
        )
        self.conn.commit()
        self.addLog("ADMIN", "Added Floor", actor, f"Floor {newFloor} with {roomCount} rooms @ ₱{rate:,.2f}/hr")
        return newFloor

    def deleteFloor(self, floor, actor):
        self.execSql("DELETE FROM rooms WHERE floor=?", (floor,))
        self.addLog("ADMIN", "Deleted Floor", actor, f"Floor {floor}")

    def addRoom(self, floor, rate, actor):
        newSlot = self.conn.execute("SELECT COALESCE(MAX(slot), 0) FROM rooms WHERE floor=?", (floor,)).fetchone()[0] + 1
        self.execSql("INSERT INTO rooms (floor, slot, rate) VALUES (?, ?, ?)", (floor, newSlot, rate))
        self.addLog("ADMIN", "Added Room", actor, f"Floor {floor} Room {newSlot} @ ₱{rate:,.2f}/hr")
        return newSlot

    def deleteRoom(self, floor, slot, actor):
        self.execSql("DELETE FROM rooms WHERE floor=? AND slot=?", (floor, slot))
        self.addLog("ADMIN", "Deleted Room", actor, f"Floor {floor} Room {slot}")

    def updateRate(self, floor, slot, rate, actor):
        self.execSql("UPDATE rooms SET rate=? WHERE floor=? AND slot=?", (rate, floor, slot))
        self.addLog("ADMIN", "Updated Rate", actor, f"Floor {floor} Room {slot} -> ₱{rate:,.2f}/hr")

    # Reservations
    def checkIn(self, floor, slot, guest, contact, hours, actor):
        now = int(datetime.now().timestamp())
        staySec = int(round(hours * 3600))
        checkOut = now + staySec
        rm = self.getRoom(floor, slot)
        rate = rm.rate if rm else 0.0
        desiredHrs = max(1, math.ceil(staySec / 3600))
        self.execSql(
            "UPDATE rooms SET occupied=1, guest_name=?, contact_number=?, check_in_time=?, check_out_time=? WHERE floor=? AND slot=?",
            (guest, contact, now, checkOut, floor, slot),
        )
        self.addLog("STAFF", "Check In", actor, (
            f"F{floor}-R{slot} | Guest: {guest} ({contact})\n"
            f"Checked In: {formatTs(now)} | Desired Check-Out: {formatTs(checkOut)}\n"
            f"Stay Time: {fmtDur(staySec)} | Rate: ₱{rate:,.2f}/hr\n"
            f"Est. Total (Desired): ₱{desiredHrs * rate:,.2f} ({desiredHrs}h)"
        ))

    def updateRoom(self, floor, slot, guest, contact, extraHours, actor):
        rm = self.getRoom(floor, slot)
        if not rm or not rm.occupied: return
        extraSec = int(round(extraHours * 3600))
        newOut = rm.checkOutTime + extraSec
        totalSec = max(0, newOut - rm.checkInTime)
        desiredHrs = max(1, math.ceil(totalSec / 3600))
        self.execSql(
            "UPDATE rooms SET guest_name=?, contact_number=?, check_out_time=? WHERE floor=? AND slot=?",
            (guest, contact, newOut, floor, slot),
        )
        self.addLog("STAFF", "Update Room", actor, (
            f"F{floor}-R{slot} | Guest: {guest} ({contact})\n"
            f"Checked In: {formatTs(rm.checkInTime)} | Previous Check-Out: {formatTs(rm.checkOutTime)}\n"
            f"Added Time: +{fmtDur(extraSec)} | New Desired Check-Out: {formatTs(newOut)}\n"
            f"Total Stay Time: {fmtDur(totalSec)} | Rate: ₱{rm.rate:,.2f}/hr\n"
            f"Est. Total (Desired): ₱{desiredHrs * rm.rate:,.2f} ({desiredHrs}h)"
        ))

    def checkOut(self, room, amount, actor):
        now = int(datetime.now().timestamp())
        staySec = max(0, room.checkOutTime - room.checkInTime)
        desiredHrs = max(1, math.ceil(staySec / 3600))
        actualHrs = max(1, math.ceil((now - room.checkInTime) / 3600))
        self.conn.execute(
            "INSERT INTO sales (timestamp, floor, room_num, guest_name, amount, actor) VALUES (?, ?, ?, ?, ?, ?)",
            (now, room.floor, room.slot, room.guestName, amount, actor),
        )
        self.execSql(
            "UPDATE rooms SET occupied=0, guest_name='', contact_number='', check_in_time=0, check_out_time=0 WHERE floor=? AND slot=?",
            (room.floor, room.slot),
        )
        self.addLog("STAFF", "Check Out", actor, (
            f"F{room.floor}-R{room.slot} | Guest: {room.guestName} ({room.contactNumber})\n"
            f"Checked In: {formatTs(room.checkInTime)} | Stay Time: {fmtDur(staySec)}\n"
            f"Desired Check-Out: {formatTs(room.checkOutTime)} | Actual Check-Out: {formatTs(now)}\n"
            f"Rate at Time: ₱{room.rate:,.2f}/hr\n"
            f"Desired Total: ₱{desiredHrs * room.rate:,.2f} ({desiredHrs}h) | Actual Paid: ₱{amount:,.2f} ({actualHrs}h)"
        ))

    # Sales & Logs
    def getSalesSummary(self):
        now = datetime.now()
        totals = {"daily": 0.0, "weekly": 0.0, "monthly": 0.0, "total": 0.0}
        counts = {"daily": 0, "weekly": 0, "monthly": 0, "total": 0}
        for r in self.conn.execute("SELECT timestamp, amount FROM sales").fetchall():
            dt, amt = datetime.fromtimestamp(r["timestamp"]), r["amount"]
            checks = [
                ("total", True),
                ("daily", dt.date() == now.date()),
                ("weekly", (now - dt).days < 7 and dt.date() <= now.date()),
                ("monthly", dt.year == now.year and dt.month == now.month),
            ]
            for k, ok in checks:
                if ok:
                    totals[k] += amt
                    counts[k] += 1
        return totals, counts

    def addLog(self, category, title, actor, details=""):
        self.execSql(
            "INSERT INTO logs (timestamp, category, title, actor, details) VALUES (?, ?, ?, ?, ?)",
            (int(datetime.now().timestamp()), category, title, actor, details),
        )

    def getLogs(self, includeAdmin=True):
        sql = "SELECT * FROM logs ORDER BY id DESC LIMIT 100" if includeAdmin else "SELECT * FROM logs WHERE category != 'ADMIN' ORDER BY id DESC LIMIT 100"
        return [LogEntry(r["id"], r["timestamp"], r["category"], r["title"], r["actor"], r["details"]) for r in self.conn.execute(sql).fetchall()]