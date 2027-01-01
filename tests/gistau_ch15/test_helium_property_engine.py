"""HeliumPropertyEngine and verify_mass_balance return ABACUS values or refuse."""

from __future__ import annotations

import pytest

from src.gistau_ch15.properties.helium_property_engine import (
    HeliumPropertyEngine,
    verify_mass_balance,
)


@pytest.fixture(scope="module")
def engine():
    return HeliumPropertyEngine()


def test_physical_size_of_the_enthalpy_rise(engine):
    """Independent bound: vapour cp at 1 bar is 5.2 to 7.5 J/(g K) from 4.6 to 10 K."""
    rise = engine.get_enthalpy(10.0) - engine.get_enthalpy(4.6)
    assert 5.2 * 5.4 < rise < 7.5 * 5.4  # the retired quadratic gave about 1000 J/g


def test_table_state_and_interpolation(engine):
    assert engine.get_enthalpy(5.0) == pytest.approx(26.627165)
    # CoolProp 7.2.0 at 7.5 K, 1 bar, which is not a table state
    assert engine.get_enthalpy(7.5) == pytest.approx(41.606, abs=0.02)


@pytest.mark.parametrize("temperature", [1.8, 4.2, 4.5])
def test_hepak_range_is_refused(engine, temperature):
    with pytest.raises(ValueError, match="HEPAK_REQUIRED"):
        engine.get_enthalpy(temperature)


@pytest.mark.parametrize("temperature, pressure, message", [
    (0.0, 1.0, "positive"), (float("nan"), 1.0, "positive"),
    (4.55, 1.0, "table range"), (10.1, 1.0, "table range"), (5.0, 1.2, "0.95-1.05 bar"),
])
def test_states_outside_the_range_are_refused(engine, temperature, pressure, message):
    with pytest.raises(ValueError, match=message):
        engine.get_enthalpy(temperature, pressure)


def test_mass_flow_in_kg_per_s():
    result = verify_mass_balance(16.0, t_in_k=4.6, t_out_k=5.0)
    assert result["delta_h_j_g"] == pytest.approx(2.828, abs=1e-3)
    assert result["calculated_mass_flow_kg_s"] == pytest.approx(0.00566, abs=1e-5)
    assert result["system_verification_status"] == "PASS"


def test_warn_status_for_high_load():
    assert verify_mass_balance(50000.0, 4.6, 5.0)["system_verification_status"] == "WARN_LIMIT"


def test_equal_temperatures_are_refused():
    with pytest.raises(ValueError, match="zero"):
        verify_mass_balance(16.0, 5.0, 5.0)


def test_caller_can_supply_hepak_values():
    class Hepak:
        def get_enthalpy(self, temperature_k, pressure_bar):
            return {4.2: 1.0, 4.5: 24.0}[temperature_k]

    assert verify_mass_balance(23.0, 4.2, 4.5, engine=Hepak())["calculated_mass_flow_kg_s"] == 0.001
