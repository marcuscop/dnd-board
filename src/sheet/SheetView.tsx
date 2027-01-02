import { Influence } from "./Influence";
import { Hiding } from "./Hiding";
import { AttackSight, CoverChoice, CoverGuide, sightRuling } from "./AttackSight";
import { StepWind } from "./StepWind";
import { useCheckEquipment } from "./CheckEquipment";
import { Footwear, Utilize } from "./Utilize";
import { Tinderbox } from "./Tinderbox";
import { Lighting, devices, pattern } from "./Lighting";
import { PourOil, GroundOil } from "./GroundOil";
import { Flask, thrownGear, type Gear } from "./Flask";
import { Coating, coatingLabel } from "./Coating";
import { Burning } from "./Burning";
import { DailySupplies } from "./DailySupplies";
import { ThinIceSettings } from "./ThinIceSettings";
import { LoadControl } from "./LoadControl";
import { Weather, HearingCheck, SightCheck, useSight } from "./Weather";
import { IcePosition } from "./IcePosition";
import { Temperature } from "./Temperature";
import { WaterExposure } from "./WaterExposure";
import { Breathing, breathLabel } from "./Breathing";
import { RidingControl, DirectMount } from "./RidingControl";
import { descentLabel, FallControl } from "./FallControl";
import { RepeatedAttack } from "./RepeatedAttack";
import type { ResolvedCard } from "./sheetUtils";
import { CardTargets, RegisterTargets, type CardSelection } from "./Targets";
import { ConjuredWeapon, missingPreparation } from "./ConjuredWeapon";
import { FirstAid } from "./FirstAid";
import { HelpControl } from "./HelpControl";
import { DartVolley, ManualDartHint } from "./DartVolley";
import { openQuickAction, QuickBar, timedCastDetail } from "./QuickBar";
import { ActionReview } from "./ActionReview";
import type { ActionPolicy, Proposal } from "../types";
import { HoldSpell, ReleaseSpell } from "./HeldSpell";
import { ReadyControl, canTakeAction } from "./ReadyControl";
import { MovementControl } from "./MovementControl";
import { DefenseControl, DefenseHint } from "./DefenseControl";
import { DodgeControl } from "./DodgeControl";
import { NpcInitiative } from "./NpcInitiative";
import { Trade } from "./Trade";
import { Inventory } from "./Inventory";
import { CampaignHistory, HitPointCorrection } from "./CampaignHistory";
import { Fragment, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { MutableRefObject } from "react";
import { AbilityRollType, RollResolutionMode, SheetSectionType, TokenKind } from "../types";
import type {
  AbilityCheckRequest,
  AbilityType,
  CharacterBuilderDraft,
  CharacterSheet,
  ConditionType,
  DamageType,
  DiceType,
  EncounterState,
  EquipmentSlot,
  ProgressionChoice,
  RestGrantPrompt,
  ResourceId,
  RollAction,
  RollLogEntry,
  RollPayload,
  Token
} from "../types";
import { ABILITY_SCORE_OPTIONS, SAME_ABILITY_VALUE } from "../character/abilityOptions";
import { CharacterBuilderPanel, shouldShowCharacterBuilder } from "../builder/CharacterBuilderPanel";
import { AdHocDiceRoller } from "./AdHocDiceRoller";
import { EncounterControls } from "./EncounterControls";
import { AwardInspiration } from "./InspirationPanel";
import { CircumstanceControl, QueuedRuling } from "./Circumstance";
import { SustainedArea } from "./SustainedArea";
import { ProtectionCast, ProtectionStatus, TemporaryChoice } from "./Protection";
import { WeaponBond } from "./WeaponBond";
import { ResourceExchange } from "./ResourceExchange";
import { TableCasting } from "./TableCasting";
import { MarkControl, type MarkContext } from "./MarkControl";
import { UnarmedActions } from "./UnarmedActions";
import { ArmorPreference, SavePreference } from "./SaveChoicePanel";
import { RestGrantPromptPanel } from "./RestGrantPromptPanel";
import { JourneySettings } from "./JourneySettings";
import { TimeSettings } from "./TimeSettings";
import { RestSettings, SheetCharges } from "./Charges";
import type { ShortRests } from "../types";
import { RestControls } from "./RestControls";
import type { RestReport } from "./RestControls";
import { InlineRolls, isTargetableRoll, RollCard, RollLogRow } from "./Rolls";
import {
  canRollSheet,
  cardResolvedRolls,
  characterLabel,
  cleanName,
  equipmentSlotOptions,
  formatHp,
  formatPlayerName,
  formatSigned,
  hasDamageDefenses,
  hasPurseCoins,
  rollMatchesSource,
  rollMatchesSourceAction,
  shortAbilityName
} from "./sheetUtils";

type ConnectionState = "connecting" | "connected" | "disconnected";

const CONDITION_OPTIONS: ConditionType[] = [
  "bane",
  "banished",
  "barkskin",
  "blinded",
  "bladeWard",
  "blessed",
  "blurred",
  "calmEmotionsImmunity",
  "calmEmotionsIndifferent",
  "charmed",
  "commandApproach",
  "commandDrop",
  "commandFlee",
  "commandGrovel",
  "commandHalt",
  "darkvision",
  "dead",
  "deafened",
  "enhanceAbilityCharisma",
  "enhanceAbilityDexterity",
  "enhanceAbilityIntelligence",
  "enhanceAbilityStrength",
  "enhanceAbilityWisdom",
  "enlarged",
  "expeditiousRetreat",
  "faerieFire",
  "featherFall",
  "fullCover",
  "flying",
  "frightened",
  "grappled",
  "guidance",
  "halfCover",
  "hasted",
  "heavilyObscured",
  "heroism",
  "incapacitated",
  "invisible",
  "jump",
  "levitating",
  "longstrider",
  "mageArmor",
  "paralyzed",
  "petrified",
  "phantasmalKiller",
  "passWithoutTrace",
  "poisoned",
  "prone",
  "protectionFromPoison",
  "rayOfEnfeeblement",
  "reduced",
  "resistantAcid",
  "resistantBludgeoning",
  "resistantCold",
  "resistantFire",
  "resistantForce",
  "resistantLightning",
  "resistantNecrotic",
  "resistantPiercing",
  "resistantPoison",
  "resistantPsychic",
  "resistantRadiant",
  "resistantSlashing",
  "resistantThunder",
  "resistanceAcid",
  "resistanceBludgeoning",
  "resistanceCold",
  "resistanceFire",
  "resistanceForce",
  "resistanceLightning",
  "resistanceNecrotic",
  "resistancePiercing",
  "resistancePoison",
  "resistancePsychic",
  "resistanceRadiant",
  "resistanceSlashing",
  "resistanceThunder",
  "restrained",
  "shielded",
  "shieldOfFaith",
  "shillelagh",
  "slowed",
  "stable",
  "stunned",
  "synapticStatic",
  "threeQuartersCover",
  "unconscious",
  "seeInvisibility",
  "wardingBond",
  "zoneOfTruth"
];
export type DamageDefenseType = "resistance" | "vulnerability" | "immunity";
const DAMAGE_TYPE_OPTIONS: DamageType[] = [
  "acid",
  "bludgeoning",
  "cold",
  "fire",
  "force",
  "lightning",
  "necrotic",
  "piercing",
  "poison",
  "psychic",
  "radiant",
  "slashing",
  "thunder"
];

type SheetContext = MarkContext & { reviewPending: boolean; reportingBlocked: boolean; encounter: EncounterState | null; loadingTurn: boolean; readyReview: boolean; targetedReview: boolean; pendingProposal: boolean };

export type SheetViewProps = {
  thinIce?: import("../types").ThinIce;
  shortRests?: ShortRests;
  onUpdateSheetLevel: (sheet: CharacterSheet, delta: 1 | -1) => void;
  lastReview: string | null;
  actionPolicy: ActionPolicy;
  proposals: Proposal[];
  connection: ConnectionState;
  encounter: EncounterState | null;
  expandedSheetId: string | null;
  isDm: boolean;
  onReloadSheets: () => Promise<void>;
  onCreateCharacter: (draft: CharacterBuilderDraft) => Promise<void>;
  onExpand: (sheetId: string | null) => void;
  onEncounterChange: (encounter: EncounterState | null) => void;
  onClearSheetRolls: (sheet: CharacterSheet) => void;
  onRollAbilityCheck: (sheet: CharacterSheet, check: AbilityCheckRequest) => void;
  onRollAttack: (sheet: CharacterSheet, attackId: string, weaponOption?: string) => void;
  onRollDamage: (sheet: CharacterSheet, attackId: string, weaponOption?: string) => void;
  onRollResourceAction: (sheet: CharacterSheet, abilityId: string, actionId: string) => void;
  onRollSavingThrow: (sheet: CharacterSheet, ability: string, difficultyClass?: number) => void;
  onRollDeathSavingThrow: (sheet: CharacterSheet) => void;
  onRollSpellAttack: (sheet: CharacterSheet, spellId: string, spellSlotLevel?: number) => void;
  onRollSpellDamage: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number, instanceIndex?: number, choiceIndex?: number) => void;
  onRollBoundWeaponSpell: (sheet: CharacterSheet, spellId: string, effectIndex: number, equipmentInstanceId: string, choiceIndex?: number) => void;
  onRollSpellHealing: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number) => void;
  onRollSpellTemporaryHitPoints: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number) => void;
  onRollSpellEffect: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number, choiceIndex?: number, equipmentInstanceId?: string) => void;
  onRollAdHocDice: (dice: DiceType, count: number) => Promise<RollPayload | null>;
  onRestSheets: (rest: "short" | "long", report: RestReport) => Promise<boolean>;
  onUpdateProgressionChoice: (sheet: CharacterSheet, choiceId: string, values: string[]) => void;
  onUpdateCondition: (sheet: CharacterSheet, condition: ConditionType, active: boolean) => void;
  onRemoveOngoingEffect: (sheet: CharacterSheet, resolutionSeed: number, effectNodePath: number[]) => void;
  onUpdateExhaustion: (sheet: CharacterSheet, level: number) => void;
  onUpdateDamageDefense: (sheet: CharacterSheet, defense: DamageDefenseType, damageType: DamageType, active: boolean) => void;
  onUpdateEquipmentSlot: (sheet: CharacterSheet, itemId: string, slot: EquipmentSlot) => void;
  onUpdateResource: (sheet: CharacterSheet, resourceId: string, currentUses: number) => void;
  onPrepareProactiveResource: (sheet: CharacterSheet, resource: ResourceId, prepared: boolean) => void;
  onRespondToRestGrantPrompt: (prompt: RestGrantPrompt, targetSheetIds: string[]) => void;
  playerKey: string;
  roomId: string;
  rollHeld: boolean;
  inspirationPending: boolean;
  restPrompts: RestGrantPrompt[];
  preparedProactiveResources: Record<string, ResourceId>;
  rollHistory: RollLogEntry[];
  rolls: RollPayload[];
  sheets: CharacterSheet[];
  sheetStatus: "idle" | "loading" | "error";
  tokens: Token[];
};

function readClearedRolls(key: string): Set<string> {
  try {
    return new Set(JSON.parse(sessionStorage.getItem(key) ?? "[]"));
  } catch {
    return new Set();
  }
}

