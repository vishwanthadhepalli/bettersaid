# BetterSaid

Got an important talk? Practise here first.

A voice-first agent that helps you rehearse an important conversation, such as a leave request or a talk with your landlord or bank. It is not legal or financial advice, and it never contacts anyone for you.

Built with [Sarvam AI](https://docs.sarvam.ai) for the Sarvam Year-End Hackathon.

## Status

Work in progress. You can practise a conversation by voice:

1. BetterSaid asks up to two questions to understand the problem.
2. It draws the talk as a map: your goal, how to open, likely pushbacks and answers.
3. It plays the other person, and after each attempt gives one tip that quotes your words, for up to three rounds.
4. Next time, it opens with "last time you..." and, once a habit has been seen three times, names it.

A short walkthrough guides first-time visitors.

It is not deployed yet.

## What is remembered

Only picks from fixed lists: who the talk was with (manager, landlord, bank, family, other), the topic, the number of rounds and the habit noticed. Your words, names and audio are never saved. You can view and delete your memory in the app.

On your own computer this goes to `.data/memory.json`. To use Firestore, set `FIREBASE_PROJECT_ID` for the server, put the four `VITE_FIREBASE_*` values named in `web/src/auth.js` in `web/.env.local`, and deploy `firestore.rules`.

## Setup

You need:

- Git
- Python 3.12 or later
- Node.js 22.12 or later
- A Sarvam API key from the [Sarvam dashboard](https://dashboard.sarvam.ai)

1. Get the code:

   ```
   git clone https://github.com/vishwanthadhepalli/bettersaid.git
   cd bettersaid
   ```

2. Create your settings file:

   ```
   cp .env.example .env
   ```

3. Open `.env` and add your key after the `=`:

   ```
   SARVAM_API_KEY=your-key-here
   ```

   Git ignores `.env`. Never commit your key.

4. Try a single chat call (no extra packages needed):

   ```
   python3 scripts/chat.py "I need to ask my manager for five days off."
   ```

   You should see a short reply asking for one missing detail.

## Run the voice app

Start the server:

```
python3 -m venv .venv
.venv/bin/pip install -r server/requirements.txt
.venv/bin/uvicorn server.main:app --port 8100
```

In a second terminal, start the web page:

```
cd web
npm install
npm run dev
```

Open http://localhost:5173, tap the waves, allow the microphone and talk. BetterSaid notices when you stop, answers aloud and listens again. Tap the waves to finish your turn early or to skip its reply.

Audio is sent to Sarvam to be transcribed. BetterSaid does not store it.

## Tests

```
.venv/bin/pip install -r server/requirements-dev.txt
.venv/bin/pytest -q
```

## Troubleshooting

| Message | What to do |
|---|---|
| `CERTIFICATE_VERIFY_FAILED` (macOS, python.org installer) | Run `Install Certificates.command` from your Python folder in Applications. |
| `SARVAM_API_KEY is missing` | Check that `.env` is in the project folder and has your key. |
| `Sarvam returned 401` or `403` | The key is wrong. Copy it again from the dashboard. |
| `Sarvam returned 402` | Your account is out of credits. |
| `Sarvam returned 429` | Too many requests. Wait a minute and retry. |
