"""SRD 5.2.1 pp. 14–15. One enemy must meet every close combat requirement."""
from dnd_board.application.action_service import ActionServiceError
from dnd_board.character_sheet import ConditionType
from dnd_board.rules.shared.condition_effects import incapacitated


def confirm(enemy, actor, target, sheets, close, sees, sight):
    """The DM certifies hostility, sight (including special senses) and distance from the attacker."""
    if enemy == "@table":
        return close, sees
    observer = next((s for s in sheets if s.id == enemy), None)
    if not observer or observer.id == actor:
        raise ActionServiceError(409, "Choose an enemy within 5 feet of the attacker")
    if (incapacitated(observer.conditions, observer.suppressedConditions, observer.conditionImmunities)
            or ConditionType.DEAD in observer.conditions):
        raise ActionServiceError(409, "Choose a nearby enemy who isn’t Incapacitated")
    if enemy == target and (close is False or sees is False or sight == "absent"):
        raise ActionServiceError(409, "The selected defender must be present, within 5 feet and able to see the attacker")
    return (True, True) if enemy == target else (close, sees)


def confirmed_request(request, actor, target, sheets):
    close, sees = confirm(request.nearbyEnemy, actor, target, sheets, request.withinFiveFeet,
                          request.defenderSeesAttacker, request.targetSight)
    return request.model_copy(update=dict(withinFiveFeet=close, defenderSeesAttacker=sees))
