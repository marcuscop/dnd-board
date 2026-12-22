import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

type Props = MarkContext & { sheet: CharacterSheet; isDm: boolean; hasBonus: boolean };

export function WeaponBond({ sheet, sheets, roomId, playerKey, turnId, reload, disabled, isDm, hasBonus }: Props) {
  const [selected, select] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, show] = useState("");
  const bond = sheet.weaponBond;
  if (!bond) return null;

  const forms = bond.forms.map(form => ({ ...form, id: "form-" + form.key, holder: undefined }));
  const weapons = sheets.flatMap(owner => owner.equipment
    .filter(item => item.magicWeapon && item.itemType === "weapon" && item.quantity === 1)
    .map(item => ({
      key: item.id, id: owner.id + "/" + item.id, holder: owner.id,
      name: owner.name + " · " + item.name,
      blocked: (!!item.attunedTo && item.attunedTo !== sheet.id)
        || sheets.some(other => other.id !== sheet.id && other.weaponBond?.current === item.id)
    })));
  const choice = [...forms, ...weapons].find(o => o.id === selected) ?? forms[0];
  const blocked = weapons.some(o => o.id === choice.id && o.blocked);

  async function submit(action: "conjure" | "touch" | "separated", key: string, holder?: string) {
    setBusy(true);
    show("");
    try {
      const response = await postJson<{ outcome: string }>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/weapon-bond/${action}`,
        { playerKey, turnId, key, holder, confirmed: action !== "conjure" }
      );
      show(response.outcome);
    } catch (error) {
      let detail = "Could not change the bond. Check your turn, hands and weapon.";
      if (error instanceof Error) {
        try {
          const body = JSON.parse(error.message);
          if (typeof body.detail === "string") detail = body.detail;
        } catch { /* Keep the connection error message. */ }
      }
      show(detail);
    } finally {
      setBusy(false);
      await reload();
    }
  }

  return <fieldset className="attack-list" disabled={disabled || busy}>
    <legend>{bond.name}</legend>
    <strong>{bond.weapon ? "Bonded to " + bond.weapon : "No bonded weapon"}</strong>
    <small>{bond.description}</small>
    <select aria-label="Weapon to bond" value={choice.id} onChange={e => select(e.target.value)}>
      <optgroup label="Conjure in hand">
        {forms.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}
      </optgroup>
      {!!weapons.length && <optgroup label="Touch a magic weapon">
        {weapons.map(o => <option key={o.id} value={o.id} disabled={o.blocked}>
          {o.name}{o.blocked && " (already bonded or attuned)"}
        </option>)}
      </optgroup>}
    </select>
    <small>Bonus Action. Replaces the current bond. A conjured weapon vanishes when the bond ends.</small>
    <button disabled={!hasBonus || blocked}
      onClick={() => submit(choice.holder ? "touch" : "conjure", choice.key, choice.holder)}>
      {choice.holder ? "Confirm touch and bond" : "Conjure " + choice.name}
    </button>
    {bond.current && <>
      <small>Death ends the bond. The DM ends it after more than {bond.distance} feet of separation for
        {" "}{bond.minutes} continuous minute{bond.minutes === 1 ? "" : "s"}.</small>
      {isDm && <button onClick={() => submit("separated", bond.current!)}>
        Confirm separation and end bond
      </button>}
    </>}
    {message && <small role="status">{message}</small>}
  </fieldset>;
}
