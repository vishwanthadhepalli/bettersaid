"""The practice flow: questions -> a map of the talk -> role-play with one tip, three rounds.

Code decides what happens next. The model only writes the words.
"""

import json
import logging
import re
import unicodedata
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from server import sarvam
from server.memory import Habit, OtherKind, Topic

LANGUAGES = {
    "bn-IN": "Bengali", "en-IN": "English", "gu-IN": "Gujarati", "hi-IN": "Hindi",
    "kn-IN": "Kannada", "ml-IN": "Malayalam", "mr-IN": "Marathi", "od-IN": "Odia",
    "pa-IN": "Punjabi", "ta-IN": "Tamil", "te-IN": "Telugu",
}  # fmt: skip
MAX_ROUNDS = 3
MAX_QUESTIONS = 2
# Used if the model forgets to ask anything.
ROLE_QUESTION = {
    "hi-IN": "अच्छा, इस बात में आप कौन हो, और किससे बात करनी है?",
    "en-IN": "Just so I get it right: who are you here, and who are you talking to?",
}
FALLBACK_QUESTION = {
    "hi-IN": "अच्छा, कब की बात है और किस वजह से?",
    "en-IN": "Can you tell me when this is, and why?",
}
MAX_HISTORY = 12
TIP_ATTEMPTS = 2
JSON_ATTEMPTS = 2
# One angle per round, so the tips do not repeat each other.
ANGLES = (
    "how the {other} sees it: what worries them, and how to answer that worry up front",
    "giving a choice: offer the {other} an option or a plan B, not only a demand",
    "dignity and confidence: say it plainly, without pleading or over-explaining",
)

log = logging.getLogger("bettersaid")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class Session(BaseModel):
    """Held by the browser and sent back with every turn. Nothing is stored here."""

    phase: Literal["intake", "plan", "practice", "done"] = "intake"
    round: int = Field(0, ge=0, le=MAX_ROUNDS)
    questions: int = Field(0, ge=0, le=MAX_QUESTIONS)
    other_person: str = Field("", max_length=200)
    my_role: str = Field("", max_length=200)
    situation: str = Field("", max_length=2000)
    # The worry from the map that the person chose to practise.
    focus: str = Field("", max_length=300)
    history: list[Message] = Field(default_factory=list, max_length=MAX_HISTORY)
    # Used to save memory: an id for this practice and two picks from fixed lists.
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, pattern="^[0-9a-f]{32}$")
    other_kind: OtherKind = "other"
    topic: Topic = "other"


class Intake(BaseModel):
    ready: bool
    say: str
    my_role: str
    other_person: str
    situation: str
    other_kind: OtherKind
    topic: Topic


class Branch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    worry: str
    say: str
    why: str


class Plan(BaseModel):
    """The talk drawn as a small tree: goal, opening line, then likely pushbacks."""

    intro: str
    goal: str
    opening: str
    branches: list[Branch] = Field(min_length=2, max_length=3)


class Practice(BaseModel):
    reply: str
    quote: str
    advice: str
    better: str
    habit: Habit


VOICE = (
    "Speak warmly and gently, like a supportive friend. Talk the way people really talk every "
    "day: casual, colloquial, with common slang and fillers where they sound natural, and the "
    "same regional flavour as the person. Never use classical, bookish or news-reader words. "
    "In Hindi say amount, problem, role, please and plan, not राशि, समस्या, भूमिका, कृपया or "
    "योजना. Do the same in other languages: everyday spoken forms, not written ones. Any "
    "sentence you suggest they say must sound like something they would really say out loud. "
    "No crude or insulting slang. Use the same language mix and script "
    "as the person. Do not guess the person's gender: avoid verb forms that assume it. Keep "
    "their own words for family and colleagues. Your words are spoken aloud, so use short plain sentences, no lists and "
    "no markdown. Address the person respectfully (आप in Hindi, never तुम). You never contact anyone, and you do not give legal or financial advice."
)

