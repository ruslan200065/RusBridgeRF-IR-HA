"""Pure server-side decoder; no Home Assistant dependencies.

Port of the working v5/v6 alignment and scoring algorithm. Model data are
imported locally; no key-specific data are shipped in the public repository.
"""
from dataclasses import dataclass

BUTTONS = ("light", "unlock", "lock", "trunk")

@dataclass(frozen=True)
class Result:
    button: str | None
    context: int = 0
    score: int = 0
    margin: int = 0

def _binary(value, length):
    if not isinstance(value, str) or len(value) != length or set(value) - {"0", "1"}:
        raise ValueError(f"Expected {length} binary digits")
    return int(value, 2)

@dataclass(frozen=True)
class KeyModel:
    guard: int
    positions: tuple[int, ...]
    patterns: tuple[int, ...]

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Model must be an object")
        context = data["context"]
        _binary(context, 66)
        positions = tuple(data["positions"])
        if (len(positions) != 18 or len(set(positions)) != 18
                or any(type(p) is not int or not 66 <= p <= 135 for p in positions)):
            raise ValueError("Invalid feature positions")
        if max(positions) > 135:
            raise ValueError("Position exceeds packet window")
        patterns = tuple(_binary(data["templates"][name], 18) for name in BUTTONS)
        if len(set(patterns)) != 4:
            raise ValueError("Templates must be distinct")
        return cls(int(context[16:], 2), positions, patterns)

    def decode(self, packet: bytes) -> Result:
        if len(packet) != 16:
            return Result(None)
        bits = int.from_bytes(packet, "big")
        best = -1
        winners = []
        for shift in range(9):
            guard = (bits >> (128 - 50 - shift)) & ((1 << 50) - 1)
            normal = 50 - (guard ^ self.guard).bit_count()
            quality = max(normal, 50 - normal)
            if quality > best:
                best, winners = quality, [(shift, normal < 25)]
            elif quality == best:
                winners.append((shift, normal < 25))
        if best < 44 or len(winners) != 1:
            return Result(None, best)
        shift, inverted = winners[0]
        features = 0
        for position in self.positions:
            offset = position - 16 + shift
            if not 0 <= offset < 128:
                return Result(None, best)
            features = (features << 1) | (((bits >> (127 - offset)) & 1) ^ inverted)
        scores = [18 - (features ^ p).bit_count() for p in self.patterns]
        ranking = sorted(range(4), key=scores.__getitem__, reverse=True)
        score, second = scores[ranking[0]], scores[ranking[1]]
        margin = score - second
        return Result(BUTTONS[ranking[0]] if score >= 16 and margin >= 4 else None,
                      best, score, margin)
