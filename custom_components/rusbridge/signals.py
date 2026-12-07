"""Validation shared by learning, persistence and transmission."""
from dataclasses import dataclass

MAX_PULSES = 512

@dataclass(frozen=True)
class Signal:
    medium: str
    frequency: int
    timings: tuple[int, ...]

    @classmethod
    def make(cls, medium, frequency, timings):
        if medium not in ("ir", "rf"):
            raise ValueError("Unsupported medium")
        if type(frequency) is not int or not (
            20_000 <= frequency <= 60_000 if medium == "ir"
            else 433_050_000 <= frequency <= 434_790_000
        ):
            raise ValueError("Unsupported frequency")
        values = tuple(timings)
        if not 2 <= len(values) <= MAX_PULSES:
            raise ValueError("Invalid pulse count")
        if any(type(x) is not int or x == 0 or abs(x) > 100_000 for x in values):
            raise ValueError("Invalid pulse duration")
        if any((x > 0) != (i % 2 == 0) for i, x in enumerate(values)):
            raise ValueError("Expected alternating marks and spaces")
        if sum(map(abs, values)) > 500_000:
            raise ValueError("Signal is too long")
        return cls(medium, frequency, values)

    def as_dict(self):
        return {"medium": self.medium, "frequency": self.frequency,
                "modulation": "OOK" if self.medium == "rf" else "IR",
                "timings": list(self.timings)}

    @classmethod
    def from_dict(cls, data):
        return cls.make(data["medium"], data["frequency"], data["timings"])

def name_key(device, command):
    device, command = str(device).strip(), str(command).strip()
    if not device or not command or len(device) > 64 or len(command) > 64:
        raise ValueError("Device and command must be 1–64 characters")
    return device, command
