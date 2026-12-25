import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

type Props = MarkContext & {
  sheet: CharacterSheet;
  spell: CharacterSheet["spells"][number];
  slot?: number;
  castKey: () => string;
  canCast: boolean;
  pending: boolean;
};

export function SustainedArea({ roomId, playerKey, sheet, turnId, reload, disabled,
  spell, slot, castKey, canCast, pending }: Props) {
  const [weather, setWeather] = useState("");
  const [confirmed, confirm] = useState(false);
  const [repeat, confirmRepeat] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const area = sheet.activeConcentration?.area;
  const active = area?.castKey === spell.castKey ? area : undefined;
  const rule = spell.area;
  if (!rule) return null;

  async function submit(action: "cast" | "strike" | "end") {
    setBusy(true);
    setError("");
    try {
      const params = action === "cast"
        ? { castKey: castKey(), spellSlotLevel: slot, storm: weather === "storm", confirmed }
        : { startedAt: active?.startedAt, strikes: active?.strikes, confirmed: repeat };
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/area/${action}`,
        { playerKey, turnId, ...params });
      confirm(false);
      confirmRepeat(false);
      setWeather("");
    } catch {
      setError("Check the current turn, casting and pending rolls, then retry.");
    } finally {
      setBusy(false);
      await reload();
    }
  }

  return <fieldset className="attack-list" disabled={busy || disabled}>
    <legend>{spell.nameLabel}</legend>
    <small>{rule.strike}</small>
    <small>DM · Shift-drag the same damage roll to each creature except the last. Drag normally for the last, or clear an empty strike.</small>
    {active && <>
      <strong>Level {active.level} · {active.storm ? "Existing storm" : "Created cloud"} · {active.strikes} {active.strikes === 1 ? "strike" : "strikes"}</strong>
      <small>{active.remaining} caster turns left. Track elapsed time outside initiative.</small>
      <label><input type="checkbox" checked={repeat} onChange={e => confirmRepeat(e.target.checked)} />
        I can see the same or a new point under the original cloud with a clear path.</label>
      <button disabled={pending || !repeat} onClick={() => submit("strike")}>Strike again · Magic action</button>
      <button onClick={() => submit("end")}>End {spell.nameLabel}</button>
    </>}
    <small>{rule.placement}</small>
    <select aria-label="Weather at casting" value={weather} onChange={e => { setWeather(e.target.value); confirm(false); }}>
      <option value="">Choose the DM’s weather ruling</option>
      <option value="cloud">Create a cloud</option>
      <option value="storm">Outdoors in a storm · control it (+{rule.stormDice}d10 per strike)</option>
    </select>
    <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
      I confirm the components and placement, including the first strike point.</label>
    <button disabled={pending || !canCast || !weather || !confirmed} onClick={() => submit("cast")}>
      {active ? "Recast" : "Cast"} {spell.nameLabel}</button>
    {error && <small role="alert">{error}</small>}
  </fieldset>;
}