export function SheetView({ thinIce, shortRests, lastReview, actionPolicy, proposals, connection, encounter, expandedSheetId, isDm, onReloadSheets, onCreateCharacter, onClearSheetRolls, onExpand, onEncounterChange, onRollAbilityCheck, onRollAttack, onRollDamage, onRollResourceAction, onRollSavingThrow, onRollDeathSavingThrow, onRollSpellAttack, onRollSpellDamage, onRollBoundWeaponSpell, onRollSpellHealing, onRollSpellTemporaryHitPoints, onRollSpellEffect, onRollAdHocDice, onRestSheets, onUpdateProgressionChoice, onUpdateCondition, onRemoveOngoingEffect, onUpdateExhaustion, onUpdateDamageDefense, onUpdateEquipmentSlot, onUpdateSheetLevel, onUpdateResource, onPrepareProactiveResource, onRespondToRestGrantPrompt, playerKey, roomId, rollHeld, restPrompts, inspirationPending, preparedProactiveResources, rollHistory, rolls, sheets, sheetStatus, tokens }: SheetViewProps) {
  const offers = sheets.filter(s => s.temporaryOffer != null);
  const pendingDecision = rollHeld || offers.length > 0;
  const [refreshSlot, setRefreshSlot] = useState<HTMLDivElement | null>(null);
  const [history, showHistory] = useState(false);
  const [activitySize, sizeActivity] = useState<"collapsed" | "normal" | "expanded">("normal");
  const collapsed = activitySize === "collapsed";
  const panel = useRef<HTMLDivElement>(null);
  const followKey = JSON.stringify(["follow-activity", roomId, playerKey]);
  const [follow, setFollow] = useState(false);
  useEffect(() => {
    try { setFollow(localStorage.getItem(followKey) === "true"); }
    catch { setFollow(false); }
  }, [followKey]);
  function changeFollow(enabled: boolean) {
    setFollow(enabled);
    try { localStorage.setItem(followKey, String(enabled)); } catch { /* Session only */ }
  }
  function selectActivity(next: boolean) {
    showHistory(next);
    if (collapsed) sizeActivity("normal");
  }
  const lastRoll = rollHistory[rollHistory.length - 1]?.id;
  useLayoutEffect(() => {
    if (follow && !collapsed && panel.current) panel.current.scrollTop = panel.current.scrollHeight;
  }, [follow, history, activitySize, collapsed, history ? undefined : lastRoll]);
  const [dock, setDock] = useState<HTMLDivElement | null>(null);
  const quickBar = (sheet: CharacterSheet) => !rollHeld && canRollSheet(sheet, playerKey, isDm) && (
    <QuickBar dock={dock} inline={!expandedSheetId} key={roomId + sheet.id} roomId={roomId} playerKey={playerKey} sheet={sheet} sheets={sheets}
      loadingTurn={connection === "connecting"} turnId={encounter?.turnId} encounter={encounter} policy={actionPolicy}
      disabled={pendingDecision || proposals.some(p => p.actor === sheet.id)} reload={onReloadSheets}
      onOpenSheet={() => onExpand(sheet.id)} />
  );
  const expandedSheet = expandedSheetId ? sheets.find((sheet) => sheet.id === expandedSheetId) : null;
  const partySheets = useMemo(() => sheets.filter((sheet) => sheet.kind === TokenKind.CHARACTER), [sheets]);
  const otherSheets = useMemo(() => sheets.filter((sheet) => sheet.kind !== TokenKind.CHARACTER), [sheets]);
  const interaction = (npc: CharacterSheet) => (
    <Trade npc={npc} party={partySheets} roomId={roomId} playerKey={playerKey} isDm={isDm}
      inEncounter={!!encounter} reload={onReloadSheets} onExpand={onExpand} />
  );
  const [selection, setSelection] = useState<CardSelection>();
  const [encounterChoice, setEncounterChoice] = useState<CardSelection>();
  const choosing = !!(encounterChoice || selection?.eligible.length);
  const [menu, setMenu] = useState<"settings" | "builder">();
  const showCharacterBuilder = shouldShowCharacterBuilder(isDm, playerKey, partySheets);
  const [draggingRollId, setDraggingRollId] = useState<string | null>(null);
  const preserveDraggingRollRef = useRef(false);
  const [dropTargetSheetId, setDropTargetSheetId] = useState<string | null>(null);
  const storageKey = JSON.stringify(["cleared-rolls", roomId, playerKey]);
  const [clearedCardRollIds, setClearedCardRollIds] = useState(() => readClearedRolls(storageKey));
  useEffect(() => setClearedCardRollIds(readClearedRolls(storageKey)), [storageKey]);
  const draggingRoll = useMemo(() => rolls.find((roll) => roll.id === draggingRollId), [draggingRollId, rolls]);
  const canDropRoll = isDm && isTargetableRoll(draggingRoll);

  const [reviewDrops, setReviewDrops] = useState(false);
  const distanceDialog = useRef<HTMLDialogElement>(null);
  const [distanceChoice, setDistanceChoice] = useState<{
    rollId: string;
    target: CharacterSheet;
    preserveRoll: boolean;
    askDistance: boolean;
    reachFeet?: number;
    attack: boolean;
    actor?: string;
  } | null>(null);

  const applyRollToSheet = useCallback(
    async (rollId: string, target: CharacterSheet, preserveRoll = false, withinFiveFeet?: boolean, sees?: boolean, targetSight?: string, cover?: string, nearbyEnemy?: string) => {
      setDraggingRollId(null);
      preserveDraggingRollRef.current = false;
      setDropTargetSheetId(null);
      const roll = rolls.find((candidate) => candidate.id === rollId);
      if (!isDm || !isTargetableRoll(roll)) return;
      const askDistance = !!target.attackNeedsDistance || roll?.resolution !== RollResolutionMode.ATTACK_VS_ARMOR_CLASS;
      if (withinFiveFeet === undefined && (reviewDrops || (roll?.containsAttack && (target.dodging || askDistance)))) {
        const reachFeet = roll?.resolution === RollResolutionMode.ATTACK_VS_ARMOR_CLASS ? roll.reachFeet : undefined;
        setDistanceChoice({ rollId, target, preserveRoll, askDistance, reachFeet, attack: !!roll?.containsAttack, actor: roll?.sheetId });
        distanceDialog.current?.showModal();
        return;
      }
      try {
        const params = new URLSearchParams({ playerKey, targetSheetId: target.id, preserveRoll: String(preserveRoll) });
        if (nearbyEnemy) params.set("nearbyEnemy", nearbyEnemy);
        if (cover) params.set("cover", cover);
        if (targetSight) params.set("targetSight", targetSight);
        if (sees !== undefined) params.set("defenderSeesAttacker", String(sees));
        if (withinFiveFeet !== undefined && askDistance) params.set("withinFiveFeet", String(withinFiveFeet));
        const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/rolls/${encodeURIComponent(rollId)}/resolve?${params}`, {
          method: "POST"
        });
        if (!response.ok) {
          throw new Error(await response.text());
        }
        await onReloadSheets();
      } catch (error) {
        console.error(error);
      }
    },
    [isDm, onReloadSheets, playerKey, rolls, roomId, reviewDrops]
  );

  function chooseDistance(withinFiveFeet: boolean, sees?: boolean, targetSight?: string, cover?: string, nearbyEnemy?: string) {
    distanceDialog.current?.close();
    if (!distanceChoice) return;
    const { rollId, target, preserveRoll } = distanceChoice;
    void applyRollToSheet(rollId, target, preserveRoll, withinFiveFeet, sees, targetSight, cover, nearbyEnemy);
  }

  useEffect(() => {
    const handleShiftRollDrop = (event: Event) => {
      const detail = (event as CustomEvent<{ rollId?: string; targetSheetId?: string }>).detail;
      if (!detail?.rollId || !detail.targetSheetId) return;
      const target = sheets.find((sheet) => sheet.id === detail.targetSheetId);
      if (!target) return;
      void applyRollToSheet(detail.rollId, target, true);
    };
    window.addEventListener("roll-card-shift-drop", handleShiftRollDrop);
    return () => window.removeEventListener("roll-card-shift-drop", handleShiftRollDrop);
  }, [applyRollToSheet, sheets]);
  const clearRollsForSheet = useCallback(
    (sheet: CharacterSheet) => {
      if (sheet.kind === TokenKind.ASSET) {
        onClearSheetRolls(sheet);
        return;
      }
      const ids = rollHistory.filter(entry => entry.resolution &&
        (entry.roll.tokenId === sheet.tokenId || clearedCardRollIds.has(entry.id))).map(entry => entry.id);
      setClearedCardRollIds(new Set(ids));
      try {
        sessionStorage.setItem(storageKey, JSON.stringify(ids));
      } catch {
        // Clearing still works in memory when browser storage is unavailable.
      }
      onClearSheetRolls(sheet);
    },
    [onClearSheetRolls, rollHistory, clearedCardRollIds, storageKey]
  );

  const header = (
    <header className="sheet-header" aria-hidden={!!expandedSheet} inert={!!expandedSheet || choosing}>
      <div>
        <h1>Character Sheets</h1>
        <p className="status">{connection} · You are {formatPlayerName(playerKey, tokens)}</p>
      </div>
      <RestControls key={shortRests?.timing?.revision} isDm={isDm} rests={shortRests} sheets={partySheets} disabled={pendingDecision || encounter !== null || restPrompts.length > 0} onRest={onRestSheets} />
      <div className="sheet-tools">
        <AdHocDiceRoller onRoll={onRollAdHocDice} />
        <button className="sheet-settings" aria-label="Settings" title="Settings"
          aria-haspopup="dialog" onClick={() => setMenu("settings")}>
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
            <path strokeLinejoin="round" d="M10 2h4l.7 2.7 2 .9 2.5-1.2 2.1 3.4-2 2.1v4.2l2 2.1-2.1 3.4-2.5-1.2-2 .9L14 22h-4l-.7-2.7-2-.9-2.5 1.2-2.1-3.4 2-2.1V9.9l-2-2.1 2.1-3.4 2.5 1.2 2-.9Z"/>
            <circle cx="12" cy="12" r="3.5"/>
          </svg>
        </button>
      </div>
      <RegisterTargets.Provider value={setEncounterChoice}>
      <EncounterControls traveling={!!shortRests?.timing?.stage} dock={dock} encounter={encounter} inspirationPending={inspirationPending}
        isDm={isDm} onEncounterChange={onEncounterChange} playerKey={playerKey}
        roomId={roomId} sheets={sheets} tokens={tokens} />
      </RegisterTargets.Provider>
    </header>
  );
  return (
    <main className="sheet-shell" data-choosing={choosing || undefined}>
      {menu && <Popup key={menu} label={menu === "builder" ? "Add new character" : "Settings"}
        className={"sheet-menu " + menu} close={() => setMenu(undefined)}>
        <header>
          <h2>{menu === "builder" ? "Add new character" : "Settings"}</h2>
          <button aria-label="Close settings" onClick={() => setMenu(undefined)}>×</button>
        </header>
        {menu === "builder" && showCharacterBuilder ?
          <CharacterBuilderPanel isDm={isDm} onCreateCharacter={async draft => {
            await onCreateCharacter(draft);
            setMenu(undefined);
          }} playerKey={playerKey} roomId={roomId} sheets={partySheets} /> :
          <>
            {showCharacterBuilder && <button className="new-character" onClick={() => setMenu("builder")}>Add new character</button>}
            <label className="settings-section activity-follow">
              <input type="checkbox" checked={follow} onChange={e => changeFollow(e.target.checked)} />
              Auto-scroll Logs and History
            </label>
            {shortRests?.timing && <TimeSettings timing={shortRests.timing} roomId={roomId} isDm={isDm}
              playerKey={playerKey} reload={onReloadSheets} disabled={pendingDecision || !!encounter || !!restPrompts.length} />}
            {shortRests?.timing && <JourneySettings timing={shortRests.timing} sheets={partySheets}
              roomId={roomId} playerKey={playerKey} isDm={isDm} reload={onReloadSheets}
              disabled={pendingDecision || !!encounter || !!restPrompts.length || !!proposals.length || !!shortRests.timing.interruptions} />}
            {isDm && thinIce && <ThinIceSettings state={thinIce} sheets={partySheets} roomId={roomId}
              playerKey={playerKey} reload={onReloadSheets} disabled={pendingDecision || !!proposals.length || !!restPrompts.length} />}
            {isDm && shortRests && <RestSettings rests={shortRests} roomId={roomId}
              playerKey={playerKey} reload={onReloadSheets} />}
            {isDm && <details className="settings-section">
              <summary>Action review</summary>
              <label><input type="checkbox" checked={reviewDrops} onChange={e => setReviewDrops(e.target.checked)} />
                Ask about sight on attack drops, nearby enemies and cover this session</label>
              <ActionReview settings lastReview={null} roomId={roomId} playerKey={playerKey} isDm
              sheets={sheets} policy={actionPolicy} proposals={[]} reload={onReloadSheets} />
            </details>}
            {isDm && partySheets.length > 0 && <details className="settings-section">
              <summary>Character levels</summary>
              {partySheets.map(sheet => <div key={sheet.id} className="settings-level">
                <strong>{sheet.name}</strong>
                <LevelStepper sheet={sheet} onUpdateSheetLevel={onUpdateSheetLevel} />
              </div>)}
            </details>}
          </>}
      </Popup>}
      <dialog ref={distanceDialog} className="attack-distance" aria-labelledby="attack-distance-title"
        onClose={() => setDistanceChoice(null)}>
        {reviewDrops && distanceChoice ? <form onSubmit={e => {
          e.preventDefault();
          const data = new FormData(e.currentTarget);
          const ruling = sightRuling(data);
          chooseDistance(data.get("close") === "yes", ruling.defenderSeesAttacker, ruling.targetSight, ruling.cover, ruling.nearbyEnemy);
        }}>
          <h2 id="attack-distance-title">{distanceChoice.attack ? "Attack against " : "Effect on "}{distanceChoice.target.name}</h2>
          {distanceChoice.attack ? <AttackSight required enemies={sheets.filter(s => s.id !== distanceChoice.actor)} dodge={!!distanceChoice.target.dodging} /> : <><CoverGuide /><CoverChoice /></>}
          {distanceChoice.attack && distanceChoice.askDistance && <label>Within 5 feet?
            <select required name="close" defaultValue=""><option value="">Choose</option>
              <option value="yes">Yes</option><option value="no" disabled={distanceChoice.reachFeet === 5}>No</option></select></label>}
          <div className="roll-action-buttons">
            <button type="submit">{distanceChoice.attack ? "Resolve attack" : "Resolve effect"}</button>
            <button type="button" onClick={() => distanceDialog.current?.close()}>Cancel</button>
          </div>
        </form> : distanceChoice?.target.dodging ? <>
          <h2 id="attack-distance-title">Can {distanceChoice.target.name} see the attacker?</h2>
          <p>Judge sight at the time of the attack, including darkness, conditions and special senses.
            Dodge gives a visible attacker Disadvantage. An unseen attacker gains Advantage.</p>
          {(distanceChoice.askDistance ? (distanceChoice.reachFeet === 5 ? [true] : [true, false]) : [false]).map(close => (
            <div key={String(close)} className="roll-action-buttons" role="group"
              aria-label={distanceChoice.askDistance ? (close ? "Within 5 feet" : "Farther away") : "Sight"}>
              {distanceChoice.askDistance && <span>{close ? "Within 5 feet" : "Farther away"}</span>}
              <button onClick={() => chooseDistance(close, true)}>Yes, visible</button>
              <button onClick={() => chooseDistance(close, false)}>No, unseen</button>
            </div>
          ))}
          <button onClick={() => distanceDialog.current?.close()}>Cancel</button>
        </> : <>
          <h2 id="attack-distance-title">Is the attacker within 5 feet of {distanceChoice?.target.name}?</h2>
          {distanceChoice?.reachFeet && <p>Check this attack’s {distanceChoice.reachFeet} ft reach before assigning it.</p>}
          <p>Against a Prone target, attacks have Advantage within 5 feet and Disadvantage farther away.
            The attack still has to hit. Hits against a Paralyzed or Unconscious target become critical within 5 feet.</p>
          <div className="roll-action-buttons">
            <button onClick={() => chooseDistance(true)}>Within 5 feet</button>
            <button disabled={distanceChoice?.reachFeet === 5} onClick={() => chooseDistance(false)}>Farther away</button>
            <button onClick={() => distanceDialog.current?.close()}>Cancel</button>
          </div>
        </>}
      </dialog>
      {header}
      <SheetFrame sheet={expandedSheet} close={() => onExpand(null)}>
      {(lastReview || expandedSheet || proposals.length || (!isDm && actionPolicy !== "automatic") || offers.length > 0 || restPrompts.length > 0) && (
        <div className="sheet-prompts">
          <ActionReview lastReview={lastReview} roomId={roomId} playerKey={playerKey} isDm={isDm} sheets={sheets}
            policy={actionPolicy} proposals={proposals} reload={onReloadSheets} />
          {expandedSheet && <div className="popup-actions">
            {quickBar(expandedSheet)}
            {expandedSheet.kind === TokenKind.ASSET && interaction(expandedSheet)}
            {isDm && <HitPointCorrection roomId={roomId} playerKey={playerKey} sheet={expandedSheet} reload={onReloadSheets} />}
            <button data-close-sheet aria-label="Back to sheets" title="Close sheet" onClick={() => onExpand(null)}>×</button>
          </div>}
          {offers.filter(s => canRollSheet(s, playerKey, isDm)).map(sheet =>
            <TemporaryChoice key={sheet.id} sheet={sheet} sheets={sheets} roomId={roomId} playerKey={playerKey}
              turnId={encounter?.turnId} reload={onReloadSheets} disabled={!encounter?.turnId} />)}
          <RestGrantPromptPanel prompts={restPrompts} onRespond={onRespondToRestGrantPrompt} />
        </div>
      )}

      {expandedSheet && (
        <FullSheet
          inventory={expandedSheet.stock && expandedSheet.kind === TokenKind.CHARACTER && canRollSheet(expandedSheet, playerKey, isDm) ?
            <Inventory key={roomId + "/" + expandedSheet.id} sheet={expandedSheet} party={partySheets} roomId={roomId} review={!isDm && actionPolicy !== "automatic"}
              isDm={isDm} playerKey={playerKey} turnId={encounter?.turnId} reload={onReloadSheets} /> : null}
          sheet={expandedSheet}
          circumstance={isDm ? (
            <CircumstanceControl key={"CircumstanceControl-" + expandedSheet.id} sheet={expandedSheet} playerKey={playerKey}
              roomId={roomId} disabled={pendingDecision} reload={onReloadSheets} />
          ) : <QueuedRuling ruling={expandedSheet.circumstance} />}
          markContext={{ roomId, playerKey, sheets, encounter,
            reviewPending: proposals.length > 0,
            reportingBlocked: !!encounter || !!proposals.length || !!shortRests?.timing?.stage || !!shortRests?.timing?.interruptions,
            loadingTurn: connection === "connecting", readyReview: !isDm && actionPolicy === "approval",
            targetedReview: !isDm && actionPolicy !== "automatic",
            pendingProposal: proposals.some(p => p.actor === expandedSheet.id), turnId: encounter?.turnId, reload: onReloadSheets,
            disabled: pendingDecision || !canRollSheet(expandedSheet, playerKey, isDm) }}
          unarmedActions={canRollSheet(expandedSheet, playerKey, isDm) && (
            <UnarmedActions key={"UnarmedActions-" + expandedSheet.id} roomId={roomId} playerKey={playerKey}
              sheet={expandedSheet} sheets={sheets} turnId={encounter?.turnId}
              review={!isDm && actionPolicy !== "automatic"} reload={onReloadSheets} disabled={pendingDecision} />
          )}
          npcInitiative={isDm && expandedSheet.kind === TokenKind.ASSET && (
            <NpcInitiative key={JSON.stringify([expandedSheet.id, expandedSheet.printedInitiative])}
              roomId={roomId} playerKey={playerKey} sheet={expandedSheet} reload={onReloadSheets} disabled={pendingDecision} />
          )}
          armorPreference={canRollSheet(expandedSheet, playerKey, isDm) && (
            <ArmorPreference key={"ArmorPreference-" + expandedSheet.id} roomId={roomId} playerKey={playerKey} sheet={expandedSheet}
              reload={onReloadSheets} disabled={pendingDecision} />
          )}
          savePreference={expandedSheet.kind === TokenKind.CHARACTER && canRollSheet(expandedSheet, playerKey, isDm) && (
            <SavePreference key={"SavePreference-" + expandedSheet.id} roomId={roomId} playerKey={playerKey} sheet={expandedSheet}
              reload={onReloadSheets} disabled={pendingDecision} />
          )}
          awardInspiration={isDm && (
            <AwardInspiration key={"AwardInspiration-" + expandedSheet.id} roomId={roomId} playerKey={playerKey} sheetId={expandedSheet.id}
              reload={onReloadSheets} disabled={pendingDecision} />
          )}
          pendingDecision={pendingDecision}
          encounter={encounter}
          currentParticipantName={sheets.find((sheet) => sheet.id === encounter?.currentParticipantId)?.name}
          canRoll={connection !== "connecting" && canRollSheet(expandedSheet, playerKey, isDm)}
          pendingRolls={rolls.filter((roll) => roll.tokenId === expandedSheet.tokenId)}
          resolvedRolls={cardResolvedRolls(expandedSheet, rollHistory, clearedCardRollIds, rolls)}
          rollDraggable={isDm}
          onClearSheetRolls={clearRollsForSheet}
          onDragRollEnd={() => {
            setDraggingRollId(null);
            preserveDraggingRollRef.current = false;
            setDropTargetSheetId(null);
          }}
          onDragRollStart={(rollId, preserveRoll) => {
            preserveDraggingRollRef.current = preserveRoll;
            setDraggingRollId(rollId);
          }}
          onRollAbilityCheck={onRollAbilityCheck}
          onRollAttack={onRollAttack}
          onRollDamage={onRollDamage}
          onRollResourceAction={onRollResourceAction}
          onRollSavingThrow={onRollSavingThrow}
          onRollDeathSavingThrow={onRollDeathSavingThrow}
          onRollSpellAttack={onRollSpellAttack}
          onRollSpellDamage={onRollSpellDamage}
          onRollBoundWeaponSpell={onRollBoundWeaponSpell}
          onRollSpellHealing={onRollSpellHealing}
          onRollSpellTemporaryHitPoints={onRollSpellTemporaryHitPoints}
          onRollSpellEffect={onRollSpellEffect}
          onUpdateProgressionChoice={onUpdateProgressionChoice}
          onUpdateCondition={onUpdateCondition}
          onRemoveOngoingEffect={onRemoveOngoingEffect}
          onUpdateExhaustion={onUpdateExhaustion}
          onUpdateDamageDefense={onUpdateDamageDefense}
          onUpdateEquipmentSlot={onUpdateEquipmentSlot}
          onUpdateResource={onUpdateResource}
          onPrepareProactiveResource={onPrepareProactiveResource}
          preparedProactiveResource={preparedProactiveResources[expandedSheet.id]}
          isDm={isDm}
        />
      )}
      </SheetFrame>
      <CardTargets.Provider value={encounterChoice ?? selection}>
      <RegisterTargets.Provider value={setSelection}>
      <div className="sheet-workspace" aria-hidden={!!expandedSheet} inert={!!expandedSheet}>
        <div className="sheet-sections" aria-busy={sheetStatus === "loading"}>
          <SheetSection
            interaction={sheet => {
              const rider = encounter?.participantStates.find(p => p.participantId === sheet.id);
              const mountId = rider?.mountId;
              const mount = mountId && partySheets.find(s => s.id === mountId);
              return !expandedSheet && <>
                {rider?.kindling && <span className="condition-pill">
                  Kindling · {rider.kindling.location} · {rider.kindling.turns ? rider.kindling.turns + " turns left" : "Ready to finish"}
                </span>}
                {mount && <span className="condition-pill">Riding {mount.name} · {rider?.controlling ? "controlled" : "independent"}</span>}
                {quickBar(sheet)}
              </>;
            }}
            title="Party"
            currentParticipantId={encounter?.currentParticipantId}
            sheets={partySheets}
            canDrop={canDropRoll}
            dropTargetSheetId={dropTargetSheetId}
            onApplyRoll={applyRollToSheet}
            onClearSheetRolls={clearRollsForSheet}
            onDropTarget={setDropTargetSheetId}
            onExpand={onExpand}
            onUpdateProgressionChoice={onUpdateProgressionChoice}
            rolls={expandedSheet ? [] : rolls}
            rollHistory={expandedSheet ? [] : rollHistory}
            clearedCardRollIds={clearedCardRollIds}
            playerKey={playerKey}
            isDm={isDm}
            draggingRollId={draggingRollId}
            onDragRollEnd={() => {
              setDraggingRollId(null);
              preserveDraggingRollRef.current = false;
              setDropTargetSheetId(null);
            }}
            onDragRollStart={(rollId, preserveRoll) => {
              preserveDraggingRollRef.current = preserveRoll;
              setDraggingRollId(rollId);
            }}
            preserveDraggingRollRef={preserveDraggingRollRef}
          />
          {otherSheets.length > 0 && (
            <SheetSection
              title="NPCs"
              currentParticipantId={encounter?.currentParticipantId}
              interaction={sheet => !expandedSheet && <>{quickBar(sheet)}{interaction(sheet)}</>}
              sheets={otherSheets}
              canDrop={canDropRoll}
              dropTargetSheetId={dropTargetSheetId}
              onApplyRoll={applyRollToSheet}
              onClearSheetRolls={clearRollsForSheet}
              onDropTarget={setDropTargetSheetId}
              onExpand={onExpand}
              onUpdateProgressionChoice={onUpdateProgressionChoice}
              rolls={expandedSheet ? [] : rolls}
              rollHistory={expandedSheet ? [] : rollHistory}
              clearedCardRollIds={clearedCardRollIds}
              playerKey={playerKey}
              isDm={isDm}
              draggingRollId={draggingRollId}
              onDragRollEnd={() => {
                setDraggingRollId(null);
                preserveDraggingRollRef.current = false;
                setDropTargetSheetId(null);
              }}
              onDragRollStart={(rollId, preserveRoll) => {
                preserveDraggingRollRef.current = preserveRoll;
                setDraggingRollId(rollId);
              }}
              preserveDraggingRollRef={preserveDraggingRollRef}
            />
          )}
        </div>
        <div className="action-dock" ref={setDock} />
      </div>
      </RegisterTargets.Provider>
      </CardTargets.Provider>

      <aside className="roll-log" data-size={activitySize} inert={choosing} aria-label="Campaign activity">
        <div className="activity-toolbar">
        <div className="activity-tabs" role="tablist" aria-label="Campaign activity">
          {["Logs", "History"].map((title, i) => (
            <button key={title} id={"activity-" + i} role="tab" aria-selected={history === !!i}
              aria-controls="activity-panel" tabIndex={history === !!i ? 0 : -1}
              onKeyDown={event => {
                if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
                event.preventDefault();
                const next = event.key === "Home" ? false : event.key === "End" ? true : !history;
                selectActivity(next);
                document.getElementById("activity-" + Number(next))?.focus();
              }}
              onClick={() => selectActivity(!!i)}>{title}</button>
          ))}
        </div>
        <div ref={setRefreshSlot} />
        <div className="activity-size">
          <button aria-label="Expand activity" title="Expand activity" aria-controls="activity-panel"
            disabled={activitySize === "expanded"} onClick={() => sizeActivity(collapsed ? "normal" : "expanded")}>
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 11l5-5 5 5" stroke="currentColor" strokeWidth="2" fill="none"/></svg>
          </button>
          <button aria-label="Shrink activity" title="Shrink activity" aria-controls="activity-panel"
            disabled={collapsed} onClick={() => sizeActivity(activitySize === "expanded" ? "normal" : "collapsed")}>
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 5l5 5 5-5" stroke="currentColor" strokeWidth="2" fill="none"/></svg>
          </button>
        </div>
        </div>
        <div key={String(history)} ref={panel} hidden={collapsed} id="activity-panel" role="tabpanel" aria-labelledby={"activity-" + Number(history)}>
        {history ? !expandedSheet && !collapsed && <CampaignHistory follow={follow} panel={panel} refreshSlot={refreshSlot} key={roomId + "/" + playerKey} roomId={roomId} playerKey={playerKey} /> :
          rollHistory.length > 0 && (
          <>
          <ol>
            {rollHistory.map((entry) => (
              <RollLogRow key={entry.id} latest={entry.id === lastRoll} entry={entry} roller={sheets.find((sheet) => sheet.tokenId === entry.roll.tokenId)} />
            ))}
          </ol>
          <small className="latest-entry">Latest</small>
          </>
        )}
        </div>
      </aside>
    </main>
  );
}

function Popup({ label, close, children, className }: {
  label: string; close: () => void; children: React.ReactNode; className: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    // Opening the sheet should not activate search or summon a mobile keyboard.
    const closeSheet = dialog.querySelector<HTMLButtonElement>("[data-close-sheet]");
    if (closeSheet) closeSheet.autofocus = true;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return <dialog ref={ref} className={className} aria-label={label}
    onCancel={event => {
      if (event.target !== event.currentTarget) return;
      event.preventDefault();
      close();
    }}
    onClick={event => { if (event.target === event.currentTarget) {
      const box = event.currentTarget.getBoundingClientRect();
      if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) close();
    } }}>
    {children}
  </dialog>;
}

function SheetFrame({ sheet, close, children }: {
  sheet?: CharacterSheet | null; close: () => void; children: React.ReactNode;
}) {
  return sheet ? <Popup label={sheet.name + " character sheet"} className="sheet-popup" close={close}>
    {children}
  </Popup> : <Fragment>{children}</Fragment>;
}

function SheetSection({
  currentParticipantId,
  interaction,
  title,
  sheets,
  canDrop,
  dropTargetSheetId,
  onApplyRoll,
  onClearSheetRolls,
  onDragRollEnd,
  onDragRollStart,
  onDropTarget,
  onExpand,
  onUpdateProgressionChoice,
  playerKey,
  isDm,
  draggingRollId,
  rolls,
  rollHistory,
  clearedCardRollIds,
  preserveDraggingRollRef
}: {
  currentParticipantId?: string;
  interaction?: (npc: CharacterSheet) => React.ReactNode;
  title: string;
  sheets: CharacterSheet[];
  canDrop: boolean;
  dropTargetSheetId: string | null;
  onApplyRoll: (rollId: string, target: CharacterSheet, preserveRoll?: boolean) => void;
  onClearSheetRolls: (sheet: CharacterSheet) => void;
  onDragRollEnd: () => void;
  onDragRollStart: (rollId: string, preserveRoll: boolean) => void;
  onDropTarget: (sheetId: string | null) => void;
  onExpand: (sheetId: string | null) => void;
  onUpdateProgressionChoice: (sheet: CharacterSheet, choiceId: string, values: string[]) => void;
  playerKey: string;
  isDm: boolean;
  draggingRollId: string | null;
  rolls: RollPayload[];
  rollHistory: RollLogEntry[];
  clearedCardRollIds: Set<string>;
  preserveDraggingRollRef: MutableRefObject<boolean>;
}) {
  if (sheets.length === 0) return null;

  return (
    <section>
      <h2>{title}</h2>
      <div className="sheet-grid">
        {sheets.map((sheet) => (
          <SheetCard
            currentTurn={currentParticipantId === sheet.id}
            targetLabel={characterLabel(sheet, sheets)}
            interaction={interaction?.(sheet)}
            key={sheet.id}
            sheet={sheet}
            canDrop={canDrop}
            draggingRollId={draggingRollId}
            isDropTarget={dropTargetSheetId === sheet.id}
            canClearRolls={canRollSheet(sheet, playerKey, isDm)}
            onApplyRoll={onApplyRoll}
            onClearSheetRolls={onClearSheetRolls}
            onDragRollEnd={onDragRollEnd}
            onDragRollStart={onDragRollStart}
            onDropTarget={onDropTarget}
            onExpand={() => onExpand(sheet.id)}
            onUpdateProgressionChoice={onUpdateProgressionChoice}
            pendingRolls={rolls.filter((roll) => roll.tokenId === sheet.tokenId)}
            preserveDraggingRollRef={preserveDraggingRollRef}
            resolvedRolls={cardResolvedRolls(sheet, rollHistory, clearedCardRollIds, rolls)}
            rollDraggable={isDm}
          />
        ))}
      </div>
    </section>
  );
}

function SheetCard({
  currentTurn,
  targetLabel,
  interaction,
  sheet,
  canClearRolls,
  canDrop,
  draggingRollId,
  isDropTarget,
  onApplyRoll,
  onClearSheetRolls,
  onDragRollEnd,
  onDragRollStart,
  onDropTarget,
  onExpand,
  onUpdateProgressionChoice,
  pendingRolls,
  preserveDraggingRollRef,
  resolvedRolls,
  rollDraggable
}: {
  currentTurn: boolean;
  targetLabel: string;
  interaction?: React.ReactNode;
  sheet: CharacterSheet;
  canClearRolls: boolean;
  canDrop: boolean;
  draggingRollId: string | null;
  isDropTarget: boolean;
  onApplyRoll: (rollId: string, target: CharacterSheet, preserveRoll?: boolean) => void;
  onClearSheetRolls: (sheet: CharacterSheet) => void;
  onDragRollEnd: () => void;
  onDragRollStart: (rollId: string, preserveRoll: boolean) => void;
  onDropTarget: (sheetId: string | null) => void;
  onExpand: () => void;
  onUpdateProgressionChoice: (sheet: CharacterSheet, choiceId: string, values: string[]) => void;
  pendingRolls: RollPayload[];
  preserveDraggingRollRef: MutableRefObject<boolean>;
  resolvedRolls: ResolvedCard[];
  rollDraggable: boolean;
}) {
  const selection = useContext(CardTargets);
  const picking = !!selection?.eligible.length;
  const eligible = selection?.eligible.includes(sheet.id);
  const selected = selection?.ids.includes(sheet.id);
  const hasCardRolls = pendingRolls.length > 0 || resolvedRolls.length > 0;

  return (
    <article
      aria-current={currentTurn ? "step" : undefined}
      data-roll-drop-sheet-id={sheet.id}
      inert={picking && !eligible}
      data-targetable={eligible || undefined}
      data-selected={selected || undefined}
      onClickCapture={event => {
        if (!eligible || (event.target as Element).closest(".quick-dialog")) return;
        event.preventDefault();
        event.stopPropagation();
        selection?.toggle(sheet.id);
      }}
      className={["sheet-card", canDrop ? "drop-ready" : "", isDropTarget ? "drop-target" : ""].filter(Boolean).join(" ")}
      onDragEnter={() => {
        if (canDrop) onDropTarget(sheet.id);
      }}
      onDragOver={(event) => {
        if (!canDrop) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = "copy";
        onDropTarget(sheet.id);
      }}
      onDragLeave={() => {
        if (isDropTarget) onDropTarget(null);
      }}
      onDrop={(event) => {
        if (!canDrop || !draggingRollId) return;
        event.preventDefault();
        const preserveRoll = preserveDraggingRollRef.current || event.shiftKey;
        onApplyRoll(draggingRollId, sheet, preserveRoll);
      }}
    >
      <button className="sheet-portrait" onClick={onExpand} aria-pressed={eligible ? selected : undefined}
        aria-label={eligible ? (selection?.encounter ? "Include " : "Target ") + targetLabel : "Open " + sheet.name}>
        {sheet.avatarUrl ? <img src={sheet.avatarUrl} alt="" draggable={false} /> : sheet.name.slice(0, 2).toUpperCase()}
      </button>
      <div className="sheet-card-main">
        <button className="text-button" onClick={onExpand}>
          {eligible ? targetLabel : sheet.name}
        </button>
        <p className="status">
          HP {formatHp(sheet.hp)} · AC {sheet.armorClass} · {sheet.characterClass.nameLabel} {sheet.characterClass.level}
        </p>
        {devices(sheet).filter(i => i.lamp?.lit).map(i =>
          <span className="condition-pill" key={"lit-" + i.id}>{i.name} · {pattern(i)}</span>)}
        {sheet.groundOil?.filter(area => area.inside).map(area =>
          <span className="condition-pill" key={area.id}>Oil · {area.location} · {area.lit ? "Lit" : "Unlit"}</span>)}
        {sheet.coating && <span className="condition-pill">{coatingLabel(sheet.coating)}</span>}
        {sheet.burning && <span className="condition-pill">Burning · 1d4 Fire</span>}
        {sheet.breathing && <span className="condition-pill">{breathLabel(sheet)}</span>}
        {sheet.equipment.filter(i => i.scrap).map(i =>
          <span className="condition-pill" key={i.id}>{i.name} · {i.scrap?.seconds}s left</span>)}
        {sheet.footwear && <span className="condition-pill">{sheet.footwear.name} · Acrobatics Advantage</span>}
        {sheet.naturalSleep && <span className="condition-pill">Natural sleep</span>}
        {sheet.hidden && <span className="condition-pill">Hidden</span>}
        {sheet.voiceBlocked && <span className="condition-pill">Voice blocked</span>}
        {sheet.underwater && <span className="condition-pill">Underwater · Fire resistance</span>}
        {sheet.jumpMultiplier > 1 && <span className="condition-pill">Jump ×{sheet.jumpMultiplier}</span>}
        {sheet.disengaged && <span className="condition-pill">Disengaged</span>}
        {sheet.dodging && <span className="condition-pill">Dodging</span>}
        {Object.keys(sheet.feyFearSources ?? {}).length > 0 && <span className="condition-pill">
          Frightened of caster and Fey · Cannot willingly approach either
          {Object.values(sheet.feyFearSources ?? {}).some(Boolean) ? " · Disadvantage on checks and attacks" : " · Both out of sight"}
        </span>}
        {sheet.handHolds?.map(h => <span className="condition-pill" key={h.startedAt}>
          Grappled by {h.name}’s Arcane Hand · DC {h.dc} · Search Escape
        </span>)}
        {sheet.healingBlocked && <span className="condition-pill">Cannot regain HP</span>}
        {sheet.opportunityBlocked && <span className="condition-pill">No Opportunity Attacks until next turn</span>}
        {sheet.hitDefense && <span className="condition-pill">{cleanName(sheet.hitDefense)}</span>}
        <QueuedRuling ruling={sheet.circumstance} />
        {sheet.pendingChoices.length > 0 && (
          <button className="choice-alert" onClick={onExpand}>
            {pendingChoiceSummary(sheet)}
          </button>
        )}
        {(sheet.activeConcentration || sheet.conditions.length > 0) && (
          <div className="condition-list">
            {sheet.activeConcentration && <span className="concentration-pill">Concentration: {sheet.activeConcentration.spellName}</span>}
            {sheet.conditions.map((condition) => <span className={condition === "dead" ? "dead-pill" : ""} key={condition}>{cleanName(condition)}</span>)}
          </div>
        )}
      </div>
      <div className="card-roll-slot" inert={picking}>
        {hasCardRolls ? (
          <>
            {canClearRolls && (
              <button className="clear-rolls-button" onClick={() => onClearSheetRolls(sheet)} type="button">
                Clear Rolls
              </button>
            )}
            {pendingRolls.map((pendingRoll) => (
              <RollCard
                key={pendingRoll.id}
                roll={pendingRoll}
                roller={sheet}
                draggable={rollDraggable && isTargetableRoll(pendingRoll)}
                compact
                onDragEnd={onDragRollEnd}
                onDragStart={(preserveRoll) => onDragRollStart(pendingRoll.id, preserveRoll)}
              />
            ))}
            {resolvedRolls.map((entry) => (
              <RollCard
                key={entry.id}
                roll={entry.roll}
                targets={entry.targets}
                hitPointsLost={entry.hitPointsLost}
                roller={sheet}
                draggable={false}
                compact
                onDragEnd={onDragRollEnd}
                onDragStart={() => undefined}
              />
            ))}
          </>
        ) : (
          <span className="empty-roll-slot">No roll</span>
        )}
      </div>
      {interaction && <div className="card-tools" inert={picking}>{interaction}</div>}
    </article>
  );
}

function LevelStepper({ sheet, onUpdateSheetLevel }: { sheet: CharacterSheet; onUpdateSheetLevel: (sheet: CharacterSheet, delta: 1 | -1) => void }) {
  const hasPendingChoices = sheet.pendingChoices.length > 0;
  const pendingSummary = pendingChoiceSummary(sheet);
  return (
    <>
      <div className="level-stepper">
        <button disabled={sheet.characterClass.level <= 1} onClick={() => onUpdateSheetLevel(sheet, -1)} aria-label={`Level down ${sheet.name}`}>
          -
        </button>
        <span>Level {sheet.characterClass.level}</span>
        <button
          disabled={sheet.characterClass.level >= 20 || hasPendingChoices}
          onClick={() => onUpdateSheetLevel(sheet, 1)}
          aria-label={`Level up ${sheet.name}`}
        >
          +
        </button>
      </div>
      {hasPendingChoices && <span className="level-blocker">Resolve: {pendingSummary}</span>}
    </>
  );
}

function pendingChoiceSummary(sheet: CharacterSheet): string {
  if (sheet.pendingChoices.length === 0) return "";
  return sheet.pendingChoices.map((choice) => choice.label).join(", ");
}

function ConditionPanel({
  trackProne, canRoll,
  sheet,
  onUpdateCondition,
  onUpdateExhaustion
}: {
  canRoll: boolean;
  sheet: CharacterSheet;
  trackProne: boolean;
  onUpdateCondition: (sheet: CharacterSheet, condition: ConditionType, active: boolean) => void;
  onUpdateExhaustion: (sheet: CharacterSheet, level: number) => void;
}) {
  const activeConditions = new Set(sheet.conditions);
  if (sheet.handHolds?.length) activeConditions.add("grappled");
  const protectedLevels = (sheet.intake?.dehydration ?? 0) + (sheet.intake?.malnutrition ?? 0);
  const exhaustionLevel = sheet.exhaustionLevel ?? (activeConditions.has("exhaustion") ? 1 : 0);

  return (
    <section className="sheet-panel">
      <h2>Conditions</h2>
      <div className="resource-row">
        <span>Exhaustion</span>
        <div className="resource-controls">
          <button disabled={!canRoll || exhaustionLevel <= protectedLevels} onClick={() => onUpdateExhaustion(sheet, exhaustionLevel - 1)} type="button">-</button>
          <strong>{exhaustionLevel}</strong>
          <button disabled={!canRoll || exhaustionLevel >= 6} onClick={() => onUpdateExhaustion(sheet, exhaustionLevel + 1)} type="button">+</button>
        </div>
      </div>
      {protectedLevels > 0 && <small>Recovery blocked for {protectedLevels} {protectedLevels === 1 ? "level" : "levels"} · See Food and water</small>}
      <div className="condition-toggle-grid">
        {CONDITION_OPTIONS.map((condition) => {
          const active = activeConditions.has(condition);
          return (
            <button
              className={active ? "active" : ""}
              disabled={!canRoll || ((sheet.naturalSleep || !!sheet.deathSaves) && condition === "unconscious") ||
                (condition === "prone" && (trackProne || (activeConditions.has("unconscious") && !sheet.suppressedConditions.includes("unconscious"))))}
              title={trackProne && condition === "prone" ? "Use Drop Prone or Stand Up on your turn" : undefined}
              key={condition}
              onClick={() => onUpdateCondition(sheet, condition, !active)}
              type="button"
            >
              {cleanName(condition)}
            </button>
          );
        })}
      </div>
    </section>
  );
}

function NaturalSleep({ sheet, roomId, playerKey, reload, disabled }: MarkContext & { sheet: CharacterSheet }) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  async function update() {
    setSaving(true);
    setError("");
    try {
      const params = new URLSearchParams({ playerKey, active: String(!sheet.naturalSleep) });
      const path = `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/natural-sleep`;
      const response = await fetch(path + "?" + params, { method: "POST" });
      if (!response.ok) setError((await response.json()).detail);
      await reload();
    } catch {
      setError("Could not confirm sleep. Refresh the sheet.");
    } finally {
      setSaving(false);
    }
  }
  const unavailable = sheet.hp.current <= 0 || sheet.conditions.some(c => c === "dead" || c === "unconscious");
  return <div>
    <label><input type="checkbox" disabled={disabled || saving || (!sheet.naturalSleep && unavailable)}
      checked={sheet.naturalSleep} onChange={update} /> Natural sleep</label>
    {sheet.naturalSleep && <small> End sleep when the sleeper wakes. Prone and other causes of unconsciousness can remain.</small>}
    {error && <p role="alert">{error}</p>}
  </div>;
}

function EnvironmentToggle({ sheet, roomId, playerKey, reload, disabled, voice }: MarkContext & { sheet: CharacterSheet; voice?: boolean }) {
  const active = voice ? sheet.voiceBlocked : sheet.underwater;
  const path = voice ? "voice-blocked" : "underwater";
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  async function update() {
    setSaving(true);
    setError("");
    try {
      const params = new URLSearchParams({ playerKey, active: String(!active) });
      const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/${path}?${params}`, { method: "POST" });
      if (!response.ok) setError((await response.json()).detail);
      await reload();
    } catch {
      setError("Could not update the environment. Refresh the sheet.");
    } finally {
      setSaving(false);
    }
  }
  return <div>
    <label><input type="checkbox" disabled={disabled || saving} checked={active} onChange={update} /> {voice ? "Voice blocked" : "Underwater"}</label>
    {voice && <small> Use for a gag or magical silence. Blocks Verbal components until cleared.</small>}
    {!voice && active && <span className="condition-pill">Fire resistance</span>}
    {error && <p role="alert">{error}</p>}
  </div>;
}

