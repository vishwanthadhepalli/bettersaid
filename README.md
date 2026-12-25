# BetterSaid

Got an important talk? Practise here first.

A voice-first agent that helps you rehearse an important conversation, such as a leave request or a talk with your landlord or bank. It is not legal or financial advice, and it never contacts anyone for you.

Built with [Sarvam AI](https://docs.sarvam.ai) for the Sarvam Year-End Hackathon. Work in progress: today it is a single chat call from a script.

## Run it

Needs Python 3.12 or later and a Sarvam API key.

```
cp .env.example .env    # then add your key to .env
python3 scripts/chat.py "I need to ask my manager for five days off."
```
