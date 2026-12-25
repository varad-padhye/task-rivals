# AI Interview Assistant: a voice agent that interviews seniors so juniors don't start from zero

**Assumption:** "interview idea" means the agent interviews a senior about a course or internship. It is not a mock job interview, which is already crowded.

**Use case:** a junior enters a course and up to 3 real questions. A senior opens a link and talks for 6-8 minutes in English, Hindi or a mix. The junior gets a one-page guide backed by the senior's own words.

**What makes it different:** AI expert interviews already exist: a research system called ASK, and getAbstract's product for departing employees. In two quick searches I found no student version. Our twist is that juniors' questions drive the call, and the second senior is asked about the first one's claims: "Another senior said skip the tutorials. Do you agree?"

## 1. Live conversation
- **Problem:** seniors won't write a guide, and a laggy bot makes them hang up.
- **Solution:** one phone-friendly web page streams the mic to `gemini-live-1` and plays its voice back. A small FastAPI server creates short-lived tokens with the interviewer prompt locked in. When the senior interrupts, playback stops at once.
- **Why it works:** one model handles speech in and out, and the API key stays on the server. The risk is mixed Hindi-English accuracy, so it is tested first.

## 2. Follow-ups that get past generic advice
- **Problem:** "Start early, do the assignments" is useless to a junior.
- **Solution:** the prompt allows one short question at a time. A vague answer gets a follow-up asking for a week, number, example or mistake. The junior's questions come first, with at most 2 follow-ups per topic.
- **Why it works:** it targets the exact details people leave out, and the limit stops it feeling like an interrogation. This part needs the most tuning.

## 3. Seniors who disagree
- **Problem:** one senior's opinion can look like fact.
- **Solution:** the next interview on the same course receives up to 3 earlier claims, without names, and asks about them after the senior has given their own view. The guide shows "Seniors agree" and "Seniors disagree".
- **Why it works:** asking second avoids steering the answer. With one interview, the guide clearly says "based on 1 senior".

## 4. A guide that doesn't invent things
- **Problem:** an AI summary can add advice nobody gave.
- **Solution:** after the call, a second Gemini request returns structured tips, each with a supporting quote. Code drops any tip whose quote isn't in the senior's transcript. Unanswered questions are listed as "Still unknown".
- **Why it works:** every tip traces back to something transcribed. It can't catch a transcription error or a quote that weakly supports its tip, so the senior reviews it next.

## 5. Senior approval and privacy
- **Problem:** a senior may criticise a professor or share confidential internship details.
- **Solution:** a consent screen explains that audio goes to Google, whose free tier uses content to improve its products. The agent avoids names and confidential details. The senior can edit or delete tips, and nothing reaches the junior until they press Approve. Audio is not saved; the transcript is deleted on approval.
- **Why it works:** a person makes the final call, not the model.

## 6. Failures and limits
- **Problem:** calls drop, mics get blocked, and the free tier lists 20 requests a day.
- **Solution:** the transcript is saved in the browser during the call, so a dropped call can still become a guide. Calls end at 8 minutes, under the 15-minute audio limit. Mic and quota errors get clear messages. Links contain a random code.
- **Why it works:** the likely failures lose little or no work, and strangers can't easily use up the quota.

## Build order
1. **Voice check:** confirm the key from `policy-assistance-rag/.env` works with the Live API and hold a short mixed-language call. If this fails, stop and choose another voice provider.
2. **Core:** in a new `ai-interview-assistant` folder, build `server.py`, `index.html` and JSON file storage. No database or frontend framework.
3. **Guide:** add extraction, the quote check, senior review and the junior's page.
4. **Checks:** test quote matching, approval gating and invalid links, then run one full call.
5. **Real use:** put it online over HTTPS, since phone mics need it. I'll ask before deploying.
6. **Submission:** write the README and explainer, including what broke.

## What only you can do
- Choose one real course or internship and get 3 questions from an actual junior.
- Get at least one senior to do the call, ideally two so the disagreement feature is real.
- Ask the junior: "What will you do differently after reading this?" Their answer is your best evidence.

**Left out:** accounts, search, ratings, phone calls, saved audio and a multi-course library.

**Done when:** a senior finishes a call without your help, approves the guide, and a junior learns something specific from it.
