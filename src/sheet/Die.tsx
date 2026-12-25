import { useId } from "react";
import type { DiceType } from "../types";

// Keep the central face clear for the rolled total, including multi-die sums.
const cuts: Record<DiceType, { hue: number; outline: string; face: string; facets: string[] }> = {
  d4: {
    hue: 348, outline: "M50 5 97 86 48 95 3 86Z", face: "M50 5 84 78H16Z",
    facets: ["M3 86 50 5 16 78Z", "M16 78H84L48 95 3 86Z", "M50 5 97 86 84 78Z", "M84 78 97 86 48 95Z"]
  },
  d6: {
    hue: 167, outline: "M7 21 29 7 92 14 92 78 72 94 7 86Z", face: "M7 21 72 28V94L7 86Z",
    facets: ["M7 21 29 7 92 14 72 28Z", "M72 28 92 14V78L72 94Z"]
  },
  d8: {
    hue: 202, outline: "M50 3 94 40 82 70 50 97 18 70 6 40Z", face: "M50 3 82 70H18Z",
    facets: ["M6 40 50 3 18 70Z", "M50 3 94 40 82 70Z", "M18 70H82L50 97Z"]
  },
  d10: {
    hue: 27, outline: "M50 4 85 22 97 50 82 74 50 96 18 74 3 50 15 22Z", face: "M50 4 79 55 50 78 21 55Z",
    facets: ["M3 50 15 22 50 4 21 55Z", "M50 4 85 22 97 50 79 55Z", "M3 50 21 55 50 78 18 74Z M79 55 97 50 82 74 50 78Z", "M18 74 50 78 82 74 50 96Z"]
  },
  d12: {
    hue: 315, outline: "M50 3 78 12 95 36V64L78 88 50 97 22 88 5 64V36L22 12Z", face: "M50 20 80 42 68 77H32L20 42Z",
    facets: ["M5 36 22 12 50 3V20L20 42Z", "M50 3 78 12 95 36 80 42 50 20Z", "M5 36 20 42 32 77 22 88 5 64Z M95 36 95 64 78 88 68 77 80 42Z", "M22 88 32 77H68L78 88 50 97Z"]
  },
  d20: {
    hue: 263, outline: "M50 3 91 26V74L50 97 9 74V26Z", face: "M50 17 84 71H16Z",
    facets: ["M9 26 50 3V17Z M9 26 50 17 16 71Z", "M50 3 91 26 50 17Z M50 17 91 26 84 71Z", "M9 26 16 71 9 74Z M91 26V74L84 71Z M16 71H84L50 97Z", "M9 74 16 71 50 97Z M91 74 84 71 50 97Z"]
  }
};

export function Die({ type }: { type: DiceType }) {
  const id = useId();
  const { hue, outline, face, facets } = cuts[type];
  return <svg viewBox="0 0 100 100" aria-hidden="true" className="die-art">
    <defs>
      <linearGradient id={id} x2="35%" y2="100%">
        <stop stopColor={`hsl(${hue} 90% 80%)`} />
        <stop offset=".47" stopColor={`hsl(${hue} 70% 35%)`} />
        <stop offset="1" stopColor={`hsl(${hue + 10} 80% 14%)`} />
      </linearGradient>
    </defs>
    <g strokeLinejoin="round" stroke="#ffdfa0">
      <path d={outline} fill={`url(#${id})`} strokeWidth="3" />
      {facets.map((d, i) => <path key={d} d={d} fill={i === 0 ? "#fff" : "#10081d"}
        fillOpacity={[.32, .12, .28, .56][i]} strokeOpacity=".68" />)}
      <path d={face} fill={`url(#${id})`} strokeWidth="1.6" />
    </g>
  </svg>;
}
