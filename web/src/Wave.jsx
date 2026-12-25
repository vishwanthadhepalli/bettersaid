import { useEffect, useRef } from "react";
import { loudness } from "./voice.js";

const COLOURS = ["#ffe066", "#ff7a59", "#5b8cff", "#4ee1b8"];

// Layered waves that swell with your voice while listening and with the reply while speaking.
export default function Wave({ mode }) {
  const canvas = useRef(null);
  const current = useRef(mode);
  current.current = mode;

  useEffect(() => {
    const element = canvas.current;
    const draw = element.getContext("2d");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame;
    let size = 0;
    let time = 0;

    function paint() {
      const ratio = window.devicePixelRatio || 1;
      const width = element.clientWidth * ratio;
      const height = element.clientHeight * ratio;
      if (element.width !== width || element.height !== height) {
        element.width = width;
        element.height = height;
      }
      const state = current.current;
      const resting = { idle: 0.08, starting: 0.08, listening: 0.1, thinking: 0.22, speaking: 0.12 };
      const target = Math.min(1, resting[state] + loudness() * 6);
      size += (target - size) * 0.18;
      if (!still) time += state === "thinking" ? 0.09 : 0.045;

      draw.clearRect(0, 0, width, height);
      draw.globalCompositeOperation = "lighter";
      COLOURS.forEach((colour, layer) => {
        draw.beginPath();
        for (let x = 0; x <= width; x += 4 * ratio) {
          const across = x / width;
          const envelope = Math.sin(Math.PI * across) ** 2;
          const wave = Math.sin(across * (7 + layer * 2.3) + time * (1 + layer * 0.35) + layer);
          const y = height / 2 + wave * envelope * size * height * 0.45;
          if (x === 0) draw.moveTo(x, y);
          else draw.lineTo(x, y);
        }
        draw.strokeStyle = colour;
        draw.lineWidth = 3 * ratio;
        draw.shadowColor = colour;
        draw.shadowBlur = 16 * ratio;
        draw.stroke();
      });
      frame = requestAnimationFrame(paint);
    }
    paint();
    return () => cancelAnimationFrame(frame);
  }, []);

  return <canvas ref={canvas} className="wave" aria-hidden="true" />;
}
