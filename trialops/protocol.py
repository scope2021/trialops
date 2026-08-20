"""Load and validate a protocol YAML against the trialops schema."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, Optional, Union

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

Op = Literal["gte", "lte", "gt", "lt", "eq", "neq", "in", "between"]
Grouping = Literal["identity", "zero_vs_rest"]


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class WhenClause(FrozenModel):
    field: str
    op: Op
    value: Any


class EligibilityRule(FrozenModel):
    id: str
    description: str
    field: str
    op: Op
    value: Any
    when: Optional[WhenClause] = None


class Eligibility(FrozenModel):
    inclusion: list[EligibilityRule]
    exclusion: list[EligibilityRule]

    @model_validator(mode="after")
    def _unique_ids(self) -> "Eligibility":
        ids = [r.id for r in self.inclusion] + [r.id for r in self.exclusion]
        if len(ids) != len(set(ids)):
            raise ValueError("eligibility rule ids must be unique")
        return self


class Arm(FrozenModel):
    id: str
    name: str
    description: str = ""


class StratumFactor(FrozenModel):
    factor: str
    field: str
    levels: list[str]
    grouping: Grouping = "identity"

    @model_validator(mode="after")
    def _levels_ok(self) -> "StratumFactor":
        if self.grouping == "zero_vs_rest" and len(self.levels) != 2:
            raise ValueError("zero_vs_rest grouping requires exactly two levels")
        if len(self.levels) != len(set(self.levels)):
            raise ValueError("stratum levels must be unique")
        return self


class Randomization(FrozenModel):
    method: str = "stratified_permuted_block"
    ratio: list[int]
    block_size: int
    strata: list[StratumFactor] = Field(default_factory=list)

    @model_validator(mode="after")
    def _block_matches_ratio(self) -> "Randomization":
        if any(r <= 0 for r in self.ratio):
            raise ValueError("randomization ratio entries must be positive")
        total = sum(self.ratio)
        if self.block_size <= 0 or self.block_size % total != 0:
            raise ValueError("block_size must be a positive multiple of sum(ratio)")
        return self


class Visit(FrozenModel):
    id: str
    name: str
    day: int
    window_minus: int = 0
    window_plus: int = 0
    required: bool = True

    @model_validator(mode="after")
    def _windows_nonneg(self) -> "Visit":
        if self.window_minus < 0 or self.window_plus < 0:
            raise ValueError("visit windows must be non-negative")
        if self.day == 0:
            raise ValueError("study day 0 is not used; C1D1 is day 1, pre-dose days are negative")
        return self


class Endpoint(FrozenModel):
    name: str
    description: str = ""


class Endpoints(FrozenModel):
    primary: Endpoint


class TrialMeta(FrozenModel):
    id: str
    title: str
    phase: Union[int, str]
    indication: str
    short_title: str = ""
    notes: list[str] = Field(default_factory=list)


class Protocol(FrozenModel):
    trial: TrialMeta
    arms: list[Arm]
    randomization: Randomization
    eligibility: Eligibility
    visits: list[Visit]
    endpoints: Endpoints

    @model_validator(mode="after")
    def _consistency(self) -> "Protocol":
        if len(self.arms) < 2:
            raise ValueError("protocol must define at least two arms")
        if len(self.randomization.ratio) != len(self.arms):
            raise ValueError("randomization.ratio length must match number of arms")
        arm_ids = [a.id for a in self.arms]
        if len(arm_ids) != len(set(arm_ids)):
            raise ValueError("arm ids must be unique")
        visit_ids = [v.id for v in self.visits]
        if len(visit_ids) != len(set(visit_ids)):
            raise ValueError("visit ids must be unique")
        return self

    def arm_by_id(self, arm_id: str) -> Arm:
        for arm in self.arms:
            if arm.id == arm_id:
                return arm
        raise KeyError(arm_id)


def load_protocol(path: Union[str, Path]) -> Protocol:
    path = Path(path)
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"protocol YAML must be a mapping: {path}")
    return Protocol.model_validate(data)
