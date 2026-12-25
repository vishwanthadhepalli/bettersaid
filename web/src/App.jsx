import { useRef, useState } from "react";

// Sarvam's limit is 30 s, so stop a little early.
const MAX_MS = 29000;
const MAX_ROUNDS = 3;

const NEW_SESSION = { phase: "intake" };

export default function App() {
  const [status, setStatus] = useState("idle"); // idle | starting | recording | thinking
  const [turns, setTurns] = useState([]);
  const [session, setSession] = useState(NEW_SESSION);
  const [error, setError] = useState("");
  const [audioUrl, setAudioUrl] = useState("");
  const recorder = useRef(null);
  const player = useRef(null);

  async function start() {
    setError("");
    setStatus("starting");
    player.current.pause();
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      const chunks = [];
      rec.ondataavailable = (event) => chunks.push(event.data);
      const timer = setTimeout(() => rec.state === "recording" && rec.stop(), MAX_MS);
      rec.onstop = () => {
        clearTimeout(timer);
        stream.getTracks().forEach((track) => track.stop());
        send(new Blob(chunks, { type: rec.mimeType }));
      };
      rec.start();
      recorder.current = rec;
      setStatus("recording");
    } catch {
      stream?.getTracks().forEach((track) => track.stop());
      setError("I could not use the microphone. Allow access and try again.");
      setStatus("idle");
    }
  }

  function stop() {
    if (recorder.current?.state === "recording") recorder.current.stop();
  }

  async function send(blob) {
    setStatus("thinking");
    const form = new FormData();
    form.append("audio", blob, blob.type.includes("mp4") ? "speech.mp4" : "speech.webm");
    form.append("session", JSON.stringify(session));
    try {
      const response = await fetch("/api/turn", { method: "POST", body: form });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : "");
      }
      setTurns((past) => [
        ...past,
        { role: "user", text: data.transcript },
        ...data.messages.map((message) => ({ ...message, person: data.session.other_person })),
      ]);
      setSession(data.session);
      const url = `data:audio/mpeg;base64,${data.audio}`;
      setAudioUrl(url);
      player.current.src = url;
      // Some phones block autoplay; the visible player is the fallback.
      player.current.play().catch(() => {});
    } catch (problem) {
      setError(problem.message || "Something went wrong. Please try again.");
    } finally {
      setStatus("idle");
    }
  }

  function startOver() {
    player.current.pause();
    setSession(NEW_SESSION);
    setTurns([]);
    setAudioUrl("");
    setError("");
  }

  const names = { user: "You", coach: "BetterSaid", tip: "One tip" };
  const busy = status !== "idle";
  const label = {
    idle: "Tap to speak",
    starting: "Starting…",
    recording: "Tap to stop",
    thinking: "Thinking…",
  }[status];

  return (
    <main>
      <h1>BetterSaid</h1>
      <p className="tagline">Got an important talk? Practise here first.</p>

      {session.phase === "practice" && (
        <p className="round">
          Practice round {(session.round || 0) + 1} of {MAX_ROUNDS}. I am your{" "}
          {session.other_person}.
        </p>
      )}

      <ul aria-live="polite">
        {turns.map((turn, index) => (
          <li key={index} className={turn.role}>
            <strong>{names[turn.role] || `Your ${turn.person} (practice)`}</strong>
            {turn.text}
          </li>
        ))}
      </ul>

      <div className="controls">
        {error && <p role="alert">{error}</p>}
        <audio ref={player} controls hidden={!audioUrl} />

        {session.phase === "done" ? (
          <p className="round">That was your third round. You are ready for the real talk.</p>
        ) : (
          <button
            className={status}
            onClick={status === "recording" ? stop : start}
            disabled={status === "starting" || status === "thinking"}
          >
            {label}
          </button>
        )}
        {turns.length > 0 && (
          <button className="secondary" onClick={startOver} disabled={busy}>
            Start over
          </button>
        )}
        <p className="note">Not legal or financial advice. Nothing is sent to anyone else.</p>
      </div>
    </main>
  );
}
