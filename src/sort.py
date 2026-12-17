from datetime import datetime


def sortFloor(rooms, sortMode=0, now=None):
    order = list(range(len(rooms)))
    if sortMode == 0: return order
    if now is None: now = int(datetime.now().timestamp())

    for i in range(len(rooms) - 1):
        best = i
        for j in range(i + 1, len(rooms)):
            a, b = rooms[order[best]], rooms[order[j]]
            if not b.occupied: continue
            if not a.occupied:
                best = j
                continue
            remA, remB = a.checkOutTime - now, b.checkOutTime - now
            if (sortMode == 1 and remB < remA) or (sortMode == 2 and remB > remA):
                best = j
        order[i], order[best] = order[best], order[i]
    return order