import { useId, useState } from "react";
import type { CharacterSheet } from "../types";

export function compact(text: string) {
  return text.normalize("NFKD").toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
}

export function Targets({ multi, creatures, ids, pick, mentions }: {
  multi: boolean;
  creatures: CharacterSheet[];
  ids: string[];
  pick: (ids: string[]) => void;
  mentions: string[];
}) {
  const [query, search] = useState(() => mentions.find(name => name && !ids.some(id =>
    compact(creatures.find(s => s.id === id)?.name || "") === compact(name)))?.trim() ?? "");
  const matches = creatures.filter(s => compact(s.name).includes(compact(query)));
  const [cursor, setCursor] = useState<number>();
  const focused = Math.min(cursor ?? 0, matches.length - 1);
  const group = useId();
  function toggle(id: string) {
    pick(ids.includes(id) ? ids.filter(target => target !== id) : [...(multi ? ids : []), id]);
    search("");
    setCursor(undefined);
  }

  return <div className="quick-targets">
    <strong>{multi ? "Affected creatures" : "Target"}</strong>
    <input data-initial autoComplete="off" value={query} aria-label="Find a target" placeholder="@ Name or click below"
      onChange={e => { search(e.target.value); setCursor(undefined); }}
      onKeyDown={e => {
        if (e.nativeEvent.isComposing) return;
        if (e.key === "Enter" && (query || cursor !== undefined || !ids.length)) {
          e.preventDefault();
          if ((query || cursor !== undefined) && matches[focused]) toggle(matches[focused].id);
        }
        if ((e.key === "ArrowUp" || e.key === "ArrowDown") && matches.length) {
          e.preventDefault();
          const next = (focused + (e.key === "ArrowUp" ? -1 : 1) + matches.length) % matches.length;
          setCursor(next);
          document.getElementById(group + "-" + next)?.scrollIntoView({ block: "nearest" });
        }
      }} />
    <div>
      {matches.map((s, i) => <button key={s.id} type="button" id={group + "-" + i} className={i === focused && (query || cursor !== undefined) ? "quick-focus" : ""}
        aria-pressed={ids.includes(s.id)} onClick={() => toggle(s.id)}>{s.name}</button>)}
      {!matches.length && <small>No matching creatures</small>}
    </div>
    {!!ids.length && <button className="quick-clear" type="button" onClick={() => pick([])}>
      Clear selection · {ids.map(id => creatures.find(s => s.id === id)?.name ?? "Unavailable").join(", ")}
    </button>}
  </div>;
}
