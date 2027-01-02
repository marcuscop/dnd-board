"""Append gameplay outcomes at their source and freeze the audience at commit time."""
from time import time_ns
from uuid import uuid4

from dnd_board.application.campaign_state import CampaignEvent
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import RollLogEntry, TokenKind, enum_key, enum_label


def record_event(room: Room, player: Player, subject: str, kind: str, summary: str) -> None:
    record_outcome(room, player.player_key, subject, kind, summary)


def record_outcome(room: Room, actor: str, subject: str, kind: str, summary: str) -> None:
    private = bool(subject) and not public_subject(room, subject)
    room.events.append(CampaignEvent(uuid4().hex, time_ns(), kind, actor, subject, summary, private))


def public_subject(room: Room, subject: str) -> bool:
    token = room.tokens.get(subject)
    return token is not None and (token.kind == TokenKind.CHARACTER or token.tradeOpen is not None)


def public_roll(room: Room, entry: RollLogEntry) -> bool:
    subjects = [entry.roll.tokenId]
    if entry.resolution:
        subjects.append(entry.resolution.targetTokenId)
        subjects.extend(update.tokenId for update in entry.resolution.sheetUpdates or [])
        subjects.extend(roll.tokenId for roll in entry.resolution.responseRolls or [])
    return all(public_subject(room, subject) for subject in subjects)


def log_outcome(room: Room, entry: RollLogEntry) -> None:
    roll = entry.roll
    summary = roll.label if roll.checkSkill or roll.checkTool or roll.usedCheckBonus else f"{roll.sourceLabel} · {roll.label}"
    if entry.resolution:
        summary += f" · {entry.resolution.targetName} · {entry.resolution.outcome}"
    elif roll.automaticCheckFailure:
        summary = roll.label
        if roll.testDifficultyClass is not None:
            summary += f" · DC {roll.testDifficultyClass}"
    elif roll.dice:
        summary += f" · {roll.total}"
        if roll.testSucceeded is not None:
            if roll.testDifficultyClass is not None:
                summary += f" vs DC {roll.testDifficultyClass}"
            summary += " · Success" if roll.testSucceeded else " · Failure"
            if roll.automaticSaveFailure:
                summary += " (automatic)"
    for result in [roll, *((entry.resolution.responseRolls or []) if entry.resolution else [])]:
        if result.circumstance:
            summary += f" · DM grants {enum_label(result.circumstance.mode)} on {enum_label(result.circumstance.test)}"
        for change in result.dieReplacements or []:
            if change.sourceResource:
                summary += f" · {change.sourceResource.value} {change.original} → {change.replacement}"
    room.events.append(CampaignEvent(
        uuid4().hex, entry.createdAt, enum_key(entry.entryType), roll.roller,
        roll.tokenId, summary, not public_roll(room, entry),
    ))
