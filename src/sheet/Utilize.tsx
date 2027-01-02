import { useEffect, useState } from "react";
import { postJson } from "../api/client";
import { HearingCheck, SightCheck } from "./Weather";
import { useCheckEquipment } from "./CheckEquipment";
import { useCardTargets } from "./Targets";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { characterLabel, cleanName } from "./sheetUtils";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter?: EncounterState | null;
  tool: CharacterSheet["checkTools"][number];
  skill?: string;
  sound?: {checked: boolean; change: (checked: boolean) => void};
  sight?: {checked: boolean; change: (checked: boolean) => void};
  sheetEquipment?: ReturnType<typeof useCheckEquipment>;
  review: boolean;
  done?: () => void;
};

function wearerLabel(wearer: CharacterSheet, sheets: CharacterSheet[]) {
  return wearer.kind === TokenKind.ASSET ? `${wearer.name} (${wearer.id})` : characterLabel(wearer, sheets);
}

export function Utilize(props: Props) {
  const {sheet, tool, turnId} = props;
  const kit = sheet.equipment.find(i => i.slot === "carried" && i.quantity > 0 && i.itemType === "gear" &&
    (i.definitionId === tool.id || (!i.definitionId && i.id === tool.id)));
  const alchemy = tool.id === "alchemistsSupplies";
  const key = JSON.stringify([sheet.id, tool.id, turnId, sheet.fastHands, tool.requiresSample && kit?.id,
    alchemy && sheet.groundOil?.map(p => p.revision)]);
  return <TaskForm key={key} {...props} alchemy={alchemy} kit={kit?.id} />;
}

