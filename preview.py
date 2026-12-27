"""Builds a server-free preview of the page with the sample tasks, for GitHub Pages.
Run: python preview.py <output folder>"""
import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

import demo
import game

HERE = Path(__file__).parent
CONTACT = "https://github.com/varad-padhye"

# Stands in for the server: same rules as game.py, kept in this browser tab only.
BEFORE = """<script>
{
  const { names, built, tasks, challenges } = __DATA__;
  const local = d => new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 19), now = () => local(new Date());
  // Keeps the sample fresh: times move forward by the age of this build.
  const age = new Date(now()) - new Date(built), fresh = t => t && local(new Date(+new Date(t) + age));
  let db;
  try { db = JSON.parse(sessionStorage.getItem("preview")); } catch {}
  db ??= { tasks: tasks.map(t => ({ ...t, deadline: fresh(t.deadline), finished_at: fresh(t.finished_at) })), challenges };
  if (!names.includes(location.hash.slice(4))) history.replaceState(null, "", "#me=" + names[0]);
  const me = location.hash.slice(4), friend = names.find(n => n !== me);
  const describe = t => {
    const onTime = t.finished_at <= t.deadline, done = t.status === "done";
    return { ...t, points: done ? t.effort * (onTime ? 10 : 5) : 0, state: done ? (onTime ? "on time" : "late") : t.status === "open" && t.deadline < now() ? "missed" : t.status };
  };
  const of = who => db.tasks.filter(t => t.who === who).map(describe).sort((a, b) => a.deadline < b.deadline ? -1 : 1);
  const state = () => {
    const theirs = of(friend);
    return { room: "preview", me, friend, mine: of(me), theirs: theirs.filter(t => t.shared), hidden: theirs.filter(t => !t.shared).length,
      challenges: db.challenges.filter(c => c.to === me),
      board: names.map(name => { const all = of(name), n = (...s) => all.filter(t => s.includes(t.state)).length;
        return { name, me: name === me, points: all.reduce((sum, t) => sum + t.points, 0), finished: n("on time", "late"), on_time: n("on time"), missed: n("missed"), open: n("open", "waiting") }; }) };
  };
  const change = (path, body) => {
    const [, kind, id, action] = path.match(/^\\/api\\/(\\w+)(?:\\/(\\d+)\\/(\\w+))?$/), task = db.tasks.find(t => t.id == id);
    if (kind === "challenges") db.challenges = db.challenges.filter(c => c.id != id);
    else if (action === "finish") Object.assign(task, { status: "waiting", shared: true, finished_at: now() });
    else if (action === "confirm") Object.assign(task, body.accept ? { status: "done" } : { status: "open", finished_at: null });
    else {
      if (body.deadline <= now()) return "The deadline is in the past. Choose a later one.";
      db.tasks.push({ ...body, id: Date.now(), who: me, status: "open", shared: body.shared || body.check_by === "friend" });
    }
    try { sessionStorage.setItem("preview", JSON.stringify(db)); } catch {}
  };
  window.fetch = async (path, { body } = {}) => {
    const detail = body && change(path, JSON.parse(body));
    return { ok: !detail, status: detail ? 400 : 200, json: async () => detail ? { detail } : body ? {} : state() };
  };
}
</script>
"""
BANNER = f"""<div class="note" id="preview" style="margin:0 0 1rem"><p style="flex-basis:100%"><strong>Preview with made-up tasks.</strong> Buttons and typing work here and stay in this tab. The voice referee needs the full version. <a href="{CONTACT}">Contact Varad Padhye</a> for details or a live demo.</p>
<a href="#me=Aarav">See Aarav's side</a><a href="#me=Rohan">See Rohan's side</a></div>
"""
AFTER = """<script>
$("talk").onclick = () => $("status").replaceChildren("Voice isn't available in this preview. ", el("a", { href: "__CONTACT__", textContent: "Contact Varad Padhye" }), " to try the full version.");
</script>
"""


def sample():
    old = game.DB
    with tempfile.TemporaryDirectory() as folder:
        game.DB = Path(folder) / "preview.db"
        try:
            with game.connect() as con:
                demo.fill_room(con, "preview")
                names = dict(con.execute("SELECT id, name FROM players").fetchall())
                keep = "id title amount effort check_by shared deadline status finished_at question answer".split()
                return {"names": list(names.values()), "built": game.stamp(),
                        "tasks": [{**{k: t[k] for k in keep}, "who": names[t["player_id"]]} for t in con.execute("SELECT * FROM tasks")],
                        "challenges": [{"id": c["id"], "text": c["text"], "to": names[c["to_id"]]} for c in con.execute("SELECT * FROM challenges")]}
        finally:
            game.DB = old


def build():
    page = (HERE / "index.html").read_text(encoding="utf-8")
    for old, new in [
        ("<h1>Task Rivals</h1>\n", "<h1>Task Rivals</h1>\n" + BANNER),
        ("<script>\nconst WS_URL", BEFORE.replace("__DATA__", json.dumps(sample())) + "<script>\nconst WS_URL"),
        ("<small>Your voice is sent to Google's Gemini to understand it. This app doesn't save the audio.</small>", ""),
        ("</body>", AFTER.replace("__CONTACT__", CONTACT) + "</body>"),
    ]:
        assert page.count(old) == 1, f"index.html changed, update preview.py: {old[:40]}"
        page = page.replace(old, new)
    return page


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(build(), encoding="utf-8")
