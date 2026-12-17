from datetime import datetime


def format_time_left(seconds: int) -> str:
    if seconds <= 0:
        over = abs(seconds)
        h, rem = divmod(over, 3600)
        m, s = divmod(rem, 60)
        if h > 0: return f"-{h}h {m:02d}m"
        return f"-{m:02d}:{s:02d}"
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h >= 24:
        d, h = divmod(h, 24)
        return f"{d}d {h}h left"
    if h > 0: return f"{h}h {m:02d}m left"
    return f"{m:02d}:{s:02d} left"


def format_ts(ts: int) -> str:
    if ts <= 0: return "—"
    return datetime.fromtimestamp(ts).strftime("%b %d, %Y  %I:%M %p")