import { SharedEnd } from "./OccupiedSpace";
import { createPortal } from "react-dom";
import { useCardTargets } from "./Targets";
import { useCallback, useEffect, useMemo, useState } from "react";

import { TokenKind } from "../types";
import type { CharacterSheet, EncounterParticipant, EncounterState, InitiativeResult, InspirationChoice, ResourceId, Token } from "../types";

type EncounterControlsProps = {
  dock: HTMLElement | null;
  encounter: EncounterState | null;
  isDm: boolean;
  traveling?: boolean;
  inspirationPending: boolean;
  playerKey: string;
  roomId: string;
  sheets: CharacterSheet[];
  tokens: Token[];
  onEncounterChange: (encounter: EncounterState | null) => void;
};

type Result = Pick<InitiativeResult, "participantId" | "total" | "swap" | "advantageFeatures" | "tableRoll" | "recovered">;
type Exchange = { holder: string; ally: string; willing: boolean };

function Hourglass() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 2h14M5 22h14M6.5 2v4Q6.5 9 12 12Q17.5 15 17.5 18v4M17.5 2v4Q17.5 9 12 12Q6.5 15 6.5 18v4"/>
      <path d="M9 6h6l-3 3ZM8 20l4-3 4 3Z" fill="currentColor" stroke="none"/>
    </svg>
  );
}

type Slot = EncounterParticipant & { second: boolean };