function TaskForm({sheet, sheets, encounter, tool, skill, sight, sound, sheetEquipment, review, done, turnId, playerKey, roomId, reload, disabled, alchemy, kit}:
  Props & {alchemy:boolean; kit?:string}) {
  const [selectedSkill, chooseSkill] = useState("");
  const [hearing, setHearing] = useState(false);
  const requiresHearing = sound?.checked ?? hearing;
  const [obscured, setObscured] = useState(false);
  const [index, choose] = useState(0);
  const [target, select] = useState("");
  const [subject, name] = useState("");
  const [detail, setDetail] = useState("");
  const [qualified, qualify] = useState(false);
  const work = tool.tasks[index]?.work;
  const [shared, setShared] = useState(false);
  const item = work?.sharedSet && shared ? "@shared" : kit;
  const quickEquipment = useCheckEquipment(sheet, !done ? undefined :
    tool.ability === "strength" ? "crowbar" : tool.ability === "wisdom" && selectedSkill === "survival" ? "map" : undefined, "Utilize");
  const equipment = sheetEquipment ?? quickEquipment;
  const [confirmed, confirm] = useState(false);
  useEffect(() => {
    confirm(false);
    qualify(false);
  }, [skill]);
  const [bonus, fast] = useState(false);
  const [busy, wait] = useState(false);
  const [status, show] = useState("");
  const squares = sheet.groundOil?.filter(p => !p.lit && !p.heavyRain && !p.strongWind) ?? [];
  const tinker = tool.id === "tinkersTools";
  const cobbler = tool.id === "cobblersTools";
  const makeup = tool.id === "disguiseKit";
  const thieves = tool.id === "thievesTools";
  const fixedSkill = work?.sleightChoices?.includes(detail);
  const taskSkill = fixedSkill ? "sleightOfHand" : (skill ?? selectedSkill);
  const needsWearer = cobbler || makeup;
  const unworn = cobbler && target === "@unworn";
  const candidates = sheets.filter(s => (s.kind === TokenKind.CHARACTER || (cobbler && s.tradeOpen != null)) &&
    (!cobbler || !s.footwear) &&
    (!work?.participant || s.id !== sheet.id));
  const chosen = candidates.find(s => s.id === target);
  const wearer = unworn ? target : needsWearer ? chosen?.id : undefined;
  const participant = work?.participant ? (target === "@table" ? target : chosen?.id) : undefined;
  function chooseCharacter(id:string) {
    select(id);
    resetConfirmation();
  }
  useCardTargets(candidates, chosen ? [chosen.id] : [], id => chooseCharacter(id === target ? "" : id),
    !!done && !unworn && (needsWearer || !!work?.participant) && !!item && !disabled && !busy && !!candidates.length);
  const fire = alchemy && index === 1;
  const patch = fire ? squares.find(p => p.id === target) : undefined;
  const actor = encounter?.participantStates.find(p => p.participantId === sheet.id);
  const resource = bonus ? "bonusAction" : "action";
  const available = !encounter || (encounter.status === "active" && encounter.currentParticipantId === sheet.id &&
    (actor?.resources.some(r => r.resource === resource && r.current > 0) ||
     actor?.allowances.some(g => g.resource === resource && (!g.allowedCategories.length || g.allowedCategories.includes("item")))));

  function resetConfirmation() {
    equipment.unconfirm();
    qualify(false);
    confirm(false);
  }

  const subjectLabel = work?.subject ?? (tinker ? "Public Tiny item name" : cobbler ? "Public footwear name" :
    fire ? "Public fire name" : "Public sample name");
  const missingDetail = !!work?.detail && !detail.trim();
  const missingRequirement = !!work?.requirement && !qualified;

  const perception = taskSkill === "perception" && tool.ability === "wisdom";
  async function submit(task: number) {
    wait(true);
    show("");
    try {
      const result = await postJson<{proposal?:object}>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/rolls/ability-check`,
        {playerKey, turnId, ability:tool.ability, tool:tool.id, task, difficultyClass:tool.tasks[task].dc,
          requiresHearing: requiresHearing || undefined,
          lightlyObscured: (perception && (sight?.checked ?? obscured)) || undefined,
          skill:taskSkill || undefined, bonus, confirmed, item:tool.requiresSample ? item : undefined,
          ...equipment.params, detail:work?.detail ? detail.trim() : participant, qualified:work?.requirement ? qualified : undefined,
          wearer, subject:tool.requiresSample && !patch ? subject.trim() : undefined, patch:patch?.id, revision:patch?.revision});
      show(result.proposal ? "Sent to the DM." : "");
      (sound?.change ?? setHearing)(false);
      if (perception) (sight?.change ?? setObscured)(false);
      equipment.reset();
      resetConfirmation();
      done?.();
    } catch {
      show(tool.requiresSample ? "Check the supplies, free hand, target and available action." :
        "Check the task, tool, target and available action.");
    } finally {
      wait(false);
      await reload();
    }
  }

  return <fieldset className="tool-tasks" disabled={disabled || busy}>
    <legend>{done && tool.name + " · "}Utilize · {bonus ? "Bonus Action" : "1 Action"}</legend>
    <small>Confirm with the DM that the tool is available, applies to the task and meets any special requirements.</small>
    {fixedSkill && <small>This task uses Sleight of Hand regardless of the ordinary check selection.</small>}
    {!fixedSkill && skill === undefined && <label>Applicable skill <select value={selectedSkill}
      onChange={e => { chooseSkill(e.target.value); setObscured(false); quickEquipment.reset(); resetConfirmation(); }}>
      <option value="">No skill</option>
      {sheet.skills.map(s => <option key={s.name} value={s.name} disabled={sheet.unaware && s.name === "perception"}>{cleanName(s.name)} · {cleanName(s.proficiency)}</option>)}
    </select></label>}
    {!sound && <HearingCheck sheet={sheet} checked={hearing} change={setHearing} />}
    {perception && !sight && <SightCheck sheet={sheet} checked={obscured} change={setObscured} />}
    {sheet.fastHands && <label><input type="checkbox" checked={bonus} onChange={e => { fast(e.target.checked); if (thieves) resetConfirmation(); }} />
      Fast Hands · Bonus Action</label>}
    {thieves && bonus && <small>{taskSkill === "sleightOfHand" ? "Fast Hands · Sleight of Hand" :
      "Fast Hands · Use an Object (Utilize). Select Sleight of Hand for the dedicated check."}</small>}
    {tool.requiresSample && <>
      {work?.sharedSet && <label><input type="checkbox" checked={shared}
        onChange={e => { setShared(e.target.checked); resetConfirmation(); }} />
        Use a shared {tool.name} provided at the table</label>}
      {!item && <small>Carry {tool.name}{work?.sharedSet ? " or confirm a shared set" : ""} to perform these tasks.</small>}
      {needsWearer && <label>Wearer <select value={wearer ?? ""} onChange={e => chooseCharacter(e.target.value)}>
        <option value="">Choose a wearer</option>
        {cobbler && <option value="@unworn">Unworn · Keep with the maker</option>}
        {candidates.map(s => <option key={s.id} value={s.id}>{wearerLabel(s, sheets)}</option>)}
      </select></label>}
      {tool.tasks.length > 1 && <label>{alchemy ? "Alchemy task" : "Tool task"} <select value={index} onChange={e => {
        choose(Number(e.target.value)); select(""); name(""); setDetail(""); resetConfirmation();
      }}>
        {tool.tasks.map((t,i) => <option key={i} value={i}>{t.description}</option>)}
      </select></label>}
      {work?.participant && <label>Participant <select value={participant ?? ""} onChange={e => chooseCharacter(e.target.value)}>
        <option value="">Choose a participant</option>
        <option value="@table">Identify privately to DM</option>
        {candidates.map(s => <option key={s.id} value={s.id}>{characterLabel(s, sheets)}</option>)}
      </select></label>}
      {fire && !!squares.length && <label>Fire target <select value={target}
        onChange={e => { select(e.target.value); confirm(false); }}>
        <option value="">Other fire</option>
        {squares.map(p => <option key={p.id} value={p.id}>Ground Oil · {p.location}</option>)}
      </select></label>}
      {!patch && <label>{subjectLabel}
        <input value={subject} maxLength={80} onChange={e => { name(e.target.value); resetConfirmation(); }} /></label>}
      {work?.detail && <label>{work.detail}
        {work.choices.length ? <select value={detail} onChange={e => { setDetail(e.target.value); resetConfirmation(); }}>
          <option value="">Choose one</option>
          {work.choices.map(choice => <option key={choice}>{choice}</option>)}
        </select> : <input value={detail} maxLength={80} onChange={e => { setDetail(e.target.value); resetConfirmation(); }} />}
      </label>}
      {work?.requirement && <label><input type="checkbox" checked={qualified} onChange={e => qualify(e.target.checked)} />
        {work.requirement}</label>}
      <small>{work ? work.guidance ?? "Describe the work publicly. The DM applies the result to the scene." :
        tinker ? "Success adds a Tiny item to Inventory for one minute. Agree on its function with the DM." :
        unworn ? "The pair grants no benefit until the DM assigns a wearer." :
        cobbler ? "Confirm the pair is worn and within reach. Only one modified pair per wearer." :
        tool.tasks[index]?.inquiry ? "Use a public name only. On success the DM tells you privately. Failure is inconclusive." :
        !fire ?
        "Success improves flavor only. It does not make unsafe food safe." : patch ?
        "Success lights this Oil square without immediate damage." : "The DM handles the fire on success."}</small>
      <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
        {tinker ? "Confirm available scrap, Tiny size, access, free hand and skill relevance." :
          work?.sharedSet ? "Confirm access to this game and set, free hand and skill relevance." :
          makeup ? "Confirm access to the wearer, reach, free hand, materials and skill relevance." :
          "Confirm access, free hand, materials and skill relevance."}</label>
    </>}
    {quickEquipment.control}
    <div className="tool-task-buttons">
      {tool.tasks.map((t, i) => (!tool.requiresSample || index === i) && <button type="button" key={i}
        disabled={!available || (sheet.unaware && (requiresHearing || taskSkill === "perception")) || equipment.invalid || missingDetail || missingRequirement || (needsWearer && !wearer) || (work?.participant && !participant) || (tool.requiresSample && (!item || !confirmed || (!patch && !subject.trim())))}
        onClick={() => submit(i)}>
        {review && "Send to DM · "}{t.description} · {cleanName(tool.ability)} DC {t.dc}
      </button>)}
    </div>
    {!tool.requiresSample && <small>The DM resolves the effects of each task.</small>}
    {status && <small role="status">{status}</small>}
  </fieldset>;
}

export function Footwear({sheet, pair, stored, playerKey, sheets, roomId, disabled, reload}:
  MarkContext & {sheet:CharacterSheet; stored?:boolean; pair:NonNullable<CharacterSheet["footwear"]>}) {
  const [target, select] = useState("");
  const [busy, wait] = useState(false);
  const [error, show] = useState("");
  const candidates = sheets.filter(s => !s.footwear);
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
    <legend>{stored ? "Unworn footwear" : "Modified footwear"} · {pair.name}</legend>
    <small>{stored ? "No benefit until worn." : "Advantage on the wearer’s next Dexterity (Acrobatics) check."}</small>
    {playerKey === "dm" && <>
      <label>New wearer <select value={recipient?.id ?? ""} onChange={e => select(e.target.value)}>
        <option value="">Choose a character</option>
        {candidates.map(s =>
          <option key={s.id} value={s.id}>{wearerLabel(s, sheets)}</option>)}
      </select></label>
      <button type="button" disabled={!recipient} onClick={() => recipient && change(recipient.id)}>
        {stored ? "Equip footwear" : "Transfer footwear"}</button>
      {!stored && <button type="button" onClick={() => change("@unworn")}>Take off footwear</button>}
      <button type="button" onClick={() => change()}>Remove modification</button>
    </>}
    {error && <small role="alert">{error}</small>}
  </fieldset>;
}
