"""Evaluate a subject dict against protocol inclusion/exclusion rules.

Eligibility sees only baseline fields declared on the rule. Treatment
assignment is not an input and must not be consulted.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from trialops.protocol import EligibilityRule, Protocol, WhenClause

_TREATMENT_KEYS = frozenset(
    {"ARM", "ARMCD", "TRT01P", "TRT01A", "arm", "armcd", "trt01p"}
)


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"y", "yes", "true", "t", "1"}:
            return True
        if lowered in {"n", "no", "false", "f", "0"}:
            return False
    raise TypeError(f"cannot coerce {value!r} to bool")


def _compare(op: str, left: Any, right: Any) -> bool:
    if op == "in":
        return left in right
    if op == "between":
        lo, hi = right
        return lo <= left <= hi
    if isinstance(right, bool) or (isinstance(left, bool) and op in {"eq", "neq"}):
        left_b = _as_bool(left)
        right_b = _as_bool(right)
        if op == "eq":
            return left_b == right_b
        if op == "neq":
            return left_b != right_b
    if op == "gte":
        return left >= right
    if op == "lte":
        return left <= right
    if op == "gt":
        return left > right
    if op == "lt":
        return left < right
    if op == "eq":
        return left == right
    if op == "neq":
        return left != right
    raise ValueError(f"unknown operator {op!r}")


def _when_applies(clause: WhenClause | None, subject: Mapping[str, Any]) -> bool:
    if clause is None:
        return True
    if clause.field not in subject:
        return False
    return _compare(clause.op, subject[clause.field], clause.value)


def _rule_holds(rule: EligibilityRule, subject: Mapping[str, Any]) -> bool:
    if rule.field not in subject:
        return False
    return _compare(rule.op, subject[rule.field], rule.value)


@dataclass(frozen=True)
class EligibilityResult:
    passed: bool
    failed_rules: list[str] = field(default_factory=list)

    @property
    def ieorres(self) -> str:
        return "PASS" if self.passed else "FAIL"


def evaluate(subject: Mapping[str, Any], protocol: Protocol) -> EligibilityResult:
    """Return pass/fail and the list of failed rule ids.

    Extra keys on ``subject`` (including treatment) are ignored. Rules
    whose ``when`` predicate is false are skipped.
    """
    failed: list[str] = []
    for rule in protocol.eligibility.inclusion:
        if not _when_applies(rule.when, subject):
            continue
        if not _rule_holds(rule, subject):
            failed.append(rule.id)
    for rule in protocol.eligibility.exclusion:
        if not _when_applies(rule.when, subject):
            continue
        if _rule_holds(rule, subject):
            failed.append(rule.id)
    return EligibilityResult(passed=not failed, failed_rules=failed)


def treatment_keys_ignored(subject: Mapping[str, Any], protocol: Protocol) -> bool:
    """Helper for tests: stripping treatment keys must not change the result."""
    stripped = {k: v for k, v in subject.items() if k not in _TREATMENT_KEYS}
    return evaluate(subject, protocol) == evaluate(stripped, protocol)
