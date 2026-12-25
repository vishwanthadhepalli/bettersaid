import { useEffect, useRef, useState } from "react";
import { authHeaders } from "./auth.js";
import { listen, play, unlock } from "./voice.js";
import Guide from "./Guide.jsx";
import TalkMap from "./TalkMap.jsx";
import Wave from "./Wave.jsx";

const MAX_ROUNDS = 3;
const NEW_SESSION = { phase: "intake" };
const STEP_NAMES = ["Tell me", "Your map", "Practise"];
const GUIDE_SEEN = "bettersaid-guide-seen";

export default function App() {
  // idle | starting | listening | thinking | speaking
  const [mode, setMode] = useState("idle");
  const [turns, setTurns] = useState([]);
  const [session, setSession] = useState(NEW_SESSION);
  const [error, setError] = useState("");
  const [memory, setMemory] = useState(null);
  const [plan, setPlan] = useState(null);
  const [showMap, setShowMap] = useState(false);
  const [coaching, setCoaching] = useState(true); // false while the other person speaks
  const [voiceOf, setVoiceOf] = useState("");
  const [guide, setGuide] = useState(() => !localStorage.getItem(GUIDE_SEEN));
  const latest = useRef(NEW_SESSION); // the conversation loop needs the newest session
  const run = useRef(0); // changing this cancels the running conversation
  const recording = useRef(null);
  const playing = useRef(null);
  const request = useRef(null);
  const stage = useRef(null);

  // Keep the newest line, usually the tip, on screen.
  useEffect(() => {
    // The map reads from the top; captions from the newest line.
    const top = session.phase === "plan" || showMap ? 0 : stage.current.scrollHeight;
    stage.current.scrollTo({ top, behavior: "smooth" });
  }, [turns, session.phase, showMap]);

  async function loadMemory() {
    try {
      const response = await fetch("/api/memory", { headers: await authHeaders() });
      if (response.ok) setMemory(await response.json());
    } catch {
      // Practice still works without memory.
    }
  }

  useEffect(() => {
    loadMemory();
  }, []);

  function halt() {
    run.current += 1;
    recording.current?.stop(false);
    playing.current?.stop();
    request.current?.abort();
    setMode("idle");
  }

  async function ask(blob) {
    const form = new FormData();
    form.append("audio", blob, blob.type.includes("mp4") ? "speech.mp4" : "speech.webm");
    form.append("session", JSON.stringify(latest.current));
    request.current = new AbortController();
    const response = await fetch("/api/turn", {
      method: "POST",
      headers: await authHeaders(),
      body: form,
      signal: request.current.signal,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "");
    if (!Array.isArray(data.messages) || !data.session) {
      throw new Error("The server sent an unexpected reply. Restart it and try again.");
    }
    return data;
  }

  // Listen, think, speak, then listen again until the three rounds are done.
  async function converse() {
    const id = ++run.current;
    const cancelled = () => id !== run.current;
    setError("");
    try {
      while (!cancelled()) {
        setMode("starting");
        const mic = await listen();
        if (cancelled()) return mic.stop(false);
        recording.current = mic;
        setMode("listening");
        const blob = await mic.done;
        if (cancelled()) return;
        if (!blob) break; // nothing was said

        setMode("thinking");
        const data = await ask(blob);
        if (cancelled()) return;
        const rounds = latest.current.round || 0;
        latest.current = data.session;
        setSession(data.session);
        const map = data.messages.find((message) => message.role === "plan");
        if (map) setPlan(map.plan);
        setTurns((past) => [
          ...past,
          { role: "user", text: data.transcript },
          ...data.messages.map((message) => ({ ...message, person: data.session.other_person })),
        ]);
        if (data.session.round > rounds) loadMemory();

        const tipped = data.messages.some((message) => message.role === "tip");
        setCoaching(!tipped || data.audio[0].role === "tip");
        // One voice at a time: the other person first, then the coach.
        for (const clip of data.audio) {
          const voice = await play(clip.data);
          if (cancelled()) return voice.stop();
          playing.current = voice;
          setVoiceOf(clip.role);
          if (clip.role === "tip") setCoaching(true);
          setMode("speaking");
          await voice.done;
          if (cancelled()) return;
        }
        // Wait for a tap while the map or a coach tip is open.
        if (tipped || data.session.phase === "plan" || data.session.phase === "done") break;
      }
    } catch (problem) {
      if (cancelled()) return;
      const blocked = ["NotAllowedError", "NotFoundError"].includes(problem.name);
      setError(
        blocked
          ? "I could not use the microphone. Allow access and try again."
          : problem.message || "Something went wrong. Please try again.",
      );
    }
    if (!cancelled()) setMode("idle");
  }

  function tap() {
    unlock();
    if (mode === "idle") converse();
    else if (mode === "listening") recording.current.stop();
    else if (mode === "speaking") playing.current.stop(); // skip ahead and answer
  }

  function startPractice(focus) {
    unlock();
    halt();
    latest.current = { ...latest.current, phase: "practice", focus };
    setSession(latest.current);
    setShowMap(false);
    setTurns([]);
    converse();
  }

  function closeGuide() {
    localStorage.setItem(GUIDE_SEEN, "yes");
    setGuide(false);
  }

  function startOver() {
    halt();
    setPlan(null);
    setShowMap(false);
    latest.current = NEW_SESSION;
    setSession(NEW_SESSION);
    setTurns([]);
    setError("");
  }

  async function forget() {
    if (!window.confirm("Delete everything BetterSaid remembers about you?")) return;
    try {
      const response = await fetch("/api/memory", {
        method: "DELETE",
        headers: await authHeaders(),
      });
      if (!response.ok) throw new Error();
    } catch {
      setError("I could not delete your memory. Please try again.");
      return;
    }
    startOver();
    loadMemory();
  }

  const done = session.phase === "done";
  const lastSaid = turns.findLastIndex((turn) => turn.role === "user");
  const you = turns[lastSaid];
  const replies = turns.slice(lastSaid + 1);
  const person = session.other_person || "other person";
  const planning = session.phase === "plan";
  const mapOpen = plan && (planning || showMap);
  const step = session.phase === "intake" ? 0 : mapOpen ? 1 : 2;
  const waiting = {
    intake: turns.length ? "Tap the mic and answer" : "Tap and tell me who you need to talk to",
    practice: session.round
      ? `Your turn. Tap and answer your ${person}`
      : `Tap and say it to your ${person}`,
  }[session.phase];
  const hint = {
    idle: done ? "" : waiting,
    starting: "One moment…",
    listening: "Listening. Just stop talking when you’re done",
    thinking: "Thinking…",
    speaking:
      voiceOf === "other"
        ? `Your ${person} is speaking. Tap to skip`
        : voiceOf === "tip"
          ? "Coach is speaking. Tap to skip"
          : "Tap to skip",
  }[mode];

  return (
    <main className={mode}>
      {guide && <Guide onClose={closeGuide} />}
      <header>
        <h1>BetterSaid</h1>
        <span>
          {plan && !planning && (
            <button
              className="link"
              onClick={() => {
                halt();
                setShowMap(!showMap);
              }}
            >
              {showMap ? "Back" : "My map"}
            </button>
          )}
          {turns.length > 0 || plan ? (
            <button className="link" onClick={startOver}>
              Start over
            </button>
          ) : (
            <button className="link" onClick={() => setGuide(true)}>
              How it works
            </button>
          )}
        </span>
      </header>

      <ol className="steps">
        {STEP_NAMES.map((name, index) => (
          <li key={name} aria-current={index === step ? "step" : undefined}>
            {index + 1}. {name}
          </li>
        ))}
      </ol>

      {session.phase === "practice" && !showMap && (
        <p className="round">
          Round {(session.round || 0) + 1} of {MAX_ROUNDS} · I’m your {person}
        </p>
      )}

      <section
        ref={stage}
        className={replies.some((turn) => turn.role === "tip") ? "stage compact" : "stage"}
        aria-live="polite"
      >
        {mapOpen ? (
          <TalkMap plan={plan} person={person} onStart={startPractice} />
        ) : (
          <>
            {turns.length === 0 && !plan && (
              <>
                <p className="big">Got an important talk? Practise here first.</p>
                <p className="opening">
                  {memory?.opening ||
                    "For example: “I need five days’ leave from my manager for a wedding.”"}
                </p>
              </>
            )}
            {you && <p className="said">{you.text}</p>}
            {replies.map((turn, index) =>
              turn.role === "plan" ? null : turn.role === "tip" ? (
                coaching && (
                  <div key={index} className="tip">
                    <strong>Coach pause · not your {turn.person}</strong>
                    <p>
                      You said “{turn.quote}”. {turn.advice}
                    </p>
                    {!done && <strong>Say this next</strong>}
                    {done && <strong>Better words</strong>}
                    <p className="better">{turn.better}</p>
                  </div>
                )
              ) : (
                <p key={index} className={turn.role === "other" ? "big them" : "big"}>
                  {turn.role === "other" && <strong>Your {turn.person} says</strong>}
                  {turn.text}
                </p>
              ),
            )}
            {done && <p className="opening">That was your third round. You’re ready.</p>}
          </>
        )}
      </section>

      {error && <p role="alert">{error}</p>}

      {!mapOpen && (
        <>
          <button
            className="orb"
            onClick={done && mode === "idle" ? startOver : tap}
            disabled={mode === "starting" || mode === "thinking"}
            aria-label={done ? "Practise another talk" : hint}
          >
            <Wave mode={mode} />
            {mode === "idle" && (
              <span className="mic">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <rect x="9" y="3" width="6" height="11" rx="3" />
                  <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
                </svg>
              </span>
            )}
          </button>
          <p className="hint">{done && mode === "idle" ? "Tap to practise another talk" : hint}</p>
        </>
      )}

      <footer>
        {mode !== "idle" && (
          <button className="link" onClick={halt}>
            End
          </button>
        )}
        {memory?.practised.length > 0 && mode === "idle" && !plan && (
          <details>
            <summary>What I remember</summary>
            <ul>
              {memory.practised.map((item, index) => (
                <li key={index}>
                  {item.date}: {item.who}
                  {item.topic !== "other" && `, ${item.topic}`} ({item.rounds} of {MAX_ROUNDS}{" "}
                  rounds)
                </li>
              ))}
              {memory.habits.map((item) => (
                <li key={item.habit}>
                  Habit: {item.habit} (seen {item.seen} times)
                </li>
              ))}
            </ul>
            <button className="link" onClick={forget}>
              Delete my memory
            </button>
          </details>
        )}
        <p className="note">Not legal or financial advice. I never contact anyone for you.</p>
      </footer>
    </main>
  );
}
