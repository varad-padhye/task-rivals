"""Rooms, tasks and scoring. Points are always worked out here, never by the model."""
import datetime as dt
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB = Path(__file__).parent / "data" / "rivals.db"
SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (code TEXT PRIMARY KEY, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS players (
  id INTEGER PRIMARY KEY, room TEXT NOT NULL REFERENCES rooms(code) ON DELETE CASCADE,
  name TEXT NOT NULL, token TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY, player_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  title TEXT NOT NULL, amount TEXT NOT NULL,
  effort INTEGER NOT NULL CHECK (effort IN (1, 2, 3)),
  check_by TEXT NOT NULL CHECK (check_by IN ('question', 'friend')),
  shared INTEGER NOT NULL, deadline TEXT NOT NULL, created_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'waiting', 'done')),
  finished_at TEXT, question TEXT, answer TEXT);
CREATE TABLE IF NOT EXISTS challenges (
  id INTEGER PRIMARY KEY, from_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  to_id INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  text TEXT NOT NULL, created_at TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0);
"""


class GameError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


@contextmanager
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        con.executescript(SCHEMA)
        with con:
            yield con
    finally:
        con.close()


# shortcut: times are the server's local time, store UTC when friends are in different time zones
def stamp(when=None):
    return (when or dt.datetime.now()).isoformat(timespec="seconds")


def find_player(con, token):
    row = con.execute("SELECT * FROM players WHERE token = ?", (token,)).fetchone()
    if not row:
        raise GameError("Join a room first.", 401)
    return row


def find_friend(con, me):
    return con.execute("SELECT * FROM players WHERE room = ? AND id != ?", (me["room"], me["id"])).fetchone()


def join(con, code, name):
    token = secrets.token_urlsafe(24)
    if not con.execute("SELECT 1 FROM rooms WHERE code = ?", (code,)).fetchone():
        raise GameError("This room link isn't valid.", 404)
    # Counting inside the insert stops two people taking the last place at once.
    added = con.execute(
        "INSERT INTO players (room, name, token) SELECT ?, ?, ? WHERE (SELECT count(*) FROM players WHERE room = ?) < 2",
        (code, name, token, code)).rowcount
    if not added:
        raise GameError("This room already has two players.", 409)
    return token


def create_room(con, name):
    code = secrets.token_urlsafe(9)
    con.execute("INSERT INTO rooms VALUES (?, ?)", (code, stamp()))
    return join(con, code, name)


def add_task(con, me, title, amount, deadline, effort, check_by, shared):
    if deadline.tzinfo:
        deadline = deadline.astimezone().replace(tzinfo=None)
    if deadline <= dt.datetime.now():
        raise GameError("The deadline is in the past. Choose a later one.")
    # A friend can't confirm a task they can't see.
    shared = shared or check_by == "friend"
    return con.execute(
        "INSERT INTO tasks (player_id, title, amount, effort, check_by, shared, deadline, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (me["id"], title, amount, effort, check_by, shared, stamp(deadline), stamp())).lastrowid


# shortcut: the browser reports the agent's verdict, so a player could fake it; judge on the server if strangers play
def finish_task(con, me, task_id, accepted, question, answer):
    task = con.execute("SELECT * FROM tasks WHERE id = ? AND player_id = ?", (task_id, me["id"])).fetchone()
    if not task:
        raise GameError("That isn't one of your tasks.", 404)
    if task["status"] != "open":
        raise GameError("That task is already finished or waiting for your friend.", 409)
    done = accepted and task["check_by"] == "question"
    if done and not (question and answer):
        raise GameError("Ask a question about the work and get an answer first.")
    con.execute("UPDATE tasks SET status = ?, shared = ?, finished_at = ?, question = ?, answer = ? WHERE id = ?",
                ("done" if done else "waiting", task["shared"] if done else 1, stamp(), question, answer, task_id))


def confirm_task(con, me, task_id, accept):
    friend = find_friend(con, me)
    changed = friend and con.execute(
        "UPDATE tasks SET status = ?, finished_at = CASE WHEN ? THEN finished_at END WHERE id = ? AND player_id = ? AND status = 'waiting'",
        ("done" if accept else "open", accept, task_id, friend["id"])).rowcount
    if not changed:
        raise GameError("There is nothing to confirm for that task.", 404)


def send_challenge(con, me, text):
    friend = find_friend(con, me)
    if not friend:
        raise GameError("Your friend hasn't joined yet.")
    con.execute("INSERT INTO challenges (from_id, to_id, text, created_at) VALUES (?,?,?,?)",
                (me["id"], friend["id"], text, stamp()))


def points(task):
    if task["status"] != "done":
        return 0
    return task["effort"] * (10 if task["finished_at"] <= task["deadline"] else 5)


def describe(row):
    task = dict(row, points=points(row), shared=bool(row["shared"]))
    if row["status"] == "done":
        task["state"] = "on time" if row["finished_at"] <= row["deadline"] else "late"
    elif row["status"] == "open" and row["deadline"] < stamp():
        task["state"] = "missed"
    else:
        task["state"] = row["status"]
    return task


def tasks_of(con, player):
    return [describe(r) for r in con.execute("SELECT * FROM tasks WHERE player_id = ? ORDER BY deadline", (player["id"],))]


def state(con, me):
    friend = find_friend(con, me)
    players = [me, friend] if friend else [me]
    tasks = {p["id"]: tasks_of(con, p) for p in players}
    board = []
    for p in players:
        states = [t["state"] for t in tasks[p["id"]]]
        board.append({"name": p["name"], "me": p["id"] == me["id"],
                      "points": sum(t["points"] for t in tasks[p["id"]]),
                      "finished": states.count("on time") + states.count("late"),
                      "on_time": states.count("on time"), "missed": states.count("missed"),
                      "open": states.count("open") + states.count("waiting")})
    theirs = tasks[friend["id"]] if friend else []
    return {
        "room": me["room"], "me": me["name"], "friend": friend["name"] if friend else None,
        "board": sorted(board, key=lambda b: -b["points"]),
        "mine": tasks[me["id"]],
        "theirs": [t for t in theirs if t["shared"]],
        "hidden": sum(not t["shared"] for t in theirs),
        "challenges": [dict(r) for r in con.execute(
            "SELECT id, text FROM challenges WHERE to_id = ? AND NOT seen ORDER BY id", (me["id"],))],
    }
