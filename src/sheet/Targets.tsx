import { createContext, useContext, useId, useLayoutEffect, useRef, useState } from "react";
import type { CharacterSheet } from "../types";

export type CardSelection = {
  encounter?: boolean;
  ids: string[];
  eligible: string[];
  toggle: (id: string) => void;
};
export const CardTargets = createContext<CardSelection | undefined>(undefined);
export const RegisterTargets = createContext<((selection?: CardSelection) => void) | undefined>(undefined);

export function useCardTargets(creatures: CharacterSheet[], ids: string[], toggle: (id: string) => void, active = true, encounter = false) {
  const register = useContext(RegisterTargets);
  const latest = useRef(toggle);
  useLayoutEffect(() => { latest.current = toggle; });
  // Sheet broadcasts can replace the objects without changing target identity.
  const eligible = JSON.stringify(creatures.map(c => c.id));
  const selected = JSON.stringify(ids);
  useLayoutEffect(() => {
    if (!register || !active) return;
    register({ encounter, ids: JSON.parse(selected), eligible: JSON.parse(eligible), toggle: id => latest.current(id) });
    return () => register(undefined);
  }, [register, eligible, selected, active, encounter]);

  return register;
}

// Fill one projectile at a time. A further click can undo the last matching assignment.
export function useCardAssignments(creatures: CharacterSheet[], ids: string[], assign: (ids: string[]) => void, disabled: boolean) {
  useCardTargets(disabled ? [] : creatures, ids, id => {
    const next = [...ids];
    const available = next.indexOf("");
    if (available >= 0) next[available] = id;
    else if (next.length === 1) next[0] = next[0] === id ? "" : id;
    else if (next.includes(id)) next[next.lastIndexOf(id)] = "";
    else next[next.length - 1] = id;
    assign(next);
  });
}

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

  const input = useRef<HTMLInputElement>(null);
  // A disabled parent fieldset also locks this picker while the turn loads.
  // Advertise card targets only when the matching input accepts a selection.
  const [locked, setLocked] = useState(true);
  useLayoutEffect(() => { setLocked(!!input.current?.matches(":disabled")); });
  const register = useCardTargets(locked ? [] : creatures, ids, id => {
    if (!input.current?.matches(":disabled")) toggle(id);
  });

  return <div className="quick-targets">
    {register && !locked && <small>Click a character card or choose below. Click again to remove a target.</small>}
    <strong>{multi ? "Affected creatures" : "Target"}</strong>
    <input ref={input} data-initial autoComplete="off" value={query} aria-label="Find a target" placeholder="@ Name or click below"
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
