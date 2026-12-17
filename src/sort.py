from datetime import datetime
from src.models import Room


def sort_floor(floor_rooms: list[Room], sort_mode: int = 0, now: int | None = None) -> list[int]:
    """
    Exact port of Sort.c's selection sort.
    Returns an order[] list of indices without mutating floor_rooms.
      sort_mode == 0 -> Default room number order
      sort_mode == 1 -> ASC (smallest / overdue first, empty last)
      sort_mode == 2 -> DESC (largest remaining first, empty last)
    """
    count = len(floor_rooms)
    order = list(range(count))

    if sort_mode == 0: return order

    if now is None: now = int(datetime.now().timestamp())

    for i in range(count - 1):
        best = i

        for j in range(i + 1, count):
            a = floor_rooms[order[best]]
            b = floor_rooms[order[j]]

            # Rule 1: Empty rooms never move up
            if not b.occupied: continue

            # Rule 2: Any occupied room automatically beats an empty room
            if not a.occupied:
                best = j
                continue

            # Rule 3: Both are occupied -> compare remaining seconds
            rem_a = a.check_out_time - now
            rem_b = b.check_out_time - now

            if (sort_mode == 1 and rem_b < rem_a) or (sort_mode == 2 and rem_b > rem_a):
                best = j

        if best != i:
            order[i], order[best] = order[best], order[i]

    return order