function DamageDefensePanel({
  isDm,
  sheet,
  onUpdateDamageDefense
}: {
  isDm: boolean;
  sheet: CharacterSheet;
  onUpdateDamageDefense: (sheet: CharacterSheet, defense: DamageDefenseType, damageType: DamageType, active: boolean) => void;
}) {
  return (
    <section className="sheet-panel">
      <h2>Defenses</h2>
      {hasDamageDefenses(sheet) && (
        <div className="compact-list">
          {sheet.damageResistances.length > 0 && <span>Resist {sheet.damageResistancesLabel.join(", ")}</span>}
          {sheet.damageVulnerabilities.length > 0 && <span>Vulnerable {sheet.damageVulnerabilitiesLabel.join(", ")}</span>}
          {sheet.damageImmunities.length > 0 && <span>Immune {sheet.damageImmunitiesLabel.join(", ")}</span>}
        </div>
      )}
      {isDm && (
        <div className="damage-defense-list">
          <DamageDefenseToggleRow
            activeDamageTypes={sheet.damageResistances}
            defense="resistance"
            label="Resist"
            onUpdateDamageDefense={onUpdateDamageDefense}
            sheet={sheet}
          />
          <DamageDefenseToggleRow
            activeDamageTypes={sheet.damageVulnerabilities}
            defense="vulnerability"
            label="Vulnerable"
            onUpdateDamageDefense={onUpdateDamageDefense}
            sheet={sheet}
          />
          <DamageDefenseToggleRow
            activeDamageTypes={sheet.damageImmunities}
            defense="immunity"
            label="Immune"
            onUpdateDamageDefense={onUpdateDamageDefense}
            sheet={sheet}
          />
        </div>
      )}
    </section>
  );
}

