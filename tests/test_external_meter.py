"""Tests for the external electricity meter helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from custom_components.qube_heatpump.const import ENERGY_SOURCE_QUBE
from custom_components.qube_heatpump.helpers import energy_source, sum_entity_values
from homeassistant.util.unit_conversion import EnergyConverter

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


def _set(hass: HomeAssistant, entity_id: str, state: str, unit: str | None) -> None:
    attrs = {"unit_of_measurement": unit} if unit else {}
    hass.states.async_set(entity_id, state, attrs)


@pytest.mark.parametrize(
    ("states", "expected"),
    [
        ([("1500", "Wh")], 1.5),
        ([("2", "MWh")], 2000.0),
        ([("3.2", None)], 3.2),
        ([("1.0", "kWh"), ("500", "Wh"), ("0.25", "kWh")], 1.75),
    ],
)
def test_sum_converts_units(
    hass: HomeAssistant, states: list[tuple[str, str | None]], expected: float
) -> None:
    """Each sensor is converted to kWh before summing."""
    ids = []
    for i, (state, unit) in enumerate(states):
        ids.append(f"sensor.meter_{i}")
        _set(hass, ids[-1], state, unit)
    result = sum_entity_values(hass, ids, EnergyConverter, "kWh")
    assert result == pytest.approx(expected)


@pytest.mark.parametrize(
    "case",
    ["empty", "missing", "unavailable", "unknown", "abc", "nan", "inf", "bad_unit"],
)
def test_sum_unreadable(hass: HomeAssistant, case: str) -> None:
    """Any unreadable sensor makes the whole reading unavailable."""
    ids = ["sensor.a", "sensor.b", "sensor.c"]
    _set(hass, "sensor.a", "1", "kWh")
    _set(hass, "sensor.b", "2", "kWh")
    _set(hass, "sensor.c", "3", "kWh")
    if case == "empty":
        ids = []
    elif case == "missing":
        hass.states.async_remove("sensor.b")
    elif case == "bad_unit":
        _set(hass, "sensor.b", "2", "W")
    else:
        _set(hass, "sensor.b", case, "kWh")
    assert sum_entity_values(hass, ids, EnergyConverter, "kWh") is None


def test_energy_source() -> None:
    """The source is 'qube' without a meter, else the sorted entity ids."""
    assert energy_source(None) == ENERGY_SOURCE_QUBE == "qube"
    assert energy_source([]) == "qube"
    assert energy_source(["sensor.l2", "sensor.l1"]) == "sensor.l1, sensor.l2"
