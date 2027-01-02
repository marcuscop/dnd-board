import type { ActionPolicy, Proposal } from "../types";
import { useCallback, useEffect, useRef, useState } from "react";
import type { MutableRefObject } from "react";

import { DEFAULT_BOARD_HEIGHT, DEFAULT_BOARD_WIDTH, reconcilePendingTokenRadius } from "../board/boardRendering";
import { formatPlayerName, resolvePlayerKey } from "../routing";
import type { AppView, ConnectionState } from "../routing";
import type {
  Asset,
  Board,
  CharacterSheet,
  EncounterState,
  FogState,
  SaveChoice,
  InspirationChoice,
  InspirationAward,
  PlayerSummary,
  ResolutionInterceptorPrompt,
  RestGrantPrompt,
  ThinIce, ShortRests, RestTiming,
  RollLogEntry,
  RollPayload,
  ResourceId,
  ServerMessage,
  Token
} from "../types";

const SHEET_SYNC_INTERVAL_MS = 10000;
const ROOM_SYNC_INTERVAL_MS = 1500;
const ROLL_HISTORY_LIMIT = 10;
const DEFAULT_FOG: FogState = { hideMode: false, brushSize: 120, revealedAreas: [] };
const DEFAULT_BOARD: Board = { id: "", name: "", width: DEFAULT_BOARD_WIDTH, height: DEFAULT_BOARD_HEIGHT };

type RoomConnectionOptions = {
  roomId: string;
  requestedPlayerKey: string;
  view: AppView;
  webSocketUrl: string;
  pendingTokenRadiiRef: MutableRefObject<Map<string, number>>;
};

