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
    guestName: str = ""
    contactNumber: str = ""
    checkInTime: int = 0
    checkOutTime: int = 0


@dataclass
class LogEntry:
    id: int
    timestamp: int
    category: str
    title: str
    actor: str
    details: str = ""