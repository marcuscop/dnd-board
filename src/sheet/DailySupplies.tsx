import { useEffect, useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function DailySupplies({ sheet, dm, roomId, playerKey, disabled, reload }: MarkContext & {
  sheet: CharacterSheet; dm: boolean;
}) {
  const { intake, dailyNeeds } = sheet;
  const [size, choose] = useState(intake?.size ?? "");
  const [food, eat] = useState("");
  const [water, drink] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, show] = useState("");
  useEffect(() => {
    eat("");
    drink("");
  }, [intake?.days]);
  if (!dailyNeeds) return null;
  const selected = sheet.creatureSize || size;
  const need = dailyNeeds[selected];
  const pounds = intake?.fed ? String(need) : food;
  const gallons = intake?.hydrated ? String(need) : water;
  const valid = (amount: string) => amount !== "" && Number.isFinite(Number(amount)) && Number(amount) >= 0;
  const blocked = [
    intake?.dehydration && `${intake.dehydration} from dehydration`,
    intake?.malnutrition && `${intake.malnutrition} from malnutrition`
  ].filter(Boolean).join(" · ");

  async function record(provided?: "food" | "water") {
    setBusy(true);
    show("");
    try {
      const result = await postJson<{summary?: string}>(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/supplies`,
        { playerKey }, { size: selected, revision: intake?.revision ?? "initial",
          ...(provided ? { provided } : { food: Number(pounds), water: Number(gallons) }) });
      if (provided !== "water") eat("");
      if (provided !== "food") drink("");
      show(result.summary ?? "");
    } catch {
      show("Check the current intake and finish combat, travel, resumed rests or pending choices first.");
    } finally {
      try { await reload(); } finally { setBusy(false); }
    }
  }

  return <details>
    <summary>Food and water{intake?.foodless ? ` · ${intake.foodless} ${intake.foodless === 1 ? "day" : "days"} without food` : ""}</summary>
    <div className="daily-supplies">
      <small>Days recorded · {intake?.days ?? 0}</small>
      {blocked && <strong>Exhaustion awaiting full intake · {blocked}</strong>}
      {intake?.fed && <small>Full food consumed today</small>}
      {intake?.hydrated && <small>Full water consumed today</small>}
      {dm && !sheet.creatureSize && <label>Daily needs by size <select value={size}
        disabled={busy || disabled} onChange={e => choose(e.target.value)}>
        <option value="">Choose size</option>
        {Object.keys(dailyNeeds).map(value => <option key={value}>{value}</option>)}
      </select></label>}
      {need && <small>{selected} · {need} lb food and {need} gal water per day</small>}
      <small>Under half water adds 1 Exhaustion. Some food below half requires a DC 10 Constitution save. No food adds 1 Exhaustion daily from day five. Full intake allows recovery from that shortage.</small>
      {dm && !sheet.conditions.includes("dead") && <>
        {disabled && <small>Finish combat, travel, resumed rests or pending choices first.</small>}
        <fieldset disabled={!need || busy || disabled}>
          {!!intake?.malnutrition && <button type="button" onClick={() => record("food")}>Confirm full food now</button>}
          {!!intake?.dehydration && <button type="button" onClick={() => record("water")}>Confirm full water now</button>}
          <label>Food eaten (lb) <input type="number" min="0" step="any" value={pounds} disabled={intake?.fed}
            onChange={e => eat(e.target.value)} /></label>
          <label>Water drunk (gal) <input type="number" min="0" step="any" value={gallons} disabled={intake?.hydrated}
            onChange={e => drink(e.target.value)} /></label>
          <button type="button" disabled={!valid(pounds) || !valid(gallons)} onClick={() => record()}>
            {busy ? "Recording…" : "Record day " + ((intake?.days ?? 0) + 1)}
          </button>
        </fieldset>
        <small>Report each day’s totals once. This leaves time, travel and inventory unchanged.</small>
      </>}
      {message && <small role="status">{message}</small>}
    </div>
  </details>;
}
