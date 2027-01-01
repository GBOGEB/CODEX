"""Connect repositories to the pinned ABACUS helium-4 provider.

A consumer keeps a folder with ``points.csv`` and ``manifest.json``. It chooses the
states (pressure and temperature columns); this tool fills in the values from the
provider pinned in governance/physics/HE4_PROPERTY_AUTHORITY_PIN.yaml.

    python tools/he4_consumer.py table --abacus PATH --table DIR --write  # refresh
    python tools/he4_consumer.py table --abacus PATH --table DIR          # verify
    python tools/he4_consumer.py status                                   # drift across repos

States at or below the HEPAK limit (4.5 K) are refused: HEPAK governs there and its
values are not in any public repository.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from physics_crosscheck import abacus_provider
from verify_physics_authority_pin import (
    REPO_ROOT,
    check_pin,
    load_pin,
    verify_checkout,
)

CONSUMERS = REPO_ROOT / "governance" / "physics" / "HE4_CONSUMERS.yaml"
PROVIDER = "models/helium_properties/provider.py"
HEADER = ["pressure_pa", "temperature_k", "density_kg_m3", "enthalpy_j_kg"]
Fetch = Callable[[str, str], bytes]


def binding(pin: dict[str, Any]) -> dict[str, str]:
    """The manifest fields that tie a table to the pin."""
    auth = pin["authority"]
    provider_sha = next(f["sha256"] for f in pin["pinned_files"] if f["path"] == PROVIDER)
    return {
        "source_id": f"{auth['repository']}@{auth['commit_sha']}:{PROVIDER}",
        "source_sha256": provider_sha,
        "runtime_dependency": auth["runtime_dependency"],
    }


def read_states(text: str, hepak_max_k: float) -> list[tuple[float, float]]:
    """Return unique (pressure_pa, temperature_k) rows, refusing the HEPAK range."""
    states = [(float(r["pressure_pa"]), float(r["temperature_k"])) for r in csv.DictReader(io.StringIO(text))]
    if not states:
        raise ValueError("points.csv holds no states")
    if len(set(states)) != len(states):
        raise ValueError("points.csv repeats a state")
    cold = sorted({t for _, t in states if t <= hepak_max_k})
    if cold:
        raise ValueError(f"HEPAK governs at or below {hepak_max_k} K; remove T = {cold}")
    return states


def render(pin: dict[str, Any], states: list[tuple[float, float]], provider: Callable[..., dict[str, float]]) -> dict[str, bytes]:
    digits = pin["output_crosscheck"]["round_significant_digits"]
    lines = [",".join(HEADER)]
    for p, t in states:
        v = provider(t, p / 1000.0)
        lines.append(f"{p:.10g},{t:.10g},{v['density_kg_m3']:.{digits}g},{v['enthalpy_J_kg']:.{digits}g}")
    table = ("\n".join(lines) + "\n").encode()
    manifest = {
        "schema": "codex-he4-consumer-table/v1",
        "source_class": "COOLPROP_CONTROLLED_EXPORT",
        **binding(pin),
        "table_sha256": hashlib.sha256(table).hexdigest(),
        "freshness": "CURRENT",
        "production_credit_allowed": False,
        "validity": f"T > {pin['pinned_constants']['qplant_hepak_band_K'][1]} K; HEPAK governs at or below it",
    }
    return {"points.csv": table, "manifest.json": (json.dumps(manifest, indent=2) + "\n").encode()}


def cmd_table(pin: dict[str, Any], abacus: Path, table: Path, write: bool) -> list[str]:
    problems = verify_checkout(pin, abacus)
    if problems:
        return problems
    provider, version = abacus_provider(abacus)
    if f"CoolProp=={version}" != pin["authority"]["runtime_dependency"]:
        return [f"WRONG_COOLPROP: {version}, pin needs {pin['authority']['runtime_dependency']}"]
    states = read_states((table / "points.csv").read_text(encoding="utf-8"), pin["pinned_constants"]["qplant_hepak_band_K"][1])
    for name, data in render(pin, states, provider).items():
        path = table / name
        if write:
            path.write_bytes(data)
        elif not path.is_file() or path.read_bytes() != data:
            problems.append(f"TABLE_DRIFT: {path} differs from the pinned provider")
    return problems


def consumer_state(pin: dict[str, Any], consumer: dict[str, str], fetch: Fetch) -> tuple[str, str]:
    """Return (CONNECTED | STALE | MISSING, detail) for one registered consumer."""
    folder = consumer["table"]
    try:
        manifest = json.loads(fetch(consumer["repo"], f"{folder}/manifest.json"))
        points = fetch(consumer["repo"], f"{folder}/points.csv")
    except FileNotFoundError as exc:
        return "MISSING", str(exc)
    stale = [k for k, v in binding(pin).items() if manifest.get(k) != v]
    if hashlib.sha256(points).hexdigest() != manifest.get("table_sha256"):
        stale.append("table_sha256")
    return ("STALE", "differs from the pin: " + ", ".join(stale)) if stale else ("CONNECTED", "")


def fetch_public(repo: str, path: str) -> bytes:
    """Read a file from a public repository's default branch."""
    try:
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/HEAD/{path}", timeout=30) as r:  # nosec B310
            return r.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise FileNotFoundError(f"{repo}: {path} not on the default branch") from exc
        raise


def cmd_status(pin: dict[str, Any], consumers: list[dict[str, str]], fetch: Fetch) -> list[str]:
    problems = []
    for c in consumers:
        state, detail = consumer_state(pin, c, fetch)
        print(f"{state:<10}{c['repo']} {c['table']} {detail}".rstrip())
        if state != "CONNECTED":
            problems.append(f"{state}: {c['repo']}")
    auth = pin["authority"]
    upstream = hashlib.sha256(fetch(auth["repository"], PROVIDER)).hexdigest()
    if upstream != binding(pin)["source_sha256"]:
        # Not a failure: the pin moves on purpose. It names who must follow.
        print(f"::warning::UPSTREAM_MOVED {auth['repository']} {PROVIDER} changed since the pin; "
              f"re-pinning means refreshing {len(consumers)} consumer tables")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    table = sub.add_parser("table", help="verify or refresh one consumer table")
    table.add_argument("--abacus", type=Path, required=True)
    table.add_argument("--table", type=Path, required=True)
    table.add_argument("--write", action="store_true")
    sub.add_parser("status", help="compare every registered consumer with the pin")
    args = ap.parse_args(argv)

    pin = load_pin()
    check_pin(pin)
    try:
        if args.command == "table":
            problems = cmd_table(pin, args.abacus, args.table, args.write)
        else:
            problems = cmd_status(pin, yaml.safe_load(CONSUMERS.read_text(encoding="utf-8"))["consumers"], fetch_public)
    except ValueError as exc:
        problems = [f"INVALID: {exc}"]
    for p in problems:
        print(p)
    if not problems:
        print("HE4_CONSUMER_OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
