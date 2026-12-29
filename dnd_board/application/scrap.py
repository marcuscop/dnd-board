"""Tiny items assembled with Tinker's Tools (SRD 5.2.1 p. 94)."""
from time import time_ns
from uuid import uuid4

from dnd_board.application.campaign_state import CampaignEvent
from dnd_board.application.history import public_subject
from dnd_board.character_sheet import EquipmentItem, ScrapState


def assemble(owner, name):
    item = EquipmentItem(
        id="item-" + uuid4().hex, name=f"Tiny scrap · {name}", inventoryManaged=True,
        scrap=ScrapState(seconds=60, revision=uuid4().hex),
    )
    owner.equipment = [*(owner.equipment or []), item]


def active(room):
    for index, member in enumerate(room.party.members if room.party else (), 1):
        if member.sheet:
            for item in member.sheet.equipment or ():
                if item.scrap:
                    yield index, member, item


def elapse(owner, item, seconds):
    left = item.scrap.seconds - seconds
    if left > 0:
        item.scrap = ScrapState(seconds=left, revision=uuid4().hex)
        return f"{item.name} · {left} seconds left"
    owner.equipment.remove(item)
    return f"{item.name} · Fell apart"


def tick(room, seconds, normalize):
    items = list(active(room))
    for index, member, item in items:
        summary = elapse(member.sheet, item, seconds)
        if item not in member.sheet.equipment:
            owner = normalize(member.id, f"player-{index}")
            room.equipment_slots.get(owner, {}).pop(item.id, None)
            room.events.append(CampaignEvent(
                uuid4().hex, time_ns(), "inventory", "system", owner,
                f"{member.name} · {summary}", not public_subject(room, owner),
            ))
    return bool(items)