INTAKE_PROMPT = f"""You are BetterSaid. You help a person prepare for an important conversation.
{VOICE}

First settle the two roles: who the person is in this talk (such as employee, tenant,
customer, client, vendor) and who they will talk to. If either one is unclear or could go
both ways, your question must be about that, before anything else. Do not assume it is an
office or a leave request.

After the roles, you need to know: what they want, and the one or two facts that matter
(such as dates or amounts). Ask only for what is missing, and ask one thing only. Do not ask
about anything the person does not need in order to practise. Once you know who, what and
when or how much, you are ready. Make your question concrete and suited to this talk, with
an example answer if it helps; never ask vaguely for "a date or amount". Never ask again for something they already told you,
such as their reason.

Return JSON:
- ready: true once you understand the problem well enough to plan the talk.
- say: if not ready, one short question, after briefly acknowledging what they said. It must
  end with a question mark. If ready, a few words of acknowledgement.
- my_role: the person's own role in this talk, in one or two words. Empty if not yet known.
- other_person: the other role only, such as "manager" or "landlord", never a name. Empty if
  not yet known.
- situation: a short summary in English of what you know. Never include a person's name;
  write "a colleague" or "a relative" instead.
- other_kind: which of the listed kinds the other person is.
- topic: which of the listed topics the talk is about. Use deposit for a security deposit."""

PRACTICE_PROMPT = """You are BetterSaid, running a practice conversation.
The person is rehearsing with you. They are the {my_role}. You play their {other_person};
never swap these roles.
Situation: {situation}
{voice}

Return JSON:
- reply: what the {other_person} would realistically say next, in character, in at most two
  short sentences. Be believable:
  neither a pushover nor cruel. Do not agree straight away. Raise a realistic concern or ask
  a hard question, and only agree once the person has answered it well.
- quote: a few consecutive words copied exactly from the person's latest message, the part
  your tip is about.
- advice: ONE piece of coaching in one short sentence, spoken by you and not the
  {other_person}. The quote is shown just before it, so do not repeat the quote. This round's
  angle is {angle}. Only mention apologising if their latest message actually apologises. Do
  not put an example sentence here. Call the other person "your {other_person}", never "I".
- better: the exact words the person can say NEXT, answering what the {other_person} just said
  in your reply, and following your advice. It is their line, spoken as the {my_role}. Use only
  facts they have told you; never invent any. Never suggest giving up money, time off or rights
  they are owed.
Write advice and better in the same language mix and script as the person's latest message.
- habit: a weakness that is clearly present in the latest message: needless_apology,
  vague_ask, over_explaining, no_option (only demands), missed_concern (ignored the worry
  just raised). Use none if nothing is clearly present."""


PLAN_PROMPT = """You are BetterSaid. Draw a small map that prepares the person for this talk.
The person is the {my_role}. They will talk to their {other_person}. Situation: {situation}
{voice}

Return JSON:
- intro: one short sentence: here is their map, have a look, then start practising.
- goal: what they want from the talk, in under 12 words.
- opening: one sentence they can open with.
- branches: the three most likely pushbacks from the {other_person}. For each:
  - worry: what the {other_person} may say, in their words, under 15 words.
  - say: what the person can answer, one sentence.
  - why: why that works, under 12 words.
Use only facts they told you. Where a detail is unknown, leave it out instead of inventing it.
Never suggest giving up money, time off or rights the person is owed."""


def _plain(text: str) -> str:
    """Lower case, no punctuation, single spaces. Keeps Indic vowel signs."""
    text = unicodedata.normalize("NFC", text).casefold()
    kept = (" " if unicodedata.category(c)[0] in "PZSC" else c for c in text)
    return re.sub(r"\s+", " ", "".join(kept)).strip()


def check_tip(quote: str, said: str) -> bool:
    """A tip is only given about words the person really said."""
    quoted = _plain(quote)
    return bool(quoted) and f" {quoted} " in f" {_plain(said)} "


async def _ask(model: type[BaseModel], messages: list[dict]):
    schema = model.model_json_schema()
    schema["additionalProperties"] = False  # nested models forbid extras themselves
    for attempt in range(1, JSON_ATTEMPTS + 1):
        raw = await sarvam.chat(messages, schema=schema)
        try:
            # Read the first JSON object and ignore any stray text around it.
            found, _ = json.JSONDecoder().raw_decode(raw, max(raw.find("{"), 0))
            return model.model_validate(found)
        except ValueError as error:
            log.warning("Unreadable reply from the model (attempt %s)", attempt)
            problem = type(error).__name__
    raise sarvam.SarvamError(f"bad JSON from model: {problem}")


def _remember(session: Session, said: str, answered: str) -> None:
    session.history.append(Message(role="user", content=said[:4000]))
    session.history.append(Message(role="assistant", content=answered[:4000]))
    session.history = session.history[-MAX_HISTORY:]