export function useRoomConnection({
  roomId,
  requestedPlayerKey,
  view,
  webSocketUrl,
  pendingTokenRadiiRef
}: RoomConnectionOptions) {
  const socketRef = useRef<WebSocket | null>(null);
  const sheetLoadInFlightRef = useRef<symbol | null>(null);
  const sheetRevision = useRef(0);
  const [players, setPlayers] = useState<PlayerSummary[]>([]);
  const [deletionError, setDeletionError] = useState("");
  const [tokens, setTokens] = useState<Token[]>([]);
  const [connection, setConnection] = useState<ConnectionState>("connecting");
  const [fog, setFog] = useState<FogState>(DEFAULT_FOG);
  const [board, setBoard] = useState<Board>(DEFAULT_BOARD);
  const [boards, setBoards] = useState<Board[]>([]);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [lastReview, setLastReview] = useState<string | null>(null);
  const [thinIce, setThinIce] = useState<ThinIce>();
  const [shortRests, setShortRests] = useState<ShortRests>();
  const [actionPolicy, setActionPolicy] = useState<ActionPolicy>("automatic");
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [sheets, setSheets] = useState<CharacterSheet[]>([]);
  const [expandedSheetId, setExpandedSheetId] = useState<string | null>(null);
  const [rolls, setRolls] = useState<RollPayload[]>([]);
  const [resolutionPrompts, setResolutionPrompts] = useState<ResolutionInterceptorPrompt[]>([]);
  const [pendingSaveChoices, setPendingSaveChoices] = useState<SaveChoice[]>([]);
  const [pendingInspiration, setPendingInspiration] = useState<InspirationChoice[]>([]);
  const [inspirationAwards, setInspirationAwards] = useState<InspirationAward[]>([]);
  const [restPrompts, setRestPrompts] = useState<RestGrantPrompt[]>([]);
  const [preparedProactiveResources, setPreparedProactiveResources] = useState<Record<string, ResourceId>>({});
  const [rollHistory, setRollHistory] = useState<RollLogEntry[]>([]);
  const [sheetStatus, setSheetStatus] = useState<"idle" | "loading" | "error">("idle");
  const [playerKey, setPlayerKey] = useState(requestedPlayerKey);
  const [encounter, setEncounter] = useState<EncounterState | null>(null);

  const applyRoomState = useCallback((message: Extract<ServerMessage, { type: "room_state" }>) => {
    setPlayerKey(resolvePlayerKey(requestedPlayerKey, message.tokens));
    setPlayers(message.players);
    setTokens(message.tokens.map((token) => reconcilePendingTokenRadius(token, pendingTokenRadiiRef.current)));
    setFog(message.fog);
    setBoard(message.board);
    setBoards(message.boards);
    setAssets(message.assets);
    setEncounter(message.encounter ?? null);
  }, [pendingTokenRadiiRef, requestedPlayerKey]);

  useEffect(() => {
    const socket = new WebSocket(webSocketUrl);
    socketRef.current = socket;
    setConnection("connecting");

    socket.addEventListener("open", () => {
      if (socket !== socketRef.current) return;
      socket.send(JSON.stringify({
        type: "join_room",
        includeSheets: true,
        roomId,
        playerName: formatPlayerName(requestedPlayerKey),
        playerKey: requestedPlayerKey
      }));
    });
    socket.addEventListener("close", () => {
      if (socket === socketRef.current) setConnection("disconnected");
    });
    socket.addEventListener("message", (event) => {
      if (socket !== socketRef.current) return;
      const message = JSON.parse(event.data.toString()) as ServerMessage;
      switch (message.type) {
        case "hello":
          return;
        case "room_state":
          setConnection("connected");
          applyRoomState(message);
          return;
        case "token_updated":
          setTokens((current) => upsertToken(current, reconcilePendingTokenRadius(message.token, pendingTokenRadiiRef.current)));
          return;
        case "token_delete_failed":
          setDeletionError(message.reason);
          return;
        case "token_deleted":
          setDeletionError("");
          setTokens((current) => current.filter((token) => token.id !== message.tokenId));
          return;
        case "fog_updated":
          setFog(message.fog);
          return;
        case "board_updated":
          setBoard(message.board);
          return;
        case "initiative_result":
          window.dispatchEvent(new CustomEvent("initiative_result", { detail: message.initiatives }));
          return;
        case "roll_created":
          setRolls((current) => upsertPendingRoll(current, message.roll));
          setRollHistory((current) => appendRollLogEntry(current, message.logEntry));
          setSheets((current) => applyRollResourceUpdates(current, message.roll));
          return;
        case "roll_resolved":
          setRolls((current) => (message.resolution.responseRolls ?? []).reduce(
            upsertPendingRoll,
            message.preserveRoll ? current : current.filter((roll) => roll.id !== message.rollId)
          ));
          setRollHistory((current) => appendRollLogEntry(current, message.logEntry));
          setSheets((current) => applyResolvedRollToSheetState(current, message.resolution));
          setPreparedProactiveResources((current) => {
            const updated = { ...current };
            for (const roll of [message.resolution.roll, ...(message.resolution.responseRolls ?? [])]) {
              for (const spent of roll.resourcesSpent ?? []) {
                const owner = spent.ownerSheetId ?? roll.sheetId;
                if (updated[owner] === spent.resource) delete updated[owner];
              }
            }
            return updated;
          });
          return;
        case "resolution_prompt_created":
          setResolutionPrompts((current) => upsertResolutionPrompt(current, message.prompt));
          return;
        case "resolution_prompt_resolved":
          setResolutionPrompts((current) => current.filter((prompt) => prompt.id !== message.promptId));
          return;
        case "rest_prompts_updated":
          setRestPrompts(message.prompts);
          return;
        case "proactive_resource_prepared":
          setPreparedProactiveResources((current) => {
            const updated = { ...current };
            if (message.resource) updated[message.sheetId] = message.resource;
            else delete updated[message.sheetId];
            return updated;
          });
          return;
        case "sheet_state":
          sheetRevision.current++;
          setSheetStatus("idle");
          setLastReview(message.lastReview ?? null);
          setThinIce(message.thinIce);
          setShortRests({ ...message.shortRests, timing: message.restTiming });
          setActionPolicy(message.actionPolicy ?? "automatic");
          setProposals(message.proposals ?? []);
          setSheets(message.sheets);
          setRolls(message.pendingRolls);
          setResolutionPrompts(message.pendingResolutionPrompts);
          setRestPrompts(message.pendingRestPrompts);
          setPendingSaveChoices(message.pendingSaveChoices ?? []);
          setPendingInspiration(message.pendingInspiration ?? []);
          setInspirationAwards(message.inspirationAwards ?? []);
          setPreparedProactiveResources(message.preparedProactiveResources ?? {});
          setRollHistory(message.rollHistory);
          return;
        case "roll_blocked":
        case "roll_logged":
          setRollHistory((current) => appendRollLogEntry(current, message.logEntry));
          return;
        case "player_count":
          setPlayers((current) => current.slice(0, message.count));
      }
    });

    return () => socket.close();
  }, [applyRoomState, pendingTokenRadiiRef, requestedPlayerKey, roomId, webSocketUrl]);

  const send = useCallback((message: unknown) => {
    const socket = socketRef.current;
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
  }, []);

  const loadSheets = useCallback(async (showLoading = true, fresh = false) => {
    if (sheetLoadInFlightRef.current && !fresh) return;
    // A decision response needs a snapshot requested after that response.
    const request = Symbol();
    sheetLoadInFlightRef.current = request;
    const revision = sheetRevision.current;
    if (showLoading) setSheetStatus("loading");
    try {
      const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/sheet?playerKey=${encodeURIComponent(playerKey)}`);
      if (!response.ok) throw new Error(await response.text());
      const body = (await response.json()) as SheetStateResponse;
      // An earlier GET must not overwrite a newer full snapshot from the socket.
      if (request !== sheetLoadInFlightRef.current || revision !== sheetRevision.current) return;
      setLastReview(body.lastReview ?? null);
      setThinIce(body.thinIce);
      setShortRests({ ...body.shortRests, timing: body.restTiming });
      setActionPolicy(body.actionPolicy ?? "automatic");
      setProposals(body.proposals ?? []);
      setSheets(body.sheets);
      setRolls(body.pendingRolls);
      setResolutionPrompts(body.pendingResolutionPrompts);
      setRestPrompts(body.pendingRestPrompts ?? []);
      setPendingSaveChoices(body.pendingSaveChoices ?? []);
      setPendingInspiration(body.pendingInspiration ?? []);
      setInspirationAwards(body.inspirationAwards ?? []);
      setPreparedProactiveResources(body.preparedProactiveResources ?? {});
      setRollHistory(body.rollHistory);
      setExpandedSheetId((current) => current && body.sheets.some((sheet) => sheet.id === current) ? current : null);
      setSheetStatus("idle");
    } catch (error) {
      if (request !== sheetLoadInFlightRef.current || revision !== sheetRevision.current) return;
      console.error(error);
      setSheetStatus("error");
    } finally {
      if (request === sheetLoadInFlightRef.current) sheetLoadInFlightRef.current = null;
    }
  }, [playerKey, roomId]);

  useEffect(() => {
    // On the board, fetch any outstanding choice on entry. Further updates
    // arrive by WebSocket, so only the sheet view needs continuous polling.
    void loadSheets();
    if (view !== "sheet") return;
    const intervalId = window.setInterval(() => void loadSheets(false), SHEET_SYNC_INTERVAL_MS);
    return () => window.clearInterval(intervalId);
  }, [loadSheets, view]);

  useEffect(() => {
    let cancelled = false;
    const syncRoomState = async () => {
      try {
        const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/state`);
        if (!response.ok || cancelled) return;
        applyRoomState((await response.json()) as Extract<ServerMessage, { type: "room_state" }>);
      } catch (error) {
        if (!cancelled) console.error(error);
      }
    };

    if (view === "sheet") {
      void syncRoomState();
      return () => { cancelled = true; };
    }
    const intervalId = window.setInterval(syncRoomState, ROOM_SYNC_INTERVAL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [applyRoomState, roomId, view]);

  return {
    assets,
    board,
    boards,
    connection,
    expandedSheetId,
    encounter,
    fog,
    loadSheets,
    playerKey,
    players,
    resolutionPrompts,
    restPrompts,
    pendingSaveChoices,
    pendingInspiration,
    inspirationAwards,
    preparedProactiveResources,
    rollHistory,
    rolls,
    send,
    setExpandedSheetId,
    setEncounter,
    setFog,
    setResolutionPrompts,
    setRestPrompts,
    setShortRests,
    setPendingSaveChoices,
    setPendingInspiration,
    setInspirationAwards,
    setPreparedProactiveResources,
    setRollHistory,
    setRolls,
    setSheets,
    setSheetStatus,
    setTokens,
    deletionError,
    dismissDeletionError: () => setDeletionError(""),
    sheetStatus,
    lastReview, thinIce, shortRests, actionPolicy, proposals, sheets,
    tokens
  };
}

