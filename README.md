# Task Rivals

A voice agent that referees goals between friends. Say what you'll finish and by when; it challenges unrealistic promises, asks a quick question about the work before accepting "done", and keeps a live scoreboard.

Status: voice check. You can add a task by speaking English, Hindi or a mix. Saving, friends and scoring come next; see [PLAN.md](PLAN.md).

## Run it

1. `pip install -r requirements.txt`
2. Put `GEMINI_API_KEY=...` in a file named `.env`.
3. `python -m uvicorn server:app --port 8010`
4. Open http://localhost:8010 and press **Start talking**.

`python check_voice.py` speaks three test phrases to the live agent and checks the task, number and deadline. It uses Gemini quota.
