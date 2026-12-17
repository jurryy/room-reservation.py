from datetime import datetime
import math
import random
import sqlite3

from src.database import DB_PATH, Database, _format_duration
from src.format import format_ts

FIRST_NAMES = [
    "Carlos", "Ana", "Mark", "Elena", "Paolo", "Liza", "Rico", "Sofia",
    "Diego", "Grace", "Kevin", "Maya", "Leo", "Tessa", "Nico", "Claire",
]
LAST_NAMES = [
    "Reyes", "Mendoza", "Villanueva", "Torres", "Garcia", "Bautista",
    "Cruz", "Lim", "Ramos", "Aquino", "Ong", "Santos", "Dela Cruz", "Tan",
]


def seed_sample_db() -> None:
    db = Database(DB_PATH)
    now = int(datetime.now().timestamp())
    cur = db.conn.cursor()

    # Clear existing data (keeps default superstaff & staff users)
    cur.execute("DELETE FROM rooms")
    cur.execute("DELETE FROM sales")
    cur.execute("DELETE FROM logs")
    cur.execute("DELETE FROM users WHERE user NOT IN ('superstaff', 'staff')")
    db.conn.commit()

    # Sample staff accounts
    sample_staff = [
        ("Maria Santos", "maria", "maria123"),
        ("Juan Dela Cruz", "juan", "juan123"),
    ]
    staff_names = ["Front Desk Staff"]
    for name, username, password in sample_staff:
        try:
            db.add_staff(name, username, password, "Super Admin")
            staff_names.append(name)
        except sqlite3.IntegrityError:
            pass

    # 9 floors, each with 9-17 rooms
    total_rooms = 0
    for f in range(1, 10):
        room_count = random.randint(9, 17)
        base_rate = float(150 + ((f - 1) // 2) * 50)
        floor_num = db.add_floor(room_count, base_rate, "Super Admin")
        total_rooms += room_count

        for slot in range(1, room_count + 1):
            rate = base_rate
            if slot == room_count:
                rate = base_rate + 100.0
                db.update_rate(floor_num, slot, rate, "Super Admin")

            roll = random.random()
            guest = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
            contact = f"09{random.randint(100000000, 999999999)}"
            actor = random.choice(staff_names)

            if roll < 0.12:
                cin = now - random.randint(3, 8) * 3600
                cout = now - random.randint(15, 180) * 60
                stay_sec = max(0, cout - cin)
                desired_hrs = max(1, math.ceil(stay_sec / 3600))
                desired_total = desired_hrs * rate
                cur.execute(
                    """
                    UPDATE rooms
                    SET occupied = 1, guest_name = ?, contact_number = ?, check_in_time = ?, check_out_time = ?
                    WHERE floor = ? AND slot = ?
                    """,
                    (guest, contact, cin, cout, floor_num, slot),
                )
                details = (
                    f"F{floor_num}-R{slot} | Guest: {guest} ({contact})\n"
                    f"Checked In: {format_ts(cin)} | Desired Check-Out: {format_ts(cout)}\n"
                    f"Stay Time: {_format_duration(stay_sec)} | Rate: ₱{rate:,.2f}/hr\n"
                    f"Est. Total (Desired): ₱{desired_total:,.2f} ({desired_hrs}h)"
                )
                db.add_log("STAFF", "Check In", actor, details)
            elif roll < 0.42:
                hours = random.choice([1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0])
                db.check_in(floor_num, slot, guest, contact, hours, actor)

    # Sample sales history across today, this week, and this month
    for _ in range(25):
        ts = now - random.randint(1, 20 * 24) * 3600
        floor_num = random.randint(1, 9)
        room_num = random.randint(1, 9)
        guest = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        amount = random.choice([150.0, 300.0, 450.0, 600.0, 750.0, 1000.0, 1500.0])
        actor = random.choice(staff_names)
        cur.execute(
            "INSERT INTO sales (timestamp, floor, room_num, guest_name, amount, actor) VALUES (?, ?, ?, ?, ?, ?)",
            (ts, floor_num, room_num, guest, amount, actor),
        )

    db.conn.commit()
    print(f"Sample database created at '{DB_PATH}' with 9 floors and {total_rooms} total rooms.")
    print("Accounts:")
    print("  Admin -> superstaff / iamthesuperstaff123")
    print("  Staff -> staff / staff123")
    print("  Staff -> maria / maria123")
    print("  Staff -> juan / juan123")


if __name__ == "__main__":
    seed_sample_db()