export type SheetStateResponse = {
  thinIce?: ThinIce;
  shortRests: ShortRests;
  restTiming: RestTiming;
  lastReview?: string | null;
  actionPolicy: ActionPolicy;
  proposals: Proposal[];
  sheets: CharacterSheet[];
  pendingRolls: RollPayload[];
  pendingResolutionPrompts: ResolutionInterceptorPrompt[];
  pendingRestPrompts?: RestGrantPrompt[];
  pendingSaveChoices?: SaveChoice[];
  pendingInspiration?: InspirationChoice[];
  inspirationAwards?: InspirationAward[];
  preparedProactiveResources?: Record<string, ResourceId>;
  rollHistory: RollLogEntry[];
};

export function upsertPendingRoll(rolls: RollPayload[], roll: RollPayload) {
  return [roll, ...rolls.filter((candidate) => rollKey(candidate) !== rollKey(roll))];
}

export function appendRollLogEntry(entries: RollLogEntry[], entry: RollLogEntry) {
  return [...entries.filter((candidate) => candidate.id !== entry.id), entry].slice(-ROLL_HISTORY_LIMIT);
}

export function upsertResolutionPrompt(prompts: ResolutionInterceptorPrompt[], prompt: ResolutionInterceptorPrompt) {
  return [prompt, ...prompts.filter((candidate) => candidate.id !== prompt.id)];
}