export function EncounterControls({ dock, encounter, isDm, traveling, inspirationPending, playerKey, roomId, sheets, tokens, onEncounterChange }: EncounterControlsProps) {
  const [setupOpen, setSetupOpen] = useState(false);
  const [editingTurn, setEditingTurn] = useState<string>();
  const staleSetup = setupOpen && editingTurn !== encounter?.turnId;
  const [pending, setPending] = useState<"initiative" | "save" | "advance" | "budget" | "end" | null>(null);
  const busy = pending !== null;
  const advancing = pending === "advance";
  const [error, setError] = useState<string | null>(null);
  const [groups, setGroups] = useState<Record<string, number>>({});
  const [extra, setExtra] = useState<string[]>([]);
  const [placement, setPlacement] = useState<{ signature: string; slots: Slot[] }>();
  const [tableRollers, setTableRollers] = useState<string[]>([]);
  const [refills, setRefills] = useState<string[]>([]);
  const [skipped, setSkipped] = useState<string[]>([]);
  const [surprised, setSurprised] = useState<string[]>([]);
  const [participants, setParticipants] = useState<EncounterParticipant[]>([]);
  const [results, setResults] = useState<Result[]>([]);
  const [swaps, setSwaps] = useState<Exchange[]>([]);
  const [choices, setChoices] = useState<Record<string, string>>({});
  const draft = results.find(r => r.swap)?.swap?.draft;
  const exchanged = swaps.length > 0;
  const sheetsById = useMemo(() => new Map(sheets.map((sheet) => [sheet.id, sheet])), [sheets]);
  const eligibleRefills = participants.flatMap(({ participantId: id }) =>
    tableRollers.length && !tableRollers.includes(id) ? []
      : (sheetsById.get(id)?.initiativeRefills ?? []).map(option => ({ ...option, id })));
  const npcs = sheets.filter((sheet) => sheet.kind === TokenKind.ASSET);
  const selectedNpcs = npcs.filter((npc) => participants.some((p) => p.participantId === npc.id));
  const participantName = (id: string) => {
    const sheet = sheetsById.get(id);
    if (!sheet) return id;
    return sheets.some((other) => other.id !== id && other.name === sheet.name)
      ? `${sheet.name} (${id})` : sheet.name;
  };
  const tokensById = useMemo(() => new Map(tokens.map((token) => [token.id, token])), [tokens]);
  const currentSheet = encounter ? sheetsById.get(encounter.currentParticipantId) : undefined;
  const [escape, setEscape] = useState({key:"", route:"", sight:""});
  const escapeKey = JSON.stringify([encounter?.turnId, currentSheet?.escapeCast, currentSheet?.escapeSources, currentSheet?.traveled, currentSheet?.movementSpent, currentSheet?.dashes.length]);
  const escapeRoute = currentSheet?.compulsoryDash && escape.key === escapeKey ? escape.route : "";
  const sight = currentSheet?.escapeCast && escape.key === escapeKey ? escape.sight : "";
  const escapeIncomplete = currentSheet?.compulsoryDash &&
    (!escapeRoute || currentSheet.escapeNeedsDm || (!!currentSheet.escapeCast && !sight));
  const setupLabel = encounter ? "Edit Encounter" : "Encounter";
  const canEndTurn = encounter && (isDm || currentSheet?.owner === playerKey);

  const landings = encounter?.participantStates.filter(p =>
    (p.participantId === encounter.currentParticipantId || p.directedThisTurn)
    && sheetsById.get(p.participantId)?.weather?.aloft
  ).map(p => participantName(p.participantId)) ?? [];

  const manualOrder = participants.some((p, i) => i > 0 && p.initiative > participants[i - 1].initiative);
  const options = encounter ? [] : participants.flatMap(p => {
    const feature = sheetsById.get(p.participantId)?.features.find(f => f.mechanics?.firstRoundTurnPenalty);
    const penalty = feature?.mechanics?.firstRoundTurnPenalty;
    return penalty ? [{ ...p, source: feature.name, initiative: p.initiative - penalty }] : [];
  });
  const slots: Slot[] = participants.map(p => ({ ...p, second: false }));
  for (const option of options) {
    if (!extra.includes(option.participantId)) continue;
    const first = slots.findIndex(p => p.participantId === option.participantId);
    const next = slots.findIndex((p, i) => i > first && p.initiative < option.initiative);
    slots.splice(next < 0 ? slots.length : next, 0, { ...option, second: true });
  }
  const signature = JSON.stringify(slots);
  const opening = placement?.signature === signature ? placement.slots : slots;
  const queue = encounter?.openingOrder ?? encounter?.participants.map(p => p.participantId) ?? [];
  const ties = new Map<number, string[]>();
  for (const p of participants) {
    const group = ties.get(p.initiative) ?? [];
    group.push(p.participantId);
    ties.set(p.initiative, group);
  }

  const resetRoll = () => {
    setResults([]);
    setSwaps([]);
    setChoices({});
  };

  const openSetup = () => {
    setRefills([]);
    resetRoll();
    setTableRollers([]);
    setExtra([]);
    setPlacement(undefined);
    setEditingTurn(encounter?.turnId);
    const initial = encounter?.participants.map(p => ({
      participantId: p.participantId, initiative: p.independentInitiative ?? p.initiative
    })) ?? sheets
      .filter((sheet) => tokensById.get(sheet.tokenId)?.inScene)
      .map((sheet) => ({ participantId: sheet.id, initiative: 0 }));
    window.dispatchEvent(new Event("quick-action"));
    setError(null);
    setSkipped([]);
    setGroups({});
    setSurprised([]);
    setParticipants(initial);
    setSetupOpen(true);
  };

  const toggleParticipant = (participantId: string) => {
    if (exchanged) return;
    setRefills(old => old.filter(key => !sheetsById.get(participantId)?.initiativeRefills?.some(o => o.key === key)));
    resetRoll();
    setTableRollers([]);
    setExtra(old => old.filter(id => id !== participantId));
    setGroups((current) => {
      const next = { ...current };
      delete next[participantId];
      return next;
    });
    setSkipped(current => current.filter(id => id !== participantId));
    setSurprised((current) => current.filter((id) => id !== participantId));
    setParticipants(current => {
      if (current.some(p => p.participantId === participantId)) return current.filter(p => p.participantId !== participantId);
      const next = [...current];
      const negative = next.findIndex(p => p.initiative < 0);
      next.splice(negative < 0 ? next.length : negative, 0, { participantId, initiative: 0 });
      return next;
    });
  };

  const picking = setupOpen && isDm && !inspirationPending;
  useCardTargets(sheets, participants.map(p => p.participantId), id => {
    if (!busy && !staleSetup) toggleParticipant(id);
  }, picking, true);

  useEffect(() => {
    if (!picking) return;
    const dismiss = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy && !document.querySelector("dialog:modal")) setSetupOpen(false);
    };
    window.addEventListener("keydown", dismiss);
    return () => window.removeEventListener("keydown", dismiss);
  }, [picking, busy]);

  const setInitiative = (participantId: string, initiative: number) => {
    resetRoll();
    setParticipants((current) => current
      .map((entry) => entry.participantId === participantId ? { ...entry, initiative } : entry)
      .sort((left, right) => right.initiative - left.initiative));
  };

  const moveParticipant = (index: number, delta: -1 | 1) => {
    setParticipants((current) => {
      const destination = index + delta;
      if (destination < 0 || destination >= current.length) return current;
      const next = [...current];
      [next[index], next[destination]] = [next[destination], next[index]];
      return next;
    });
  };

  const sortTotals = useCallback((initiatives: Result[]) => {
    const totals = new Map(initiatives.map((entry) => [entry.participantId, entry.total]));
    setParticipants((current) => current
      .map((entry) => ({ ...entry, initiative: totals.get(entry.participantId) ?? entry.initiative }))
      .sort((left, right) => right.initiative - left.initiative));
  }, []);

  const applyInitiatives = useCallback((initiatives: Result[]) => {
    setTableRollers([]);
    setResults(initiatives);
    setChoices({});
    setSwaps([]);
    sortTotals(initiatives);
  }, [sortTotals]);

  const exchange = (holder: string, ally: string) => {
    const first = participants.find(p => p.participantId === holder);
    const second = participants.find(p => p.participantId === ally);
    if (!first || !second || holder === ally) return;
    sortTotals([{ participantId: holder, total: second.initiative }, { participantId: ally, total: first.initiative }]);
    setSwaps(previous => [...previous, { holder, ally, willing: true }]);
    setChoices({});
  };

  useEffect(() => {
    if (!isDm || !setupOpen) return;
    // A player can resolve the pending die on another device.
    const onResult = (event: Event) => applyInitiatives((event as CustomEvent<InitiativeResult[]>).detail);
    window.addEventListener("initiative_result", onResult);
    return () => window.removeEventListener("initiative_result", onResult);
  }, [applyInitiatives, isDm, setupOpen]);

  const requestInitiative = async (fixed: boolean, table = false) => {
    if (!participants.length) return;
    setPending("initiative");
    setError(null);
    try {
      const ids = participants.map((p) => p.participantId);
      const assigned = Object.fromEntries(Object.entries(groups).filter(([, group]) => group > 0));
      const params = new URLSearchParams({ fixed: String(fixed), playerKey });
      const body = table ? {
        tableTotals: Object.fromEntries(participants.map(p => [p.participantId, p.initiative])),
        rolled: tableRollers, turnId: editingTurn
      } : Object.keys(assigned).length ? { participants: ids, groups: assigned } : ids;
      if (!fixed) {
        if (editingTurn && !table) params.set("turnId", editingTurn);
        for (const option of eligibleRefills) {
          if (refills.includes(option.key)) params.append("recover", option.key);
        }
      }
      if (!fixed && !table) skipped.forEach(id => params.append("skipProficiency", id));
      if (!table) surprised.forEach((id) => params.append("surprised", id));
      const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/encounter/initiative?${params}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      if (!response.ok) {
        const error = await response.json().catch(() => null);
        throw new Error(typeof error?.detail === "string" ? error.detail : "Unable to calculate initiative");
      }
      const result = await response.json() as { initiatives: Result[] } | { inspiration: InspirationChoice };
      setRefills([]);
      if (!fixed && !table) setSkipped([]);
      if ("initiatives" in result) applyInitiatives(result.initiatives);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to calculate initiative");
    } finally {
      setPending(null);
    }
  };

  const saveEncounter = async () => {
    if (!participants.length) return;
    setPending("save");
    setError(null);
    try {
      const query = new URLSearchParams({ playerKey });
      if (editingTurn) query.set("turnId", editingTurn);
      else if (opening.some(slot => slot.second)) {
        for (const slot of opening) query.append("openingOrder", slot.participantId);
      }
      const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/encounter?${query}`, {
        method: editingTurn ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(exchanged ? { participants, draft, swaps } : participants)
      });
      if (!response.ok) {
        const error = await response.json().catch(() => null);
        throw new Error(typeof error?.detail === "string" ? error.detail : "Unable to save encounter");
      }
      const result = await response.json() as { encounter: EncounterState };
      onEncounterChange(result.encounter);
      setSetupOpen(false);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to save encounter");
    } finally {
      setPending(null);
    }
  };

  const advance = async (space?: URLSearchParams) => {
    if (!encounter) return;
    if (escapeIncomplete) {
      setError("Confirm the escape route and line of sight before ending the turn.");
      return;
    }
    if (escapeRoute) {
      space = new URLSearchParams(space);
      space.set("escapeRoute", escapeRoute);
      if (currentSheet?.escapeCast) {
        space.set("escapeCast", currentSheet.escapeCast);
        space.set("escapeSight", sight);
      }
    }
    setPending("advance");
    setError(null);
    try {
      const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/encounter/advance?playerKey=${encodeURIComponent(playerKey)}&turnId=${encodeURIComponent(encounter.turnId)}${space ? "&" + space : ""}`, { method: "POST" });
      if (!response.ok) throw new Error(await response.text());
      const result = await response.json() as { encounter: EncounterState };
      onEncounterChange(result.encounter);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to advance turn");
    } finally {
      setPending(null);
    }
  };

  const adjustBudget = async (participantId: string, resource: ResourceId, current: number) => {
    setPending("budget");
    setError(null);
    try {
      const response = await fetch(
        `/api/rooms/${encodeURIComponent(roomId)}/encounter/participants/${encodeURIComponent(participantId)}/resources/${resource}?playerKey=${encodeURIComponent(playerKey)}&current=${current}&turnId=${encodeURIComponent(editingTurn ?? "")}`,
        { method: "POST" }
      );
      if (!response.ok) throw new Error(await response.text());
      const result = await response.json() as { encounter: EncounterState };
      onEncounterChange(result.encounter);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to adjust encounter resource");
    } finally {
      setPending(null);
    }
  };

  const end = async () => {
    if (!encounter) return;
    setPending("end");
    setError(null);
    try {
      const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/encounter?playerKey=${encodeURIComponent(playerKey)}&encounterId=${encodeURIComponent(encounter.encounterId)}`, { method: "DELETE" });
      if (!response.ok) throw new Error(await response.text());
      onEncounterChange(null);
      setSetupOpen(false);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to end encounter");
    } finally {
      setPending(null);
    }
  };

  return (
    <div className="encounter-controls">
      {encounter && (
        <div className="encounter-queue-row">
          <div className="encounter-bar">
            <strong title="About six seconds per round. The current player or DM orders simultaneous events on their turn.">Round {encounter.round}</strong>
            <ol className="encounter-queue">
              {queue.map((id, index) => {
                const participant = encounter.participants.find(p => p.participantId === id)!;
                const second = queue.indexOf(id) !== index;
                const current = id === encounter.currentParticipantId && second === !!encounter.extraTurn;
                if (participant.independentInitiative !== undefined) return null;
                const rider = encounter.participantStates.find(s => s.participantId === participant.participantId);
                const sheet = sheetsById.get(participant.participantId);
                const token = tokensById.get(sheet?.tokenId ?? participant.participantId);
                return (
                  <li className={current ? "current" : ""} key={id + "-" + second} aria-current={current ? "step" : undefined}>
                    {(token?.avatarUrl || sheet?.avatarUrl) && <img alt="" src={token?.avatarUrl || sheet?.avatarUrl} />}
                    <span className="encounter-name">{participantName(participant.participantId)}</span>
                    {second && <small>2nd turn</small>}
                    {rider?.controlling && rider.mountId && <span>+ {participantName(rider.mountId)}</span>}
                  </li>
                );
              })}
            </ol>
          </div>
        </div>
      )}
      {encounter && !canEndTurn && <span className="encounter-turn-placeholder" aria-hidden="true" />}
      {canEndTurn && currentSheet?.compulsoryDash && <div className="escape-route" role="region" aria-label="Compulsory movement">
        <strong>Dash and flee by the safest route</strong>
        <span>Move away from {currentSheet.escapeSources.join(", ") || "the source"}. Check Opportunity Attacks before leaving reach.</span>
        {currentSheet.escapeNeedsDm && <strong>Ask the DM to confirm sight and end this turn.</strong>}
        <label>Escape route <select value={escapeRoute} disabled={busy}
          onChange={e => setEscape({key: escapeKey, route:e.target.value, sight})}>
          <option value="">Confirm before End Turn</option>
          <option value="fled" disabled={!currentSheet.dashes.length || !currentSheet.traveled}>Dashed and fled by the safest route</option>
          {isDm && <option value="blocked">Nowhere to move</option>}
          {isDm && <option value="adjudicated">DM resolved conflicting or prevented movement</option>}
        </select></label>
        {currentSheet.escapeCast && <label>Line of sight to {currentSheet.escapeSources[0]} <select value={sight} disabled={busy}
          onChange={e => setEscape({key:escapeKey, route:escapeRoute, sight:e.target.value})}>
          <option value="">Check from the final space</option>
          <option value="true">Yes · No save</option>
          <option value="false">No · Wisdom save</option>
        </select></label>}
        {!isDm && <small>Ask the DM to resolve blocked or conflicting routes.</small>}
      </div>}
      {canEndTurn && <button className="encounter-end-turn" aria-label="End Turn" aria-busy={advancing}
        disabled={busy || encounter.status !== "active" || escapeIncomplete} onClick={() => advance()}>
        {advancing ? (
          <span className="turn-dots" aria-hidden="true"><span>.</span><span>.</span><span>.</span></span>
        ) : "End Turn"}
      </button>}
      {isDm && encounter && currentSheet && encounter.status === "active" &&
        <SharedEnd key={encounter.turnId} sheet={currentSheet} busy={busy || inspirationPending} advance={advance} error={error} />}
      {isDm && <button className="encounter-launch" aria-label={setupLabel} title={setupLabel}
        aria-haspopup="dialog" disabled={busy || inspirationPending || traveling} onClick={openSetup}>
        {encounter ? (
          <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor"
            strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M5 18C5 10 11 3 22 2c-.4 4-1.6 7-3.5 9L14 12l2.5 1C13.5 16 10 17.5 5 18Z"/>
            <path d="M2 22Q8 14 16 8"/>
          </svg>
        ) : <Hourglass />}
      </button>}
      {isDm && encounter && <button className="encounter-launch encounter-end" aria-label="End Encounter"
        title="End combat on defeat, surrender, flight or mutual agreement" disabled={busy} onClick={end}><Hourglass /></button>}
      {canEndTurn && landings.length > 0 && <div className="encounter-error" role="status">
        {landings.join(", ")} · Strong Wind · confirm landing on the sheet or resolve a fall before ending the turn.
      </div>}
      {error && !setupOpen && <div className="encounter-error" role="alert">{error}</div>}
      {picking && dock && createPortal(
        <div className="encounter-setup" role="dialog" aria-label="Encounter setup">
          {error && <div className="encounter-error" role="alert">{error}</div>}
          <div className="encounter-setup-heading">
            <strong>{encounter ? "Edit Encounter" : "Start Encounter"}</strong>
            <button disabled={busy} aria-label="Close encounter setup" onClick={() => setSetupOpen(false)}>×</button>
          </div>
          {staleSetup ? <p role="alert">The turn changed. Close and reopen setup to edit the current encounter.</p> : <>
          <p>{!encounter && "Confirm starting positions, directions and distances before Initiative. "}Click cards to include or exclude combatants.</p>
          <div className="encounter-roster">
            <strong>Initiative queue · {participants.length}</strong>
            <button disabled={busy || exchanged || !participants.length} onClick={() => {
              resetRoll();
              setRefills([]);
              setSkipped([]);
              setGroups({});
              setSurprised([]);
              setTableRollers([]);
              setExtra([]);
              setParticipants([]);
            }}>Clear all</button>
          </div>
          <div className="encounter-order">
            {participants.map((participant, index) => (
              <div key={participant.participantId}>
                <span>{participantName(participant.participantId)}</span>
                <label>
                  <input type="checkbox" disabled={busy}
                    aria-label={`Surprised — ${participantName(participant.participantId)}`}
                    checked={surprised.includes(participant.participantId)}
                    onChange={() => setSurprised((ids) => ids.includes(participant.participantId)
                      ? ids.filter((id) => id !== participant.participantId)
                      : [...ids, participant.participantId])} />
                  Surprised
                </label>
                <input disabled={busy || exchanged} aria-label={`${participant.participantId} initiative`} onChange={(event) => setInitiative(participant.participantId, Number(event.target.value))} type="number" value={participant.initiative} />
                <button aria-label="Move earlier" disabled={busy || index === 0} onClick={() => moveParticipant(index, -1)}>↑</button>
                <button aria-label="Move later" disabled={busy || index === participants.length - 1} onClick={() => moveParticipant(index, 1)}>↓</button>
              </div>
            ))}
          </div>
          {results.map(({ participantId, tableRoll, recovered }) => tableRoll || recovered ? (
            <small key={participantId}>{participantName(participantId)}
              {tableRoll && " · Table roll recorded"}
              {recovered && " · Recovered " + recovered.join(", ")}
            </small>
          ) : null)}
          {results.map(({ participantId, advantageFeatures }) => advantageFeatures?.length ?
            <small key={participantId}>{participantName(participantId)} · Advantage from {advantageFeatures.join(", ")}</small> : null)}
          {!encounter && draft && <fieldset className="initiative-groups" disabled={busy || tableRollers.length > 0}>
            <legend>Initiative swap</legend>
            <small>Confirm a willing ally at the table. Each holder can initiate one swap before combat.</small>
            {results.map(({ participantId: holder, swap }) => {
              if (!swap || swaps.some(s => s.holder === holder)) return null;
              const ally = choices[holder] ?? "";
              return <div key={holder}>
                <label>{participantName(holder)} · {swap.source}
                  <select aria-label={`Willing ally for ${participantName(holder)}`} value={ally}
                    onChange={e => setChoices({ ...choices, [holder]: e.target.value })}>
                    <option value="">Choose ally</option>
                    {swap.allies.map(id => <option key={id} value={id}>{participantName(id)}</option>)}
                  </select>
                </label>
                <button disabled={!ally} onClick={() => exchange(holder, ally)}>Confirm swap</button>
              </div>;
            })}
            {swaps.map(s => <p key={s.holder}>{participantName(s.holder)} ↔ {participantName(s.ally)}</p>)}
            {exchanged && <button onClick={() => applyInitiatives(results)}>Undo swaps</button>}
          </fieldset>}
          <small>Players settle ties between their characters. The DM settles other ties. Use the arrows to set the final order.</small>
          {[...ties].map(([score, ids]) => {
            if (ids.length < 2) return null;
            const players = ids.filter(id => sheetsById.get(id)?.kind === TokenKind.CHARACTER).length;
            const judge = players === ids.length ? "Players" : players >= 2 ? "Players and DM" : "DM";
            return <small key={score}>{judge} decide{judge === "DM" ? "s" : ""} · {score} · {ids.map(participantName).join(", ")}</small>;
          })}
          {manualOrder && <div className="encounter-roster">
            <small>Manual order overrides Initiative.</small>
            <button disabled={busy} onClick={() => sortTotals([])}>Sort highest first</button>
          </div>}
          {options.length > 0 && <fieldset className="initiative-groups" disabled={busy}>
            <legend>First round</legend>
            <small>Confirm each extra turn with its player. Place tied turns in the agreed order.</small>
            {options.map(o => <label key={o.participantId}>
              <input type="checkbox" checked={extra.includes(o.participantId)}
                onChange={e => setExtra(e.target.checked ? [...extra, o.participantId] : extra.filter(id => id !== o.participantId))} />
              {participantName(o.participantId)} · {o.source} · Second turn at {o.initiative}
            </label>)}
            {opening.some(s => s.second) && opening.map((slot, i) => {
              const prior = opening[i - 1];
              const canSwap = prior && (prior.second || slot.second) && prior.participantId !== slot.participantId &&
                (manualOrder || prior.initiative === slot.initiative);
              return <div key={slot.participantId + "-" + slot.second}>
                <span>{participantName(slot.participantId)}{slot.second && " · 2nd turn"} · {slot.initiative}</span>
                {canSwap && <button onClick={() => {
                  const next = opening.slice();
                  [next[i - 1], next[i]] = [next[i], next[i - 1]];
                  setPlacement({ signature, slots: next });
                }}>Move up</button>}
              </div>;
            })}
          </fieldset>}
          <div className="encounter-participant-picker">
            {sheets.map((sheet) => (
              <label key={sheet.id}>
                <input disabled={busy || exchanged} checked={participants.some((entry) => entry.participantId === sheet.id)} onChange={() => toggleParticipant(sheet.id)} type="checkbox" />
                {participantName(sheet.id)}
              </label>
            ))}
          </div>
          {selectedNpcs.length >= 2 && (
            <fieldset className="initiative-groups" disabled={busy}>
              <legend>Group identical NPCs</legend>
              <small>Use matching base stats from the map. Choose the same group to roll once, then take separate turns. Split groups for different modifiers or surprise.</small>
              {selectedNpcs.map((npc) => (
                <label key={npc.id}>
                  {participantName(npc.id)}
                  <select aria-label={`Initiative group for ${participantName(npc.id)}`} value={groups[npc.id] ?? 0}
                    onChange={(event) => {
                      const group = Number(event.target.value);
                      setGroups((current) => ({ ...current, [npc.id]: group }));
                    }}>
                    <option value={0}>Individual</option>
                    {Array.from({ length: Math.floor(npcs.length / 2) }, (_, i) => (
                      <option key={i + 1} value={i + 1}>Group {i + 1}</option>
                    ))}
                  </select>
                </label>
              ))}
            </fieldset>
          )}
          {encounter && (
            <div className="encounter-budgets">
              {encounter.participantStates.map((participant) => (
                <div key={participant.participantId}>
                  <span>{participantName(participant.participantId)}</span>
                  {participant.resources.map((resource) => (
                    <span className="encounter-budget" key={resource.resource}>
                      {resource.resource}
                      <button disabled={busy || resource.current === 0} onClick={() => adjustBudget(participant.participantId, resource.resource, resource.current - 1)}>-</button>
                      <strong>{resource.current}/{resource.maximum}</strong>
                      <button disabled={busy || resource.current === resource.maximum} onClick={() => adjustBudget(participant.participantId, resource.resource, resource.current + 1)}>+</button>
                    </span>
                  ))}
                </div>
              ))}
            </div>
          )}
          {participants.map(({ participantId: id }) => {
            const bonus = sheetsById.get(id)?.initiativeProficiency;
            return bonus ? <label key={id}>
              <input type="checkbox" checked={!skipped.includes(id)} disabled={busy || exchanged}
                onChange={() => setSkipped(old => old.includes(id) ? old.filter(k => k !== id) : [...old, id])} />
              {participantName(id)} · Add proficiency (+{bonus}) on next roll
            </label> : null;
          })}
          {eligibleRefills.length > 0 &&
            <fieldset className="initiative-groups" disabled={busy}>
              <legend>Recovery on the next Initiative roll</legend>
              <small>Confirm each player’s choice. Each option costs one use per Long Rest. Healing is rolled here, including for table Initiative.</small>
              {eligibleRefills.map(option =>
                <label key={option.key}>
                  <input type="checkbox" checked={refills.includes(option.key)}
                    onChange={() => setRefills(old => old.includes(option.key)
                      ? old.filter(key => key !== option.key) : [...old, option.key])} />
                  {participantName(option.id)} · {option.label}
                </label>)}
            </fieldset>}
          <small>Scores start at 10 + Dexterity modifier or the NPC’s stat block score. Advantage adds 5, Disadvantage subtracts 5, and both cancel. Mark surprise before using scores or rolling to apply Disadvantage. Queued rulings apply only to in-app rolls.</small>
          {!!participants.length && !exchanged && <details>
            <summary>Rolled at the table</summary>
            <fieldset className="initiative-groups" disabled={busy}>
              <legend>Confirm new rolls</legend>
              <small>Enter final totals above. Check only those who rolled. Recording restores eligible uses and interrupts tracked rest immediately.</small>
              {participants.map(({ participantId: id }) => <label key={id}>
                <input type="checkbox" checked={tableRollers.includes(id)}
                  onChange={() => setTableRollers(old => old.includes(id) ? old.filter(k => k !== id) : [...old, id])} />
                {participantName(id)} rolled
              </label>)}
              <button disabled={!tableRollers.length} onClick={() => requestInitiative(false, true)}>Record table rolls</button>
            </fieldset>
          </details>}
          {tableRollers.length > 0 && <small>Record the checked rolls or uncheck them before continuing.</small>}
          <div className="encounter-setup-actions">
            <button disabled={busy || !participants.length || tableRollers.length > 0} onClick={() => requestInitiative(true)}>Use Scores</button>
            <button disabled={busy || !participants.length || tableRollers.length > 0} onClick={() => requestInitiative(false)}>Roll Initiative</button>
            <button disabled={busy || !participants.length || tableRollers.length > 0} onClick={saveEncounter}>{encounter ? "Apply" : "Start"}</button>
          </div>
          </>}
        </div>, dock
      )}
    </div>
  );
}
