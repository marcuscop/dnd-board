"""Per-attempt facts from the table, SRD pp. 11 and 177. No map or permanent sense grant."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CheckSenses:
    hearing: bool = False
    sight: bool = False
    light: bool = False
    heavy: bool = False
    blindsight: int | None = None
    distance: int | None = None
    cover: bool | None = None

    @property
    def in_range(self):
        return self.blindsight is not None and self.distance <= self.blindsight and not self.cover

    def blocked(self, sheet):
        return ((self.hearing and sheet.deafened)
                or (self.sight and (sheet.blinded or self.heavy) and not self.in_range))

    def label(self, sheet):
        parts = []
        if self.hearing:
            parts.append("Requires hearing")
            if sheet.deafened:
                parts.append("Deafened")
        if self.sight:
            parts.append("Requires sight")
            if sheet.blinded:
                parts.append("Blinded")
            if self.heavy:
                parts.append("Heavily Obscured")
            if self.light:
                parts.append("Lightly Obscured")
            if self.blindsight is not None:
                parts.append(f"Blindsight {self.blindsight} ft at {self.distance} ft")
                parts.append("Total Cover" if self.cover else "No Total Cover")
                parts.append("Blindsight applies" if self.in_range else "Blindsight unavailable")
        if self.blocked(sheet):
            parts.append("Automatic failure")
        return "".join(f" · {part}" for part in parts)
