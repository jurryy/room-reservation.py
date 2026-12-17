from dataclasses import dataclass
from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    STAFF = "staff"


@dataclass
class User:
    user: str
    password: str
    name: str
    role: UserRole


@dataclass
class Room:
    floor: int
    slot: int
    rate: float
    occupied: bool = False
    guest_name: str = ""
    contact_number: str = ""
    check_in_time: int = 0
    check_out_time: int = 0


@dataclass
class Sale:
    id: int
    timestamp: int
    floor: int
    room_num: int
    guest_name: str
    amount: float
    actor: str


@dataclass
class LogEntry:
    id: int
    timestamp: int
    category: str
    title: str
    actor: str
    details: str = ""