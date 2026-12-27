# Task Rivals

A voice agent that referees goals between friends. Say what you'll finish and by when; it challenges unrealistic promises, asks a quick question about the work before accepting "done", and keeps a live scoreboard.

Status: works on one computer. Two friends can add and finish tasks by voice (English, Hindi or a mix), confirm each other's work, send challenges and see a live scoreboard. It is ready to host as a trial but not online yet; see [PLAN.md](PLAN.md).

## Run it

1. `pip install -r requirements.txt`
2. Put `GEMINI_API_KEY=...` in a file named `.env`.
3. `python -m uvicorn server:app --port 8010`
4. Open http://localhost:8010 and press **Start talking**.

## Try it with made-up tasks

`python demo.py Aarav Rohan` fills a demo room and prints a link for each player. Open them in two windows. Running it again resets only the demo room.

On the home page, **See a sample** does the same for any visitor, with a separate room each time.

## Online preview (GitHub Pages)

https://varad-padhye.github.io/task-rivals-preview/ shows the page with sample tasks. It also explains the project, plays a written example call and lists future ideas. It has no server, so voice is off and changes stay in the visitor's tab. After changing `index.html`, run `python preview.py <folder>` with a clone of the `task-rivals-preview` repository, then commit and push there.

## Put the full app online (Render, free)

1. In Render, choose **New > Blueprint** and pick this repository and branch. Settings come from `render.yaml`.
2. Paste the Gemini key when asked for `GEMINI_API_KEY`.

The free plan sleeps after 15 minutes without visitors, takes about a minute to wake, and **clears all rooms and tasks** each time. Fine for showing the app; real use needs lasting storage.

Daily limits protect the Gemini quota: 10 calls per player, 60 calls and 200 new rooms in total.

## Scoring

Effort is 1, 2 or 3. Finished on time: effort x 10 points. Late: effort x 5. Missed: 0.

## Tests

- `python -m unittest` checks scoring, privacy, confirmations, rooms, samples and daily limits. It is free and takes a few seconds.
- `python check_voice.py` speaks to the live agent: adding tasks, finishing one honestly, bluffing and sending a challenge. It uses Gemini quota.
