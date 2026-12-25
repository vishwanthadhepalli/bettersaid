"""What BetterSaid remembers.

Only choices from fixed lists are saved, never words the person said, so names and other
details cannot end up in memory.
"""

import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

# A habit is mentioned only after it has been seen this many times.
HABIT_THRESHOLD = 3

OtherKind = Literal["manager", "landlord", "bank", "family", "other"]
Topic = Literal["leave", "pay", "rent", "deposit", "loan", "other"]
Habit = Literal[
    "none", "needless_apology", "vague_ask", "over_explaining", "no_option", "missed_concern"
]

WORDS = {
    "en": {
        "manager": "your manager",
        "landlord": "your landlord",
        "bank": "the bank",
        "family": "a family member",
        "other": "someone",
        "leave": "leave",
        "pay": "pay",
        "rent": "rent",
        "deposit": "your deposit",
        "loan": "a loan",
        "needless_apology": "apologising when you need not",
        "vague_ask": "not saying exactly what you want",
        "over_explaining": "explaining more than you need to",
        "no_option": "asking without offering an option",
        "missed_concern": "not answering the other person's worry",
    },
    "hi": {
        "manager": "अपने manager",
        "landlord": "अपने landlord",
        "bank": "bank",
        "family": "घर के किसी सदस्य",
        "other": "किसी",
        "leave": "leave",
        "pay": "salary",
        "rent": "rent",
        "deposit": "deposit",
        "loan": "loan",
        "needless_apology": "बिना ज़रूरत माफ़ी माँगना",
        "vague_ask": "साफ़ न बताना कि आपको क्या चाहिए",
        "over_explaining": "ज़रूरत से ज़्यादा सफ़ाई देना",
        "no_option": "कोई option दिए बिना माँगना",
        "missed_concern": "सामने वाले की चिंता का जवाब न देना",
    },
}


class LocalStore:
    """A JSON file, for running on your own computer."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()

    def _read(self) -> dict:
        return json.loads(self.path.read_text()) if self.path.exists() else {}

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data))
        temporary.replace(self.path)

    def load(self, uid: str) -> dict:
        with self.lock:
            user = self._read().get(uid, {})
        return {name: user.get(name, {}) for name in ("situations", "turns", "skills")}

    def save_round(self, uid: str, situation_id: str, situation: dict, habit: str) -> None:
        with self.lock:
            data = self._read()
            user = data.setdefault(uid, {"situations": {}, "turns": {}, "skills": {}})
            turn_id = f"{situation_id}-{situation['rounds']}"
            if turn_id in user["turns"]:  # the same round sent twice counts once
                return
            user["situations"][situation_id] = situation
            user["turns"][turn_id] = {"habit": habit, "at": situation["at"]}
            if habit != "none":
                count = user["skills"].get(habit, {}).get("count", 0)
                user["skills"][habit] = {"count": count + 1}
            self._write(data)

    def delete(self, uid: str) -> None:
        with self.lock:
            data = self._read()
            if data.pop(uid, None) is not None:
                self._write(data)


class FirestoreStore:
    """users/{uid}/situations, turns and skills."""

    def __init__(self, project: str):
        from google.cloud import firestore

        self.firestore = firestore
        self.db = firestore.Client(project=project)

    def _user(self, uid: str):
        return self.db.collection("users").document(uid)

    def load(self, uid: str) -> dict:
        user = self._user(uid)
        return {
            name: {doc.id: doc.to_dict() for doc in user.collection(name).stream()}
            for name in ("situations", "turns", "skills")
        }

    def save_round(self, uid: str, situation_id: str, situation: dict, habit: str) -> None:
        from google.api_core.exceptions import AlreadyExists

        user = self._user(uid)
        turn = user.collection("turns").document(f"{situation_id}-{situation['rounds']}")
        batch = self.db.batch()
        # create() fails if the turn exists, so the same round sent twice counts once.
        batch.create(turn, {"habit": habit, "at": situation["at"]})
        batch.set(user.collection("situations").document(situation_id), situation)
        if habit != "none":
            skill = user.collection("skills").document(habit)
            batch.set(skill, {"count": self.firestore.Increment(1)}, merge=True)
        try:
            batch.commit()
        except AlreadyExists:
            pass

    def delete(self, uid: str) -> None:
        self.db.recursive_delete(self._user(uid))


def situation_record(other: str, topic: str, language: str | None, rounds: int) -> dict:
    return {
        "other": other,
        "topic": topic,
        "language": "hi" if language == "hi-IN" else "en",
        "rounds": rounds,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def _last_time(situation: dict) -> str:
    language = situation["language"]
    words = WORDS[language]
    who, topic = words[situation["other"]], situation["topic"]
    if language == "hi":
        about = "" if topic == "other" else f" {words[topic]} के बारे में"
        return f"पिछली बार आपने {who} से{about} बात करने की practice की थी।"
    about = "" if topic == "other" else f" about {words[topic]}"
    return f"Last time you practised talking to {who}{about}."


def describe(data: dict) -> dict:
    """What the page shows: the opening line, past practice and established habits."""
    situations = sorted(data["situations"].values(), key=lambda s: s["at"], reverse=True)
    language = situations[0]["language"] if situations else "en"
    habits = sorted(
        (
            (skill["count"], name)
            for name, skill in data["skills"].items()
            if skill["count"] >= HABIT_THRESHOLD
        ),
        reverse=True,
    )
    opening = ""
    if situations:
        opening = _last_time(situations[0])
        if habits:
            habit = WORDS[language][habits[0][1]]
            if language == "hi":
                opening += f" इस बार इस आदत पर ध्यान दीजिए: {habit}।"
            else:
                opening += f" This time, watch for one habit: {habit}."
    return {
        "opening": opening,
        "practised": [
            {
                "who": WORDS["en"][s["other"]],
                "topic": s["topic"],
                "rounds": s["rounds"],
                "date": s["at"][:10],
            }
            for s in situations
        ],
        "habits": [{"habit": WORDS["en"][name], "seen": count} for count, name in habits],
    }
