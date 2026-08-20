from pathlib import Path

import pytest

from trialops.protocol import load_protocol

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "oncology-phase2.yaml"


@pytest.fixture(scope="session")
def protocol():
    return load_protocol(EXAMPLE)
