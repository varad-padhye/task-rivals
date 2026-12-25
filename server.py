"""Run: python -m uvicorn server:app --port 8010, then open http://localhost:8010"""
import datetime as dt
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from google import genai
from google.genai import errors

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
MODEL = "gemini-live-1"
# Shared because creating a client is slow.
client = genai.Client(http_options={"api_version": "v1beta"})

PROMPT = """You are the referee in Task Rivals, a goal game between friends.
Speak briefly and warmly, one or two short sentences at a time. Match the user's language: English, Hindi or a mix.
Your job on this call is to add tasks. For each task get: what it is, how much of it, and a deadline.
Ask only for what is missing. Then read all three back and ask if they are right.
Call add_task only after the user confirms. Never say a task is saved before add_task succeeds.
The current local time is {now}. Work out words like "tomorrow" or "kal" from it; task deadlines are always in the future."""

ADD_TASK = {
    "name": "add_task",
    "description": "Save a task the user has just confirmed.",
    # The model waits for the result, so it can't announce a save that failed.
    "behavior": "BLOCKING",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "title": {"type": "STRING", "description": "Short task name in English letters"},
            "amount": {"type": "STRING", "description": "How much, e.g. '6 questions'"},
            "deadline": {"type": "STRING", "description": "Local time as YYYY-MM-DDTHH:MM"},
        },
        "required": ["title", "amount", "deadline"],
    },
}

app = FastAPI()


def create_token() -> str:
    now = dt.datetime.now().astimezone()
    token = client.auth_tokens.create(config={
        "uses": 1,
        "expire_time": now + dt.timedelta(minutes=10),
        "new_session_expire_time": now + dt.timedelta(minutes=1),
        # Locked here so the browser can't change the prompt or tools.
        "live_connect_constraints": {"model": MODEL, "config": {
            "response_modalities": ["AUDIO"],
            "system_instruction": PROMPT.format(now=now.strftime("%A %Y-%m-%d %H:%M")),
            "input_audio_transcription": {},
            "output_audio_transcription": {},
            "tools": [{"function_declarations": [ADD_TASK]}],
        }},
    })
    return token.name


# shortcut: anyone who can reach this can spend quota, require a room code before putting it online
@app.post("/token")
def token():
    try:
        return {"token": create_token(), "model": MODEL}
    except errors.APIError as e:
        raise HTTPException(502, f"Gemini refused the request ({e.code}). Check the key and quota.")


@app.get("/")
def page():
    return FileResponse(HERE / "index.html")
