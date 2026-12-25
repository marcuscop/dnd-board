import { useState } from "react";

import { postJson } from "../api/client";
import type { CharacterSheet, SaveChoice } from "../types";

type SaveContext = {
  roomId: string;
  playerKey: string;
  reload: () => Promise<void>;
};

function useSaveRequest({ roomId, playerKey, reload }: SaveContext) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  const submit = async (path: string, choice: { knockout: boolean } | { enabled: boolean } | { fail: boolean; ability?: string } | { formula: string }) => {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/${path}`, { playerKey, ...choice });
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
      await reload();
    }
  };
  return { busy, failed, submit };
}

export function ArmorPreference(props: SaveContext & { sheet: CharacterSheet; disabled: boolean }) {
  const { busy, failed, submit } = useSaveRequest(props);
  const { sheet } = props;
  if (!sheet.armorOptions || sheet.armorOptions.length < 2) return null;
  return (
    <div className="save-preference">
      <label>Armor Class calculation
        <select disabled={busy || props.disabled} value={sheet.armorPreference ?? "auto"}
          onChange={event => submit(`sheet/${encodeURIComponent(sheet.id)}/armor-preference`, {
            formula: event.currentTarget.value,
          })}>
          <option value="auto">Highest available</option>
          {sheet.armorOptions.map(option =>
            <option key={option.key} value={option.key}>{option.label} · AC {option.total}</option>)}
        </select>
      </label>
      {failed && <small role="alert">Couldn’t change Armor Class. Check available options and try again.</small>}
    </div>
  );
}

export function SavePreference(props: SaveContext & { sheet: CharacterSheet; disabled: boolean }) {
  const { busy, failed, submit } = useSaveRequest(props);
  return (
    <div className="save-preference">
      <label>
        <input type="checkbox" checked={!!props.sheet.askBeforeSave} disabled={busy || props.disabled}
          onChange={(event) => submit(`sheet/${encodeURIComponent(props.sheet.id)}/save-preference`, {
            enabled: event.currentTarget.checked,
          })} />
        Ask before saving throws
      </label>
      <small>Choose whether to roll or fail without rolling. Death saves always require a roll.</small>
      {failed && <small role="alert">Couldn’t change this setting. Finish any pending decisions and try again.</small>}
    </div>
  );
}

export function SaveChoicePanel(props: SaveContext & { choice: SaveChoice }) {
  const { choice } = props;
  const { busy, failed, submit } = useSaveRequest(props);
  if (choice.knockout) {
    const choose = (knockout: boolean) => submit(`save-choices/${encodeURIComponent(choice.id)}`, { knockout });
    return (
      <section className="sheet-panel resolution-prompt-panel" aria-label={`Knockout choice for ${choice.name}`} aria-live="polite">
        <h2>{choice.name} · {choice.label}</h2>
        <p>Knocking out leaves the target at 1 HP, Unconscious and Prone, and starts a Short Rest. Drop held items.</p>
        <div className="resolution-prompt-actions inspiration-actions">
          <button type="button" disabled={busy} onClick={() => choose(true)}>Knock out</button>
          <button type="button" disabled={busy} onClick={() => choose(false)}>Apply normal damage</button>
        </div>
        {failed && <small role="alert">Couldn’t save the choice. Retry the same decision.</small>}
      </section>
    );
  }
  const decide = (fail: boolean, ability?: string) => submit(`save-choices/${encodeURIComponent(choice.id)}`, { fail, ability });
  return (
    <section className="sheet-panel resolution-prompt-panel" aria-label={`Saving throw for ${choice.name}`} aria-live="polite">
      <h2>{choice.name} · {choice.label}{choice.dc != null && ` · DC ${choice.dc}`}</h2>
      <small>Choose before rolling. Failing applies the effect without rolling any dice.</small>
      <div className="resolution-prompt-actions inspiration-actions">
        {choice.abilities?.length ? choice.abilities.map(ability => (
          <button key={ability} type="button" disabled={busy} onClick={() => decide(false, ability)}>
            Roll {ability[0].toUpperCase() + ability.slice(1)}
          </button>
        )) : <button type="button" disabled={busy} onClick={() => decide(false)}>Roll</button>}
        <button type="button" disabled={busy} onClick={() => decide(true)}>Fail without rolling</button>
      </div>
      {failed && <small role="alert">Couldn’t resolve this save. Check the current choice and try again.</small>}
    </section>
  );
}
