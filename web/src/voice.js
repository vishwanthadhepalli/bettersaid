// Microphone, playback and loudness, all through one AudioContext.
const MAX_MS = 29000; // Sarvam accepts up to 30 s
const SILENCE_MS = 1600; // this much quiet after speech ends your turn
const NO_SPEECH_MS = 8000;
const MIN_LOUDNESS = 0.015;

let context;
let analyser;

// Call from a tap, or phones will not let us play sound later.
export function unlock() {
  context ||= new AudioContext();
  if (context.state === "suspended") context.resume();
}

function rms(node) {
  const samples = new Float32Array(node.fftSize);
  node.getFloatTimeDomainData(samples);
  return Math.sqrt(samples.reduce((sum, x) => sum + x * x, 0) / samples.length);
}

export function loudness() {
  return analyser ? rms(analyser) : 0;
}

// `done` gives the recording, or null if nothing was said or it was cancelled.
export async function listen() {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true },
  });
  const source = context.createMediaStreamSource(stream);
  const node = context.createAnalyser();
  source.connect(node);
  analyser = node;

  const recorder = new MediaRecorder(stream);
  const chunks = [];
  let keep = true;
  let heard = 0;
  let quietest = 1;
  const started = performance.now();
  let lastSound = started;

  const stop = (send = true) => {
    if (recorder.state !== "recording") return;
    keep = send;
    recorder.stop();
  };
  const timer = setInterval(() => {
    const now = performance.now();
    const level = rms(node);
    quietest = Math.min(quietest, level);
    // Louder than the room counts as speech.
    if (level > Math.max(MIN_LOUDNESS, Math.min(quietest * 3, 0.06))) {
      heard += 1;
      lastSound = now;
    }
    if (heard > 3 && now - lastSound > SILENCE_MS) stop();
    else if (heard <= 3 && now - started > NO_SPEECH_MS) stop(false);
    else if (now - started > MAX_MS) stop();
  }, 50);

  const done = new Promise((resolve) => {
    recorder.ondataavailable = (event) => chunks.push(event.data);
    recorder.onstop = () => {
      clearInterval(timer);
      stream.getTracks().forEach((track) => track.stop());
      source.disconnect();
      if (analyser === node) analyser = undefined;
      resolve(keep ? new Blob(chunks, { type: recorder.mimeType }) : null);
    };
  });
  recorder.start();
  return { done, stop };
}

export async function play(base64) {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
  const source = context.createBufferSource();
  source.buffer = await context.decodeAudioData(bytes.buffer);
  const node = context.createAnalyser();
  source.connect(node);
  node.connect(context.destination);
  analyser = node;
  const done = new Promise((resolve) => {
    source.onended = () => {
      if (analyser === node) analyser = undefined;
      resolve();
    };
  });
  source.start();
  return { done, stop: () => source.stop() };
}
