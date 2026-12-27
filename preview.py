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
BANNER = f"""<div class="note" id="preview" style="margin:0 0 1rem"><p style="flex-basis:100%"><strong>Preview with made-up tasks.</strong> Buttons and typing work here and stay in this tab. Press Start talking to watch an example call. <a href="{CONTACT}">Contact Varad Padhye</a> for details or a live voice demo.</p>
<a href="#about" onclick="event.preventDefault(); document.getElementById('about').scrollIntoView()">About the project</a><a href="#me=Aarav">See Aarav's side</a><a href="#me=Rohan">See Rohan's side</a></div>
"""
ABOUT = f"""
<section id="about" style="margin-top:3rem;border-top:1px solid var(--line)">
<style>#about h3 {{ font-size: 1rem; margin: 1.5rem 0 .25rem; }} #about p {{ margin: 0; max-width: 42rem; }} #about li {{ padding: .7rem 0; }} #about ol {{ padding-left: 1.2rem; }} #about ol li {{ border: 0; padding: .25rem 0; }}</style>
<h2>A voice agent that helps you finish what you promise</h2>
<p>To-do apps let you tick a box. Task Rivals listens to your promise, pushes back if it's unrealistic, asks about the work before giving points, and lets a friend compete with you.</p>
<div class="cols">
<div><h3>What happens in a call</h3>
<ol><li>You speak in English, Hindi or a mix.</li><li>The agent works out the task, amount, deadline and effort.</li><li>It reads them back and waits for your yes.</li><li>It takes the action itself: saves a task, finishes one or sends a challenge.</li><li>When you say "done", it asks a question about the work.</li></ol></div>
<div><h3>What makes it an agent</h3>
<p>It doesn't only chat. It knows your tasks and scores, decides what to ask, and calls real functions in the app. The app checks every action and works out the points in code, so the AI can't invent a score.</p>
<h3>Built with</h3><p>Gemini Live for voice, Python and FastAPI for the server, SQLite for storage, and plain HTML and JavaScript for this page.</p></div>
<div><h3>Working in the full version</h3>
<ul><li>Adding and finishing tasks by voice</li><li>Questions that check the work, with a second try</li><li>Private tasks and friend confirmation</li><li>Challenges and a live scoreboard</li></ul></div>
<div><h3>Ideas for the future, not built yet</h3>
<ul><li><strong>Claude integration:</strong> ask Claude to add a task or plan your day from your open ones.</li><li><strong>Desktop assistant:</strong> press a shortcut and speak, without opening a browser.</li><li><strong>Personal coach:</strong> a weekly review of what you finish, what you miss and how to plan better.</li><li><strong>Calendar and reminders:</strong> find free time and get a nudge before a deadline.</li><li><strong>Team rooms:</strong> study groups and project teams instead of two friends.</li></ul></div>
</div>
<h3>Want to know more?</h3><p><a href="{CONTACT}">Contact Varad Padhye</a> for details, a live voice demo or to share an idea.</p>
</section>
"""
AFTER = """<script>
$("talk").textContent = "Start talking (example)";
$("status").textContent = "Watch a written example of a voice call.";
$("talk").onclick = async () => {
  $("talk").disabled = true;
  $("log").replaceChildren();
  line = undefined;
  setStatus("Playing an example call. Your microphone is off.");
  const deadline = new Date(Date.now() + 864e5);
  deadline.setHours(21, 0, 0, 0);
  const task = { title: "Dynamic programming", amount: "6 questions", deadline: new Date(deadline - deadline.getTimezoneOffset() * 60000).toISOString().slice(0, 16), effort: 3, check_by: "question", shared: false };
  for (const [who, text] of [
    ["You", "Kal raat 9 baje tak dynamic programming ke 20 questions khatam karunga."],
    ["Agent", "Twenty by 9 tomorrow is a lot. You usually finish about six. Want to make it six?"],
    ["You", "Theek hai, six."],
    ["Agent", "Six dynamic programming questions by 9 pm tomorrow, effort 3, private. Is that right?"],
    ["You", "Haan, save kar do."],
    ["Action", "add_task: Dynamic programming, 6 questions, effort 3"],
    ["Agent", "Saved. It's worth 30 points if you finish on time. Good luck!"],
  ]) {
    if (who === "Action" && !$("mine").textContent.includes(task.title)) await act("/api/tasks", task);
    addText(who, text);
    await new Promise(done => setTimeout(done, 1500));
  }
  $("status").replaceChildren("Example finished. The task is now in your list. ", el("a", { href: "__CONTACT__", textContent: "Contact Varad Padhye" }), " to try it with your own voice.");
  $("talk").disabled = false;
  $("talk").textContent = "Play the example again";
};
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
        ("</main>\n", "</main>\n" + ABOUT),
        ("</body>", AFTER.replace("__CONTACT__", CONTACT) + "</body>"),
    ]:
        assert page.count(old) == 1, f"index.html changed, update preview.py: {old[:40]}"
        page = page.replace(old, new)
    return page


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(build(), encoding="utf-8")
