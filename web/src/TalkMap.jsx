import { useState } from "react";

// The talk as a tree. Each branch opens to show an answer, and can be practised first.
export default function TalkMap({ plan, person, onStart }) {
  const [open, setOpen] = useState(null);
  const [seen, setSeen] = useState([]);

  function toggle(index) {
    setOpen(open === index ? null : index);
    if (!seen.includes(index)) setSeen([...seen, index]);
  }

  return (
    <div className="map">
      <p className="roles">
        <span>
          <strong>You</strong>
          {plan.you}
        </span>
        <span aria-hidden="true">→</span>
        <span>
          <strong>Talking to</strong>
          {plan.them}
        </span>
      </p>
      <p className="lead">Roles wrong? Tap Start over and tell me again.</p>
      <div className="node goal">
        <strong>Your goal</strong>
        {plan.goal}
      </div>
      <div className="trunk" />
      <div className="node">
        <strong>Start with</strong>
        {plan.opening}
      </div>
      <div className="trunk" />
      <p className="lead">
        Your {person} may say… tap each one ({seen.length} of {plan.branches.length} seen)
      </p>
      <ul className="branches">
        {plan.branches.map((branch, index) => (
          <li key={index} className={`branch colour-${index}`}>
            <button className="node" aria-expanded={open === index} onClick={() => toggle(index)}>
              {seen.includes(index) ? "✓ " : ""}
              {branch.worry}
            </button>
            {open === index && (
              <div className="leaf">
                <strong>You can say</strong>
                <p>{branch.say}</p>
                <p className="why">{branch.why}</p>
                <button className="link" onClick={() => onStart(branch.worry)}>
                  Practise this one first
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
      <button className="primary" onClick={() => onStart("")}>
        Start practice
      </button>
    </div>
  );
}
