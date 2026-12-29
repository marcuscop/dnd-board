import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";
import { characterLabel } from "./sheetUtils";
import { Targets } from "./Targets";

type Item = CharacterSheet["equipment"][number];

export function activation(sheet: CharacterSheet, item: Item) {
  if (!item.inventoryManaged) return;
  const use = sheet.stock?.find(entry => entry.id === item.definitionId)?.use;
  if (use === "knock" || use === "stabilize") return use;
}

type Props = {
  sheet: CharacterSheet;
  sheets: CharacterSheet[];
  item: Item;
  playerKey: string;
  roomId: string;
  turnId?: string;
  disabled?: boolean;
  review: boolean;
  reload: () => Promise<void>;
  done?: () => void;
  mentions?: string[];
  report?: (message: string) => void;
};

export function ItemActivation({ sheet, sheets, item, playerKey, roomId, turnId, disabled, review, reload,
  done, mentions = [], report }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [ids, pick] = useState<string[]>([]);
  const knock = activation(sheet, item) === "knock";
  const patients = sheets.filter(s => s.kind === TokenKind.CHARACTER && s.id !== sheet.id &&
    s.hp.current === 0 && s.conditions.includes("unconscious") && !s.conditions.includes("dead") && !s.deathSaves?.stable)
    .map(s => ({ ...s, name: characterLabel(s, sheets) }));
  const target = patients.find(s => s.id === ids[0])?.id;
  const notify = report ?? setMessage;
  async function submit(data: FormData) {
    setBusy(true);
    notify("");
    try {
      const response = await postJson<{ proposal?: object; summary: string }>(
        "/api/rooms/" + encodeURIComponent(roomId) + "/sheet/" + encodeURIComponent(sheet.id) + "/inventory",
        { playerKey }, { action: "use", item: item.id, turnId, bonus: data.has("bonus"),
          ...(knock ? { objectName: data.get("objectName") } : { target }) });
      notify(response.proposal ? "Sent to the DM for review." : response.summary);
      pick([]);
      done?.();
    } catch (error) {
      let reason = "Check your target, item and turn.";
      if (error instanceof Error) {
        try {
          const { detail } = JSON.parse(error.message);
          if (typeof detail === "string") reason = detail;
        } catch { /* Connection error */ }
      }
      notify(reason);
    } finally {
      setBusy(false);
      await reload();
    }
  }
  if (!item.charges) return <small>{knock ? "Cracked and unusable" : "No uses left"}</small>;
  return <form onSubmit={event => { event.preventDefault(); void submit(new FormData(event.currentTarget)); }}>
    <fieldset className="roll-action-buttons" disabled={disabled || busy}>
      {knock ? <>
        <label>Visible object within 60 feet <input data-initial name="objectName" required maxLength={100} placeholder="Vault door" /></label>
        <small>Check the clear path. Ring audible up to 300 feet. The DM releases one mundane lock, bar or jam, or suppresses Arcane Lock for 10 minutes.</small>
      </> : <>
        <small>{patients.length ? "Stabilize an unconscious patient you can reach at 0 HP without a Medicine check." : "No eligible patient at 0 HP."}</small>
        {done ? <Targets multi={false} creatures={patients} ids={target ? [target] : []} pick={pick} mentions={mentions} /> :
          <label>Patient <select value={target ?? ""} onChange={e => pick([e.target.value])}>
            <option value="">Choose patient</option>
            {patients.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select></label>}
      </>}
      {sheet.fastHands && <label><input type="checkbox" name="bonus" /> Fast Hands · Bonus Action</label>}
      <button type="submit" disabled={!knock && !target}>{review ? "Send to DM" :
        knock ? "Cast Knock" + (sheet.fastHands ? "" : " (Magic action)") : "Stabilize" + (sheet.fastHands ? "" : " (Utilize)")}</button>
    </fieldset>
    {message && <small role="status">{message}</small>}
  </form>;
}
