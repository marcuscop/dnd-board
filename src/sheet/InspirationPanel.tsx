import { useState } from "react";

import { postJson } from "../api/client";
import type { InspirationAward, InspirationChoice } from "../types";

export function InspirationPanel({ choice, name, roomId, playerKey, reload }: {
  choice: InspirationChoice;
  name: string;
  roomId: string;
  playerKey: string;
  reload: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const decide = async (dieIndex?: number) => {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/inspiration/${encodeURIComponent(choice.id)}`, { playerKey, dieIndex });
    } catch {
      setFailed(true);
    } finally {
      // The DM and the owner can both see this choice. Refresh after a stale response, too.
      await reload();
      setBusy(false);
    }
  };

  return (
    <section className="sheet-panel resolution-prompt-panel" aria-label={`Heroic Inspiration for ${name}`} aria-live="polite">
      <h2>{name} · Heroic Inspiration</h2>
      <strong>{choice.label}</strong>
      <small>Keep the roll and save your Inspiration, or spend it to reroll one die. The new result stands.</small>
      <div className="resolution-prompt-actions inspiration-actions">
        <button type="button" disabled={busy} onClick={() => decide()}>Keep roll</button>
        {choice.dice.map((die, index) => (
          <button key={index} type="button" disabled={busy} onClick={() => decide(index)}>
            Reroll {die.label} · d{die.sides} rolled {die.value}
          </button>
        ))}
      </div>
      {failed && <small role="alert">Couldn’t resolve this roll. Check the current choice and try again.</small>}
    </section>
  );
}

type AwardContext = {
  roomId: string;
  playerKey: string;
  reload: () => Promise<void>;
};

function useAwardRequest({ roomId, playerKey, reload }: AwardContext, path: string) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const submit = async (body?: { targetSheetId: string | null }) => {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/${path}`, { playerKey }, body);
    } catch {
      setFailed(true);
    } finally {
      await reload();
      setBusy(false);
    }
  };
  return { busy, failed, submit };
}

export function AwardInspiration(props: AwardContext & { sheetId: string; disabled: boolean }) {
  const { busy, failed, submit } = useAwardRequest(props, `sheet/${encodeURIComponent(props.sheetId)}/inspiration-award`);
  return (
    <>
      <button type="button" disabled={props.disabled || busy} onClick={() => submit()}>Award Inspiration</button>
      {failed && <small role="alert">Couldn’t award Inspiration. Check the current sheet.</small>}
    </>
  );
}

export function InspirationAwardPanel(props: AwardContext & { award: InspirationAward }) {
  const { award } = props;
  const { busy, failed, submit } = useAwardRequest(props, `inspiration-awards/${encodeURIComponent(award.id)}`);
  if (award.turnFeature) {
    return (
      <section className="sheet-panel resolution-prompt-panel" aria-label={award.turnFeature}>
        <h2>{award.name} · {award.turnFeature}</h2>
        <small>Gain Heroic Inspiration at the start of this turn?</small>
        <div className="resolution-prompt-actions inspiration-actions">
          <button disabled={busy} onClick={() => submit({ targetSheetId: award.sheetId })}>Gain Inspiration</button>
          <button disabled={busy} onClick={() => submit({ targetSheetId: null })}>Decline</button>
        </div>
        {failed && <small role="alert">Couldn’t resolve the turn decision.</small>}
      </section>
    );
  }
  return (
    <section className="sheet-panel resolution-prompt-panel" aria-label={`Extra Inspiration for ${award.name}`}>
      <h2>{award.name} already has Heroic Inspiration</h2>
      <small>Pass the extra award to one party member or let it expire. {award.name} keeps their Inspiration.</small>
      <div className="resolution-prompt-actions inspiration-actions">
        {award.targets.map(({ sheetId, name }) => (
          <button key={sheetId} type="button" disabled={busy} onClick={() => submit({ targetSheetId: sheetId })}>
            Give to {name}
          </button>
        ))}
        <button type="button" disabled={busy} onClick={() => submit({ targetSheetId: null })}>Let it expire</button>
      </div>
      {failed && <small role="alert">Couldn’t resolve this award. Check the available choices.</small>}
    </section>
  );
}
