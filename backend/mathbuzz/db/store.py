#the sqlite wrapper, one connection per thread, WAL mode, foreign keys on, rows as dicts
import json
import os
import sqlite3
import sys
import threading

from ..core.ids import now
from . import migrations


#turn a result row into a dict of column name and value
def dictRow(cursor, row):
    item = {}
    for i in range(len(cursor.description)):
        item[cursor.description[i][0]] = row[i]
    return item


#the list the app ships with, a test may swap migrations.migrationScripts
shippedScripts = migrations.migrationScripts


#the migration scripts, read at call time so a test can swap the list
def migrationList():
    return migrations.migrationScripts


#one write transaction, used as with db.tx() as conn
class Transaction:

    def __init__(self, db):
        self.db = db
        self.conn = None

    def __enter__(self):
        self.conn = self.db.connection()
        self.db.writeLock.acquire()
        try:
            self.conn.execute("BEGIN IMMEDIATE")
        except BaseException:
            self.db.writeLock.release()
            raise
        return self.conn

    def __exit__(self, excType, exc, tb):
        try:
            if excType is None:
                self.conn.execute("COMMIT")
            else:
                self.conn.execute("ROLLBACK")
        finally:
            self.db.writeLock.release()
        return False


#the database of the app
class Database:

    def __init__(self, path):
        self.path = str(path)
        self.local = threading.local()
        self.writeLock = threading.RLock()
        if self.path != ":memory:":
            folder = os.path.dirname(os.path.abspath(self.path))
            os.makedirs(folder, exist_ok=True)
        self.migrate()

    #the connection of this thread, opened on first use
    def connection(self):
        conn = getattr(self.local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
            #rule 0: sqlite3 names this attribute
            conn.row_factory = dictRow
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            self.local.conn = conn
        return conn

    #run the migrations this file has not had yet, a failed one leaves nothing half applied
    def migrate(self):
        conn = self.connection()
        version = conn.execute("PRAGMA user_version").fetchone()["user_version"]
        scripts = migrationList()
        for i in range(version, len(scripts)):
            script = "BEGIN;" + scripts[i] + f"; PRAGMA user_version = {i + 1}; COMMIT;"
            with self.writeLock:
                try:
                    conn.executescript(script)
                except BaseException:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")
                    raise

    #a write transaction
    def tx(self):
        return Transaction(self)

    #the first row of a query or None
    def one(self, sql, params=()):
        return self.connection().execute(sql, params).fetchone()

    #every row of a query
    def all(self, sql, params=()):
        return self.connection().execute(sql, params).fetchall()

    #run one statement in its own transaction
    def execute(self, sql, params=()):
        with self.tx() as conn:
            return conn.execute(sql, params)

    #store an event for the audit log
    def logEvent(self, spaceId, kind, payload=None):
        sql = "INSERT INTO events(space_id, kind, payload_json, created_at) VALUES (?,?,?,?)"
        self.execute(sql, (spaceId, kind, json.dumps(payload or {}), now()))

    #read a value from the meta table
    def getMeta(self, key, default=None):
        row = self.one("SELECT value FROM meta WHERE key = ?", (key,))
        if row is None:
            return default
        return row["value"]

    #write a value to the meta table
    def setMeta(self, key, value):
        sql = "INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value"
        self.execute(sql, (key, value))

    #close the connection of this thread
    def close(self):
        conn = getattr(self.local, "conn", None)
        if conn is not None:
            conn.close()
            self.local.conn = None
