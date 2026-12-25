import { useState } from "react";

const STEPS = [
  {
    title: "1. Tell me the problem",
    text: "Tap the yellow mic and say who you need to talk to and what you want. Speak any way you like. I may ask a question or two.",
  },
  {
    title: "2. See your map",
    text: "I draw your talk as a tree: how to open, what they may say back, and how to answer. Tap a branch to open it.",
  },
  {
    title: "3. Practise",
    text: "I play the other person. Say your line out loud. After each try you get one tip, three rounds in all.",
  },
];

// Shown on the first visit, and again from "How it works".
export default function Guide({ onClose }) {
  const [step, setStep] = useState(0);
  const last = step === STEPS.length - 1;
  return (
    <div className="guide" role="dialog" aria-modal="true" aria-labelledby="guide-title">
      <div className="card">
        <p className="dots" aria-hidden="true">
          {STEPS.map((item, index) => (
            <span key={item.title} className={index === step ? "on" : ""} />
          ))}
        </p>
        <h2 id="guide-title">{STEPS[step].title}</h2>
        <p>{STEPS[step].text}</p>
        <button className="primary" autoFocus onClick={() => (last ? onClose() : setStep(step + 1))}>
          {last ? "Let’s start" : "Next"}
        </button>
        <button className="link" onClick={onClose}>
          Skip
        </button>
      </div>
    </div>
  );
}
