import { useState } from "react";

import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";

type Action = "grapple" | "prone" | "push" | "release" | "escapeAthletics" | "escapeAcrobatics";

type Props = {
  roomId: string;
  playerKey: string;
  sheet: CharacterSheet;
  sheets: CharacterSheet[];
  turnId?: string;
  disabled: boolean;
  reload: () => Promise<void>;
};

export function UnarmedActions({ roomId, playerKey, sheet, sheets, turnId, disabled, reload }: Props) {
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const publicSheet = (s: CharacterSheet) => s.kind === TokenKind.CHARACTER || s.tradeOpen != null;
  if (!publicSheet(sheet)) return null;
  const others = sheets.filter(other => other.id !== sheet.id && publicSheet(other));
  const target = others.find(other => other.id === selected);
  if (!others.length && !sheet.grapples?.length) return null;

  async function submit(action: Action, target: string) {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/unarmed`,
        { playerKey, turnId }, { action, target });
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
      await reload();
    }
  }

  return (
    <fieldset className="attack-list" disabled={busy || disabled}>
      <legend>Unarmed strike options</legend>
      <small>Confirm reach (normally 5 ft) and size with the DM. The target can be at most one size larger.
        Grappling requires a free hand. The DM handles movement after a push.</small>
      <div className="resolution-prompt-actions inspiration-actions">
        <select aria-label="Unarmed strike target" value={target?.id ?? ""} onChange={e => setSelected(e.target.value)}>
          <option value="">Choose target</option>
          {others.map(other => <option key={other.id} value={other.id}>{other.name}</option>)}
        </select>
        <button type="button" disabled={!target} onClick={() => submit("grapple", selected)}>Grapple</button>
        <button type="button" disabled={!target} onClick={() => submit("prone", selected)}>Shove prone</button>
        <button type="button" disabled={!target} onClick={() => submit("push", selected)}>Push 5 ft</button>
      </div>
      {sheet.grapples?.map(({ sourceId, targetId, dc }) => {
        const holding = sourceId === sheet.id;
        const other = others.find(s => s.id === (holding ? targetId : sourceId));
        return (
          <div className="resolution-prompt-actions inspiration-actions" key={sourceId + "/" + targetId}>
            <span>{holding ? "Holding" : "Grappled by"} {other?.name ?? "another creature"} · Escape DC {dc}</span>
            {holding ? <button type="button" onClick={() => submit("release", targetId)}>Release</button> : <>
              <button type="button" onClick={() => submit("escapeAthletics", sourceId)}>Escape with Athletics</button>
              <button type="button" onClick={() => submit("escapeAcrobatics", sourceId)}>Escape with Acrobatics</button>
            </>}
          </div>
        );
      })}
      {!!sheet.grapples?.length && <small>Escape takes an action. Release is free. Release if separated beyond reach.
        Select holds in Track movement to drag or carry. Each costs 1 extra foot per foot unless Tiny,
        two or more sizes smaller, or your size or smaller with Fast Wrestler.</small>}
      {failed && <small role="alert">Couldn’t resolve this move. Check the turn, free hands and any existing manual grapple.</small>}
    </fieldset>
  );
}
