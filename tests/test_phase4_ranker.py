"""Phase 4 ranker encoding. The fixture is shared with tests/test_proposer.mjs (Node)."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("torch")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("phase4_ranker", ROOT / "tools" / "phase4_ranker.py")
ranker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ranker)


def test_edit_descriptor_matches_shared_fixture():
    fixture = json.loads((ROOT / "tests/fixtures/phase4-edit-descriptor.json").read_text())
    got = ranker.edit_descriptor(fixture["ops"], fixture["s0"])
    np.testing.assert_allclose(got, fixture["expected"], atol=1e-6)


def test_edit_descriptor_layout():
    got = ranker.edit_descriptor(["shift:2@422-16"], 400)
    assert got[0] == 1
    assert got[1:4].tolist() == [0, 1, 0]  # op one-hot: shift
    assert got[4:8].tolist() == [0, 1, 0, 0]  # key one-hot: RIGHT (bit 2)
    assert got[8] == pytest.approx(0.022)
    assert got[9] == pytest.approx(-0.8)
    assert not got[10:].any()


def test_edit_descriptor_rejects_unknown_text():
    with pytest.raises(ValueError):
        ranker.edit_descriptor(["insert:1@5+3"], 0)
