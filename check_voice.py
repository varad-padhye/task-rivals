"""Speaks test phrases to the live agent and checks the task it saves. Uses Gemini quota.
Run: python check_voice.py"""
import asyncio
import base64
import datetime as dt
import json
import sys
import time
from pathlib import Path

import websockets
from google import genai

import server

URL = ("wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta."
       "GenerativeService.BidiGenerateContentConstrained?access_token=")
CACHE = Path(__file__).parent / "data" / "check_audio"
RATE = 24000
TOMORROW = dt.date.today() + dt.timedelta(days=1)
# name, spoken task, number expected in amount, expected deadline
CASES = [
    ("hinglish", "Kal raat nau baje tak DSA graphs ke chhe questions khatam karne hain.", "6", f"{TOMORROW}T21:00"),
    ("hindi", "मुझे कल शाम साढ़े सात बजे तक मशीन लर्निंग के तीन चैप्टर पढ़ने हैं।", "3", f"{TOMORROW}T19:30"),
    ("english", "I'll solve fifteen probability problems by quarter past six tomorrow evening.", "15", f"{TOMORROW}T18:15"),
]
YES = "Haan, bilkul sahi hai. Save kar do."


def speak(name, text):
    path = CACHE / f"{name}.pcm"
    if not path.exists():
        client = genai.Client()
        r = client.models.generate_content(
            model="gemini-3.8-flash-tts", contents=text,
            config={"response_modalities": ["AUDIO"]})
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.candidates[0].content.parts[0].inline_data.data)
    return path.read_bytes()


async def run(name, text, amount, deadline):
    audio, yes = await asyncio.to_thread(speak, name, text), speak("yes", YES)
    token = await asyncio.to_thread(server.create_token)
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
                        call = m["toolCall"]["functionCalls"][0]["args"]
                        break
                    c = m.get("serverContent", {})
                    for who, key in (("user", "inputTranscription"), ("agent", "outputTranscription")):
                        if c.get(key, {}).get("text"):
                            log.append((who, c[key]["text"]))
                    if c.get("modelTurn") and ended:
                        delays.append(time.monotonic() - ended)
                        ended = None
                    if c.get("turnComplete") and replies < 2:
                        replies += 1
                        queue += yes
        except TimeoutError:
            pass
        finally:
            sender.cancel()
    ok = bool(call) and replies > 0 and amount in call["amount"] and call["deadline"][:16] == deadline
    print(f"\n[{'PASS' if ok else 'FAIL'}] {name}: said {text}")
    for who in ("user", "agent"):
        print(f"  {who} heard as:" if who == "user" else "  agent said:", "".join(t for w, t in log if w == who))
    print("  saved:", json.dumps(call, ensure_ascii=False), "| expected:", amount, deadline)
    print("  reply delay (s):", [round(d, 1) for d in delays])
    return ok


async def main():
    speak("yes", YES)
    results = await asyncio.gather(*(run(*c) for c in CASES), return_exceptions=True)
    for c, r in zip(CASES, results):
        if isinstance(r, Exception):
            print(f"\n[ERROR] {c[0]}: {type(r).__name__}: {str(r)[:500]}")
    return all(r is True for r in results)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if asyncio.run(main()) else 1)
