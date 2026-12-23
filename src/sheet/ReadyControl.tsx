import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

const responses = { move: "Move up to Speed", dodge: "Dodge", dash: "Dash", disengage: "Disengage" };

export function ReadyControl({ roomId, playerKey, turnId, sheet, disabled, canAct, canReact, reload }:
  MarkContext & { sheet: CharacterSheet; canAct: boolean; canReact: boolean }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function submit(data: object, form: HTMLFormElement) {
    setBusy(true);
    try {
      const result = await postJson<{ outcome: string }>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/ready`,
        { playerKey, turnId }, data);
      form.reset();
      setMessage(result.outcome);
    } catch {
      setMessage("Could not apply Ready. Check the turn, conditions, speed and remaining actions.");
    } finally {
      await reload();
      setBusy(false);
    }
  }
  return (
    <section aria-label="Ready action">
      <details>
        <summary>Ready an action or movement</summary>
        <p>Spend one action now. React immediately after the trigger finishes, before your next turn starts.
          Ready supported spells in the Spells section. Resolve other responses at the table.</p>
        <form onSubmit={event => {
          event.preventDefault();
          const form = event.currentTarget;
          const data = new FormData(form);
          void submit({ trigger: data.get("trigger"), response: data.get("response"), perceivable: data.has("perceivable") }, form);
        }}>
          <fieldset className="roll-action-buttons" disabled={disabled || busy || !canAct}>
            <label>Trigger <input name="trigger" required maxLength={160} placeholder="The gate opens" /></label>
            <label>Response <select name="response" required defaultValue="">
              <option value="" disabled>Choose</option>
              {Object.entries(responses).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
            </select></label>
            <label><input type="checkbox" name="perceivable" required /> I can perceive this trigger.</label>
            <button>Spend action to Ready</button>
          </fieldset>
        </form>
      </details>
      {sheet.readied.map(plan => (
        <form key={plan.id} onSubmit={event => {
          event.preventDefault();
          const form = event.currentTarget;
          const data = new FormData(form);
          void submit({ id: plan.id, finished: data.has("finished"), mode: data.get("mode") }, form);
        }} onReset={() => setMessage("Ignored this occurrence. You can react to a new occurrence before your next turn.")}>
          <fieldset className="roll-action-buttons" disabled={disabled || busy || !canReact}>
            <legend>{responses[plan.response]} when {plan.trigger} · expires at your next turn</legend>
            {(plan.response === "move" || plan.response === "dash") &&
              <label>Response speed <select name="mode">
                <option value="speed">Speed · {sheet.speed} ft</option>
                {sheet.specialSpeeds.map(rate => <option key={rate.mode} value={rate.mode}>{rate.mode} · {rate.feet} ft</option>)}
              </select></label>}
            {plan.response === "move" && <small>Check Opportunity Attacks before leaving reach. Track distance and terrain at the table.</small>}
            <label><input type="checkbox" required name="finished" /> This trigger just finished.</label>
            <button>Spend Reaction</button>
            <button type="reset">Ignore this occurrence</button>
          </fieldset>
        </form>
      ))}
      {message && <p role="status">{message}</p>}
    </section>
  );
}
