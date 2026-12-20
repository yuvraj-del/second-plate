"""SQLite storage for deals, the offers sent to subscribers, and claims."""
import secrets
import sqlite3
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS deals (
    id INTEGER PRIMARY KEY, day TEXT NOT NULL, restaurant_id TEXT NOT NULL,
    restaurant TEXT NOT NULL, item TEXT NOT NULL, original_price REAL NOT NULL,
    deal_price REAL NOT NULL, meals_available INTEGER NOT NULL,
    meals_left INTEGER NOT NULL CHECK (meals_left >= 0), pickup_until TEXT NOT NULL,
    UNIQUE (day, restaurant_id, item));
CREATE TABLE IF NOT EXISTS offers (
    token TEXT PRIMARY KEY, day TEXT NOT NULL, person TEXT NOT NULL,
    deal_id INTEGER NOT NULL REFERENCES deals(id),
    sent INTEGER NOT NULL DEFAULT 0, claimed INTEGER NOT NULL DEFAULT 0,
    claim_synced INTEGER NOT NULL DEFAULT 0, UNIQUE (day, person));
"""
OFFER = """SELECT o.token, upper(substr(o.token, 1, 6)) pickup_code, o.day, o.person, o.sent, o.claimed, d.restaurant, d.item, d.original_price,
    d.deal_price, d.meals_available, d.meals_left, d.pickup_until
    FROM offers o JOIN deals d ON d.id = o.deal_id """


class Store:
    def __init__(self, path):
        self.path = path
        with closing(self._connect()) as db:
            db.executescript(SCHEMA)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def _query(self, sql, args=()):
        with closing(self._connect()) as db:
            return [dict(r) for r in db.execute(sql, args)]

    def _write(self, sql, args):
        with closing(self._connect()) as db, db:
            db.execute(sql, args)

    def save(self, day, deals, offers):
        """Save a day's deals and (person, deal) offers. Anything already saved is kept as is."""
        with closing(self._connect()) as db, db:
            for d in deals:
                db.execute(
                    "INSERT OR IGNORE INTO deals (day, restaurant_id, restaurant, item,"
                    " original_price, deal_price, meals_available, meals_left, pickup_until)"
                    " VALUES (?,?,?,?,?,?,?,?,?)",
                    (day, d["restaurant_id"], d["restaurant"], d["item"], d["original_price"],
                     d["deal_price"], d["meals_available"], d["meals_available"],
                     d["pickup_until"]))
            for person, d in offers:
                db.execute(
                    "INSERT OR IGNORE INTO offers (token, day, person, deal_id) SELECT ?,?,?,id"
                    " FROM deals WHERE day = ? AND restaurant_id = ? AND item = ?",
                    (secrets.token_hex(16), day, person, day, d["restaurant_id"], d["item"]))

    def deals(self, day):
        return self._query("SELECT * FROM deals WHERE day = ? ORDER BY meals_available DESC", (day,))

    def offers(self, day):
        return self._query(OFFER + "WHERE o.day = ? ORDER BY o.claimed DESC, o.rowid", (day,))

    def offer(self, token):
        return next(iter(self._query(OFFER + "WHERE o.token = ?", (token,))), None)

    def unsent_offers(self, day):
        return self._query(OFFER + "WHERE o.sent = 0 AND o.day = ? ORDER BY o.rowid", (day,))

    def unsynced_claims(self):
        return self._query(OFFER + "WHERE o.claimed = 1 AND o.claim_synced = 0 ORDER BY o.rowid")

    def mark_sent(self, token):
        self._write("UPDATE offers SET sent = 1 WHERE token = ?", (token,))

    def mark_claim_synced(self, token):
        self._write("UPDATE offers SET claim_synced = 1 WHERE token = ?", (token,))

    def claim(self, token, today):
        """Claim one meal: 'claimed', 'already_claimed', 'expired' or 'sold_out'."""
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")  # take the write lock so two claims cannot interleave
            offer = db.execute("SELECT deal_id, day, claimed FROM offers WHERE token = ?",
                               (token,)).fetchone()
            if offer["claimed"]:
                return "already_claimed"
            if offer["day"] != today:
                return "expired"
            taken = db.execute("UPDATE deals SET meals_left = meals_left - 1"
                               " WHERE id = ? AND meals_left > 0", (offer["deal_id"],))
            if not taken.rowcount:
                return "sold_out"
            db.execute("UPDATE offers SET claimed = 1 WHERE token = ?", (token,))
            return "claimed"

    def meals_saved_by(self, person):
        return self._query("SELECT COUNT(*) n FROM offers WHERE person = ? AND claimed = 1",
                           (person,))[0]["n"]

    def stats(self):
        row = self._query("SELECT COUNT(*) offers, COALESCE(SUM(o.claimed), 0) meals_saved,"
                          " COALESCE(SUM(o.claimed * d.deal_price), 0) money_recovered"
                          " FROM offers o JOIN deals d ON d.id = o.deal_id")[0]
        row["claim_rate"] = row["meals_saved"] / row["offers"] if row["offers"] else 0
        return row
