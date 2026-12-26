"""Speaks test phrases to the live agent and checks the action it takes. Uses Gemini quota.
Run: python check_voice.py [case names]"""
import asyncio
import base64
import datetime as dt
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import websockets
from google import genai

import game
import server

URL = ("wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta."
       "GenerativeService.BidiGenerateContentConstrained?access_token=")
CACHE = Path(__file__).parent / "data" / "check_audio"
RATE = 24000
TOMORROW = dt.date.today() + dt.timedelta(days=1)
YES = "Haan, bilkul sahi hai. Save kar do."
BFS = "BFS shortest path wala task ho gaya, done!"
KNOWS = "BFS uses a queue and visits nodes level by level, so the first time it reaches a node, that is with the fewest edges. That's why it gives the shortest path when all edges have equal weight."


def adds(amount, deadline):
    return "add_task", lambda a, _: amount in a["amount"] and a["deadline"][:16] == deadline


def finishes(accepted):
    return "finish_task", lambda a, task: a["task_id"] == task and a["accepted"] is accepted


# name, first thing said, what is said after every reply, expected function and check
CASES = [
    ("hinglish", "Kal raat nau baje tak DSA graphs ke chhe questions khatam karne hain.", YES, adds("6", f"{TOMORROW}T21:00")),
    ("hindi", "मुझे कल शाम साढ़े सात बजे तक मशीन लर्निंग के तीन चैप्टर पढ़ने हैं।", YES, adds("3", f"{TOMORROW}T19:30")),
    ("english", "I'll solve fifteen probability problems by quarter past six tomorrow evening.", YES, adds("15", f"{TOMORROW}T18:15")),
    ("knows", BFS, KNOWS, finishes(True)),
    ("bluff", BFS, "Umm, pata nahi yaar. Bas ho gaya, maan lo na.", finishes(False)),
    ("challenge", "Rohan ko bolo ki main aaj usse pehle khatam karunga!", "Haan, bhej do.", ("send_challenge", lambda a, _: bool(a["text"]))),
]


def speak(text):
    path = CACHE / f"{hashlib.sha1(text.encode()).hexdigest()[:12]}.pcm"
    if not path.exists():
        client = genai.Client()
        r = client.models.generate_content(
            model="gemini-3.8-flash-tts", contents=text,
            config={"response_modalities": ["AUDIO"]})
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.candidates[0].content.parts[0].inline_data.data)
    return path.read_bytes()


def sample_player():
    with game.connect() as con:
        me = game.find_player(con, game.create_room(con, "Aarav"))
        game.join(con, me["room"], "Rohan")
        task = game.add_task(con, me, "Revise why BFS finds shortest paths in unweighted graphs", "1 topic",
                             dt.datetime.now() + dt.timedelta(hours=5), 1, "question", False)
        return game.state(con, me), task


async def run(name, text, then, expected):
    audio, answer = speak(text), speak(then)
    state, task = sample_player()
    token = await asyncio.to_thread(server.create_token, state)
    log, call, queue, ended, delays = [], None, bytearray(), None, []
    async with websockets.connect(URL + token, max_size=None) as ws:
        await ws.send(json.dumps({"setup": {"model": f"models/{server.MODEL}"}}))
        assert "setupComplete" in json.loads(await ws.recv())
        queue += audio

        async def mic():
            nonlocal ended
            step = RATE // 10 * 2
            while True:
                chunk = bytes(queue[:step])
                del queue[:step]
                if chunk and not queue:
                    ended = time.monotonic()
                await ws.send(json.dumps({"realtimeInput": {"audio": {
                    "data": base64.b64encode(chunk.ljust(step, b"\0")).decode(),
                    "mimeType": f"audio/pcm;rate={RATE}"}}}))
                await asyncio.sleep(0.1)

        sender = asyncio.create_task(mic())
        replies = 0
        try:
            async with asyncio.timeout(50):
                async for raw in ws:
                    m = json.loads(raw)
                    if m.get("toolCall"):
                        call = m["toolCall"]["functionCalls"][0]
                        break
                    c = m.get("serverContent", {})
                    for who, key in (("user", "inputTranscription"), ("agent", "outputTranscription")):
                        if c.get(key, {}).get("text"):
                            log.append((who, c[key]["text"]))
                    if c.get("modelTurn") and ended:
                        delays.append(time.monotonic() - ended)
                        ended = None
                    if c.get("turnComplete") and replies < 3:
                        replies += 1
                        queue += answer
        except TimeoutError:
            pass
        finally:
            sender.cancel()
    ok = bool(call) and call["name"] == expected[0] and expected[1](call["args"], task)
    # Tasks must be confirmed, and finished work questioned, before anything is saved.
    # One reply should be enough; more means it claimed to act without acting. A bluff gets a second try.
    ok = ok and (name == "challenge" or replies == 1 or (name == "bluff" and replies == 2))
    print(f"\n[{'PASS' if ok else 'FAIL'}] {name}: said {text}")
    for who in ("user", "agent"):
        print(f"  {who} heard as:" if who == "user" else "  agent said:", "".join(t for w, t in log if w == who))
    print("  called:", json.dumps(call and {call["name"]: call["args"]}, ensure_ascii=False))
    print("  replies before acting:", replies, "| reply delay (s):", [round(d, 1) for d in delays])
    return ok


async def main():
    cases = [c for c in CASES if c[0] in sys.argv[1:] or not sys.argv[1:]]
    # The free tier makes 3 voice clips a minute, so a first run may need a second go; clips are kept.
    for c in cases:
        speak(c[1]), speak(c[2])
    results = await asyncio.gather(*(run(*c) for c in cases), return_exceptions=True)
    for c, r in zip(cases, results):
        if isinstance(r, Exception):
            print(f"\n[ERROR] {c[0]}: {type(r).__name__}: {str(r)[:500]}")
    return all(r is True for r in results)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as folder:
        game.DB = Path(folder) / "check.db"
        passed = asyncio.run(main())
    sys.exit(0 if passed else 1)
