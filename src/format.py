from datetime import datetime


def formatTimeLeft(seconds):
    prefix = "-" if seconds <= 0 else ""
    suffix = "" if seconds <= 0 else " left"
    h, rem = divmod(abs(seconds), 3600)
    m, s = divmod(rem, 60)
    if h >= 24:
        d, h = divmod(h, 24)
        return f"{prefix}{d}d {h}h{suffix}"
    if h > 0:
        return f"{prefix}{h}h {m:02d}m{suffix}"
    return f"{prefix}{m:02d}:{s:02d}{suffix}"


formatTs = lambda ts: datetime.fromtimestamp(ts).strftime("%b %d, %Y  %I:%M %p") if ts > 0 else "—"