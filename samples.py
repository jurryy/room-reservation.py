from datetime import datetime
import math
import random

from src.database import DB_PATH, Database, fmtDur
from src.format import formatTs

FIRST = ["Carlos", "Ana", "Mark", "Elena", "Paolo", "Liza", "Rico", "Sofia", "Diego", "Grace", "Kevin", "Maya", "Leo", "Tessa", "Nico", "Claire"]
LAST = ["Reyes", "Mendoza", "Villanueva", "Torres", "Garcia", "Bautista", "Cruz", "Lim", "Ramos", "Aquino", "Ong", "Santos", "Dela Cruz", "Tan"]


def seedSampleDb():
    db = Database(DB_PATH)
    now = int(datetime.now().timestamp())
    cur = db.conn.cursor()

    for sql in ("DELETE FROM rooms", "DELETE FROM sales", "DELETE FROM logs", "DELETE FROM users WHERE user NOT IN ('superstaff', 'staff')"):
        cur.execute(sql)
    db.conn.commit()

    staffNames = ["Front Desk Staff"]
    for name, uname, pwd in [("Maria Santos", "maria", "maria123"), ("Juan Dela Cruz", "juan", "juan123")]:
        db.addStaff(name, uname, pwd, "Super Admin")
        staffNames.append(name)

    totalRooms = 0
    for f in range(1, 10):
        count = random.randint(9, 17)
        baseRate = float(150 + ((f - 1) // 2) * 50)
        floor = db.addFloor(count, baseRate, "Super Admin")
        totalRooms += count

        for slot in range(1, count + 1):
            rate = baseRate + (100.0 if slot == count else 0.0)
            if slot == count: db.updateRate(floor, slot, rate, "Super Admin")

            roll = random.random()
            guest = f"{random.choice(FIRST)} {random.choice(LAST)}"
            contact = f"09{random.randint(100000000, 999999999)}"
            actor = random.choice(staffNames)

            if roll < 0.12:
                cin = now - random.randint(3, 8) * 3600
                cout = now - random.randint(15, 180) * 60
                staySec = max(0, cout - cin)
                dHrs = max(1, math.ceil(staySec / 3600))
                cur.execute(
                    "UPDATE rooms SET occupied=1, guest_name=?, contact_number=?, check_in_time=?, check_out_time=? WHERE floor=? AND slot=?",
                    (guest, contact, cin, cout, floor, slot),
                )
                db.addLog("STAFF", "Check In", actor, (
                    f"F{floor}-R{slot} | Guest: {guest} ({contact})\n"
                    f"Checked In: {formatTs(cin)} | Desired Check-Out: {formatTs(cout)}\n"
                    f"Stay Time: {fmtDur(staySec)} | Rate: ₱{rate:,.2f}/hr\n"
                    f"Est. Total (Desired): ₱{dHrs * rate:,.2f} ({dHrs}h)"
                ))
            elif roll < 0.42:
                db.checkIn(floor, slot, guest, contact, random.choice([1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0]), actor)

    for _ in range(25):
        cur.execute(
            "INSERT INTO sales (timestamp, floor, room_num, guest_name, amount, actor) VALUES (?, ?, ?, ?, ?, ?)",
            (now - random.randint(1, 480) * 3600, random.randint(1, 9), random.randint(1, 9), f"{random.choice(FIRST)} {random.choice(LAST)}", random.choice([150.0, 300.0, 450.0, 600.0, 750.0, 1000.0, 1500.0]), random.choice(staffNames)),
        )

    db.conn.commit()
    print(f"Sample DB created at '{DB_PATH}' ({totalRooms} rooms across 9 floors).")
    print("Admin: superstaff / iamthesuperstaff123 | Staff: staff / staff123, maria / maria123, juan / juan123")


if __name__ == "__main__":
    seedSampleDb()