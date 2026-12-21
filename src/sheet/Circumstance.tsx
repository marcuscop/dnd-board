import { useState } from "react";
import { postJson } from "../api/client";
import { D20TestType, type CharacterSheet, type Circumstance } from "../types";

const tests: Record<Circumstance["test"], string> = {
  abilityCheck: "Ability check",
  attackRoll: "Attack roll",
  savingThrow: "Saving throw (including death saves)",
  initiative: "Initiative",
};

export function rulingLabel(ruling: Circumstance) {
  return ruling.mode === "advantage" ? "Advantage" : "Disadvantage";
}

export function QueuedRuling({ ruling }: { ruling?: Circumstance }) {
  if (!ruling) return null;
  return <p className="status">Next {tests[ruling.test].toLowerCase()} · DM grants {rulingLabel(ruling)}</p>;
}

export function CircumstanceControl({ sheet, playerKey, roomId, disabled, reload }: {
  sheet: CharacterSheet;
  playerKey: string;
  roomId: string;
  disabled: boolean;
  reload: () => Promise<void>;
}) {
  const [test, setTest] = useState<Circumstance["test"]>(sheet.circumstance?.test ?? D20TestType.ABILITY_CHECK);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function update(mode: Circumstance["mode"] | "clear") {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/circumstance`,
        { playerKey, mode, test: mode === "clear" ? sheet.circumstance?.test : test });
      await reload();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div aria-live="polite">
      <QueuedRuling ruling={sheet.circumstance} />
      <details className="circumstance">
        <summary>DM ruling for next roll</summary>
        <small>Applies once to the next matching roll. A new ruling replaces the current one. Opposing sources cancel.</small>
        <div className="circumstance-actions">
          <select aria-label="Next roll type" disabled={busy || disabled}
            value={test} onChange={event => setTest(event.target.value as Circumstance["test"])}>
            {Object.entries(tests).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <button disabled={busy || disabled} onClick={() => update("advantage")}>Advantage</button>
          <button disabled={busy || disabled} onClick={() => update("disadvantage")}>Disadvantage</button>
          {sheet.circumstance && <button disabled={busy || disabled} onClick={() => update("clear")}>Clear ruling</button>}
        </div>
        {failed && <small role="alert">Couldn’t update this ruling. Check for a pending decision and try again.</small>}
      </details>
    </div>
  );
}
