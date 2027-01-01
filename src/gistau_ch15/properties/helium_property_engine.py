"""He-4 enthalpy near 1 bar and a mass-balance check, on ABACUS values.

Enthalpies come from ``data/he4_1bar``, a table exported from the pinned ABACUS
provider by ``tools/he4_consumer.py``. They replace a quadratic copied from
GBOGEB/cryogenic-accelerator-workspace that was labelled as a NIST fit but gave
1047 J/g instead of 55 J/g between 4.2 and 10 K.

Range: 4.6-10 K, 0.95-1.05 bar. HEPAK governs at and below 4.5 K and its values are
not in this public repository, so those states raise instead of returning a guess.
Cross-check use only (see local_roles in HE4_PROPERTY_AUTHORITY_PIN.yaml).
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

TABLE = Path(__file__).resolve().parent / "data" / "he4_1bar" / "points.csv"
HEPAK_MAX_K = 4.5


class HeliumPropertyEngine:
    """Specific enthalpy of He-4 vapour, interpolated linearly at 1 bar.

    Interpolation adds at most 0.02 J/g. Ignoring the pressure offset inside
    0.95-1.05 bar adds at most 0.36 J/g, at the 4.6 K end.
    """

    def __init__(self, table: Path = TABLE) -> None:
        with table.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self._t = np.array([float(r["temperature_k"]) for r in rows])
        self._h = np.array([float(r["enthalpy_j_kg"]) / 1000.0 for r in rows])

    def get_enthalpy(self, temperature_k: float, pressure_bar: float = 1.0) -> float:
        """Return specific enthalpy [J/g] (CoolProp reference state)."""
        if not temperature_k > 0.0:
            raise ValueError(f"Temperature must be positive, got {temperature_k} K")
        if temperature_k <= HEPAK_MAX_K:
            raise ValueError(f"HEPAK_REQUIRED: {temperature_k} K is at or below {HEPAK_MAX_K} K, where HEPAK governs")
        if not self._t[0] <= temperature_k <= self._t[-1]:
            raise ValueError(f"{temperature_k} K is outside the table range {self._t[0]:g}-{self._t[-1]:g} K")
        if not 0.95 <= pressure_bar <= 1.05:
            raise ValueError(f"{pressure_bar} bar is outside 0.95-1.05 bar")
        return float(np.interp(temperature_k, self._t, self._h))


def verify_mass_balance(
    total_heat_load_w: float,
    t_in_k: float,
    t_out_k: float,
    p_bar: float = 1.0,
    warn_limit_kg_s: float = 0.2,
    engine: HeliumPropertyEngine | None = None,
) -> dict:
    """Return the helium mass flow that carries a heat load: ``Q_total / delta_h``.

    The temperatures have no default: the former 4.2 -> 4.5 K pair needs HEPAK.
    Pass an ``engine`` with a compatible ``get_enthalpy`` to use other values.
    """
    if engine is None:
        engine = HeliumPropertyEngine()
    h_in = engine.get_enthalpy(t_in_k, p_bar)
    h_out = engine.get_enthalpy(t_out_k, p_bar)
    delta_h = h_out - h_in
    if abs(delta_h) < 1e-12:
        raise ValueError("Enthalpy difference is effectively zero; check T_in/T_out.")
    # W = J/s; delta_h in J/g times 1000 is J/kg, so the result is kg/s.
    mass_flow_kg_s = total_heat_load_w / (delta_h * 1000.0)
    status = "PASS" if mass_flow_kg_s < warn_limit_kg_s else "WARN_LIMIT"
    return {
        "calculated_mass_flow_kg_s": round(mass_flow_kg_s, 5),
        "enthalpy_in_j_g": round(h_in, 3),
        "enthalpy_out_j_g": round(h_out, 3),
        "delta_h_j_g": round(delta_h, 3),
        "system_verification_status": status,
    }


def main() -> None:
    """Run a demonstration mass-balance check above the HEPAK range."""
    result = verify_mass_balance(total_heat_load_w=16.0, t_in_k=4.6, t_out_k=5.0)
    for key, value in result.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
