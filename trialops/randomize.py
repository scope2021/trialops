"""Stratified permuted-block randomization.

Deterministic given a seed and a subject arrival order. Screen failures
are never assigned an arm and never consume a slot from a block.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from trialops.protocol import Protocol, StratumFactor


def map_stratum_level(value: Any, spec: StratumFactor) -> str:
    if spec.grouping == "zero_vs_rest":
        return spec.levels[0] if int(value) == 0 else spec.levels[1]
    as_str = str(value)
    if as_str in spec.levels:
        return as_str
    raise ValueError(f"value {value!r} is not a declared level of {spec.factor}")


def stratum_key(subject: Mapping[str, Any], protocol: Protocol) -> str:
    parts: list[str] = []
    for spec in protocol.randomization.strata:
        if spec.field not in subject:
            raise KeyError(f"missing stratum field {spec.field}")
        level = map_stratum_level(subject[spec.field], spec)
        parts.append(f"{spec.factor}={level}")
    return "|".join(parts) if parts else "ALL"


@dataclass
class Assignment:
    usubjid: str
    arm_id: str
    arm_name: str
    stratum: str


class StratifiedBlockRandomizer:
    """One shared RNG; each stratum holds its own queue of upcoming assignments."""

    def __init__(self, protocol: Protocol, seed: int) -> None:
        self.protocol = protocol
        self.seed = seed
        self._rng = random.Random(seed)
        self._queues: dict[str, list[str]] = {}
        self._assigned: dict[str, Assignment] = {}

    def _new_block(self) -> list[str]:
        ratio = self.protocol.randomization.ratio
        unit = sum(ratio)
        n_units = self.protocol.randomization.block_size // unit
        block: list[str] = []
        for arm, r in zip(self.protocol.arms, ratio):
            block.extend([arm.id] * (r * n_units))
        self._rng.shuffle(block)
        return block

    def assign(self, usubjid: str, subject: Mapping[str, Any]) -> Assignment:
        if usubjid in self._assigned:
            raise ValueError(f"{usubjid} is already randomized")
        key = stratum_key(subject, self.protocol)
        queue = self._queues.setdefault(key, [])
        if not queue:
            queue.extend(self._new_block())
        arm_id = queue.pop(0)
        arm = self.protocol.arm_by_id(arm_id)
        rec = Assignment(
            usubjid=usubjid, arm_id=arm.id, arm_name=arm.name, stratum=key
        )
        self._assigned[usubjid] = rec
        return rec

    def get(self, usubjid: str) -> Optional[Assignment]:
        return self._assigned.get(usubjid)


def randomize_eligible(
    subjects: list[dict[str, Any]],
    protocol: Protocol,
    seed: int,
    eligible_flag: str = "_eligible",
    id_field: str = "usubjid",
) -> StratifiedBlockRandomizer:
    """Assign arms to subjects whose ``eligible_flag`` is true, in list order."""
    rnd = StratifiedBlockRandomizer(protocol, seed)
    for subj in subjects:
        if not subj.get(eligible_flag):
            continue
        rnd.assign(subj[id_field], subj)
    return rnd
