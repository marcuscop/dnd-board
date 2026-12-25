import { useEffect, useRef } from "react";

import { BoardView } from "./board/BoardView";
import { useBoardInteractions } from "./hooks/useBoardInteractions";
import { useRoomConnection } from "./hooks/useRoomConnection";
import { useSheetActions } from "./hooks/useSheetActions";
import { getDefaultWebSocketUrl, getInitialRoute } from "./routing";
import { InspirationAwardPanel, InspirationPanel } from "./sheet/InspirationPanel";
import { SaveChoicePanel } from "./sheet/SaveChoicePanel";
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

  if (view === "sheet") {
    return (
      <SheetView
        lastReview={room.lastReview} actionPolicy={room.actionPolicy} proposals={room.proposals}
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
        resolutionPrompts={room.resolutionPrompts}
        restPrompts={room.restPrompts}
        pendingSaveChoices={room.pendingSaveChoices}
        pendingInspiration={room.pendingInspiration}
        inspirationAwards={room.inspirationAwards}
        preparedProactiveResources={room.preparedProactiveResources}
        rollHistory={room.rollHistory}
        rolls={room.rolls}
        sheets={room.sheets}
        sheetStatus={room.sheetStatus}
        tokens={room.tokens}
        onRespondToResolutionPrompt={sheetActions.respondToResolutionPrompt}
      />
    );
  }

  return (
    <BoardView
      roomId={INITIAL_ROUTE.roomId}
      {...boardInteractions}
      inspiration={<>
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
            name={room.sheets.find((sheet) => sheet.id === choice.sheetId)?.name ?? choice.sheetId}
            roomId={INITIAL_ROUTE.roomId}
            playerKey={room.playerKey}
            reload={room.loadSheets}
          />
        ))}
      </>}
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
  );
}
