"""Logic of tools/he4_consumer.py, without network, CoolProp or an ABACUS checkout."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import he4_consumer as hc


@pytest.fixture()
def pin():
    return hc.load_pin()


def _fake_provider(t_k, p_kpa):
    return {"density_kg_m3": p_kpa / t_k, "enthalpy_J_kg": 5193.0 * t_k}


def _repo(pin):
    files = hc.render(pin, [(100000.0, 5.0)], _fake_provider)
    return {f"d/{name}": data for name, data in files.items()}


def _state(pin, files):
    def fetch(repo, path):
        if path not in files:
            raise FileNotFoundError(path)
        return files[path]
    return hc.consumer_state(pin, {"repo": "GBOGEB/X", "table": "d"}, fetch)[0]


def test_every_registered_consumer_is_complete_and_codex_is_connected(pin):
    consumers = yaml.safe_load(hc.CONSUMERS.read_text(encoding="utf-8"))["consumers"]
    assert len({(c["repo"], c["table"]) for c in consumers}) == len(consumers)
    own = [c for c in consumers if c["repo"] == "GBOGEB/CODEX"]
    assert own
    for c in own:
        assert (ROOT / c["used_by"]).is_file()
        assert hc.consumer_state(pin, c, lambda _, path: (ROOT / path).read_bytes())[0] == "CONNECTED"


def test_connected_stale_and_missing(pin):
    files = _repo(pin)
    assert _state(pin, files) == "CONNECTED"
    edited = dict(files, **{"d/points.csv": files["d/points.csv"].replace(b"5", b"6")})
    assert _state(pin, edited) == "STALE"
    moved = json.loads(json.dumps(pin))
    moved["authority"]["commit_sha"] = "0" * 40
    assert _state(moved, files) == "STALE"
    assert _state(pin, {}) == "MISSING"


def test_manifest_binds_the_table_and_grants_no_credit(pin):
    files = _repo(pin)
    manifest = json.loads(files["d/manifest.json"])
    assert manifest["table_sha256"] == hashlib.sha256(files["d/points.csv"]).hexdigest()
    assert manifest["production_credit_allowed"] is False


@pytest.mark.parametrize("rows, message", [
    ("", "no states"), ("1e5,4.5\n", "HEPAK governs"), ("1e5,5\n100000,5.0\n", "repeats"),
])
def test_bad_state_lists_are_refused(rows, message):
    with pytest.raises(ValueError, match=message):
        hc.read_states("pressure_pa,temperature_k\n" + rows, 4.5)


def test_status_reports_moved_upstream_without_failing(pin, capsys):
    assert hc.cmd_status(pin, [], lambda repo, path: b"newer provider") == []
    assert "UPSTREAM_MOVED" in capsys.readouterr().out
