"""Tests for the external electricity meter helpers."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)

from custom_components.qube_heatpump.const import (
    CONF_ELECTRIC_ENERGY_SENSOR,
    CONF_ELECTRIC_POWER_SENSOR,
    CONF_HEATER_STEP_POWER,
    ENERGY_SOURCE_QUBE,
)
from custom_components.qube_heatpump.helpers import energy_source, sum_entity_values
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import State, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from . import async_poll, setup_integration

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from freezegun.api import FrozenDateTimeFactory

    from homeassistant.core import HomeAssistant

VALVE_KEY = "dout_threewayvlv_val"  # True = DHW, False = CH
ELECTRIC_KEY = "energy_total_electric"
THERMIC_KEY = "energy_total_thermic"

CH_DAY = "sensor.qube_1_electric_consumption_ch_day"
DHW_DAY = "sensor.qube_1_electric_consumption_dhw_day"
MONTH = "sensor.qube_1_electric_consumption_month"
CH_MONTH = "sensor.qube_1_electric_consumption_ch_month"
SCOP_CH_DAY = "sensor.qube_1_scop_ch_day"
THERMIC_CH_MONTH = "sensor.qube_1_thermic_yield_ch_month"
QUBE_ELECTRIC = "sensor.qube_1_energy_total_electric"
STANDBY_ENTITIES = (
    "sensor.qube_1_standby_power",
    "sensor.qube_1_standby_energy",
    "sensor.qube_1_total_energy_incl_standby",
)
# The 12 entities that switch to the meter, and their EN names with a meter
MEASURED_NAMES = {
    "electric_consumption_ch_month": "Electric consumption CH (month, measured)",
    "electric_consumption_dhw_month": "Electric consumption DHW (month, measured)",
    "electric_consumption_month": "Electric consumption total (month, measured)",
    "electric_consumption_day": "Electric consumption total (day, measured)",
    "electric_consumption_ch_day": "Electric consumption CH (day, measured)",
    "electric_consumption_dhw_day": "Electric consumption DHW (day, measured)",
    "scop_month": "SCOP (month, measured)",
    "scop_ch_month": "SCOP CH (month, measured)",
    "scop_dhw_month": "SCOP DHW (month, measured)",
    "scop_day": "SCOP (day, measured)",
    "scop_ch_day": "SCOP CH (day, measured)",
    "scop_dhw_day": "SCOP DHW (day, measured)",
}
METER_L1 = {CONF_ELECTRIC_ENERGY_SENSOR: ["sensor.l1"]}
METER_3P = {CONF_ELECTRIC_ENERGY_SENSOR: ["sensor.l1", "sensor.l2", "sensor.l3"]}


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


def _meter(hass: HomeAssistant, entity_id: str, value: float | str) -> None:
    hass.states.async_set(entity_id, str(value), {"unit_of_measurement": "kWh"})


def _value(hass: HomeAssistant, entity_id: str) -> float:
    return float(hass.states.get(entity_id).state)


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_meter_feeds_consumption_and_scop(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """The meter delta is booked, not Qube's; Qube's own register stays."""
    client_values.update({VALVE_KEY: False, ELECTRIC_KEY: 100.0, THERMIC_KEY: 200.0})
    _meter(hass, "sensor.l1", 100.0)
    await setup_integration(hass, mock_config_entry)

    _meter(hass, "sensor.l1", 100.5)
    client_values.update({ELECTRIC_KEY: 105.0, THERMIC_KEY: 202.0})
    await async_poll(hass, freezer)

    assert _value(hass, CH_DAY) == pytest.approx(0.5)
    assert _value(hass, SCOP_CH_DAY) == pytest.approx(4.0)
    assert _value(hass, QUBE_ELECTRIC) == pytest.approx(105.0)
    for key, name in MEASURED_NAMES.items():
        state = hass.states.get(f"sensor.qube_1_{key}")
        assert state.attributes["energy_source"] == "sensor.l1"
        assert state.attributes["friendly_name"].endswith(name)
    thermic = hass.states.get(THERMIC_CH_MONTH)
    assert thermic.attributes["energy_source"] == ENERGY_SOURCE_QUBE
    assert "measured" not in thermic.attributes["friendly_name"]


@pytest.mark.parametrize("config_entry_options", [METER_3P])
async def test_three_phases_summed(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Every selected phase counts."""
    client_values[VALVE_KEY] = False
    for i, entity_id in enumerate(("sensor.l1", "sensor.l2", "sensor.l3")):
        _meter(hass, entity_id, 10.0 * (i + 1))
    await setup_integration(hass, mock_config_entry)

    for i, entity_id in enumerate(("sensor.l1", "sensor.l2", "sensor.l3")):
        _meter(hass, entity_id, 10.0 * (i + 1) + 0.1)
    await async_poll(hass, freezer)

    assert _value(hass, CH_DAY) == pytest.approx(0.3)
    assert (
        hass.states.get(CH_DAY).attributes["energy_source"]
        == "sensor.l1, sensor.l2, sensor.l3"
    )


