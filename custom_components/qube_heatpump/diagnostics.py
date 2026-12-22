"""Diagnostics support for Qube Heat Pump."""

from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import UnitOfEnergy, UnitOfPower
from homeassistant.util.unit_conversion import EnergyConverter, PowerConverter

from .const import CONF_ELECTRIC_ENERGY_SENSOR, CONF_ELECTRIC_POWER_SENSOR
from .helpers import sum_entity_values

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from . import QubeConfigEntry

# Entity unique_ids are the library register keys and stay readable so a
# diagnostics dump can be matched against the register documentation.
TO_REDACT = {"host", "port", "ip_address", "resolved_ip"}


def _meter_sensors(hass: HomeAssistant, entity_ids: list[str]) -> list[dict[str, Any]]:
    """Return the state and unit of each configured meter sensor."""
    sensors: list[dict[str, Any]] = []
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        sensors.append(
            {
                "entity_id": entity_id,
                "state": state.state if state else None,
                "unit": state.attributes.get("unit_of_measurement") if state else None,
            }
        )
    return sensors


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: QubeConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    data = entry.runtime_data
    hub = data.hub
    coordinator = data.coordinator

    summary = {
        "entry": {
            "entry_id": entry.entry_id,
            "data": entry.data,
            "options": entry.options,
        },
        "firmware_version": data.version,
        "mdns": asdict(coordinator.mdns_info) if coordinator.mdns_info else None,
        "hub": {
            "host": hub.host,
            "port": hub.port,
            "resolved_ip": hub.resolved_ip,
            "label": hub.label,
            "multi_device": data.multi_device,
            "err_connect": hub.err_connect,
            "err_read": hub.err_read,
        },
        "entities": [
            {
                "name": ent.name,
                "unique_id": ent.unique_id,
                "platform": ent.platform,
                "address": ent.address,
            }
            for ent in hub.entities
        ],
        # Three views of the same registers: what the controller reported this
        # poll, what Home Assistant shows, and the maximum the clamp is holding.
        "raw_data": coordinator.raw_data,
        "coordinator_data": coordinator.data,
        "monotonic_cache": dict(hub.client.monotonic_cache),
        "energy_totals_stale": coordinator.energy_totals_stale,
    }
    # The external meters (options), as the integration reads them right now.
    meter: dict[str, Any] = {}
    energy_ids: list[str] = list(entry.options.get(CONF_ELECTRIC_ENERGY_SENSOR) or [])
    if energy_ids:
        meter["energy"] = {
            "sensors": _meter_sensors(hass, energy_ids),
            "total_kwh": sum_entity_values(
                hass, energy_ids, EnergyConverter, UnitOfEnergy.KILO_WATT_HOUR
            ),
        }
    power_ids: list[str] = list(entry.options.get(CONF_ELECTRIC_POWER_SENSOR) or [])
    if power_ids:
        meter["power"] = {
            "sensors": _meter_sensors(hass, power_ids),
            "total_w": sum_entity_values(
                hass, power_ids, PowerConverter, UnitOfPower.WATT
            ),
        }
    if meter:
        summary["electric_meter"] = meter
    return async_redact_data(summary, TO_REDACT)
