import { useEffect, useRef } from "react";

import { ResolutionPromptPanel } from "./sheet/ResolutionPromptPanel";
import { BoardView } from "./board/BoardView";
import { useBoardInteractions } from "./hooks/useBoardInteractions";
import { useRoomConnection } from "./hooks/useRoomConnection";
import { useSheetActions } from "./hooks/useSheetActions";
import { getDefaultWebSocketUrl, getInitialRoute } from "./routing";
import { MarchPanel } from "./sheet/MarchPanel";
import { RestDicePanel } from "./sheet/RestDicePanel";
import { InspirationAwardPanel, InspirationPanel } from "./sheet/InspirationPanel";
import { SaveChoicePanel } from "./sheet/SaveChoicePanel";
import { characterLabel } from "./sheet/sheetUtils";
import { SheetView } from "./sheet/SheetView";

const INITIAL_ROUTE = getInitialRoute();
const WS_URL = import.meta.env.VITE_WS_URL ?? getDefaultWebSocketUrl();

export function App() {
  const pendingTokenRadiiRef = useRef<Map<string, number>>(new Map());
  const view = INITIAL_ROUTE.view;
  const room = useRoomConnection({
    roomId: INITIAL_ROUTE.roomId,
    requestedPlayerKey: INITIAL_ROUTE.playerKey,
    view,
    webSocketUrl: WS_URL,
    pendingTokenRadiiRef
  });
  const isDm = room.playerKey === "dm";
  const sheetActions = useSheetActions({
    roomId: INITIAL_ROUTE.roomId,
    playerKey: room.playerKey,
    turnId: room.encounter?.turnId,
    loadSheets: room.loadSheets,
    setSheets: room.setSheets,
    setRolls: room.setRolls,
    setResolutionPrompts: room.setResolutionPrompts,
    setRestPrompts: room.setRestPrompts,
    setShortRests: room.setShortRests,
    setPendingSaveChoices: room.setPendingSaveChoices,
    setPendingInspiration: room.setPendingInspiration,
    setInspirationAwards: room.setInspirationAwards,
    setPreparedProactiveResources: room.setPreparedProactiveResources,
    setRollHistory: room.setRollHistory,
    setSheetStatus: room.setSheetStatus
  });
  const boardInteractions = useBoardInteractions({
    roomId: INITIAL_ROUTE.roomId,
    playerKey: room.playerKey,
    isDm,
    assets: room.assets,
    board: room.board,
    fog: room.fog,
    tokens: room.tokens,
    send: room.send,
    setTokens: room.setTokens,
    pendingTokenRadiiRef
  });

  useEffect(() => {
    document.title = view === "sheet" ? "DnD Sheets" : "DnD Board";
  }, [view]);

  function rollerName(id: string) {
    const sheet = room.sheets.find(s => s.id === id);
    return sheet ? characterLabel(sheet, room.sheets) : id;
  }
  const diceChoice = room.shortRests?.timing?.choice;
  const timing = room.shortRests?.timing;
  const traveler = timing?.marchSaves?.[0];
  const deciding = !!(diceChoice || room.pendingSaveChoices.length || room.inspirationAwards.length ||
    room.pendingInspiration.length || room.resolutionPrompts.length);
  const held = deciding || !!traveler;
  const decisions = held && (
    <RollDecisionDialog>
      {!deciding && traveler && timing && <MarchPanel key={timing.revision} timing={timing}
        name={rollerName(traveler)} roomId={INITIAL_ROUTE.roomId} playerKey={room.playerKey}
        canRoll={isDm || room.sheets.some(s => s.id === traveler && s.owner === room.playerKey)}
        reload={room.loadSheets} />}
      {diceChoice && <RestDicePanel key={diceChoice.id} choice={diceChoice} roomId={INITIAL_ROUTE.roomId}
        playerKey={room.playerKey} reload={room.loadSheets} />}
      {room.pendingSaveChoices.map((choice) => (
        <SaveChoicePanel key={choice.id} choice={choice} roomId={INITIAL_ROUTE.roomId}
          playerKey={room.playerKey} reload={room.loadSheets} />
      ))}
      {room.inspirationAwards.map((award) => (
        <InspirationAwardPanel key={award.id} award={award} roomId={INITIAL_ROUTE.roomId}
          playerKey={room.playerKey} reload={room.loadSheets} />
      ))}
      {room.pendingInspiration.map((choice) => (
        <InspirationPanel
          key={choice.id}
          choice={choice}
          name={rollerName(choice.sheetId)}
          roomId={INITIAL_ROUTE.roomId}
          playerKey={room.playerKey}
          reload={room.loadSheets}
        />
      ))}
      <ResolutionPromptPanel isDm={isDm} prompts={room.resolutionPrompts} reload={() => room.loadSheets(false, true)} onRespond={sheetActions.respondToResolutionPrompt} />
    </RollDecisionDialog>
  );

  if (view === "sheet") {
    return (<>
      <SheetView
        thinIce={room.thinIce} shortRests={room.shortRests} lastReview={room.lastReview} actionPolicy={room.actionPolicy} proposals={room.proposals}
        connection={room.connection}
        encounter={room.encounter}
        expandedSheetId={room.expandedSheetId}
        isDm={isDm}
        onReloadSheets={room.loadSheets}
        onCreateCharacter={sheetActions.createCharacter}
        onExpand={room.setExpandedSheetId}
        onEncounterChange={room.setEncounter}
        onRollDamage={sheetActions.rollDamage}
        onRollAttack={sheetActions.rollAttack}
        onRollAbilityCheck={sheetActions.rollAbilityCheck}
        onRollResourceAction={sheetActions.rollResourceAction}
        onRollSavingThrow={sheetActions.rollSavingThrow}
        onRollDeathSavingThrow={sheetActions.rollDeathSavingThrow}
        onRollSpellAttack={sheetActions.rollSpellAttack}
        onRollSpellDamage={sheetActions.rollSpellDamage}
        onRollBoundWeaponSpell={sheetActions.rollBoundWeaponSpell}
        onRollSpellHealing={sheetActions.rollSpellHealing}
        onRollSpellTemporaryHitPoints={sheetActions.rollSpellTemporaryHitPoints}
        onRollSpellEffect={sheetActions.rollSpellEffect}
        onRollAdHocDice={sheetActions.rollAdHocDice}
        onClearSheetRolls={sheetActions.clearSheetRolls}
        onRestSheets={sheetActions.restSheets}
        onRespondToRestGrantPrompt={sheetActions.respondToRestGrantPrompt}
        onUpdateProgressionChoice={sheetActions.updateProgressionChoice}
        onUpdateCondition={sheetActions.updateCondition}
        onRemoveOngoingEffect={sheetActions.removeOngoingEffect}
        onUpdateExhaustion={sheetActions.updateExhaustion}
        onUpdateDamageDefense={sheetActions.updateDamageDefense}
        onUpdateEquipmentSlot={sheetActions.updateEquipmentSlot}
        onUpdateSheetLevel={sheetActions.updateSheetLevel}
        onUpdateResource={sheetActions.updateResource}
        onPrepareProactiveResource={sheetActions.prepareProactiveResource}
        playerKey={room.playerKey}
        roomId={INITIAL_ROUTE.roomId}
        rollHeld={held}
        restPrompts={room.restPrompts}
        inspirationPending={room.pendingInspiration.length > 0}
        preparedProactiveResources={room.preparedProactiveResources}
        rollHistory={room.rollHistory}
        rolls={room.rolls}
        sheets={room.sheets}
        sheetStatus={room.sheetStatus}
        tokens={room.tokens}
      />
      {decisions}
    </>);
  }

  return (<>
    {room.deletionError && <div role="alert" className="board-deletion-error">
      {room.deletionError}
      <button type="button" onClick={room.dismissDeletionError}>Dismiss</button>
    </div>}
    <BoardView
      roomId={INITIAL_ROUTE.roomId}
      {...boardInteractions}
      assets={room.assets}
      board={room.board}
      boards={room.boards}
      connection={room.connection}
      fog={room.fog}
      isDm={isDm}
      playerCount={room.players.length}
      playerKey={room.playerKey}
      tokens={room.tokens}
      onLoadRoom={boardInteractions.loadRoom}
      onResizeToken={boardInteractions.setTokenRadius}
    />
    {decisions}
  </>);
}

// Mount after the active view so a held roll takes precedence over an open sheet.
function RollDecisionDialog({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    dialog.querySelector("h2")?.focus();
    return () => dialog.close();
  }, []);
  return <dialog className="roll-decision" ref={ref} aria-labelledby="roll-decision-title"
    onCancel={event => event.preventDefault()}>
    <h2 id="roll-decision-title" tabIndex={-1}>Roll on hold</h2>
    {children}
  </dialog>;
}
