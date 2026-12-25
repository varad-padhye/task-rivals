# Task Rivals: plan

**Use case:** two friends want to finish their study and project tasks. Each tells the agent their tasks and deadlines by voice. The agent checks the work with a spoken question and keeps score.

**What makes it different:** friend leaderboards (DuoDo), accountability calls (CoachCall, Commitify) and photo proof (Buddy Bits) already exist. Neuri, a hackathon prototype, combines voice with an optional leaderboard. In one search per piece, we found no app where a voice agent acts as referee: challenging promises and checking work by asking about it.

## First version
One phone-friendly web page:
1. **Join:** one friend creates a room and shares its link; the other joins with a name.
2. **Add a task by voice:** the agent gets a clear task, an amount and a deadline, then reads them back. Nothing is saved until the user confirms.
3. **Challenge the promise:** it pushes back once if a goal is vague or beyond what the user's history suggests. The user decides.
4. **Finish a task:** the user says "done" and the agent asks one short question about the work, with one retry. Tasks that can't be checked by a question, such as going to the gym, wait for the friend to confirm.
5. **Scoreboard:** updates for both friends as tasks are finished.
6. **Send a challenge:** "Tell Rohan I'll finish before him." Rohan hears it when he next opens the page.

## Scoring
- The agent suggests an effort of 1, 2 or 3 when the task is added; the user can dispute it, and the friend can see it on shared tasks.
- On time and accepted: effort x 10 points. Late and accepted: effort x 5. Missed: 0.
- The score is computed in code from saved tasks, never by the model.

These numbers are a starting guess, to be adjusted after real use.

## How it is built
- **Voice:** the browser streams audio to the Gemini Live API. The server issues short-lived tokens, so the API key never reaches the browser.
- **Actions:** the model calls a few functions (add task, finish task, list tasks, send challenge). The server validates every call and works out deadlines and points itself.
- **Server and storage:** FastAPI and SQLite, because two people write at the same time.
- **Page:** plain HTML and JavaScript, no framework.

## Privacy and failures
- Tasks are private unless the user shares them. The friend sees private tasks only as points.
- Room links contain a random code, and each player has their own secret token, so one friend can't act as the other.
- Audio is not saved. The page says that audio goes to Google.
- If the mic or voice service fails, tasks can still be added and finished by typing.

## Risks to test early
- Hindi-English speech, especially names, numbers and times.
- Whether the spoken check is fair: it should catch bluffing without failing honest work. It is a light check, not proof.
- Free-tier limits with two people using it daily.

## Build order
1. **Voice check:** confirm the Gemini key works with the Live API and hold a short mixed-language call. If this fails, choose another voice provider first. *Automated checks passed on 25 Dec 2026 with recorded computer voices; a real-voice call is still to do.*
2. **Core:** rooms, tasks, scoring and scoreboard, with tests for scoring, deadlines and private tasks.
3. **Voice actions:** add and finish tasks by speaking, including the promise challenge and spoken check.
4. **Rivalry:** challenges between friends.
5. **Real use:** put it online over HTTPS, after approval, and use it with a friend for three days.
6. **Submission:** README, explainer and what broke.

**Left out for now:** phone calls, push notifications, photo proof, money stakes, groups larger than two, accounts and a mobile app.

**Done when:** two friends use it for three days, and each adds and finishes tasks by voice without help.
