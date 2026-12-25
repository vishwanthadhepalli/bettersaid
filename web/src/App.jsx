import { useRef, useState } from "react";

// Sarvam's limit is 30 s, so stop a little early.
const MAX_MS = 29000;

export default function App() {
  const [status, setStatus] = useState("idle"); // idle | starting | recording | thinking
  const [turns, setTurns] = useState([]);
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
    form.append("history", JSON.stringify(turns));
    try {
      const response = await fetch("/api/turn", { method: "POST", body: form });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : "");
      }
      setTurns((past) => [
        ...past,
        { role: "user", content: data.transcript },
        { role: "assistant", content: data.reply },
      ]);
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

      <ul aria-live="polite">
        {turns.map((turn, index) => (
          <li key={index} className={turn.role}>
            <strong>{turn.role === "user" ? "You" : "BetterSaid"}</strong>
            {turn.content}
          </li>
        ))}
      </ul>

      {error && <p role="alert">{error}</p>}
      <audio ref={player} controls hidden={!audioUrl} />

      <button
        className={status}
        onClick={status === "recording" ? stop : start}
        disabled={status === "starting" || status === "thinking"}
      >
        {label}
      </button>
      <p className="note">Not legal or financial advice. Nothing is sent to anyone else.</p>
    </main>
  );
}
