"""SRD 5.2.1 proficiency bonus table and adjustments."""
from enum import Enum, auto
from fractions import Fraction
from typing import Iterable


_RATINGS = (Fraction(1, 8), Fraction(1, 4), Fraction(1, 2), *range(31))
_RATING_LABELS = {label: rating for rating in _RATINGS for label in (str(rating), str(float(rating)))}


def proficiency_bonus_for_cr(challenge_rating: int | float | str | Fraction) -> int:
    """Accept published fractional ratings as well as their numeric equivalents."""
    rating = _RATING_LABELS.get(challenge_rating.strip()) if isinstance(challenge_rating, str) else challenge_rating
    if isinstance(rating, bool) or rating not in _RATINGS:
        raise ValueError("Invalid challenge rating")
    return 2 + max(0, int(rating) - 1) // 4


class ProficiencyAdjustment(Enum):
    DOUBLE = auto()
    HALVE = auto()


def adjusted_proficiency(
    bonus: int, *, proficient: bool, adjustments: Iterable[ProficiencyAdjustment] = (),
) -> int:
    """Combine all sources before rounding the single contribution to a roll."""
    if not proficient:
        return 0
    operations = set(adjustments)
    if ProficiencyAdjustment.DOUBLE in operations:
        bonus *= 2
    if ProficiencyAdjustment.HALVE in operations:
        bonus //= 2
    return bonus
