"""ADR-019. One local writer, integer monetary units, no refunds or settlement."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from uuid import uuid4


class Refused(Exception):
    """Only fixed codes cross the broker boundary."""


def _positive(value):
    return type(value) is int and 0 < value < 2**63


@dataclass(frozen=True)
class Bounds:
    model: str
    max_input: int
    max_output: int
    input_rate: int
    output_rate: int
    monthly_cap: int

    def charge(self):
        if not all(map(_positive, (self.max_input, self.max_output, self.input_rate,
                                   self.output_rate, self.monthly_cap))):
            raise Refused('COST_BOUND_UNAVAILABLE')
        amount = self.max_input * self.input_rate + self.max_output * self.output_rate
        if not _positive(amount):
            raise Refused('COST_BOUND_UNAVAILABLE')
        return amount


class Budget:
    """Provision once, separately from admission. Never recreate a lost store on a call."""
    def __init__(self, path, bounds):
        self.path = Path(path).absolute()
        self.bounds = bounds

    def initialize(self):
        try:
            self.path.touch(exist_ok=False)
            with closing(self._open()) as db, db:
                db.execute('''CREATE TABLE reservations (
                    id TEXT PRIMARY KEY, month TEXT NOT NULL, request_hash TEXT NOT NULL,
                    amount INTEGER NOT NULL CHECK(typeof(amount)='integer' AND amount>0))''')
        except (sqlite3.Error, OSError, ValueError):
            raise Refused('ACCOUNTING_UNAVAILABLE') from None

    def _open(self):
        return sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True, timeout=0)

    def current_month(self):
        """Read the UTC balance for display without opening a write transaction."""
        try:
            with closing(sqlite3.connect(self.path.as_uri() + '?mode=ro', uri=True, timeout=0)) as db:
                month = datetime.now(timezone.utc).strftime('%Y-%m')
                spent, = db.execute('SELECT COALESCE(SUM(amount),0) FROM reservations '
                                    'WHERE month=?', (month,)).fetchone()
                if type(spent) is not int or spent < 0:
                    raise Refused('ACCOUNTING_UNAVAILABLE')
                return month, spent
        except (sqlite3.Error, OSError, ValueError, OverflowError):
            raise Refused('ACCOUNTING_UNAVAILABLE') from None

    def reserve(self, request_hash):
        if not isinstance(self.bounds, Bounds):
            raise Refused('COST_BOUND_UNAVAILABLE')
        amount = self.bounds.charge()
        try:
            with closing(self._open()) as db:
                db.execute('PRAGMA synchronous=FULL')
                db.execute('BEGIN IMMEDIATE')
                month = datetime.now(timezone.utc).strftime('%Y-%m')
                spent, = db.execute('SELECT COALESCE(SUM(amount),0) FROM reservations '
                                    'WHERE month=?', (month,)).fetchone()
                if type(spent) is not int or spent < 0:
                    raise Refused('ACCOUNTING_UNAVAILABLE')
                if spent + amount > self.bounds.monthly_cap:
                    raise Refused('COST_CAP_REACHED')
                token = uuid4().hex
                db.execute('INSERT INTO reservations VALUES (?,?,?,?)',
                           (token, month, request_hash, amount))
                db.commit()
                return dict(reservation=token, month=month, cost_reserved=amount,
                            monthly_used=spent + amount, monthly_cap=self.bounds.monthly_cap)
        except (sqlite3.Error, OSError, ValueError, OverflowError):
            raise Refused('ACCOUNTING_UNAVAILABLE') from None