function DamageDefenseToggleRow({
  activeDamageTypes,
  defense,
  label,
  sheet,
  onUpdateDamageDefense
}: {
  activeDamageTypes: DamageType[];
  defense: DamageDefenseType;
  label: string;
  sheet: CharacterSheet;
  onUpdateDamageDefense: (sheet: CharacterSheet, defense: DamageDefenseType, damageType: DamageType, active: boolean) => void;
}) {
  const active = new Set(activeDamageTypes);
  return (
    <div className="damage-defense-row">
      <span>{label}</span>
      <div className="damage-defense-toggle-grid">
        {DAMAGE_TYPE_OPTIONS.map((damageType) => {
          const isActive = active.has(damageType);
          return (
            <button
              className={isActive ? "active" : ""}
              key={`${defense}-${damageType}`}
              onClick={() => onUpdateDamageDefense(sheet, defense, damageType, !isActive)}
              type="button"
            >
              {cleanName(damageType)}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function ProgressionChoicePanel({
  sheet,
  onUpdateProgressionChoice
}: {
  sheet: CharacterSheet;
  onUpdateProgressionChoice: (sheet: CharacterSheet, choiceId: string, values: string[]) => void;
}) {
  return (
    <section className="sheet-panel progression-panel">
      <h2>Level Choices</h2>
      <div className="progression-choice-list">
        {sheet.pendingChoices.map((choice) => (
          <ProgressionChoiceRow key={choice.id} sheet={sheet} choice={choice} onUpdateProgressionChoice={onUpdateProgressionChoice} />
        ))}
      </div>
    </section>
  );
}

function ProgressionChoiceRow({
  sheet,
  choice,
  onUpdateProgressionChoice
}: {
  sheet: CharacterSheet;
  choice: ProgressionChoice;
  onUpdateProgressionChoice: (sheet: CharacterSheet, choiceId: string, values: string[]) => void;
}) {
  const [selected, setSelected] = useState<string[]>(choice.selected);
  const choiceStateKey = [
    choice.id,
    choice.sourceClass ?? "",
    choice.sourceLevel ?? "",
    choice.minimum,
    choice.maximum,
    choice.selected.join(","),
    choice.options.map((option) => option.value).join(",")
  ].join(":");

  useEffect(() => {
    setSelected(choice.selected);
  }, [choiceStateKey]);

  if (choice.choiceType === "abilityScoreImprovement" || (choice.choiceType === "featAbilityScoreIncrease" && choice.maximum === 2)) {
    return <AbilityScoreImprovementChoice sheet={sheet} choice={choice} onUpdateProgressionChoice={onUpdateProgressionChoice} />;
  }

  if (choice.options.length === 0) {
    return (
      <article className="progression-choice">
        <div>
          <strong>{choice.label}</strong>
          <span>{choice.description}</span>
        </div>
      </article>
    );
  }

  const canApply = selected.length >= choice.minimum && selected.length <= choice.maximum;
  const single = choice.maximum === 1;

  return (
    <article className="progression-choice">
      <div>
        <strong>{choice.label}</strong>
        <span>
          {choice.description} Choose {choice.maximum}.
        </span>
      </div>
      {single ? (
        <select value={selected[0] ?? ""} onChange={(event) => setSelected(event.currentTarget.value ? [event.currentTarget.value] : [])}>
          <option value="">Choose...</option>
          {choice.options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      ) : (
        <div className="choice-options">
          {choice.options.map((option) => {
            const checked = selected.includes(option.value);
            return (
              <label className="choice-option" key={option.value}>
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={!checked && selected.length >= choice.maximum}
                  onChange={(event) => {
                    if (event.currentTarget.checked) {
                      setSelected((current) => [...current, option.value].slice(0, choice.maximum));
                    } else {
                      setSelected((current) => current.filter((value) => value !== option.value));
                    }
                  }}
                />
                {option.label}
              </label>
            );
          })}
        </div>
      )}
      <button disabled={!canApply} onClick={() => onUpdateProgressionChoice(sheet, choice.id, selected)}>
        Apply
      </button>
    </article>
  );
}

function AbilityScoreImprovementChoice({
  sheet,
  choice,
  onUpdateProgressionChoice
}: {
  sheet: CharacterSheet;
  choice: ProgressionChoice;
  onUpdateProgressionChoice: (sheet: CharacterSheet, choiceId: string, values: string[]) => void;
}) {
  const [mode, setMode] = useState<"scores" | "feat">("scores");
  const [firstAbility, setFirstAbility] = useState<AbilityType>("strength");
  const [secondAbility, setSecondAbility] = useState<AbilityType | typeof SAME_ABILITY_VALUE>(SAME_ABILITY_VALUE);
  const [selectedFeat, setSelectedFeat] = useState("");
  const canSelectFeat = choice.choiceType === "abilityScoreImprovement";
  const effectiveMode = canSelectFeat ? mode : "scores";
  const values = effectiveMode === "feat" ? [`feat:${selectedFeat}`] : [firstAbility, secondAbility === SAME_ABILITY_VALUE ? firstAbility : secondAbility];
  const canApply = effectiveMode === "scores" || selectedFeat.length > 0;

  return (
    <article className="progression-choice">
      <div>
        <strong>{choice.label}</strong>
        <span>{choice.description}</span>
      </div>
      <div className="asi-choice-controls">
        {canSelectFeat && <div className="choice-mode-toggle" role="group" aria-label="Ability Score Improvement type">
          <button className={mode === "scores" ? "active" : ""} type="button" onClick={() => setMode("scores")}>
            Scores
          </button>
          <button className={mode === "feat" ? "active" : ""} type="button" onClick={() => setMode("feat")}>
            Feat
          </button>
        </div>}
        {effectiveMode === "scores" ? (
          <>
            <label>
              <span>First +1</span>
              <select value={firstAbility} onChange={(event) => setFirstAbility(event.currentTarget.value as AbilityType)}>
                {ABILITY_SCORE_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Second +1</span>
              <select value={secondAbility} onChange={(event) => setSecondAbility(event.currentTarget.value as AbilityType | typeof SAME_ABILITY_VALUE)}>
                <option value={SAME_ABILITY_VALUE}>Same ability</option>
                {ABILITY_SCORE_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
          </>
        ) : (
          <label>
            <span>Feat</span>
            <select value={selectedFeat} onChange={(event) => setSelectedFeat(event.currentTarget.value)}>
              <option value="">Choose...</option>
              {choice.options.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      <button disabled={!canApply} onClick={() => onUpdateProgressionChoice(sheet, choice.id, values)}>
        Apply
      </button>
    </article>
  );
}

function RollActionList({
  canRoll,
  pendingRolls,
  resolvedRolls = [],
  roller,
  rollActions,
  rollDraggable,
  onDragRollEnd,
  onDragRollStart,
  onRollAction
}: {
  canRoll: boolean;
  pendingRolls: RollPayload[];
  resolvedRolls?: ResolvedCard[];
  roller: CharacterSheet;
  rollActions: RollAction[];
  rollDraggable: boolean;
  onDragRollEnd: () => void;
  onDragRollStart: (rollId: string, preserveRoll: boolean) => void;
  onRollAction: (actionId: string) => void;
}) {
  if (rollActions.length === 0 && pendingRolls.length === 0 && resolvedRolls.length === 0) return null;

  return (
    <div className="inline-roll-area">
      {rollActions.length > 0 && (
        <div className="roll-action-buttons">
          {rollActions.map((action) => (
            <button key={action.id} disabled={!canRoll} onClick={() => onRollAction(action.id)}>
              Roll
            </button>
          ))}
        </div>
      )}
      <InlineRolls
        pendingRolls={pendingRolls}
        resolvedRolls={resolvedRolls}
        roller={roller}
        rollDraggable={rollDraggable}
        onDragRollEnd={onDragRollEnd}
        onDragRollStart={onDragRollStart}
      />
    </div>
  );
}

function SheetAbilityList({
  canRoll,
  onDragRollEnd,
  onDragRollStart,
  onRollResourceAction,
  onUpdateResource,
  pendingRolls,
  resolvedRolls = [],
  rollDraggable,
  sheet
}: {
  canRoll: boolean;
  onDragRollEnd: () => void;
  onDragRollStart: (rollId: string, preserveRoll: boolean) => void;
  onRollResourceAction: (sheet: CharacterSheet, resourceId: string, actionId: string) => void;
  onUpdateResource: (sheet: CharacterSheet, resourceId: string, currentUses: number) => void;
  pendingRolls: RollPayload[];
  resolvedRolls?: ResolvedCard[];
  rollDraggable: boolean;
  sheet: CharacterSheet;
}) {
  if (sheet.abilities.length === 0) return null;

  return (
    <section className="sheet-panel">
      <h2>Abilities</h2>
      <div className="resource-list">
        {sheet.abilities.map((ability) => {
          const resource = ability.resourceId ? sheet.resources.find((candidate) => candidate.resource === ability.resourceId) : undefined;
          const matchingRolls = pendingRolls.filter((roll) => rollMatchesSource(roll, SheetSectionType.ABILITIES, ability.id));
          const matchingResolvedRolls = resolvedRolls.filter((entry) => rollMatchesSource(entry.roll, SheetSectionType.ABILITIES, ability.id));

          return (
            <div className="resource-row" key={ability.id}>
              <div>
                <strong>{ability.name}</strong>
                <span>
                  {ability.source}
                  {ability.source ? " · " : ""}
                  {ability.activationLabel}
                </span>
              </div>
              {resource && (
                <ResourceStepper
                  canRoll={canRoll}
                  currentUses={resource.currentUses}
                  maxUses={resource.maxUses}
                  onUpdate={(currentUses) => onUpdateResource(sheet, resource.id, currentUses)}
                />
              )}
              {ability.description && <p>{ability.description}</p>}
              {ability.controls.some((control) => control.kind === "boundWeaponAttack") && (
                <div className="ability-roll-actions">
                  {ability.controls.map((control) => control.kind === "boundWeaponAttack" && control.attackId ? (
                    <button
                      disabled={!canRoll || Boolean(resource && resource.currentUses === 0)}
                      key={`${control.effectIndex ?? 0}:${control.attackId}`}
                      onClick={() => openQuickAction({ sheetId: sheet.id, abilityKey: "ability/" + ability.id + "/" + control.attackId })}
                    >
                      {control.label}
                    </button>
                  ) : null)}
                </div>
              )}
              {(ability.rollActions ?? []).length > 0 ? (
                <RollActionList
                  canRoll={canRoll && (!resource || resource.currentUses > 0)}
                  pendingRolls={matchingRolls}
                  resolvedRolls={matchingResolvedRolls}
                  roller={sheet}
                  rollDraggable={rollDraggable}
                  rollActions={ability.rollActions ?? []}
                  onDragRollEnd={onDragRollEnd}
                  onDragRollStart={onDragRollStart}
                  onRollAction={(actionId) => onRollResourceAction(sheet, ability.id, actionId)}
                />
              ) : (
                <InlineRolls
                  pendingRolls={matchingRolls}
                  resolvedRolls={matchingResolvedRolls}
                  roller={sheet}
                  rollDraggable={rollDraggable}
                  onDragRollEnd={onDragRollEnd}
                  onDragRollStart={onDragRollStart}
                />
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

function ResourceStepper({
  canRoll,
  currentUses,
  maxUses,
  onUpdate
}: {
  canRoll: boolean;
  currentUses: number;
  maxUses: number;
  onUpdate: (currentUses: number) => void;
}) {
  return (
    <div className="stepper">
      <button disabled={!canRoll || currentUses <= 0} onClick={() => onUpdate(currentUses - 1)}>
        -
      </button>
      <strong>
        {currentUses}/{maxUses}
      </strong>
      <button disabled={!canRoll || currentUses >= maxUses} onClick={() => onUpdate(currentUses + 1)}>
        +
      </button>
    </div>
  );
}

function FullSheet({
  inventory,
  circumstance,
  markContext,
  unarmedActions,
  npcInitiative,
  armorPreference,
  savePreference,
  awardInspiration,
  pendingDecision,
  sheet,
  encounter,
  currentParticipantName,
  canRoll,
  isDm,
  onClearSheetRolls,
  pendingRolls,
  resolvedRolls,
  rollDraggable,
  onDragRollEnd,
  onDragRollStart,
  onRollAbilityCheck,
  onRollAttack,
  onRollDamage,
  onRollResourceAction,
  onRollSavingThrow,
  onRollDeathSavingThrow,
  onRollSpellAttack,
  onRollSpellDamage,
  onRollBoundWeaponSpell,
  onRollSpellHealing,
  onRollSpellTemporaryHitPoints,
  onRollSpellEffect,
  onUpdateProgressionChoice,
  onUpdateCondition,
  onRemoveOngoingEffect,
  onUpdateExhaustion,
  onUpdateDamageDefense,
  onUpdateEquipmentSlot,
  onUpdateResource,
  onPrepareProactiveResource,
  preparedProactiveResource
}: {
  circumstance: React.ReactNode;
  markContext: SheetContext;
  unarmedActions: React.ReactNode;
  npcInitiative: React.ReactNode;
  armorPreference: React.ReactNode;
  savePreference: React.ReactNode;
  awardInspiration: React.ReactNode;
  pendingDecision: boolean;
  inventory: React.ReactNode;
  sheet: CharacterSheet;
  encounter: EncounterState | null;
  currentParticipantName?: string;
  canRoll: boolean;
  isDm: boolean;
  onClearSheetRolls: (sheet: CharacterSheet) => void;
  pendingRolls: RollPayload[];
  resolvedRolls: ResolvedCard[];
  rollDraggable: boolean;
  onDragRollEnd: () => void;
  onDragRollStart: (rollId: string, preserveRoll: boolean) => void;
  onRollAbilityCheck: (sheet: CharacterSheet, check: AbilityCheckRequest) => void;
  onRollAttack: (sheet: CharacterSheet, attackId: string, weaponOption?: string) => void;
  onRollDamage: (sheet: CharacterSheet, attackId: string, weaponOption?: string) => void;
  onRollResourceAction: (sheet: CharacterSheet, resourceId: string, actionId: string) => void;
  onRollSavingThrow: (sheet: CharacterSheet, ability: string, difficultyClass?: number) => void;
  onRollDeathSavingThrow: (sheet: CharacterSheet) => void;
  onRollSpellAttack: (sheet: CharacterSheet, spellId: string, spellSlotLevel?: number) => void;
  onRollSpellDamage: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number, instanceIndex?: number, choiceIndex?: number) => void;
  onRollBoundWeaponSpell: (sheet: CharacterSheet, spellId: string, effectIndex: number, equipmentInstanceId: string, choiceIndex?: number) => void;
  onRollSpellHealing: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number) => void;
  onRollSpellTemporaryHitPoints: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number) => void;
  onRollSpellEffect: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number, choiceIndex?: number, equipmentInstanceId?: string) => void;
  onUpdateProgressionChoice: (sheet: CharacterSheet, choiceId: string, values: string[]) => void;
  onUpdateCondition: (sheet: CharacterSheet, condition: ConditionType, active: boolean) => void;
  onRemoveOngoingEffect: (sheet: CharacterSheet, resolutionSeed: number, effectNodePath: number[]) => void;
  onUpdateExhaustion: (sheet: CharacterSheet, level: number) => void;
  onUpdateDamageDefense: (sheet: CharacterSheet, defense: DamageDefenseType, damageType: DamageType, active: boolean) => void;
  onUpdateEquipmentSlot: (sheet: CharacterSheet, itemId: string, slot: EquipmentSlot) => void;
  onUpdateResource: (sheet: CharacterSheet, resourceId: string, currentUses: number) => void;
  onPrepareProactiveResource: (sheet: CharacterSheet, resource: ResourceId, prepared: boolean) => void;
  preparedProactiveResource?: ResourceId;
}) {
  const gripBlocked = sheet.conditions.some(condition =>
    (condition === "unconscious" || condition === "dead") && !sheet.suppressedConditions.includes(condition));
  const scores = Object.entries(sheet.abilityScores);
  const metadata = [sheet.race, sheet.background, sheet.alignment].filter(Boolean).join(" · ");
  const [selectedWeaponOptions, setSelectedWeaponOptions] = useState<Record<string, string>>({});
  const inspiration = sheet.resources.find((resource) => resource.resource === "heroicInspiration");
  const proactiveResources = sheet.resources.filter((resource) => resource !== inspiration && resource.proactiveReroll);
  const [hearing, setHearing] = useState(false);
  const sight = useSight(sheet);
  const [checkSkill, setCheckSkill] = useState("");
  const map = useCheckEquipment(sheet, checkSkill === "survival" ? "map" : undefined, "Wayfinding");
  const bar = useCheckEquipment(sheet, "crowbar", "Leverage");
  const equipmentFor = (ability: string) => ability === "strength" ? bar : ability === "wisdom" ? map : undefined;
  const [checkTool, setCheckTool] = useState("");
  const selectedTool = sheet.checkTools.find((tool) => tool.id === checkTool);
  const [testDc, setTestDc] = useState<number | "">("");
  const invalidDc = testDc !== "" && (!Number.isInteger(testDc) || testDc < 1 || testDc > 99);
  const currentActor = encounter?.participantStates.find(p => p.participantId === encounter.currentParticipantId);
  const sharesTurn = currentActor?.controlling && currentActor.mountId === sheet.id;
  const deathSaveDue = sheet.hp.current === 0 && !sheet.deathSaves?.stable && !sheet.conditions.includes("dead") &&
    (!encounter || ((encounter.currentParticipantId === sheet.id || sharesTurn) && encounter.turnId !== sheet.deathSaves?.lastTurn));
  const encounterParticipant = encounter?.participantStates.find((participant) => participant.participantId === sheet.id);
  const slotCastUsed = encounterParticipant?.interactionUsages.some(usage =>
    usage.resource === "spellSlot" && usage.turnId === encounter?.turnId
  );
  const actionBudget = encounterParticipant?.resources.find((resource) => resource.resource === "action");
  const canAct = canRoll && !!encounter && canTakeAction(encounter, sheet.id);
  const bonusActionBudget = encounterParticipant?.resources.find((resource) => resource.resource === "bonusAction");
  const reactionBudget = encounterParticipant?.resources.find((resource) => resource.resource === "reaction");

  return (
    <section className="full-sheet">
      <div className="full-sheet-title">

        <div className="full-sheet-identity">
          <span className="full-sheet-portrait">{sheet.avatarUrl ? <img src={sheet.avatarUrl} alt="" draggable={false} /> : sheet.name.slice(0, 2).toUpperCase()}</span>
          <div>
            <h2>{sheet.name}</h2>
            <p className="status">
              {sheet.characterClass.nameLabel} {sheet.characterClass.level}
              {metadata ? ` · ${metadata}` : ""}
              {isDm && sheet.creatureTypes.length > 0 && <span> · Creature type · {sheet.creatureTypes.map(t => cleanName(t)).join(", ")}</span>}
            </p>
            {canRoll && (pendingRolls.length > 0 || resolvedRolls.length > 0) && (
              <button className="clear-rolls-button" onClick={() => onClearSheetRolls(sheet)} type="button">
                Clear Rolls
              </button>
            )}
          </div>
        </div>
      </div>
      <SheetCharges sheet={sheet} participant={encounterParticipant} />
      {circumstance}
      {isDm ? <>
        <EnvironmentToggle key={"water-" + sheet.id} sheet={sheet} {...markContext} />
        <EnvironmentToggle voice key={"voice-" + sheet.id} sheet={sheet} {...markContext} />
      </> : <>
        {sheet.underwater && <p>Underwater · Fire resistance</p>}
        {sheet.voiceBlocked && <p>Voice blocked · Cannot supply Verbal components.</p>}
      </>}
      {sheet.speechless && <p>Incapacitated · Cannot speak or take actions, Bonus Actions or Reactions.</p>}
      {sheet.kind === TokenKind.CHARACTER &&
        <Burning key={sheet.id + sheet.burning + markContext.turnId} {...markContext} sheet={sheet}
          canAct={canRoll && (!encounter || canAct)} review={markContext.readyReview}
          disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />}
      {canRoll && sheet.kind === TokenKind.CHARACTER &&
        <Lighting key={"lighting-" + sheet.id + markContext.turnId} {...markContext} sheet={sheet} review={markContext.readyReview}
          disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />}
      {canRoll && sheet.kind === TokenKind.CHARACTER &&
        <Tinderbox {...markContext} sheet={sheet} review={markContext.targetedReview}
          disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />}
      <GroundOil {...markContext} sheet={sheet} disabled={markContext.disabled || markContext.loadingTurn} />
      {canRoll && sheet.kind === TokenKind.CHARACTER &&
        <PourOil key={"pour-" + sheet.id + markContext.turnId} {...markContext} sheet={sheet} review={markContext.targetedReview}
          disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />}
      {sheet.coating && <Coating key={sheet.coating.revision} {...markContext} sheet={sheet} dm={isDm}
        disabled={markContext.disabled || markContext.loadingTurn} />}
      {sheet.kind === TokenKind.CHARACTER && <DailySupplies key={"intake-" + sheet.id} sheet={sheet} dm={isDm} {...markContext}
        disabled={markContext.disabled || markContext.loadingTurn || markContext.reportingBlocked} />}
      {sheet.loadOptions && <LoadControl key={"load-" + sheet.id + sheet.load?.revision} sheet={sheet} {...markContext}
        canEdit={canRoll} review={markContext.readyReview}
        disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />}
      {sheet.kind === TokenKind.CHARACTER && <Weather key={"weather-" + sheet.id} sheet={sheet} {...markContext}
        disabled={markContext.disabled || markContext.loadingTurn || markContext.reviewPending} />}
      {sheet.kind === TokenKind.CHARACTER && <IcePosition key={"ice-" + sheet.id} sheet={sheet} {...markContext}
        disabled={markContext.disabled || markContext.loadingTurn || markContext.reviewPending} />}
      {sheet.kind === TokenKind.CHARACTER && <Temperature key={"temperature-" + sheet.id} sheet={sheet} dm={isDm} {...markContext}
        disabled={markContext.disabled || markContext.loadingTurn || markContext.reviewPending} />}
      {sheet.kind === TokenKind.CHARACTER && <WaterExposure key={"WaterExposure-" + sheet.id} sheet={sheet} dm={isDm} {...markContext}
        disabled={markContext.disabled || markContext.loadingTurn} />}
      {isDm ? <Breathing key={"Breathing-" + sheet.id} sheet={sheet} {...markContext} inInitiative={!!encounterParticipant}
        disabled={markContext.disabled || markContext.loadingTurn} /> : sheet.breathing && <p>{breathLabel(sheet)}</p>}
      {canRoll && <details>
        <summary>Resolve fall{descentLabel(sheet) && " · " + descentLabel(sheet)}{sheet.flightLoss && " · if flying, check hover (" + sheet.flightLoss + ")"}</summary>
        <FallControl key={sheet.id + markContext.turnId} {...markContext} sheet={sheet} review={markContext.readyReview}
          disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />
      </details>}
      {canRoll && sheet.kind === TokenKind.CHARACTER &&
        (Object.keys(thrownGear) as Gear[]).map(gear =>
          <Flask key={gear + sheet.id + markContext.turnId} gear={gear} {...markContext} sheet={sheet} review={markContext.targetedReview}
            disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />)}
      {canRoll && <Influence key={"influence-" + sheet.id + markContext.turnId} {...markContext} sheet={sheet} />}
      {canRoll && <Hiding key={"hide-" + sheet.id + markContext.turnId} {...markContext} sheet={sheet} review={markContext.targetedReview} />}
      {canRoll && <Hiding search key={"search-" + sheet.id + markContext.turnId} {...markContext} sheet={sheet} review={markContext.targetedReview} />}
      {canRoll && <FirstAid key={`aid-${sheet.id}-${encounter?.turnId}`} {...markContext} sheet={sheet}
        encounter={encounter} review={markContext.targetedReview} />}
      {canRoll && sheet.pendingChoices.length > 0 && (
        <ProgressionChoicePanel sheet={sheet} onUpdateProgressionChoice={onUpdateProgressionChoice} />
      )}
      {encounter && (
        <div className="encounter-turn-notice">
          {deathSaveDue ? "Death save due · Roll in Saving Throws before advancing the turn" : encounter.currentParticipantId === sheet.id
            ? `Current turn · Action ${actionBudget?.current ?? 0}/${actionBudget?.maximum ?? 0} · Bonus Action ${bonusActionBudget?.current ?? 0}/${bonusActionBudget?.maximum ?? 0} · Reaction ${reactionBudget?.current ?? 0}/${reactionBudget?.maximum ?? 0}`
            : `Waiting for ${currentParticipantName ?? "current participant"} · Reactions ${reactionBudget?.current ?? 0}/${reactionBudget?.maximum ?? 0}`}
          {encounterParticipant?.usedQuickenedSpell && <span> · Quickened Spell used. Only cantrips for the rest of this turn.</span>}
          {slotCastUsed && <span> · Spell slot used this turn</span>}
          {sheet.hitDefense && <DefenseControl key={`defense-${sheet.id}`} {...markContext} sheet={sheet} canRoll={canRoll} />}
          {encounterParticipant && canRoll && sheet.kind === TokenKind.CHARACTER &&
            <RidingControl key={sheet.id + encounter.turnId + encounterParticipant.mountId} {...markContext} sheet={sheet}
              encounter={encounter} review={markContext.targetedReview}
              disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />}
          {encounterParticipant?.controlling && canRoll && encounter.currentParticipantId === sheet.id &&
            <DirectMount {...markContext} key={encounter.turnId + encounterParticipant.mountId} sheet={sheet} encounter={encounter}
              review={markContext.readyReview} disabled={markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />}
          {encounterParticipant && (canRoll || sheet.dodging) && (
            <DodgeControl key={sheet.id} {...markContext} sheet={sheet} available={canAct} />
          )}
          {encounterParticipant && canRoll && (
            <HelpControl key={`help-${sheet.id}-${encounter.turnId}`} {...markContext} sheet={sheet} encounter={encounter}
              review={markContext.targetedReview} />
          )}
          {encounterParticipant && canRoll && (
            <ReadyControl key={`ready-${sheet.id}-${encounter.turnId}`} {...markContext} sheet={sheet} encounter={encounter}
              review={markContext.readyReview} pendingProposal={markContext.pendingProposal} />
          )}
          {encounterParticipant && canRoll && sheet.stepWind && encounter.currentParticipantId === sheet.id &&
            <StepWind {...markContext} key={sheet.id + encounter.turnId} sheet={sheet} encounter={encounter}
              review={markContext.readyReview} disabled={markContext.disabled || (!isDm && markContext.pendingProposal)} />}
          {encounterParticipant && (canRoll || sheet.disengaged || sheet.dashes.length > 0) && (
            <MovementControl current={canRoll && encounter.status === "active" && encounter.currentParticipantId === sheet.id}
              review={markContext.readyReview} key={sheet.id + encounter.turnId} {...markContext}
              disabled={markContext.disabled || (!isDm && markContext.pendingProposal)} sheet={sheet} isDm={isDm} participants={encounter.participantStates}
              actionAvailable={canAct} bonusAvailable={canRoll && encounter.currentParticipantId === sheet.id &&
                encounter.status === "active" && (bonusActionBudget?.current ?? 0) > 0} />
          )}
          {encounterParticipant?.allowances.map(grant => {
            const source = sheet.resources.find(resource => resource.resource === grant.sourceResource);
            return (
              <span key={`${grant.sourceResource}-${grant.sourceGrantIndex}`}>
                {" · "}{source?.name ?? cleanName(grant.sourceResource)} · +{grant.amount} {grant.resource}
                {grant.allowedCategories.length > 0 && ` (${grant.allowedCategories.join(", ")})`}
              </span>
            );
          })}
        </div>
      )}

      <section className="sheet-panel proactive-resource-panel">
        {sheet.stowedFootwear?.map(pair =>
          <Footwear key={pair.revision} {...markContext} sheet={sheet} pair={pair} stored />)}
        {sheet.footwear && <Footwear key={sheet.footwear.revision} {...markContext} sheet={sheet} pair={sheet.footwear} />}
        <label className="proactive-dc-input">
          Skill for checks
          <select value={checkSkill} onChange={(event) => { map.reset(); bar.reset(); sight.reset(); setHearing(false); setCheckSkill(event.target.value); }}>
            <option value="">No skill</option>
            {sheet.skills.map((skill) => (
              <option key={skill.name} value={skill.name} disabled={sheet.unaware && skill.name === "perception"}>
                {cleanName(skill.name)} ({shortAbilityName(skill.ability)}){skill.proficiency === "none" ? "" : " · " + cleanName(skill.proficiency)}
              </option>
            ))}
          </select>
        </label>
        <HearingCheck sheet={sheet} checked={hearing} change={setHearing} />
        <SightCheck sheet={sheet} sight={sight} perception={checkSkill === "perception"} />
        <label className="proactive-dc-input">
          Tool for checks
          <select value={checkTool} onChange={(event) => { map.reset(); bar.reset(); setCheckTool(event.target.value); }}>
            <option value="">No tool</option>
            {sheet.checkTools.map((tool) => (
              <option key={tool.id} value={tool.id}>
                {tool.name} · {tool.trained ? "Trained" : "Untrained"}
              </option>
            ))}
          </select>
        </label>
        {map.control}
        {bar.control}
        {selectedTool && selectedTool.tasks.length > 0 &&
          <Utilize {...markContext} sheet={sheet} tool={selectedTool} skill={checkSkill}
            sound={{checked: hearing, change: setHearing}} sight={sight} sheetEquipment={equipmentFor(selectedTool.ability)}
            review={selectedTool.requiresSample ? markContext.targetedReview : markContext.readyReview}
            disabled={!canRoll || markContext.disabled || markContext.loadingTurn || (!isDm && markContext.pendingProposal)} />}
        <label className="proactive-dc-input">
          Check or save DC
          <input
            type="number"
            min={1}
            max={99}
            value={testDc}
            onChange={(event) => setTestDc(event.currentTarget.value === "" ? "" : Number(event.currentTarget.value))}
          />
        </label>
        {invalidDc && <small role="alert">Enter a whole DC from 1 to 99 or leave it blank.</small>}
        <small>For an improvised check, use Roll Check under the ability the DM calls for. The suggested ability is in parentheses.</small>
      </section>

      <div className="ability-grid">
        {scores.map(([ability, score]) => (
          <div key={ability}>
            <span>{shortAbilityName(ability)}</span>
            <strong>{score}</strong>
            <small>{formatSigned(Math.floor((score - 10) / 2))}</small>
            <div className="ability-roll-actions">
              <button disabled={!canRoll || invalidDc || !!sight.invalid || (sheet.unaware && (hearing || checkSkill === "perception")) || equipmentFor(ability)?.invalid} onClick={() => {
                onRollAbilityCheck(sheet, {
                  requiresHearing: hearing || undefined,
                  ...sight.params(ability === "wisdom" && checkSkill === "perception"),
                  ability, difficultyClass: testDc || undefined, skill: checkSkill || undefined,
                  tool: selectedTool?.id, ...equipmentFor(ability)?.params,
                });
                map.reset(); bar.reset(); sight.reset(); setHearing(false);
              }}>
                {sight.blocked || (hearing && sheet.deafened) ? "Record failure" : "Roll Check"}
              </button>
            </div>
            <InlineRolls
              pendingRolls={pendingRolls.filter((roll) => rollMatchesSourceAction(roll, SheetSectionType.ABILITY_SCORES, ability, "check"))}
              roller={sheet}
              rollDraggable={rollDraggable}
              onDragRollEnd={onDragRollEnd}
              onDragRollStart={onDragRollStart}
            />
          </div>
        ))}
      </div>

      <div className="sheet-stat-row">
        <SheetStat label="Armor" value={String(sheet.armorClass)} />
        <SheetStat label="Initiative" value={formatSigned(sheet.initiativeBonus)} />
        <SheetStat label="Speed" value={`${sheet.speed} ft`} />
        <SheetStat label="Proficiency" value={formatSigned(sheet.proficiencyBonus)} />
        <SheetStat label="HP" value={formatHp(sheet.hp)} />
        <SheetStat label="Temp HP" value={String(sheet.hp.temporary)} />
      </div>

      {sheet.speedBonuses.map(bonus => <small key={bonus.source}>
        {bonus.source} · +{bonus.feet} ft {bonus.active ? "before conditions and load" : "inactive with current equipment"}
      </small>)}
      {isDm && (sheet.kind === TokenKind.CHARACTER || sheet.tradeOpen != null)
        ? <NaturalSleep key={sheet.id} sheet={sheet} {...markContext} />
        : sheet.naturalSleep && <p>Natural sleep · The DM records waking.</p>}
      {sheet.knockoutResting != null && sheet.hp.current > 0 && (
        <p>Knocked out · {sheet.knockoutResting ? `Short Rest underway · ${Math.floor((sheet.knockoutRestSeconds ?? 0) / 60)} min recorded · DM confirms downtime in Short Rest` :
          "Short Rest interrupted"} · Healing or first aid ends the knockout.</p>
      )}
      {sheet.challengeRating && <small>Challenge rating {sheet.challengeRating}</small>}
      {sheet.printedInitiative && <small>Stat block Initiative {formatSigned(sheet.printedInitiative.modifier)} ({sheet.printedInitiative.score})</small>}
      {npcInitiative}
      {armorPreference}

      {(inspiration || proactiveResources.length > 0) && (
        <section className="sheet-panel proactive-resource-panel">
          {inspiration && (
            <div className="proactive-resource-row" role="group" aria-label="Heroic Inspiration">
              <strong>{inspiration.name}</strong>
              <small>After rolling, you can spend it to reroll one die. You must use the new result.</small>
              {awardInspiration}
              {isDm ? (
                <ResourceStepper
                  canRoll={!pendingDecision}
                  currentUses={inspiration.currentUses}
                  maxUses={inspiration.maxUses}
                  onUpdate={(currentUses) => onUpdateResource(sheet, inspiration.id, currentUses)}
                />
              ) : (
                <span>{inspiration.currentUses}/{inspiration.maxUses}</span>
              )}
            </div>
          )}
          {proactiveResources.map((resource) => (
            <div className="proactive-resource-row" key={resource.id}>
              <strong>{resource.name}</strong>
              <ResourceStepper
                canRoll={canRoll}
                currentUses={resource.currentUses}
                maxUses={resource.maxUses}
                onUpdate={(currentUses) => onUpdateResource(sheet, resource.id, currentUses)}
              />
              <label title={resource.proactiveReroll?.description}>
                <input
                  type="checkbox"
                  checked={preparedProactiveResource === resource.resource}
                  disabled={!canRoll || (resource.currentUses === 0 && preparedProactiveResource !== resource.resource)}
                  onChange={(event) => onPrepareProactiveResource(sheet, resource.resource, event.currentTarget.checked)}
                />
                Next roll
              </label>
            </div>
          ))}
        </section>
      )}

      <div className="sheet-columns">
        <section className="sheet-panel">
          <h2>Saving Throws</h2>
          {savePreference}
          <div className="saving-throw-list">
            {sheet.savingThrows.map((save) => (
              <div className="saving-throw-row" key={save.ability}>
                <span>
                  {cleanName(save.ability)} {save.proficient ? "*" : ""} <strong>{formatSigned(save.modifier)}</strong>
                </span>
                <button disabled={!canRoll || invalidDc || pendingDecision} onClick={() => onRollSavingThrow(sheet, save.ability, testDc || undefined)}>
                  Roll Save
                </button>
                <InlineRolls
                  pendingRolls={pendingRolls.filter((roll) => rollMatchesSourceAction(roll, SheetSectionType.ABILITY_SCORES, save.ability, "save"))}
                  roller={sheet}
                  rollDraggable={rollDraggable}
                  onDragRollEnd={onDragRollEnd}
                  onDragRollStart={onDragRollStart}
                />
              </div>
            ))}
            <div className="saving-throw-row">
              <span>Death Save
                {sheet.hp.current === 0 && !sheet.conditions.includes("dead") && (
                  <small aria-live="polite" style={{ display: "block" }}>
                    {sheet.deathSaves?.stable ? "Stable" :
                      `${sheet.deathSaves?.successes ?? 0}/3 successes · ${sheet.deathSaves?.failures ?? 0}/3 failures`}
                  </small>
                )}
              </span>
              <button disabled={!canRoll || !deathSaveDue} onClick={() => onRollDeathSavingThrow(sheet)}>
                Roll Save
              </button>
              <InlineRolls
                pendingRolls={pendingRolls.filter((roll) => rollMatchesSourceAction(roll, SheetSectionType.ABILITY_SCORES, AbilityRollType.DEATH_SAVE, AbilityRollType.DEATH_SAVE))}
                roller={sheet}
                rollDraggable={rollDraggable}
                onDragRollEnd={onDragRollEnd}
                onDragRollStart={onDragRollStart}
              />
            </div>
          </div>
        </section>

        <section className="sheet-panel">
          <h2>Passive</h2>
          {sheet.blinded && !sheet.unaware && <p>Blinded · Ordinary sight is unavailable. Check Blindsight for a specific subject. Other cues can still reveal activity.</p>}
          {sheet.deafened && !sheet.unaware && <p>Deafened · Cannot hear. Passive Perception still applies to other cues.</p>}
          {sheet.unaware && <p>Unaware of surroundings. Passive Perception is unavailable. Sight, hearing and other senses cannot reveal nearby activity.</p>}
          <div className="compact-list">
            {Object.entries(sheet.passiveChecks).map(([name, value]) => (
              <span key={name}>
                {cleanName(name)} <strong>{value}</strong>
              </span>
            ))}
          </div>
        </section>

        <ConditionPanel trackProne={!isDm && !!encounterParticipant} canRoll={canRoll} sheet={sheet} onUpdateCondition={onUpdateCondition} onUpdateExhaustion={onUpdateExhaustion} />
        {sheet.ongoingEffects.length > 0 && (
          <section className="sheet-panel">
            <h2>Active Effects</h2>
            <div className="compact-list">
              {sheet.ongoingEffects.map((active) => {
                const manual = active.effect.endingConditions.some((ending) => ending.endingCondition === "manual");
                return <span key={`${active.id.resolutionSeed}:${active.id.effectNodeId.path.join(".")}`}>
                  {active.sourceLabel}
                  {manual && (
                    <button
                      disabled={!canRoll}
                      onClick={() => onRemoveOngoingEffect(sheet, active.id.resolutionSeed, active.id.effectNodeId.path)}
                    >
                      Remove
                    </button>
                  )}
                </span>;
              })}
            </div>
          </section>
        )}
        {(isDm || hasDamageDefenses(sheet)) && (
          <DamageDefensePanel isDm={isDm} sheet={sheet} onUpdateDamageDefense={onUpdateDamageDefense} />
        )}
      </div>

      <SheetAbilityList
        canRoll={canRoll}
        pendingRolls={pendingRolls}
        resolvedRolls={resolvedRolls}
        rollDraggable={rollDraggable}
        sheet={sheet}
        onDragRollEnd={onDragRollEnd}
        onDragRollStart={onDragRollStart}
        onRollResourceAction={onRollResourceAction}
        onUpdateResource={onUpdateResource}
      />

      {sheet.heldSpell && canRoll && <ReleaseSpell key={sheet.heldSpell.id + encounter?.turnId}
        {...markContext} sheet={sheet} canReact={encounter?.status === "active" && (reactionBudget?.current ?? 0) > 0} />}
      <ProtectionStatus key={"protection-" + sheet.id} {...markContext} sheet={sheet} />
      <WeaponBond key={"bond-" + sheet.id} {...markContext} sheet={sheet} isDm={isDm}
        hasBonus={!encounter || (encounter.currentParticipantId === sheet.id && (bonusActionBudget?.current ?? 0) > 0)} />
      <ResourceExchange key={"exchange-" + sheet.id} {...markContext} sheet={sheet}
        hasBonus={!encounter || (encounter.currentParticipantId === sheet.id && (bonusActionBudget?.current ?? 0) > 0)} />
      <SheetSpellList
        markContext={markContext}
        slotCastUsed={!!slotCastUsed}
        usedQuickened={!!encounterParticipant?.usedQuickenedSpell}
        canQuicken={!encounter || (encounter.currentParticipantId === sheet.id && !encounterParticipant?.castLevelledSpell
          && (bonusActionBudget?.current ?? 0) > 0)}
        canRoll={canRoll}
        pendingRolls={pendingRolls}
        resolvedRolls={resolvedRolls}
        rollDraggable={rollDraggable}
        sheet={sheet}
        onDragRollEnd={onDragRollEnd}
        onDragRollStart={onDragRollStart}
        onRollSpellAttack={onRollSpellAttack}
        onRollSpellDamage={onRollSpellDamage}
        onRollBoundWeaponSpell={onRollBoundWeaponSpell}
        onRollSpellHealing={onRollSpellHealing}
        onRollSpellTemporaryHitPoints={onRollSpellTemporaryHitPoints}
        onRollSpellEffect={onRollSpellEffect}
        onUpdateResource={onUpdateResource}
      />

      <section className="attack-list sheet-panel">
        <h2>Attacks</h2>
        {canRoll && <button type="button" onClick={() => openQuickAction({sheetId:sheet.id, abilityKey:"improvised"})}>
          Improvised weapon…</button>}
        {unarmedActions}
        {sheet.attacks.map((attack) => {
          const weaponOption = attack.weaponAttackOptions?.find(o => o.id === selectedWeaponOptions[attack.id])?.id
            ?? attack.weaponAttackOptions?.[0]?.id;
          const damageDie = attack.weaponAttackOptions?.find(o => o.id === weaponOption)?.damageDie ?? attack.damageDie;
          return <div className="attack-actions" key={attack.id}>
            <span>
              {attack.name} · {(attack.weaponAttackOptions?.length ?? 0) < 2 && `${attack.abilityLabel} · `}{damageDie} {attack.damageTypeLabel}
              {attack.ammunition && <small> · {attack.ammunition}</small>}
              {attack.reachFeet && !attack.weaponRanges?.[weaponOption ?? ""] && <small> · Reach {attack.reachFeet} ft</small>}
              {canRoll && <button type="button" onClick={() => openQuickAction({
                sheetId: sheet.id, attackId: attack.id, weaponOption
              })}>Quick action…</button>}
              {canRoll && attack.bonusStrike && <button type="button" onClick={() => openQuickAction({
                sheetId: sheet.id, attackId: attack.id, weaponOption, bonusStrike: true
              })}>Bonus Unarmed Strike…</button>}
              {canRoll && attack.flurryEligible && sheet.flurry && <button type="button" onClick={() => openQuickAction({
                sheetId: sheet.id, abilityKey: "flurry/attack/" + attack.id, weaponOption
              })}>Flurry of Blows · {sheet.flurry.strike}/{sheet.flurry.total}…</button>}
              {attack.activeSpellConditions?.map((spellId) => (
                <small className="attack-condition-pill" key={spellId}>{cleanName(spellId)}</small>
              ))}
            </span>
            {attack.weaponAttackOptions && attack.weaponAttackOptions.length > 1 && (
              <select
                disabled={!canRoll}
                aria-label={`${attack.name} attack option`}
                value={weaponOption}
                onChange={(event) => setSelectedWeaponOptions((current) => ({
                  ...current,
                  [attack.id]: event.target.value,
                }))}
              >
                {attack.weaponAttackOptions.map((option) => (
                  <option key={option.id} value={option.id}>{option.label}</option>
                ))}
              </select>
            )}
            <button
              disabled={!canRoll || !attack.available}
              title={attack.unavailableReason}
              onClick={() => attack.weaponRanges?.[weaponOption ?? ""]
                ? openQuickAction({ sheetId: sheet.id, attackId: attack.id, weaponOption })
                : onRollAttack(sheet, attack.id, weaponOption)}
            >
              Attack
            </button>
            <InlineRolls
              pendingRolls={pendingRolls.filter((roll) => rollMatchesSource(roll, SheetSectionType.ATTACKS, attack.id))}
              resolvedRolls={resolvedRolls.filter(entry => rollMatchesSource(entry.roll, SheetSectionType.ATTACKS, attack.id))}
              roller={sheet}
              rollDraggable={rollDraggable}
              onDragRollEnd={onDragRollEnd}
              onDragRollStart={onDragRollStart}
            />
          </div>;
        })}
      </section>

      <section className="sheet-panel">
        <h2>Skills</h2>
        <div className="skill-grid">
          {sheet.skills.map((skill) => (
            <span key={skill.name} className={skill.proficiency !== "none" ? "proficient" : ""}>
              {cleanName(skill.name)} <strong>{formatSigned(skill.modifier)}</strong>
            </span>
          ))}
        </div>
      </section>

      {inventory}
      {(sheet.features.length > 0 || sheet.proficiencies.length > 0 || sheet.equipment.length > 0 || hasPurseCoins(sheet)) && (
        <div className="sheet-columns">
          {sheet.features.length > 0 && (
            <section className="sheet-panel">
              <h2>Features</h2>
              <div className="feature-list">
                {sheet.features.map((feature) => (
                  <article key={feature.id}>
                    <strong>{feature.name}</strong>
                    <span>
                      {feature.source}
                      {feature.source ? " · " : ""}
                      {feature.activationLabel}
                    </span>
                    {feature.description && <p>{feature.description}</p>}
                    <RollActionList
                      canRoll={canRoll}
                      pendingRolls={pendingRolls.filter((roll) => rollMatchesSource(roll, SheetSectionType.FEATURES, feature.id))}
                      roller={sheet}
                      rollDraggable={rollDraggable}
                      rollActions={feature.rollActions ?? []}
                      onDragRollEnd={onDragRollEnd}
                      onDragRollStart={onDragRollStart}
                      onRollAction={() => undefined}
                    />
                  </article>
                ))}
              </div>
            </section>
          )}

          {sheet.proficiencies.length > 0 && (
            <section className="sheet-panel">
              <h2>Proficiencies</h2>
              <div className="tag-list">{sheet.proficiencies.map((proficiency) => <span key={proficiency}>{proficiency}</span>)}</div>
            </section>
          )}

          {!inventory && hasPurseCoins(sheet) && (
            <section className="sheet-panel">
              <h2>Purse</h2>
              <div className="purse-list">
                <span>{sheet.purse.gold} GP</span>
                <span>{sheet.purse.silver} SP</span>
                <span>{sheet.purse.copper} CP</span>
              </div>
            </section>
          )}

          {sheet.equipment.length > 0 && (
            <section className="sheet-panel">
              <h2>Equipment</h2>
              {gripBlocked && <small>Cannot hold gear. Dropped items appear as Carried. Confirm retrieval with the DM after recovery.</small>}
              <div className="equipment-list">
                {sheet.equipment.map((item) => (
                  <div className="equipment-row" key={item.id}>
                    <span>
                      <strong>{item.name}</strong>
                      {item.quantity > 1 ? ` x${item.quantity}` : ""}
                      <small>{item.itemTypeLabel} · {item.slotLabel}</small>
                      {item.gripNote && <small>{item.gripNote}</small>}
                    </span>
                    <select disabled={!canRoll} value={item.slot} onChange={(event) => onUpdateEquipmentSlot(sheet, item.id, event.target.value as EquipmentSlot)}>
                      {equipmentSlotOptions(item).map((slot) => (
                        <option key={slot} value={slot} disabled={gripBlocked && ["mainHand", "offHand", "twoHands"].includes(slot)}>
                          {cleanName(slot)}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </section>
  );
}

function SheetSpellList({
  markContext,
  canRoll,
  slotCastUsed,
  usedQuickened,
  canQuicken,
  onDragRollEnd,
  onDragRollStart,
  onRollSpellAttack,
  onRollSpellDamage,
  onRollBoundWeaponSpell,
  onRollSpellHealing,
  onRollSpellTemporaryHitPoints,
  onRollSpellEffect,
  onUpdateResource,
  pendingRolls,
  resolvedRolls = [],
  rollDraggable,
  sheet
}: {
  canRoll: boolean;
  markContext: SheetContext;
  slotCastUsed: boolean;
  usedQuickened: boolean;
  canQuicken: boolean;
  onDragRollEnd: () => void;
  onDragRollStart: (rollId: string, preserveRoll: boolean) => void;
  onRollSpellAttack: (sheet: CharacterSheet, spellId: string, spellSlotLevel?: number) => void;
  onRollSpellDamage: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number, instanceIndex?: number, choiceIndex?: number) => void;
  onRollBoundWeaponSpell: (sheet: CharacterSheet, spellId: string, effectIndex: number, equipmentInstanceId: string, choiceIndex?: number) => void;
  onRollSpellHealing: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number) => void;
  onRollSpellTemporaryHitPoints: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number) => void;
  onRollSpellEffect: (sheet: CharacterSheet, spellId: string, effectIndex: number, spellSlotLevel?: number, choiceIndex?: number, equipmentInstanceId?: string) => void;
  onUpdateResource: (sheet: CharacterSheet, resourceId: string, currentUses: number) => void;
  pendingRolls: RollPayload[];
  resolvedRolls?: ResolvedCard[];
  rollDraggable: boolean;
  sheet: CharacterSheet;
}) {
  const [quickened, setQuickened] = useState<string>();
  const [selectedSpellSlots, setSelectedSpellSlots] = useState<Record<string, string>>({});
  const [selectedSpellChoices, setSelectedSpellChoices] = useState<Record<string, number>>({});
  const repeated = sheet.activeConcentration?.repeatedAttack;
  const movementSpell = sheet.activeConcentration?.movementSpell;
  if (!movementSpell && !sheet.timedCasts?.length && !repeated && !missingPreparation(sheet) && !sheet.tableCasts?.length && !sheet.activeConcentration?.ritualActionsLeft && sheet.spells.length === 0 && sheet.spellbook.length === 0) return null;

  return (
    <section className="sheet-panel">
      <h2>Spells</h2>
      {canRoll && movementSpell && <article className="spell-row">
        <strong>{sheet.activeConcentration?.spellName}</strong>
        <small>Concentration · {movementSpell.remaining} rounds left</small>
        <button type="button" disabled={markContext.disabled} onClick={() => openQuickAction({
          sheetId: sheet.id, abilityKey: "end-movement/" + movementSpell.startedAt
        })}>End Concentration…</button>
      </article>}
      {canRoll && sheet.timedCasts?.map(cast => <article className="spell-row" key={cast.castId}>
        <strong>{cast.name}</strong>
        <small>{timedCastDetail(cast)}</small>
        {cast.blocked ? <small>Cannot dismiss while Incapacitated</small> :
          <button type="button" disabled={markContext.disabled} onClick={() => openQuickAction({
            sheetId: sheet.id, abilityKey: "dismiss-timed/" + cast.castId
          })}>Dismiss {cast.name}…</button>}
      </article>)}
      {repeated && <RepeatedAttack {...markContext} sheet={sheet} review={markContext.targetedReview}
        disabled={markContext.disabled || markContext.pendingProposal}
        key={[markContext.turnId, repeated.startedAt, repeated.revision].join("/")} />}
      {missingPreparation(sheet) && <ConjuredWeapon {...markContext} sheet={sheet} />}
      <TableCasting key={"TableCasting-" + sheet.id} {...markContext} sheet={sheet} slotUsed={slotCastUsed} quickened={usedQuickened} />
      {sheet.spells.length > 0 && <div className="spell-list">
        {sheet.spells.map((spell) => {
          const resource = spell.resourceId ? sheet.resources.find((candidate) => candidate.resource === spell.resourceId) : undefined;
          const matchingRolls = pendingRolls.filter((roll) => rollMatchesSource(roll, SheetSectionType.SPELLS, spell.castKey));
          const matchingResolvedRolls = resolvedRolls.filter((entry) => rollMatchesSource(entry.roll, SheetSectionType.SPELLS, spell.castKey));
          const slotControlKey = spell.castKey;
          const paymentId = (slot: { slotLevel: number; pactSlot: boolean }) =>
            (slot.pactSlot ? "pact-" : "") + slot.slotLevel;
          const paidParts = sheet.spellParts.filter(part => part.castKey === spell.castKey);
          const payments = spell.controls.castOptions;
          const freeCast = spell.controls.allowsFreeCast;
          const cached = selectedSpellSlots[slotControlKey];
          const paidIds = new Set(paidParts.map(paymentId));
          const payment = paidParts.length ? (paidIds.has(cached) ? cached : paymentId(paidParts[0])) : cached;
          const selectedCastOption = payment === undefined && !freeCast
            ? payments[0] : payments.find(o => paymentId(o) === payment);
          const needsPayment = !!payment && payment !== "0" && !selectedCastOption;
          const selectedSlotLevel = selectedCastOption?.slotLevel;
          const prefix = selectedCastOption?.pactSlot ? "pact-" : "";
          const actions = selectedCastOption?.actions ?? spell.controls.actions;
          const isMark = spell.id === "hunterSMark";
          const paysSlot = spell.controls.requiresSpellSlot || (freeCast && selectedSlotLevel !== undefined);
          const option = spell.quickened;
          const canSelect = !!option && canQuicken && !paidParts.length
            && sheet.resources.some(r => r.resource === option.resource && r.currentUses >= option.amount);
          const selected = canSelect && quickened === option?.key;
          const castingKey = prefix + (selected && option ? option.key : spell.castKey);
          const dart = spell.mechanics?.readyDartsBlockedBy && actions.find(a => a.kind === "damage");
          const castKey = () => {
            setQuickened(undefined);
            return castingKey;
          };
          const spellCanRoll = canRoll && !spell.castBlock && !needsPayment && !(slotCastUsed && paysSlot) && !(usedQuickened && spell.level > 0)
            && (!spell.controls.requiresSpellSlot || selectedSlotLevel !== undefined)
            && (freeCast
              ? selectedSlotLevel !== undefined || (resource?.currentUses ?? 0) > 0
              : !resource || resource.currentUses > 0);
          const tags = [
            spell.sourceLabel,
            spell.level === 0 ? "Cantrip" : `Level ${spell.level}`,
            spell.schoolLabel,
            spell.castingAbilityLabel,
            spell.ritual ? "Ritual" : "",
            spell.concentration ? "Concentration" : ""
          ].filter(Boolean);

          return (
            <article className="spell-row" key={spell.castKey}>
              <div>
                <strong>{spell.nameLabel}</strong>
                {canRoll && actions.length > 0 && <button type="button" onClick={() => openQuickAction({
                  sheetId: sheet.id, castKey: spell.castKey, cost: payment, quicken: selected
                })}>Quick action…</button>}
                <span>{tags.join(" · ")}</span>
                {spell.castBlock && !paidParts.length && <small>{spell.castBlock}</small>}
                <small>
                  {spell.castingTimeLabel} · {spell.targeting.summary} · {spell.duration.summary} · {spell.componentsLabel.join(", ")}
                  {spell.reset !== "none" ? ` · ${spell.resetLabel}` : ""}
                </small>
              </div>
              {resource && (
                <ResourceStepper
                  canRoll={canRoll}
                  currentUses={resource.currentUses}
                  maxUses={resource.maxUses}
                  onUpdate={(currentUses) => onUpdateResource(sheet, resource.id, currentUses)}
                />
              )}
              {spell.targeting.attackNote && <p>{spell.targeting.attackNote}</p>}
              {spell.description && <p>{spell.description}</p>}
              {spell.mechanics?.hitDefense && markContext.turnId && <DefenseHint />}
              {(spell.conjuredWeapon || spell.area || spell.protection || isMark || actions.length > 0 || matchingRolls.length > 0 || matchingResolvedRolls.length > 0) && (
                <div className="inline-roll-area">
                  {(spell.conjuredWeapon || spell.area || spell.protection || isMark || actions.length > 0) && (
                    <div className="roll-action-buttons">
                      {option && !paidParts.length && (
                        <label>
                          <input type="checkbox" checked={selected} disabled={!canSelect || !spellCanRoll}
                            onChange={event => setQuickened(event.target.checked ? option.key : undefined)} />
                          Quickened Spell · Bonus Action · {option.amount} Sorcery Points
                        </label>
                      )}
                      {(!spell.conjuredWeapon || sheet.activeConcentration?.conjuredWeapon?.castKey !== spell.castKey)
                        && (payments.length > 0 || needsPayment) && (
                        <select
                          disabled={!canRoll || paidIds.size === 1}
                          aria-label={`Casting cost for ${spell.nameLabel} (${spell.sourceLabel})`}
                          value={selectedCastOption ? paymentId(selectedCastOption) : needsPayment ? "" : "0"}
                          onChange={(event) => setSelectedSpellSlots((current) => ({ ...current, [slotControlKey]: event.target.value }))}
                        >
                          {needsPayment && <option value="" disabled>Selected slot unavailable</option>}
                          {freeCast && <option value={0} disabled={!!paidIds.size && !paidIds.has("0")}>Free cast ({resource?.currentUses ?? 0} left)</option>}
                          {payments.map(slot => (
                            <option key={paymentId(slot)} value={paymentId(slot)}
                              disabled={paidIds.size ? !paidIds.has(paymentId(slot)) : slotCastUsed}>
                              {slot.pactSlot ? "Pact Magic · " : ""}L{slot.slotLevel}
                            </option>
                          ))}
                        </select>
                      )}
                      {markContext.turnId && spell.canHold && !selected && <HoldSpell
                        key={sheet.id + spell.castKey + prefix + selectedSlotLevel + markContext.turnId}
                        {...markContext} sheet={sheet} name={spell.nameLabel} castKey={prefix + spell.castKey}
                        slot={selectedSlotLevel} protection={!!spell.protection} canCast={spellCanRoll} />}
                      {spell.repeatedAttack?.optionalOpening && <RepeatedAttack {...markContext} sheet={sheet}
                        key={[castingKey, selectedSlotLevel, markContext.turnId].join("/")}
                        placement={{ spell, castKey: castingKey, slot: selectedSlotLevel }} review={markContext.targetedReview}
                        disabled={markContext.disabled || markContext.pendingProposal || !spellCanRoll} />}
                      {spell.conjuredWeapon && <ConjuredWeapon {...markContext} sheet={sheet} spell={spell}
                        key={[castingKey, selectedSlotLevel, markContext.turnId, sheet.activeConcentration?.conjuredWeapon?.startedAt,
                          sheet.activeConcentration?.conjuredWeapon?.revision].join("/")}
                        castKey={castingKey} slot={selectedSlotLevel} canCast={spellCanRoll}
                        disabled={!canRoll || markContext.disabled || markContext.pendingProposal}
                        review={markContext.targetedReview} reviewCast={markContext.readyReview} />}
                      {spell.area && <SustainedArea key={sheet.id + ":" + sheet.activeConcentration?.area?.startedAt}
                        {...markContext} sheet={sheet} spell={spell} castKey={castKey} slot={selectedSlotLevel}
                        pending={pendingRolls.some(roll => roll.areaStrike)} canCast={spellCanRoll} />}
                      {spell.protection && <ProtectionCast key={sheet.id + ":" + selectedSlotLevel}
                        {...markContext} sheet={sheet} castKey={castKey} slot={selectedSlotLevel} canCast={spellCanRoll}
                        name={spell.nameLabel} limit={1 + ((selectedSlotLevel ?? spell.level) - spell.level) * spell.protection.extraTargets} />}
                      {isMark && <MarkControl {...markContext} sheet={sheet} castKey={prefix + spell.castKey}
                        slot={selectedSlotLevel} canCast={spellCanRoll} />}
                      {canRoll && dart && !paidParts.length && <DartVolley
                        key={[sheet.id, castingKey, selectedSlotLevel, markContext.turnId, dart.instanceCount].join("/")}
                        {...markContext} sheet={sheet} spell={spell} castKey={castingKey} slot={selectedSlotLevel}
                        review={markContext.targetedReview} count={dart.instanceCount} done={() => setQuickened(undefined)}
                        disabled={markContext.disabled || markContext.pendingProposal || !spellCanRoll} />}
                      {dart && <ManualDartHint />}
                      {actions.map((action, actionIndex) => {
                        const choiceKey = `${spell.source}:${spell.castKey}:${action.kind}:${action.effectIndex ?? actionIndex}`;
                        const selectedChoice = selectedSpellChoices[choiceKey] ?? action.choices[0]?.index ?? 0;
                        const choiceIndex = action.choices.length > 0 ? selectedChoice : undefined;
                        const effectIndex = action.effectIndex ?? 0;
                        const paid = paidParts.find(part => part.effectIndex === effectIndex
                          && part.pactSlot === !!selectedCastOption?.pactSlot
                          && part.slotLevel === (selectedSlotLevel ?? 0) && part.choiceIndex === (choiceIndex ?? 0));
                        return (
                          <span className="spell-roll-control" key={`${action.kind}-${effectIndex}-${action.attackId ?? actionIndex}-${action.damageType ?? ""}`}>
                            {action.choices.length > 0 && (
                              <select
                                disabled={!spellCanRoll}
                                value={selectedChoice}
                                onChange={(event) => setSelectedSpellChoices((current) => ({ ...current, [choiceKey]: Number(event.target.value) }))}
                              >
                                {action.choices.map((choice) => (
                                  <option key={choice.index} value={choice.index}>{choice.label}</option>
                                ))}
                              </select>
                            )}
                            {action.kind === "attack" && (
                              <button disabled={!spellCanRoll} onClick={() => onRollSpellAttack(sheet, castKey(), selectedSlotLevel)}>{action.label}</button>
                            )}
                            {action.kind === "damage" && !spell.repeatedAttack?.opening && Array.from({ length: action.instanceCount }, (_value, instanceIndex) => (
                              <button
                                disabled={(!!dart && markContext.pendingProposal) || (paid ? !canRoll || !paid.remaining.includes(instanceIndex) : !spellCanRoll)}
                                key={instanceIndex}
                                onClick={() => onRollSpellDamage(sheet, castKey(), effectIndex, selectedSlotLevel, action.instanceCount > 1 ? instanceIndex : undefined, choiceIndex)}
                              >
                                {action.label}{action.instanceCount > 1 ? ` ${instanceIndex + 1}` : ""}
                              </button>
                            ))}
                            {action.kind === "healing" && (
                              <button disabled={!spellCanRoll} onClick={() => onRollSpellHealing(sheet, castKey(), effectIndex, selectedSlotLevel)}>{action.label}</button>
                            )}
                            {action.kind === "temporaryHitPoints" && (
                              <button disabled={!spellCanRoll} onClick={() => onRollSpellTemporaryHitPoints(sheet, castKey(), effectIndex, selectedSlotLevel)}>{action.label}</button>
                            )}
                            {action.kind === "effect" && spell.movementSpell && (
                              <button disabled={!spellCanRoll} onClick={() => openQuickAction({
                                sheetId: sheet.id, castKey: spell.castKey, cost: payment, quicken: selected
                              })}>{action.label}</button>
                            )}
                            {action.kind === "effect" && !spell.movementSpell && (
                              <>
                                {(spell.targeting.reactionGroup || !!spell.targeting.willingTouchesPerLevel) && <button disabled={!spellCanRoll} onClick={() => openQuickAction({
                                  sheetId: sheet.id, castKey: spell.castKey, cost: payment
                                })}>{action.label}</button>}
                                <button disabled={!spellCanRoll} onClick={() => onRollSpellEffect(sheet, castKey(), effectIndex, selectedSlotLevel, choiceIndex)}>
                                  {(spell.targeting.reactionGroup || !!spell.targeting.willingTouchesPerLevel) ? "Manual roll · one recipient" : action.label}
                                </button>
                              </>
                            )}
                            {action.kind === "boundWeaponAttack" && action.attackId && (
                              <button disabled={!spellCanRoll} onClick={() =>
                                sheet.attacks.find(a => a.id === action.attackId)?.weaponRanges?.[""]
                                  ? openQuickAction({ sheetId: sheet.id, castKey: spell.castKey, cost: payment,
                                      quicken: selected, boundWeapon: action.attackId, choice: choiceIndex })
                                  : onRollBoundWeaponSpell(sheet, castKey(), effectIndex, action.attackId!, choiceIndex)}>{action.label}</button>
                            )}
                            {action.kind === "boundWeaponEffect" && action.attackId && (
                              <button disabled={!spellCanRoll} onClick={() => onRollSpellEffect(sheet, castKey(), effectIndex, selectedSlotLevel, choiceIndex, action.attackId!)}>{action.label}</button>
                            )}
                          </span>
                        );
                      })}
                    </div>
                  )}
                  <InlineRolls
                    pendingRolls={matchingRolls}
                    resolvedRolls={matchingResolvedRolls}
                    roller={sheet}
                    rollDraggable={rollDraggable}
                    onDragRollEnd={onDragRollEnd}
                    onDragRollStart={onDragRollStart}
                  />
                </div>
              )}
            </article>
          );
        })}
      </div>}
      {sheet.spellbook.length > 0 && (
        <>
          <h3>Spellbook</h3>
          <div className="spell-list">
            {sheet.spellbook.map((spell) => {
              const tags = [
                spell.level === 0 ? "Cantrip" : `Level ${spell.level}`,
                spell.schoolLabel,
                spell.ritual ? "Ritual" : "",
                spell.concentration ? "Concentration" : ""
              ].filter(Boolean);

              return (
                <article className="spell-row" key={`spellbook:${spell.id}`}>
                  <div>
                    <strong>{spell.nameLabel}</strong>
                    <span>{tags.join(" · ")}</span>
                    <small>
                      {spell.castingTimeLabel} · {spell.targeting.summary} · {spell.duration.summary} · {spell.componentsLabel.join(", ")}
                    </small>
                  </div>
                </article>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}

function SheetStat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
