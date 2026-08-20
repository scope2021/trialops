import json

from trialops.audit import AuditLog


def test_append_only_count_increases(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path, reset=True)
    assert log.n_events == 0
    log.append("protocol.loaded", {"trial": "X"})
    assert log.n_events == 1
    first = path.read_text(encoding="utf-8")
    log.append("randomization.assigned", {"USUBJID": "U-1"})
    assert log.n_events == 2
    text = path.read_text(encoding="utf-8")
    assert text.startswith(first)
    lines = [ln for ln in text.splitlines() if ln]
    assert len(lines) == 2
    rec1, rec2 = (json.loads(ln) for ln in lines)
    assert rec1["action"] == "protocol.loaded"
    assert rec2["action"] == "randomization.assigned"
    assert rec1["timestamp"].endswith("Z")
    assert rec1["actor"] == "trialops"
    assert len(rec1["payload_hash"]) == 64


def test_does_not_rewrite_prior_records(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path, reset=True)
    log.append("a", {"k": 1})
    original = path.read_bytes()
    log.append("b", {"k": 2})
    updated = path.read_bytes()
    assert updated.startswith(original)
    assert len(updated) > len(original)
