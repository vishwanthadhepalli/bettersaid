# BetterSaid

Got an important talk? Practise here first.

A voice-first agent that helps you rehearse an important conversation, such as a leave request or a talk with your landlord or bank. It is not legal or financial advice, and it never contacts anyone for you.

Built with [Sarvam AI](https://docs.sarvam.ai) for the Sarvam Year-End Hackathon.

## Status

Work in progress. Today it is one chat call from a script. Voice, role-play, memory and the web app are not built yet.

## Setup

You need:

- Git
- Python 3.12 or later (no extra packages)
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

4. Run it:

   ```
   python3 scripts/chat.py "I need to ask my manager for five days off."
   ```

   You should see a short reply asking for one missing detail.

## Troubleshooting

| Message | What to do |
|---|---|
| `CERTIFICATE_VERIFY_FAILED` (macOS, python.org installer) | Run `Install Certificates.command` from your Python folder in Applications. |
| `SARVAM_API_KEY is missing` | Check that `.env` is in the project folder and has your key. |
| `Sarvam returned 401` or `403` | The key is wrong. Copy it again from the dashboard. |
| `Sarvam returned 402` | Your account is out of credits. |
| `Sarvam returned 429` | Too many requests. Wait a minute and retry. |