def _speak_in(language: str | None) -> str:
    name = LANGUAGES.get(language or "")
    if not name:
        return ""
    if name == "English":
        return "\n\nThe person is speaking English. Write what you say in English."
    return (
        f"\n\nThe person is speaking {name}. Write what you say in {name} script, keeping the "
        "English words they would naturally mix in."
    )


def _history(session: Session) -> list[dict]:
    return [message.model_dump() for message in session.history]


def _messages(system: str, session: Session, said: str) -> list[dict]:
    return [
        {"role": "system", "content": system},
        *_history(session),
        {"role": "user", "content": said},
    ]


async def _intake(session: Session, said: str, language: str | None) -> list[dict]:
    prompt = INTAKE_PROMPT + _speak_in(language)
    if session.situation:
        prompt += f"\n\nAlready known, do not ask again: {session.situation}"
    last_chance = session.questions >= MAX_QUESTIONS
    if last_chance:
        prompt += "\n\nYou have asked enough questions. Set ready to true."
    result = await _ask(Intake, _messages(prompt, session, said))
    if not (result.ready or last_chance) and "?" not in result.say:
        known = result.my_role and result.other_person
        questions = FALLBACK_QUESTION if known else ROLE_QUESTION
        # The model's line asked nothing (often an echo), so ask instead.
        result.say = questions.get(language or "", questions["en-IN"])
    _remember(session, said, result.say)
    session.other_person = result.other_person[:200]
    session.my_role = result.my_role[:200]
    session.situation = result.situation[:2000]
    session.other_kind, session.topic = result.other_kind, result.topic
    if result.ready or last_chance:
        return await _plan(session, language)
    session.questions += 1
    return [{"role": "coach", "text": result.say}]


async def _plan(session: Session, language: str | None) -> list[dict]:
    system = PLAN_PROMPT.format(
        my_role=session.my_role or "speaker",
        other_person=session.other_person or "listener",
        situation=session.situation,
        voice=VOICE,
    ) + _speak_in(language)
    plan = await _ask(Plan, [{"role": "system", "content": system}, *_history(session)])
    session.phase = "plan"
    session.history = []
    drawn = {**plan.model_dump(), "you": session.my_role, "them": session.other_person}
    return [{"role": "plan", "text": plan.intro, "plan": drawn}]


async def _practice(session: Session, said: str, language: str | None) -> list[dict]:
    other = session.other_person or "listener"
    system = PRACTICE_PROMPT.format(
        my_role=session.my_role or "speaker",
        other_person=other,
        angle=ANGLES[session.round % len(ANGLES)].format(other=other),
        situation=session.situation,
        voice=VOICE,
    ) + _speak_in(language)
    if session.focus and session.round == 0:
        system += (
            f"\n\nThe person wants to practise this pushback, so raise it now: {session.focus}"
        )
    for _ in range(TIP_ATTEMPTS):
        result = await _ask(Practice, _messages(system, session, said))
        if check_tip(result.quote, said):
            break
        log.warning("Tip did not quote the person; trying again")
    else:
        # No honest tip: answer in character and let them repeat the round.
        return [{"role": "other", "text": result.reply}]

    quote = result.quote.strip(" \"'“”‘’।.,")
    advice = result.advice.strip(" {}")
    # The quote is already shown, so drop it if the model repeats it at the start.
    repeat = advice.lstrip(" \"'“‘")
    if repeat.casefold().startswith(quote.casefold()):
        advice = repeat[len(quote) :].lstrip(" \"'”’।.,?!:—-")
    better = result.better.strip(" {}\"'“”‘’")
    session.round += 1
    if session.round >= MAX_ROUNDS:
        session.phase = "done"
    _remember(session, said, f"{result.reply}\n[Coach advised: {advice} Suggested: {better}]")
    tip = {
        "role": "tip",
        # What the coach says aloud. It is kept clearly apart from the role-play.
        "text": f"Coach tip. {advice} अब आप ऐसे बोलो: {better}"
        if language == "hi-IN"
        else f"Coach tip. {advice} {better}",
        "quote": quote,
        "advice": advice,
        "better": better,
        "habit": result.habit,
    }
    return [{"role": "other", "text": result.reply}, tip]


async def take_turn(session: Session, said: str, language: str | None = None) -> list[dict]:
    """Updates the session and returns what to show and speak."""
    if session.phase == "intake":
        return await _intake(session, said, language)
    return await _practice(session, said, language)
