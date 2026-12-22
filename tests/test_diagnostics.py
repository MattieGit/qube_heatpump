"""Tests for the Qube Heat Pump diagnostics."""

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import MockConfigEntry
from python_qube_heatpump import QubeDeviceInfo
from syrupy.assertion import SnapshotAssertion

from custom_components.qube_heatpump.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.core import HomeAssistant

from . import async_poll, setup_integration


async def test_diagnostics(
    hass: HomeAssistant,
    snapshot: SnapshotAssertion,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The whole dump is snapshotted: entry, hub, entities and last values."""
    await setup_integration(hass, mock_config_entry)

    assert await async_get_config_entry_diagnostics(hass, mock_config_entry) == snapshot


async def test_diagnostics_redacts_only_network_identifiers(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Host, port and resolved IP are hidden; register keys stay readable.

    The register keys are the library's names for the modbus registers, so
    a dump can be matched against the register documentation.
    """
    await setup_integration(hass, mock_config_entry)

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)

    assert diagnostics["hub"]["host"] == "**REDACTED**"
    assert diagnostics["hub"]["port"] == "**REDACTED**"
    assert diagnostics["hub"]["resolved_ip"] == "**REDACTED**"
    assert diagnostics["entry"]["data"]["host"] == "**REDACTED**"

    hub = mock_config_entry.runtime_data.hub
    assert [entity["unique_id"] for entity in diagnostics["entities"]] == [
        ent.unique_id for ent in hub.entities
    ]
    assert (
        diagnostics["coordinator_data"]
        == mock_config_entry.runtime_data.coordinator.data
    )
    assert "temp_supply" in diagnostics["coordinator_data"]


async def test_diagnostics_reports_error_counters(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The counters that make an issue report actionable track the hub."""
    await setup_integration(hass, mock_config_entry)
    hub = mock_config_entry.runtime_data.hub
    hub.inc_read_error()
    hub.inc_read_error()

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)

    assert diagnostics["hub"]["err_read"] == 2
    assert diagnostics["hub"]["err_connect"] == 0
    assert diagnostics["firmware_version"] == mock_config_entry.runtime_data.version


async def test_diagnostics_show_raw_values_next_to_clamped_ones(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
    client_values: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """The dump carries the raw register value, the value HA shows and the held
    maximum, so a frozen counter can be told apart from the clamp.
    """
    client_values["energy_total_thermic"] = 4000.0
    await setup_integration(hass, mock_config_entry)
    client_values["energy_total_thermic"] = 3999.81
    await async_poll(hass, freezer)

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    assert diagnostics["raw_data"]["energy_total_thermic"] == 3999.81
    assert diagnostics["coordinator_data"]["energy_total_thermic"] == 4000.0
    assert diagnostics["monotonic_cache"]["energy_total_thermic"] == 4000.0
    assert diagnostics["energy_totals_stale"] is False


async def test_diagnostics_include_the_mdns_record(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_mdns_info: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The controller's mDNS record (panel version, firmware, uuid) is shown."""
    mock_mdns_info.return_value = QubeDeviceInfo(
        uuid="000100000007B5EA",
        software_version="4.1.00",
        controller_firmware="v5.1.007",
        project_name="DEQSIHPB000CR",
    )
    await setup_integration(hass, mock_config_entry)

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)

    assert diagnostics["firmware_version"] == "4.1.00"
    assert diagnostics["mdns"] == {
        "uuid": "000100000007B5EA",
        "software_version": "4.1.00",
        "controller_firmware": "v5.1.007",
        "project_name": "DEQSIHPB000CR",
    }


async def test_diagnostics_electric_meter(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Configured meters show their state and unit, with the summed totals."""
    hass.states.async_set("sensor.l1_energy", "10.5", {"unit_of_measurement": "kWh"})
    hass.states.async_set("sensor.l2_energy", "2000", {"unit_of_measurement": "Wh"})
    hass.states.async_set("sensor.l1_power", "1.5", {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.l2_power", "unavailable")
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry,
        options={
            **mock_config_entry.options,
            "electric_energy_sensor": ["sensor.l1_energy", "sensor.l2_energy"],
            "electric_power_sensor": ["sensor.l1_power", "sensor.l2_power"],
        },
    )
    await setup_integration(hass, mock_config_entry)

    meter = (await async_get_config_entry_diagnostics(hass, mock_config_entry))[
        "electric_meter"
    ]

    assert meter["energy"]["sensors"] == [
        {"entity_id": "sensor.l1_energy", "state": "10.5", "unit": "kWh"},
        {"entity_id": "sensor.l2_energy", "state": "2000", "unit": "Wh"},
    ]
    assert meter["energy"]["total_kwh"] == 12.5
    assert meter["power"]["sensors"][1] == {
        "entity_id": "sensor.l2_power",
        "state": "unavailable",
        "unit": None,
    }
    assert meter["power"]["total_w"] is None


async def test_diagnostics_without_meter_has_no_electric_meter_key(
    hass: HomeAssistant,
    mock_qube_client: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Without the options the dump is unchanged."""
    await setup_integration(hass, mock_config_entry)

    diagnostics = await async_get_config_entry_diagnostics(hass, mock_config_entry)

    assert "electric_meter" not in diagnostics
