import { useState } from "react";
import type { ResolutionInterceptorPrompt } from "../types";

type ResolutionPromptPanelProps = {
  isDm: boolean;
  prompts: ResolutionInterceptorPrompt[];
  reload: () => Promise<void>;
  onRespond: (prompt: ResolutionInterceptorPrompt, use: boolean, choice?: string) => Promise<boolean>;
};

export function ResolutionPromptPanel({ isDm, prompts, reload, onRespond }: ResolutionPromptPanelProps) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string>();
  const respond = async (prompt: ResolutionInterceptorPrompt, use: boolean, choice?: string) => {
    setBusy(true);
    setFailed(undefined);
    const ok = await onRespond(prompt, use, choice);
    if (!ok) setFailed(prompt.id);
    // Show failures immediately. Board clients need a fresh snapshot before retrying.
    await reload();
    setBusy(false);
  };
  if (prompts.length === 0) return null;

  return (
    <section className="sheet-panel resolution-prompt-panel">
      <div className="panel-title-row">
        <h2>Interruptions</h2>
        <span>{prompts.length}</span>
      </div>
      <div className="resolution-prompt-list">
        {prompts.map((prompt) => (
          <article className="resolution-prompt-card" key={prompt.id}>
            <div>
              <strong>{prompt.label}</strong>
              <span>{prompt.ownerName}{isDm ? " · DM override available" : ""}</span>
              <p>{prompt.description}</p>
              {prompt.trigger === "beforeD20TestFinalizes" && prompt.pendingRoll.sheetId === prompt.ownerSheetId &&
                prompt.pendingRoll.dice.length > 0 && (
                  <strong>
                    d20 · {prompt.pendingRoll.dice.join(", ")}
                    {prompt.pendingRoll.die === "2d20kh1" ? " · Advantage" :
                      prompt.pendingRoll.die === "2d20kl1" ? " · Disadvantage" : ""}
                    {" · Total "}{prompt.pendingRoll.total}
                  </strong>
                )}
              {!prompt.choiceOptions && prompt.interaction?.activation === "reaction" && (
                <small>
                  {prompt.interruptSlots
                    ? "Uses 1 Reaction. A successful save still costs a slot. You keep the slot if your response is countered or a feature preserves it."
                    : "Uses 1 Reaction. Declining keeps it available."}
                </small>
              )}
            </div>
            <div className="resolution-prompt-actions">
              {prompt.choiceOptions ? prompt.choiceOptions.map((option) => (
                <button disabled={busy} key={option.id} onClick={() => respond(prompt, true, option.id)}>{option.label}</button>
              )) : (
                <>
                  {prompt.interruptSlots ? prompt.interruptSlots.map(slot => (
                    <button disabled={busy} key={slot.id} onClick={() => respond(prompt, true, slot.id)}>
                      {prompt.useLabel} · {slot.pact && "Pact Magic · "}Level {slot.level} · DC {slot.dc}
                    </button>
                  )) : prompt.interceptorType === "rerollSavingThrow" && prompt.pendingRoll.dice.length === 2
                    ? prompt.pendingRoll.dice.map((face, index) => (
                      <button disabled={busy} key={index} onClick={() => respond(prompt, true, String(index))}>
                        Reroll die {index + 1} · {face}
                      </button>
                    ))
                    : <button disabled={busy} onClick={() => respond(prompt, true)}>{prompt.useLabel}</button>}
                  <button disabled={busy} onClick={() => respond(prompt, false)}>{prompt.declineLabel}</button>
                </>
              )}
            </div>
            {failed === prompt.id && <small role="alert">Couldn’t confirm your response. Check the choice and try again.</small>}
          </article>
        ))}
      </div>
    </section>
  );
}
