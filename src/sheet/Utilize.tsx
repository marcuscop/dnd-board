import { useState } from "react";
import { postJson } from "../api/client";
import { useCardTargets } from "./Targets";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { cleanName } from "./sheetUtils";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter?: EncounterState | null;
  tool: CharacterSheet["checkTools"][number];
  skill?: string;
  review: boolean;
  done?: () => void;
};

export function Utilize(props: Props) {
  const {sheet, tool, turnId, skill} = props;
  const kit = sheet.equipment.find(i => i.slot === "carried" && i.quantity > 0 && i.itemType === "gear" &&
    (i.definitionId === tool.id || (!i.definitionId && i.id === tool.id)));
  const alchemy = tool.id === "alchemistsSupplies";
  const key = JSON.stringify([sheet.id, tool.id, turnId, skill, sheet.fastHands, tool.requiresSample && kit?.id,
    alchemy && sheet.groundOil?.map(p => p.revision)]);
  return <TaskForm key={key} {...props} alchemy={alchemy} kit={kit?.id} />;
}

function TaskForm({sheet, sheets, encounter, tool, skill, review, done, turnId, playerKey, roomId, reload, disabled, alchemy, kit}:
  Props & {alchemy:boolean; kit?:string}) {
  const [selectedSkill, chooseSkill] = useState("");
  const [index, choose] = useState(0);
  const [target, select] = useState("");
  const [subject, name] = useState("");
  const [confirmed, confirm] = useState(false);
  const [bonus, fast] = useState(false);
  const [busy, wait] = useState(false);
  const [status, show] = useState("");
  const squares = sheet.groundOil?.filter(p => !p.lit) ?? [];
  const tinker = tool.id === "tinkersTools";
  const cobbler = tool.id === "cobblersTools";
  const candidates = sheets.filter(s => s.kind === TokenKind.CHARACTER && !s.footwear);
  const wearer = cobbler ? candidates.find(s => s.id === target) : undefined;
  function chooseWearer(id:string) {
    select(id);
    confirm(false);
  }
  useCardTargets(candidates, wearer ? [wearer.id] : [], id => chooseWearer(id === target ? "" : id),
    !!done && cobbler && !!kit && !disabled && !busy && !!candidates.length);
  const fire = alchemy && index === 1;
  const patch = fire ? squares.find(p => p.id === target) : undefined;
  const actor = encounter?.participantStates.find(p => p.participantId === sheet.id);
  const resource = bonus ? "bonusAction" : "action";
  const available = !encounter || (encounter.status === "active" && encounter.currentParticipantId === sheet.id &&
    (actor?.resources.some(r => r.resource === resource && r.current > 0) ||
     actor?.allowances.some(g => g.resource === resource && (!g.allowedCategories.length || g.allowedCategories.includes("item")))));

  async function submit(task: number) {
    wait(true);
    show("");
    try {
      const result = await postJson<{proposal?:object}>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/rolls/ability-check`,
        {playerKey, turnId, ability:tool.ability, tool:tool.id, task, difficultyClass:tool.tasks[task].dc,
          skill:(skill ?? selectedSkill) || undefined, bonus, confirmed, item:tool.requiresSample ? kit : undefined,
          wearer:wearer?.id, subject:tool.requiresSample && !patch ? subject.trim() : undefined, patch:patch?.id, revision:patch?.revision});
      show(result.proposal ? "Sent to the DM." : "");
      confirm(false);
      done?.();
    } catch {
      show("Check the task, tool, target and available action.");
    } finally {
      wait(false);
      await reload();
    }
  }

  return <fieldset className="tool-tasks" disabled={disabled || busy}>
    <legend>{done && tool.name + " · "}Utilize · {bonus ? "Bonus Action" : "1 Action"}</legend>
    <small>Confirm with the DM that the tool is available, applies to the task and meets any special requirements.</small>
    {skill === undefined && <label>Applicable skill <select value={selectedSkill}
      onChange={e => { chooseSkill(e.target.value); confirm(false); }}>
      <option value="">No skill</option>
      {sheet.skills.map(s => <option key={s.name} value={s.name}>{cleanName(s.name)} · {cleanName(s.proficiency)}</option>)}
    </select></label>}
    {sheet.fastHands && <label><input type="checkbox" checked={bonus} onChange={e => fast(e.target.checked)} />
      Fast Hands · Bonus Action</label>}
    {tool.requiresSample && <>
      {!kit && <small>Carry {tool.name} to perform these tasks.</small>}
      {cobbler && <label>Wearer <select value={wearer?.id ?? ""} onChange={e => chooseWearer(e.target.value)}>
        <option value="">Choose a wearer</option>
        {candidates.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select></label>}
      {!cobbler && !tinker && <label>{alchemy ? "Alchemy task" : "Tool task"} <select value={index} onChange={e => {
        choose(Number(e.target.value)); select(""); name(""); confirm(false);
      }}>
        {tool.tasks.map((t,i) => <option key={i} value={i}>{t.description}</option>)}
      </select></label>}
      {fire && !!squares.length && <label>Fire target <select value={target}
        onChange={e => { select(e.target.value); confirm(false); }}>
        <option value="">Other fire</option>
        {squares.map(p => <option key={p.id} value={p.id}>Ground Oil · {p.location}</option>)}
      </select></label>}
      {!patch && <label>{tinker ? "Public Tiny item name" : cobbler ? "Public footwear name" : fire ? "Public fire name" : "Public sample name"}
        <input value={subject} maxLength={80} onChange={e => { name(e.target.value); confirm(false); }} /></label>}
      <small>{tinker ? "Success adds a Tiny item to Inventory for one minute. Agree on its function with the DM." :
        cobbler ? "Confirm the pair is worn and within reach. Only one modified pair per wearer." : !fire ? (tool.id === "cooksUtensils" && index === 0 ?
        "Success improves flavor only. It does not make unsafe food safe." :
        "Use a public name only. On success the DM tells you what you learn.") : patch ?
        "Success lights this Oil square without immediate damage." : "The DM handles the fire on success."}</small>
      <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
        {tinker ? "Confirm available scrap, Tiny size, access, free hand and skill relevance." :
          "Confirm access, free hand, materials and skill relevance."}</label>
    </>}
    <div className="tool-task-buttons">
      {tool.tasks.map((t, i) => (!tool.requiresSample || index === i) && <button type="button" key={i}
        disabled={!available || (cobbler && !wearer) || (tool.requiresSample && (!kit || !confirmed || (!patch && !subject.trim())))}
        onClick={() => submit(i)}>
        {review && "Send to DM · "}{t.description} · {cleanName(tool.ability)} DC {t.dc}
      </button>)}
    </div>
    {!tool.requiresSample && <small>The DM resolves the effects of each task.</small>}
    {status && <small role="status">{status}</small>}
  </fieldset>;
}

export function Footwear({sheet, pair, playerKey, sheets, roomId, disabled, reload}:
  MarkContext & {sheet:CharacterSheet; pair:NonNullable<CharacterSheet["footwear"]>}) {
  const [target, select] = useState("");
  const [busy, wait] = useState(false);
  const [error, show] = useState("");
  const candidates = sheets.filter(s => s.kind === TokenKind.CHARACTER && !s.footwear);
  const recipient = candidates.find(s => s.id === target);
  async function change(wearer?:string) {
    wait(true);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/footwear`,
        {playerKey, revision:pair.revision, wearer});
    } catch {
      show("Check the current wearer and finish pending decisions.");
    } finally {
      await reload();
      wait(false);
    }
  }
  return <fieldset disabled={disabled || busy}>
    <legend>Modified footwear · {pair.name}</legend>
    <small>Advantage on the wearer’s next Dexterity (Acrobatics) check.</small>
    {playerKey === "dm" && <>
      <label>New wearer <select value={recipient?.id ?? ""} onChange={e => select(e.target.value)}>
        <option value="">Choose a character</option>
        {candidates.map(s =>
          <option key={s.id} value={s.id}>{s.name}</option>)}
      </select></label>
      <button type="button" disabled={!recipient} onClick={() => recipient && change(recipient.id)}>Transfer footwear</button>
      <button type="button" onClick={() => change()}>Remove modification</button>
    </>}
    {error && <small role="alert">{error}</small>}
  </fieldset>;
}