export function applyResolvedRollToSheetState(sheets: CharacterSheet[], resolution: NonNullable<RollLogEntry["resolution"]>) {
  const concentrationUpdates = new Map((resolution.concentrationUpdates ?? []).map((update) => [update.sheetId, update.activeConcentration]));
  const sheetUpdates = new Map((resolution.sheetUpdates ?? []).map((update) => [update.sheetId, update]));
  const sheetsWithResources = [resolution.roll, ...(resolution.responseRolls ?? [])].reduce(
    applyRollResourceUpdates,
    sheets
  );
  return sheetsWithResources.map((sheet) => {
    const update = sheetUpdates.get(sheet.id);
    const targetUpdate = sheet.id === resolution.targetSheetId
      ? { hp: resolution.targetHp, conditions: resolution.targetConditions }
      : {};
    return {
      ...sheet,
      ...targetUpdate,
      ...(update?.hp ? { hp: update.hp } : {}),
      ...(update?.dyingResult ? { deathSaves: update.dyingResult.progress } : {}),
      ...(update?.conditions ? { conditions: update.conditions } : {}),
      ...(update?.suppressedConditions ? { suppressedConditions: update.suppressedConditions } : {}),
      ...(update?.damageResistances ? { damageResistances: update.damageResistances } : {}),
      ...(update?.damageVulnerabilities ? { damageVulnerabilities: update.damageVulnerabilities } : {}),
      ...(update?.damageImmunities ? { damageImmunities: update.damageImmunities } : {}),
      ...(concentrationUpdates.has(sheet.id) ? { activeConcentration: concentrationUpdates.get(sheet.id) } : {})
    };
  });
}

function applyRollResourceUpdates(sheets: CharacterSheet[], roll: RollPayload): CharacterSheet[] {
  return sheets.map((sheet) => {
    const updates = new Map((roll.resourcesSpent ?? [])
      .filter((update) => (update.ownerSheetId ?? roll.sheetId) === sheet.id)
      .map((update) => [update.resource, update.current]));
    if (!updates.size) return sheet;
    return {
      ...sheet,
      resources: sheet.resources.map((resource) => updates.has(resource.resource)
        ? { ...resource, currentUses: updates.get(resource.resource)!, state: { ...resource.state, current: updates.get(resource.resource)! } }
        : resource)
    };
  });
}

function upsertToken(tokens: Token[], token: Token) {
  const index = tokens.findIndex((candidate) => candidate.id === token.id);
  if (index === -1) return [...tokens, token];
  const next = [...tokens];
  next[index] = token;
  return next;
}

function rollKey(roll: RollPayload) {
  if (roll.timedRounds) return roll.id;
  return `${roll.tokenId}:${roll.source.section}:${roll.source.sourceId}:${roll.source.actionId}`;
}
