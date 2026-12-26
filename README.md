# Task Rivals

A voice agent that referees goals between friends. Say what you'll finish and by when; it challenges unrealistic promises, asks a quick question about the work before accepting "done", and keeps a live scoreboard.

Status: works on one computer. Two friends can add and finish tasks by voice (English, Hindi or a mix), confirm each other's work, send challenges and see a live scoreboard. It is not ready to go online; see [PLAN.md](PLAN.md).

## Run it

1. `pip install -r requirements.txt`
2. Put `GEMINI_API_KEY=...` in a file named `.env`.
3. `python -m uvicorn server:app --port 8010`
4. Open http://localhost:8010 and press **Start talking**.

## Try it with made-up tasks

`python demo.py Aarav Rohan` fills a demo room and prints a link for each player. Open them in two windows. Running it again resets only the demo room.

## Scoring

Effort is 1, 2 or 3. Finished on time: effort x 10 points. Late: effort x 5. Missed: 0.

## Tests

- `python -m unittest` checks scoring, privacy, confirmations and rooms. It is free and takes a few seconds.
- `python check_voice.py` speaks to the live agent: adding tasks, finishing one honestly, bluffing and sending a challenge. It uses Gemini quota.
