import type { ResolutionInterceptorPrompt } from "../types";

type ResolutionPromptPanelProps = {
  isDm: boolean;
  prompts: ResolutionInterceptorPrompt[];
  onRespond: (prompt: ResolutionInterceptorPrompt, use: boolean, choice?: string) => void;
};

export function ResolutionPromptPanel({ isDm, prompts, onRespond }: ResolutionPromptPanelProps) {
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
                <button key={option.id} onClick={() => onRespond(prompt, true, option.id)}>{option.label}</button>
              )) : (
                <>
                  {prompt.interruptSlots ? prompt.interruptSlots.map(slot => (
                    <button key={slot.id} onClick={() => onRespond(prompt, true, slot.id)}>
                      {prompt.useLabel} · {slot.pact && "Pact Magic · "}Level {slot.level} · DC {slot.dc}
                    </button>
                  )) : prompt.interceptorType === "rerollSavingThrow" && prompt.pendingRoll.dice.length === 2
                    ? prompt.pendingRoll.dice.map((face, index) => (
                      <button key={index} onClick={() => onRespond(prompt, true, String(index))}>
                        Reroll die {index + 1} · {face}
                      </button>
                    ))
                    : <button onClick={() => onRespond(prompt, true)}>{prompt.useLabel}</button>}
                  <button onClick={() => onRespond(prompt, false)}>{prompt.declineLabel}</button>
                </>
              )}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