@pytest.mark.parametrize("config_entry_options", [METER_3P])
async def test_one_phase_unavailable_then_back(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Nothing is booked while a phase is out; then the full delta once."""
    client_values[VALVE_KEY] = False
    _meter(hass, "sensor.l1", 10.0)
    _meter(hass, "sensor.l2", 20.0)
    _meter(hass, "sensor.l3", 30.0)
    await setup_integration(hass, mock_config_entry)

    hass.states.async_set("sensor.l2", STATE_UNAVAILABLE)
    for step in (0.05, 0.1):
        _meter(hass, "sensor.l1", 10.0 + step)
        _meter(hass, "sensor.l3", 30.0 + step)
        await async_poll(hass, freezer)
        assert _value(hass, CH_DAY) == 0.0

    _meter(hass, "sensor.l2", 20.1)
    await async_poll(hass, freezer)

    assert _value(hass, CH_DAY) == pytest.approx(0.3)
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_meter_split_by_valve(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """The three-way valve splits the measured consumption."""
    client_values[VALVE_KEY] = False
    _meter(hass, "sensor.l1", 100.0)
    await setup_integration(hass, mock_config_entry)

    _meter(hass, "sensor.l1", 100.4)
    await async_poll(hass, freezer)
    client_values[VALVE_KEY] = True
    _meter(hass, "sensor.l1", 100.6)
    await async_poll(hass, freezer)

    assert _value(hass, CH_DAY) == pytest.approx(0.4)
    assert _value(hass, DHW_DAY) == pytest.approx(0.2)


def _restore(
    hass: HomeAssistant, entity_id: str, value: float, source: str | None
) -> None:
    now = dt_util.now()
    cycle_start = dt_util.as_utc(
        now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    )
    attributes = {"cycle_start": cycle_start.isoformat()}
    if source is not None:
        attributes["energy_source"] = source
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State(entity_id, str(value), attributes),
                {"native_value": value, "native_unit_of_measurement": "kWh"},
            )
        ],
    )


@pytest.mark.parametrize(
    ("config_entry_options", "stored_source", "expected"),
    [
        ({}, None, 12.5),
        ({}, "sensor.l1", 0.0),
        ({}, "sensor.l1, sensor.l2", 0.0),
        (METER_L1, None, 0.0),
        (METER_L1, "sensor.l1", 12.5),
        (METER_L1, "sensor.l1, sensor.l2", 0.0),
    ],
)
async def test_restore_skipped_when_source_changed(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    stored_source: str | None,
    expected: float,
) -> None:
    """A total accumulated from another source starts the cycle at zero."""
    freezer.move_to("2026-12-15 12:00:00+00:00")
    _meter(hass, "sensor.l1", 100.0)
    _restore(hass, CH_MONTH, 12.5, stored_source)
    await setup_integration(hass, mock_config_entry)

    assert _value(hass, CH_MONTH) == expected


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_thermic_restore_unaffected_by_meter(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Thermic totals keep their value and name with a meter."""
    freezer.move_to("2026-12-15 12:00:00+00:00")
    _meter(hass, "sensor.l1", 100.0)
    _restore(hass, THERMIC_CH_MONTH, 30.0, None)
    await setup_integration(hass, mock_config_entry)

    state = hass.states.get(THERMIC_CH_MONTH)
    assert float(state.state) == 30.0
    assert state.attributes["friendly_name"].endswith("Thermic yield CH (month)")


@pytest.mark.parametrize(
    ("config_entry_options", "created"), [(METER_L1, False), ({}, True)]
)
async def test_no_standby_sensors_with_meter(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    created: bool,
) -> None:
    """The standby correction is only made for Qube's own total."""
    _meter(hass, "sensor.l1", 100.0)
    await setup_integration(hass, mock_config_entry)

    for entity_id in STANDBY_ENTITIES:
        assert (hass.states.get(entity_id) is not None) is created


@pytest.mark.parametrize(
    "config_entry_options", [{**METER_L1, CONF_HEATER_STEP_POWER: 2500}]
)
async def test_heater_estimate_kept_with_meter(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The heater estimate splits the total; it stays with a meter."""
    _meter(hass, "sensor.l1", 100.0)
    await setup_integration(hass, mock_config_entry)

    assert hass.states.get("sensor.qube_1_heater_energy_ch") is not None


async def test_without_option_unchanged(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Without a meter the sensors follow Qube's register under their old names."""
    client_values.update({VALVE_KEY: False, ELECTRIC_KEY: 100.0})
    await setup_integration(hass, mock_config_entry)

    client_values[ELECTRIC_KEY] = 102.0
    await async_poll(hass, freezer)

    assert _value(hass, CH_DAY) == pytest.approx(2.0)
    for key in MEASURED_NAMES:
        state = hass.states.get(f"sensor.qube_1_{key}")
        assert state.attributes["energy_source"] == ENERGY_SOURCE_QUBE
        assert "measured" not in state.attributes["friendly_name"]


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_meter_missing_entity(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A meter without a state books nothing and logs no error."""
    client_values[VALVE_KEY] = False
    await setup_integration(hass, mock_config_entry)

    for step in range(3):
        client_values[ELECTRIC_KEY] = 46.0 + step
        await async_poll(hass, freezer)
        assert _value(hass, CH_DAY) == 0.0
        assert hass.states.get(SCOP_CH_DAY).state == "unknown"
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_meter_in_wh(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """A meter in Wh is converted to kWh."""
    client_values[VALVE_KEY] = False
    hass.states.async_set("sensor.l1", "100000", {"unit_of_measurement": "Wh"})
    await setup_integration(hass, mock_config_entry)

    hass.states.async_set("sensor.l1", "100400", {"unit_of_measurement": "Wh"})
    await async_poll(hass, freezer)

    assert _value(hass, CH_DAY) == pytest.approx(0.4)


COP_MEASURED = "sensor.qube_1_cop_measured"
POWER_KEY = "power_thermic"
POWER_1 = {CONF_ELECTRIC_POWER_SENSOR: ["sensor.p1"]}
POWER_3P = {CONF_ELECTRIC_POWER_SENSOR: ["sensor.p1", "sensor.p2", "sensor.p3"]}


def _power(hass: HomeAssistant, entity_id: str, value: float, unit: str = "W") -> None:
    hass.states.async_set(entity_id, str(value), {"unit_of_measurement": unit})


@pytest.mark.parametrize("config_entry_options", [POWER_1])
async def test_cop_measured(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Thermal power over the metered electric power; unknown when unreliable."""
    client_values[POWER_KEY] = 6000.0
    _power(hass, "sensor.p1", 1500.0)
    await setup_integration(hass, mock_config_entry)
    assert _value(hass, COP_MEASURED) == pytest.approx(4.0)
    state = hass.states.get(COP_MEASURED)
    assert state.attributes["energy_source"] == "sensor.p1"
    assert state.attributes["unit_of_measurement"] == "CoP"
    assert state.attributes["friendly_name"].endswith("COP (measured)")

    _power(hass, "sensor.p1", 1.5, "kW")
    await async_poll(hass, freezer)
    assert _value(hass, COP_MEASURED) == pytest.approx(4.0)

    _power(hass, "sensor.p1", 50.0)
    await async_poll(hass, freezer)
    assert hass.states.get(COP_MEASURED).state == "unknown"

    _power(hass, "sensor.p1", 500.0)  # ratio 12
    await async_poll(hass, freezer)
    assert hass.states.get(COP_MEASURED).state == "unknown"


@pytest.mark.parametrize(("thermic", "expected"), [(-500.0, "unknown"), (0.0, "0.0")])
@pytest.mark.parametrize("config_entry_options", [POWER_1])
async def test_cop_measured_thermal_edges(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    thermic: float,
    expected: str,
) -> None:
    """Negative thermal power is unknown; none with metered power is a COP of 0."""
    client_values[POWER_KEY] = thermic
    _power(hass, "sensor.p1", 100.0)
    await setup_integration(hass, mock_config_entry)
    assert hass.states.get(COP_MEASURED).state == expected


@pytest.mark.parametrize("config_entry_options", [POWER_3P])
async def test_cop_measured_three_phases(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Phases are summed; a missing phase makes the COP unknown."""
    client_values[POWER_KEY] = 6000.0
    for ent in ("p1", "p2", "p3"):
        _power(hass, f"sensor.{ent}", 500.0)
    await setup_integration(hass, mock_config_entry)
    assert _value(hass, COP_MEASURED) == pytest.approx(4.0)

    hass.states.async_set("sensor.p2", STATE_UNAVAILABLE)
    await async_poll(hass, freezer)
    assert hass.states.get(COP_MEASURED).state == "unknown"


async def test_no_cop_measured_without_option(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Without the power option the sensor does not exist."""
    await setup_integration(hass, mock_config_entry)
    assert hass.states.get(COP_MEASURED) is None


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_meter_zero_longer_than_confirm_then_recovery(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """A meter at 0 for longer than the reset check does not book its lifetime.

    The third zero moves the baseline to 0; the jump back to 5001.2 exceeds the
    plausible power, so the baseline moves there and nothing more is booked.
    """
    client_values[VALVE_KEY] = False
    _meter(hass, "sensor.l1", 5000.0)
    await setup_integration(hass, mock_config_entry)

    freezer.tick(timedelta(minutes=5))
    _meter(hass, "sensor.l1", 5001.0)
    await async_poll(hass, freezer)
    assert _value(hass, CH_DAY) == pytest.approx(1.0)

    for _ in range(4):
        _meter(hass, "sensor.l1", 0.0)
        await async_poll(hass, freezer)
    _meter(hass, "sensor.l1", 5001.2)
    await async_poll(hass, freezer)
    assert _value(hass, CH_DAY) == pytest.approx(1.0)

    _meter(hass, "sensor.l1", 5001.3)
    await async_poll(hass, freezer)
    assert _value(hass, CH_DAY) == pytest.approx(1.1)


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_meter_zero_at_setup_then_real_value(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """A meter showing 0 at startup does not book its lifetime total later."""
    client_values[VALVE_KEY] = False
    _meter(hass, "sensor.l1", 0.0)
    await setup_integration(hass, mock_config_entry)

    _meter(hass, "sensor.l1", 5000.0)
    await async_poll(hass, freezer)
    assert _value(hass, CH_DAY) == 0.0

    _meter(hass, "sensor.l1", 5000.5)
    await async_poll(hass, freezer)
    assert _value(hass, CH_DAY) == pytest.approx(0.5)


SCOP_CH_MONTH = "sensor.qube_1_scop_ch_month"
THERMIC_CH_DAY = "sensor.qube_1_thermic_yield_ch_day"


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_scop_unknown_while_meter_unreadable(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """SCOP is unknown while the meter is unreadable or a reset is pending."""
    client_values.update({VALVE_KEY: False, THERMIC_KEY: 200.0})
    _meter(hass, "sensor.l1", 100.0)
    await setup_integration(hass, mock_config_entry)

    _meter(hass, "sensor.l1", 100.5)
    client_values[THERMIC_KEY] = 202.0
    await async_poll(hass, freezer)
    assert _value(hass, SCOP_CH_DAY) == pytest.approx(4.0)

    hass.states.async_set("sensor.l1", STATE_UNAVAILABLE)
    client_values[THERMIC_KEY] = 203.0
    await async_poll(hass, freezer)
    assert hass.states.get(SCOP_CH_DAY).state == "unknown"
    assert _value(hass, CH_DAY) == pytest.approx(0.5)

    _meter(hass, "sensor.l1", 0.0)
    await async_poll(hass, freezer)
    assert hass.states.get(SCOP_CH_DAY).state == "unknown"

    _meter(hass, "sensor.l1", 100.75)
    await async_poll(hass, freezer)
    assert _value(hass, SCOP_CH_DAY) == pytest.approx(4.0)


def _restore_many(hass: HomeAssistant, rows: list[tuple[str, float, dict]]) -> None:
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State(entity_id, str(value), attributes),
                {"native_value": value, "native_unit_of_measurement": "kWh"},
            )
            for entity_id, value, attributes in rows
        ],
    )


def _cycle_starts() -> tuple[str, str]:
    """Return this month's and today's local cycle start as UTC ISO strings."""
    now = dt_util.now().replace(hour=0, minute=0, second=0, microsecond=0)
    month = dt_util.as_utc(now.replace(day=1)).isoformat()
    return month, dt_util.as_utc(now).isoformat()


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_scop_unknown_after_source_switch_mid_cycle(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """After a switch the electric total covers part of the cycle: no SCOP yet."""
    freezer.move_to("2026-12-15 12:00:00+00:00")
    month, day = _cycle_starts()
    qube_month = {"cycle_start": month, "energy_source": ENERGY_SOURCE_QUBE}
    qube_day = {"cycle_start": day, "energy_source": ENERGY_SOURCE_QUBE}
    _restore_many(
        hass,
        [
            (CH_MONTH, 12.5, qube_month),
            (THERMIC_CH_MONTH, 1.0, qube_month),
            (CH_DAY, 2.5, qube_day),
            (THERMIC_CH_DAY, 1.0, qube_day),
        ],
    )
    client_values.update({VALVE_KEY: False, THERMIC_KEY: 200.0})
    _meter(hass, "sensor.l1", 100.0)
    await setup_integration(hass, mock_config_entry)

    _meter(hass, "sensor.l1", 100.5)
    client_values[THERMIC_KEY] = 201.0
    await async_poll(hass, freezer)
    assert _value(hass, CH_MONTH) == pytest.approx(0.5)
    assert _value(hass, THERMIC_CH_MONTH) == pytest.approx(2.0)
    assert hass.states.get(SCOP_CH_MONTH).state == "unknown"
    assert hass.states.get(SCOP_CH_DAY).state == "unknown"
    assert hass.states.get(CH_MONTH).attributes["partial_cycle"] is True

    # The next month starts complete
    next_month = dt_util.now().replace(
        year=2027, month=1, day=1, hour=0, minute=5, second=0, microsecond=0
    )
    freezer.move_to(next_month)
    _meter(hass, "sensor.l1", 100.7)
    client_values[THERMIC_KEY] = 201.8
    await async_poll(hass, freezer)
    assert _value(hass, SCOP_CH_MONTH) == pytest.approx(4.0)
    assert _value(hass, SCOP_CH_DAY) == pytest.approx(4.0)
    assert "partial_cycle" not in hass.states.get(CH_MONTH).attributes


@pytest.mark.parametrize("config_entry_options", [METER_L1])
async def test_partial_cycle_survives_restart(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """A restart after a mid-cycle switch keeps the month SCOP unknown."""
    freezer.move_to("2026-12-15 12:00:00+00:00")
    month, _ = _cycle_starts()
    _restore_many(
        hass,
        [
            (
                CH_MONTH,
                0.5,
                {
                    "cycle_start": month,
                    "energy_source": "sensor.l1",
                    "partial_cycle": True,
                },
            ),
            (THERMIC_CH_MONTH, 2.0, {"cycle_start": month}),
        ],
    )
    client_values.update({VALVE_KEY: False, THERMIC_KEY: 200.0})
    _meter(hass, "sensor.l1", 100.0)
    await setup_integration(hass, mock_config_entry)

    assert _value(hass, CH_MONTH) == pytest.approx(0.5)
    assert hass.states.get(SCOP_CH_MONTH).state == "unknown"


@pytest.mark.parametrize(
    ("config_entry_options", "source"),
    [({}, ENERGY_SOURCE_QUBE), (METER_L1, "sensor.l1")],
)
async def test_totals_never_report_zero_after_restart(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    source: str,
) -> None:
    """Total sensors start at the sum of the restored CH and DHW values.

    A first state of 0 looks like a meter reset to the long-term statistics,
    which then add the whole cycle again.
    """
    freezer.move_to("2026-12-15 12:00:00+00:00")
    _meter(hass, "sensor.l1", 100.0)
    rows = []
    for period, cycle_start in zip(("month", "day"), _cycle_starts(), strict=True):
        for kind, kind_source, ch, dhw in (
            ("electric_consumption", source, 30.0, 20.0),
            ("thermic_yield", ENERGY_SOURCE_QUBE, 90.0, 60.0),
        ):
            attributes = {"cycle_start": cycle_start, "energy_source": kind_source}
            rows.append((f"sensor.qube_1_{kind}_ch_{period}", ch, attributes))
            rows.append((f"sensor.qube_1_{kind}_dhw_{period}", dhw, attributes))
    _restore_many(hass, rows)

    states: dict[str, list[float]] = {
        "sensor.qube_1_electric_consumption_day": [],
        "sensor.qube_1_electric_consumption_month": [],
        "sensor.qube_1_thermic_yield_day": [],
        "sensor.qube_1_thermic_yield_month": [],
    }
    async_track_state_change_event(
        hass,
        list(states),
        callback(
            lambda event: states[event.data["entity_id"]].append(
                float(event.data["new_state"].state)
            )
        ),
    )
    await setup_integration(hass, mock_config_entry)
    await async_poll(hass, freezer)

    assert {entity_id: set(values) for entity_id, values in states.items()} == {
        "sensor.qube_1_electric_consumption_day": {50.0},
        "sensor.qube_1_electric_consumption_month": {50.0},
        "sensor.qube_1_thermic_yield_day": {150.0},
        "sensor.qube_1_thermic_yield_month": {150.0},
    }


@pytest.mark.parametrize("config_entry_options", [{}, METER_L1])
async def test_month_total_sums_ch_and_dhw(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """The monthly total counts both valve positions and resets with the month."""
    freezer.move_to("2026-12-31 12:00:00+00:00")
    client_values[ELECTRIC_KEY] = 100.0
    client_values[VALVE_KEY] = False
    _meter(hass, "sensor.l1", 100.0)
    await setup_integration(hass, mock_config_entry)

    client_values[ELECTRIC_KEY] = 100.25
    _meter(hass, "sensor.l1", 100.25)
    await async_poll(hass, freezer)
    client_values[VALVE_KEY] = True
    client_values[ELECTRIC_KEY] = 100.5
    _meter(hass, "sensor.l1", 100.5)
    await async_poll(hass, freezer)
    assert _value(hass, CH_MONTH) == pytest.approx(0.25)
    assert _value(hass, MONTH) == pytest.approx(0.5)

    freezer.move_to("2027-01-01 12:00:00+00:00")
    await async_poll(hass, freezer)
    assert _value(hass, MONTH) == 0.0
