# BetterSaid

Voice-first agent that prepares a person for an important conversation (leave request, landlord, bank).
Line: "Got an important talk? Practise here first."
Entry for the Sarvam Year-End Hackathon. Finish by 29 Dec 2026.

## Stack
- Web app: React (Vite), mobile first, on Firebase Hosting
- Agent server: Python, FastAPI, on Google Cloud Run (asia-south1)
- Database: Cloud Firestore. Login: Firebase anonymous sign-in
- AI: Sarvam only
  - Speech to text: POST https://api.sarvam.ai/speech-to-text (saaras:v4, mode codemix, max 30 s)
  - LLM: POST https://api.sarvam.ai/v2/chat/completions (sarvam-105b)
  - Text to speech: POST https://api.sarvam.ai/text-to-speech (bulbul)
  - Check docs.sarvam.ai for exact request fields and auth headers before writing each call.

## Agent loop
recall memory -> decide next step -> speak and listen -> judge the attempt -> save memory -> follow up
Tools: recall, ask_user, start_roleplay, check_tip, save_memory, end_session

## Behaviour
- Talk the way people really talk: colloquial, everyday speech with common slang, the person's
  own regional flavour and code-mixing. Never classical, bookish or news-reader language.
- Ask only what is missing. One question at a time.
- First settle the roles: who the user is and who they are talking to. Ask if unclear.
- Understand the problem first, then show it as a tappable map (goal, opening, likely pushbacks and answers). Practice starts only when the user taps Start practice.
- Guide first-time users step by step.
- Role-play the other person, then give ONE tip (their view, dignity or choice), quoting what the user said.
- Keep the role-play and the coach clearly apart: separate voices and cards. The coach speaks after the other person, suggests what to say next, and waits for a tap.
- Maximum 3 practice rounds.
- Record a habit only after it is seen 3 times.
- Never contact anyone for the user. Say it is not legal or financial advice.

## Firestore
users/{uid}
users/{uid}/situations/{id}
users/{uid}/turns/{id}
users/{uid}/skills/{skill}
users/{uid}/tactics/{id}

## Rules
- Keys only in .env locally and Secret Manager when deployed. Never commit them.
- Only the server reads and writes Firestore. Firestore rules deny all client access.
- Never store audio or real names of other people.
- The user can view and delete their memory.
- Small steps: plan first, then one feature, test it, commit.

## Build order
1. One Sarvam chat call from a script (public repo, README)
2. Voice loop: record -> text -> reply -> speech
3. Agent with role-play and one tip
4. Firestore memory and the "last time you..." opening
5. UI polish, deploy, demo video
