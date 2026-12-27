"""Creates a room full of made-up tasks and prints a link for each player.
Run: python demo.py [your name] [friend's name]. Running it again replaces the last demo room only."""
import datetime as dt
import sys

import game

NAMES = ["Aarav", "Rohan"]
# player, title, amount, effort, check, shared, due in hours, finished in hours (None = not yet), status, question, answer
TASKS = [
    (0, "DSA graphs", "6 questions", 3, "question", 1, -20, -22, "done", "Why does BFS need a queue?", "It visits nodes level by level, so the first one in must come out first."),
    (0, "Probability notes", "2 chapters", 2, "question", 1, -44, -40, "done", "What does Bayes' theorem update?", "The prior, using new evidence."),
    (0, "Gym", "1 session", 1, "friend", 1, -30, -31, "done", None, None),
    (0, "Resume project section", "1 page", 2, "question", 0, -6, None, "open", None, None),
    (0, "Revise BFS shortest paths", "1 topic", 1, "question", 1, 5, None, "open", None, None),
    (0, "Transformer paper", "1 paper", 3, "question", 1, 28, None, "open", None, None),
    (1, "SQL joins", "10 queries", 2, "question", 1, -25, -26, "done", "When do you use a left join?", "To keep left rows even without a match."),
    (1, "Operating systems", "3 lectures", 3, "question", 1, -10, -12, "done", "What causes a deadlock?", "Circular waiting for resources that are held."),
    (1, "Mock test", "1 test", 2, "question", 0, -50, -51, "done", "Which section was weakest?", "Permutations."),
    (1, "Morning run", "3 km", 1, "friend", 1, 2, -1, "waiting", None, None),
    (1, "Assignment 4", "5 problems", 3, "question", 1, 9, None, "open", None, None),
]


def fill_room(con, code, names=NAMES):
    """Creates the room and returns a token for each player."""
    now = dt.datetime.now()
    hours = lambda h: game.stamp(now + dt.timedelta(hours=h))
    con.execute("INSERT INTO rooms VALUES (?, ?)", (code, hours(-72)))
    tokens = [game.join(con, code, n) for n in names]
    ids = [game.find_player(con, t)["id"] for t in tokens]
    con.executemany(
        "INSERT INTO tasks (player_id, title, amount, effort, check_by, shared, deadline, finished_at, status, question, answer, created_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [(ids[p], *rest, hours(due), done and hours(done), *tail, hours(-60)) for p, *rest, due, done, st, q, a in TASKS for tail in [(st, q, a)]])
    game.send_challenge(con, game.find_player(con, tokens[1]), "I'll finish Assignment 4 before you finish that transformer paper!")
    return tokens


if __name__ == "__main__":
    names = (sys.argv[1:] + NAMES[len(sys.argv) - 1:])[:2]
    with game.connect() as con:
        con.execute("DELETE FROM rooms WHERE code = 'demo'")
        tokens = fill_room(con, "demo", names)
    for name, token in zip(names, tokens):
        print(f"{name}: http://localhost:8010/#me={token}")
