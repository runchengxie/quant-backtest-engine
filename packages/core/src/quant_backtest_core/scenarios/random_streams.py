"""Stateless semantic-event random streams; no global RNG or draw cursor."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .contracts import digest


@dataclass(frozen=True, slots=True)
class RandomStream:
    seed: int
    namespace: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.seed) is not int:
            raise ValueError("random seed must be an integer")
        if (
            not isinstance(self.namespace, tuple)
            or not self.namespace
            or any(not isinstance(part, str) or not part.strip() for part in self.namespace)
        ):
            raise ValueError("random namespace requires nonempty semantic strings")

    @property
    def stream_id(self) -> str:
        return digest(["scenario-random-stream.v1", self.seed, self.namespace])

    @property
    def derived_seed(self) -> int:
        """Nonnegative 63-bit seed for explicitly seeded external generators."""
        return int(self.stream_id[:16], 16) & ((1 << 63) - 1)

    def _unit(self, domain: str, event: tuple[str | int, ...]) -> float:
        if not event or any(type(key) not in (str, int) for key in event):
            raise ValueError("random event keys must be explicit strings or integers")
        raw = digest([self.stream_id, domain, event])
        # 52 random mantissa bits plus a half-bin offset keep both endpoints open.
        return (int(raw[:13], 16) + 0.5) / (1 << 52)

    def uniform(self, *event: str | int) -> float:
        return self._unit("uniform", event)

    def normal(self, *event: str | int) -> float:
        u1, u2 = self._unit("normal-radius", event), self._unit("normal-angle", event)
        return math.sqrt(-2 * math.log(u1)) * math.cos(2 * math.pi * u2)
