"""Run: python -m unittest"""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

import game
import preview
import server

http = TestClient(server.app)


class GameTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        old, game.DB = game.DB, Path(folder.name) / "test.db"
        self.addCleanup(setattr, game, "DB", old)
        server.used.clear()
        self.a = http.post("/api/rooms", json={"name": "A"}).json()["token"]
        self.room = self.state(self.a)["room"]
        self.b = http.post(f"/api/rooms/{self.room}/join", json={"name": "B"}).json()["token"]

    def post(self, who, path, status=200, **body):
        r = http.post("/api/" + path, json=body, headers={"X-Player": who})
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def state(self, who):
        return http.get("/api/state", headers={"X-Player": who}).json()

    def add(self, who, status=200, hours=5, **more):
        body = {"title": "Graphs", "amount": "6", "effort": 3, "check_by": "question", "shared": False,
                "deadline": (dt.datetime.now() + dt.timedelta(hours=hours)).isoformat(), **more}
        return self.post(who, "tasks", status, **body).get("task_id")

    def make_overdue(self, task):
        with game.connect() as con:
            con.execute("UPDATE tasks SET deadline = '2020-01-01T00:00:00' WHERE id = ?", (task,))

    def score(self, name):
        return next(b for b in self.state(self.a)["board"] if b["name"] == name)

    def pass_check(self, who, task, status=200):
        return self.post(who, f"tasks/{task}/finish", status, accepted=True, question="Why?", answer="Because")

    def test_points_on_time_late_and_missed(self):
        self.assertEqual(self.pass_check(self.a, self.add(self.a))["points_earned"], 30)
        late = self.add(self.a, effort=2)
        self.make_overdue(late)
        self.assertEqual(self.score("A")["missed"], 1)
        self.assertEqual(self.pass_check(self.a, late)["points_earned"], 10)
        self.assertEqual((self.score("A")["points"], self.score("A")["missed"]), (40, 0))

    def test_cannot_finish_twice_or_without_an_answer(self):
        task = self.add(self.a)
        self.post(self.a, f"tasks/{task}/finish", 400, accepted=True)
        self.pass_check(self.a, task)
        self.pass_check(self.a, task, 409)

    def test_private_task_stays_hidden_until_friend_must_confirm(self):
        task = self.add(self.a)
        seen = self.state(self.b)
        self.assertEqual((seen["theirs"], seen["hidden"]), ([], 1))
        self.post(self.a, f"tasks/{task}/finish")
        self.assertEqual(self.state(self.b)["theirs"][0]["state"], "waiting")
        self.assertEqual(self.score("A")["points"], 0)

    def test_friend_confirms_or_rejects(self):
        task = self.add(self.a, check_by="friend", effort=1)
        self.assertEqual(self.pass_check(self.a, task)["state"], "waiting")
        self.post(self.a, f"tasks/{task}/confirm", 404, accept=True)
        self.post(self.b, f"tasks/{task}/confirm", accept=False)
        self.assertEqual(self.state(self.a)["mine"][0]["state"], "open")
        self.post(self.a, f"tasks/{task}/finish")
        self.post(self.b, f"tasks/{task}/confirm", accept=True)
        self.assertEqual(self.score("A")["points"], 10)

    def test_players_are_kept_apart(self):
        task = self.add(self.a)
        self.pass_check(self.b, task, 404)
        self.assertEqual(http.get("/api/state").status_code, 401)
        self.assertEqual(http.post("/token").status_code, 401)
        self.post("", f"rooms/{self.room}/join", 409, name="C")
        self.post("", "rooms/wrong/join", 404, name="C")

    def test_bad_tasks_are_refused(self):
        self.add(self.a, 400, hours=-1)
        self.add(self.a, 422, effort=9)
        self.add(self.a, 422, title="  ")

    def test_challenge_reaches_friend_once(self):
        self.post(self.a, "challenges", text="Catch me")
        got = self.state(self.b)["challenges"]
        self.assertEqual([c["text"] for c in got], ["Catch me"])
        self.post(self.b, f"challenges/{got[0]['id']}/seen")
        self.assertEqual(self.state(self.b)["challenges"], [])

    def test_each_sample_is_a_separate_full_room(self):
        one, two = (http.post("/api/sample").json()["players"] for _ in range(2))
        a, b = (self.state(p["token"]) for p in one)
        self.assertEqual({p["name"]: p["points"] for p in a["board"]}, {"Aarav": 50, "Rohan": 70})
        self.assertEqual((a["friend"], b["friend"], len(a["challenges"])), ("Rohan", "Aarav", 1))
        self.assertNotEqual(a["room"], self.state(two[0]["token"])["room"])

    def test_daily_limits(self):
        with mock.patch.object(server, "create_token", return_value="t"):
            for _ in range(10):
                self.post(self.a, "../token")
            self.post(self.a, "../token", 429)
            self.post(self.b, "../token")
        server.used[(dt.date.today(), "rooms")] = 200
        self.post("", "rooms", 429, name="C")
        self.assertEqual(http.post("/api/sample").status_code, 429)

    def test_preview_builds_from_the_current_page(self):
        page = preview.build()
        self.assertIn("DSA graphs", page)
        self.assertNotIn("__DATA__", page)


if __name__ == "__main__":
    unittest.main()
