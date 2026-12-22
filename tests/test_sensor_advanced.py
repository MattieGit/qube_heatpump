"""Advanced tests for Qube Heat Pump sensor platform covering edge cases."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.qube_heatpump.const import CONF_HOST, DOMAIN
from custom_components.qube_heatpump.sensor import (
    SCOP_MAX_EXPECTED,
    TariffEnergyTracker,
    _find_entity,
    _start_of_day,
    _start_of_month,
)
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from collections.abc import Generator

    from freezegun.api import FrozenDateTimeFactory

    from homeassistant.core import HomeAssistant


@pytest.fixture
def amsterdam_tz() -> Generator[None]:
    """Run with a non-UTC default time zone (CET/CEST, UTC+1/+2)."""
    original = dt_util.get_default_time_zone()
    dt_util.set_default_time_zone(ZoneInfo("Europe/Amsterdam"))
    yield
    dt_util.set_default_time_zone(original)


def test_start_of_month_is_local_midnight(amsterdam_tz: None) -> None:
    """The month starts at 00:00 local time, expressed in UTC."""
    # 2025-01-31 23:30 UTC is already 2025-02-01 00:30 in Amsterdam (CET).
    result = _start_of_month(datetime(2025, 1, 31, 23, 30, tzinfo=UTC))
    assert result == datetime(2025, 1, 31, 23, 0, tzinfo=UTC)
    assert result.tzinfo == UTC


def test_start_of_day_is_local_midnight(amsterdam_tz: None) -> None:
    """The day starts at 00:00 local time, expressed in UTC (DST-aware)."""
    # 2025-07-15 22:30 UTC is 2025-07-16 00:30 in Amsterdam (CEST, UTC+2).
    result = _start_of_day(datetime(2025, 7, 15, 22, 30, tzinfo=UTC))
    assert result == datetime(2025, 7, 15, 22, 0, tzinfo=UTC)
    assert result.tzinfo == UTC


def _mock_hub() -> MagicMock:
    hub = MagicMock()
    hub.host = "1.2.3.4"
    hub.unit = 1
    hub.label = "qube1"
    hub.entry_id = "test_entry"
    hub.resolved_ip = "1.2.3.4"
    hub.err_connect = 0
    hub.err_read = 0
    return hub


def test_find_entity_by_vendor_id() -> None:
    """_find_entity matches on the library key, regardless of platform."""
    from custom_components.qube_heatpump.entity_defs import EntityDef

    hub = MagicMock()
    status = EntityDef(
        platform="sensor", name="Status code", address=38, vendor_id="status_code"
    )
    valve = EntityDef(
        platform="binary_sensor",
        name="Three-way valve",
        address=4,
        vendor_id="dout_threewayvlv_val",
    )
    hub.entities = [valve, status]
    assert _find_entity(hub, "status_code") is status
    assert _find_entity(hub, "dout_threewayvlv_val") is valve
    assert _find_entity(hub, "missing") is None


class TestTariffEnergyTracker:
    """Tests for TariffEnergyTracker."""

    def test_init(self) -> None:
        """Test tracker initialization."""
        tracker = TariffEnergyTracker(
            base_key="energy",
            binary_key="tariff",
            tariffs=["CH", "DHW"],
        )
        assert tracker.base_key == "energy"
        assert tracker.tariffs == ["CH", "DHW"]
        assert tracker.current_tariff == "CH"

    def test_set_initial_total_none(self) -> None:
        """Test set_initial_total with None value."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.set_initial_total(None)
        assert tracker._last_total is None

    def test_set_initial_total_invalid(self) -> None:
        """Test set_initial_total with invalid value."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.set_initial_total("invalid")
        assert tracker._last_total is None

    def test_set_initial_total_valid(self) -> None:
        """Test set_initial_total with valid value."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.set_initial_total(100.5)
        assert tracker._last_total == 100.5

    def test_restore_total(self) -> None:
        """Test restore_total updates values."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        old_reset = tracker._last_reset
        new_reset = old_reset + timedelta(days=1)
        tracker.restore_total("CH", 50.0, new_reset)
        assert tracker._totals["CH"] == 50.0
        assert tracker._last_reset == new_reset

    def test_restore_total_discards_previous_cycle(self) -> None:
        """A value persisted in an earlier day/month cycle is not carried over."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        current_reset = tracker.last_reset
        stale_reset = current_reset - timedelta(days=1)
        tracker.restore_total("CH", 50.0, stale_reset)
        assert tracker.get_total("CH") == 0.0
        assert tracker.last_reset == current_reset

    def test_restore_total_same_cycle(self) -> None:
        """A value persisted in the current cycle is restored."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.restore_total("CH", 50.0, tracker.last_reset)
        assert tracker.get_total("CH") == 50.0

    def test_restore_total_negative_clamped(self) -> None:
        """Test restore_total clamps negative values to 0."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.restore_total("CH", -10.0, None)
        assert tracker._totals["CH"] == 0.0

    def test_update_with_duplicate_token(self) -> None:
        """Test update skips processing when token is duplicate."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        token = dt_util.utcnow()
        # First update
        tracker.update({"energy": 100.0, "tariff": False}, token)
        # Duplicate token - should skip
        tracker.update({"energy": 200.0, "tariff": False}, token)
        # Value should not have changed
        assert tracker._last_total == 100.0

    def test_update_with_new_token(self) -> None:
        """Test update processes when token changes."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        token1 = dt_util.utcnow()
        token2 = token1 + timedelta(seconds=1)
        tracker.update({"energy": 100.0, "tariff": False}, token1)
        tracker.update({"energy": 110.0, "tariff": False}, token2)
        assert tracker._last_total == 110.0
        assert tracker._totals["CH"] == 10.0

    @staticmethod
    def _run(readings: list[float | None]) -> list[float]:
        """Feed ``readings`` through a reader-backed tracker; return CH totals."""
        values = iter(readings)
        tracker = TariffEnergyTracker(
            base_key="energy",
            binary_key="tariff",
            tariffs=["CH", "DHW"],
            reader=lambda _data: next(values),
            source="sensor.meter",
        )
        assert tracker.source == "sensor.meter"
        token = dt_util.utcnow()
        totals = []
        for i in range(len(readings)):
            # Five minutes apart: every step stays below the plausibility cap
            tracker.update({"tariff": False}, token + timedelta(minutes=5 * i))
            totals.append(round(tracker.get_total("CH"), 6))
        return totals

    def test_qube_tracker_has_no_cap(self) -> None:
        """Qube's own counter is booked whatever the step (no plausibility cap)."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        token = dt_util.utcnow()
        tracker.set_initial_total(100.0)
        tracker.update(
            {"energy": 150.0, "tariff": False}, token + timedelta(seconds=15)
        )
        assert tracker.get_total("CH") == 50.0

    def test_set_initial_total_clears_pending_reset(self) -> None:
        """A new baseline drops a pending reset count."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.set_initial_total(100.0)
        tracker.update({"energy": 0.0, "tariff": False}, dt_util.utcnow())
        assert tracker._lower_reads == 1
        tracker.set_initial_total(100.0)
        assert tracker._lower_reads == 0

    def test_reading_ok(self) -> None:
        """reading_ok follows the last read and a pending reset."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.set_initial_total(None)
        assert not tracker.reading_ok
        tracker.set_initial_total(100.0)
        assert tracker.reading_ok
        token = dt_util.utcnow()
        tracker.update({"tariff": False}, token + timedelta(seconds=15))
        assert not tracker.reading_ok
        tracker.update({"energy": 50.0, "tariff": False}, token + timedelta(seconds=30))
        assert not tracker.reading_ok
        tracker.update(
            {"energy": 101.0, "tariff": False}, token + timedelta(seconds=45)
        )
        assert tracker.reading_ok

    def test_rollover_clears_partial_cycle(self) -> None:
        """A new cycle is complete again."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.partial_cycle = True
        tracker.update({"energy": 1.0, "tariff": False}, tracker.last_reset)
        assert tracker.partial_cycle
        tracker.update(
            {"energy": 1.0, "tariff": False}, tracker.last_reset + timedelta(days=40)
        )
        assert not tracker.partial_cycle

    def test_tracker_uses_reader(self) -> None:
        """A custom reader is the source; a lower read is held, not a new baseline.

        None books nothing; the two lower reads (2.0, 2.4) are pending resets,
        so nothing is booked and the baseline stays 11.5.
        """
        totals = self._run([10.0, 10.5, None, 11.5, 2.0, 2.4])
        assert totals == [0.0, 0.5, 0.5, 1.5, 1.5, 1.5]

    def test_tracker_ignores_short_dip(self) -> None:
        """A meter that drops to 0 and recovers books only the real use."""
        totals = self._run([100.0, 101.0, 0.0, 0.0, 102.0])
        assert totals == [0.0, 1.0, 1.0, 1.0, 2.0]

    def test_tracker_accepts_confirmed_reset(self) -> None:
        """Three lower reads in a row are a reset: the baseline moves."""
        totals = self._run([100.0, 101.0, 0.0, 0.1, 0.2, 0.5])
        assert totals == [0.0, 1.0, 1.0, 1.0, 1.0, 1.3]

    def test_tracker_unreadable_keeps_reset_count(self) -> None:
        """An unreadable read neither counts as lower nor clears the count."""
        totals = self._run([100.0, 0.0, None, 0.0, None, 0.2, 0.5])
        assert totals == [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.3]

    def test_update_none_base_value(self) -> None:
        """Test update handles None base value."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.update({"tariff": False}, None)
        assert tracker._last_total is None

    def test_update_invalid_base_value(self) -> None:
        """Test update handles invalid base value."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.update({"energy": "invalid", "tariff": False}, None)
        assert tracker._last_total is None

    def test_update_negative_delta(self) -> None:
        """Test update ignores negative delta."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.set_initial_total(100.0)
        # Lower value - should be ignored
        tracker.update({"energy": 50.0, "tariff": False}, dt_util.utcnow())
        assert tracker._totals["CH"] == 0.0

    def test_update_tariff_switch_dhw(self) -> None:
        """Test update switches tariff to DHW when binary is True."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker.update({"tariff": True}, None)
        assert tracker.current_tariff == "DHW"

    def test_update_tariff_switch_ch(self) -> None:
        """Test update switches tariff to CH when binary is False."""
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        tracker._current_tariff = "DHW"
        tracker.update({"tariff": False}, None)
        assert tracker.current_tariff == "CH"

    def test_reset_daily(self) -> None:
        """Test daily tracker resets at day boundary."""
        tracker = TariffEnergyTracker(
            base_key="energy",
            binary_key="tariff",
            tariffs=["CH", "DHW"],
            reset_period="day",
        )
        # Simulate some accumulation
        tracker._totals["CH"] = 10.0
        old_start = tracker._last_reset
        # Force reset by setting last_reset to yesterday
        tracker._last_reset = old_start - timedelta(days=1)
        tracker.set_initial_total(50.0)  # Set initial total first
        tracker.update({"energy": 100.0, "tariff": False}, dt_util.utcnow())
        # After reset, _last_reset should be updated to current day start
        assert tracker._last_reset >= old_start

    def test_reset_applies_while_idle(
        self, freezer: FrozenDateTimeFactory, amsterdam_tz: None
    ) -> None:
        """A cycle boundary resets totals even when no energy was consumed."""
        # 23:50 local on Sep 15 (CEST, UTC+2).
        freezer.move_to("2026-09-15 21:50:00+00:00")
        tracker = TariffEnergyTracker(
            base_key="energy",
            binary_key="tariff",
            tariffs=["CH", "DHW"],
            reset_period="day",
        )
        tracker.update({"energy": 100.0, "tariff": False}, dt_util.utcnow())
        freezer.tick(timedelta(minutes=5))
        tracker.update({"energy": 105.0, "tariff": False}, dt_util.utcnow())
        assert tracker.get_total("CH") == 5.0

        # 00:05 local on Sep 16, the heat pump is idle: base total unchanged.
        freezer.move_to("2026-09-15 22:05:00+00:00")
        tracker.update({"energy": 105.0, "tariff": False}, dt_util.utcnow())
        assert tracker.get_total("CH") == 0.0

    def test_daily_reset_at_local_midnight(
        self, freezer: FrozenDateTimeFactory, amsterdam_tz: None
    ) -> None:
        """The daily cycle rolls over at 00:00 local, not at 00:00 UTC."""
        # 23:30 local on Sep 15 (CEST, UTC+2).
        freezer.move_to("2026-09-15 21:30:00+00:00")
        tracker = TariffEnergyTracker(
            base_key="energy",
            binary_key="tariff",
            tariffs=["CH", "DHW"],
            reset_period="day",
        )
        assert tracker.last_reset == datetime(2026, 9, 14, 22, 0, tzinfo=UTC)
        tracker.update({"energy": 100.0, "tariff": False}, dt_util.utcnow())
        freezer.tick(timedelta(minutes=10))
        tracker.update({"energy": 105.0, "tariff": False}, dt_util.utcnow())
        assert tracker.get_total("CH") == 5.0

        # 00:10 local on Sep 16 - still Sep 15 in UTC.
        freezer.move_to("2026-09-15 22:10:00+00:00")
        tracker.update({"energy": 106.0, "tariff": False}, dt_util.utcnow())
        assert tracker.get_total("CH") == 1.0
        assert tracker.last_reset == datetime(2026, 9, 15, 22, 0, tzinfo=UTC)

    def test_no_daily_reset_at_utc_midnight(
        self, freezer: FrozenDateTimeFactory, amsterdam_tz: None
    ) -> None:
        """Crossing 00:00 UTC within the same local day keeps the totals."""
        # 01:30 local on Sep 16.
        freezer.move_to("2026-09-15 23:30:00+00:00")
        tracker = TariffEnergyTracker(
            base_key="energy",
            binary_key="tariff",
            tariffs=["CH", "DHW"],
            reset_period="day",
        )
        tracker.update({"energy": 100.0, "tariff": False}, dt_util.utcnow())
        freezer.tick(timedelta(minutes=10))
        tracker.update({"energy": 105.0, "tariff": False}, dt_util.utcnow())

        # 02:10 local on Sep 16 - the UTC date changed, the local one did not.
        freezer.move_to("2026-09-16 00:10:00+00:00")
        tracker.update({"energy": 106.0, "tariff": False}, dt_util.utcnow())
        assert tracker.get_total("CH") == 6.0

    def test_monthly_reset_at_local_midnight(
        self, freezer: FrozenDateTimeFactory, amsterdam_tz: None
    ) -> None:
        """The monthly cycle rolls over at 00:00 local on the 1st."""
        # 23:30 local on Aug 31.
        freezer.move_to("2026-08-31 21:30:00+00:00")
        tracker = TariffEnergyTracker(
            base_key="energy", binary_key="tariff", tariffs=["CH", "DHW"]
        )
        assert tracker.last_reset == datetime(2026, 7, 31, 22, 0, tzinfo=UTC)
        tracker.update({"energy": 100.0, "tariff": False}, dt_util.utcnow())
        freezer.tick(timedelta(minutes=10))
        tracker.update({"energy": 105.0, "tariff": False}, dt_util.utcnow())
        assert tracker.get_total("CH") == 5.0

        # 00:10 local on Sep 1 - still Aug 31 in UTC.
        freezer.move_to("2026-08-31 22:10:00+00:00")
        tracker.update({"energy": 106.0, "tariff": False}, dt_util.utcnow())
        assert tracker.get_total("CH") == 1.0
        assert tracker.last_reset == datetime(2026, 8, 31, 22, 0, tzinfo=UTC)


class TestQubeSensorDescription:
    """QubeSensor derives its entity description from the EntityDef."""

    @staticmethod
    def _make(ent: Any, data: dict[str, Any] | None = None) -> Any:
        from custom_components.qube_heatpump.sensor import QubeSensor

        coordinator = MagicMock()
        coordinator.config_entry.entry_id = "entry-1"
        coordinator.data = data or {}
        return QubeSensor(
            coordinator=coordinator, hub=_mock_hub(), version="1.0", ent=ent
        )

    @pytest.mark.parametrize(
        ("device_class", "state_class"),
        [
            ("temperature", "measurement"),
            (SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
        ],
    )
    def test_description_from_entity_def(
        self, device_class: Any, state_class: Any
    ) -> None:
        """Strings and enum members are both accepted for the classes."""
        from custom_components.qube_heatpump.entity_defs import EntityDef

        ent = EntityDef(
            platform="sensor",
            name="Supply temperature",
            address=1,
            vendor_id="temp_supply",
            unique_id="temp_supply",
            translation_key="temp_supply",
            unit_of_measurement="°C",
            device_class=device_class,
            state_class=state_class,
            precision=1,
        )
        sensor = self._make(ent)
        desc = sensor.entity_description
        assert desc.key == "temp_supply"
        assert desc.translation_key == "temp_supply"
        assert sensor.device_class is SensorDeviceClass.TEMPERATURE
        assert sensor.state_class is SensorStateClass.MEASUREMENT
        assert sensor.native_unit_of_measurement == "°C"
        assert sensor.suggested_display_precision == 1
        assert sensor.entity_registry_enabled_default is True
        assert sensor.entity_id == "sensor.qube1_temp_supply"
        assert sensor.unique_id == "entry-1_temp_supply"

    def test_no_device_class(self) -> None:
        """A definition without classes yields None, not an error."""
        from custom_components.qube_heatpump.entity_defs import EntityDef

        ent = EntityDef(
            platform="sensor",
            name="Status code",
            address=38,
            vendor_id="status_code",
            unique_id="status_code",
            translation_key="status_code",
        )
        sensor = self._make(ent)
        assert sensor.device_class is None
        assert sensor.state_class is None

    @pytest.mark.parametrize(
        "vendor_id",
        [
            "flow_rate",
            "setpoint_room_heat_day",
            "setpoint_room_heat_night",
            "setpoint_room_cool_day",
            "setpoint_room_cool_night",
            "setpoint_dhw",
            "temp_room",
            "cop_calc",
        ],
    )
    def test_disabled_by_default(self, vendor_id: str) -> None:
        """Library alias keys, temp_room and real-time COP start disabled."""
        from custom_components.qube_heatpump.entity_defs import EntityDef

        ent = EntityDef(
            platform="sensor",
            name="x",
            address=1,
            vendor_id=vendor_id,
            unique_id=vendor_id,
            translation_key=vendor_id,
        )
        assert self._make(ent).entity_registry_enabled_default is False

    def test_temp_room_not_installed_is_unknown(self) -> None:
        """-999.9 means no room sensor is connected."""
        from custom_components.qube_heatpump.entity_defs import EntityDef

        ent = EntityDef(
            platform="sensor",
            name="Room",
            address=1,
            vendor_id="temp_room",
            unique_id="temp_room",
            translation_key="temp_room",
        )
        assert self._make(ent, {"temp_room": -999.9}).native_value is None
        assert self._make(ent, {"temp_room": -999}).native_value is None
        assert self._make(ent, {"temp_room": 20.5}).native_value == 20.5

    @pytest.mark.parametrize("vendor_id", ["aout_usrpmp_val", "aout_srcpmp_val"])
    @pytest.mark.parametrize(
        ("signal", "demand"),
        [(100.0, 0.0), (0.0, 100.0), (5.0, 95.0), (30.7, 69.3), (-0.0, 100.0)],
    )
    def test_pump_demand_inverts_pwm_signal(
        self, vendor_id: str, signal: float, demand: float
    ) -> None:
        """The pump outputs show 100 - PWM signal, so a stopped pump reads 0 %."""
        from custom_components.qube_heatpump.entity_defs import EntityDef

        ent = EntityDef(
            platform="sensor",
            name="Pump",
            address=4,
            vendor_id=vendor_id,
            unique_id=vendor_id,
            translation_key=vendor_id,
        )
        assert self._make(ent, {vendor_id: signal}).native_value == demand

    def test_clamped_to_zero(self) -> None:
        """Flow and percentages never go negative (also fixes -0.0)."""
        from custom_components.qube_heatpump.entity_defs import EntityDef

        ent = EntityDef(
            platform="sensor",
            name="Flow",
            address=18,
            vendor_id="flow",
            unique_id="flow",
            translation_key="flow",
        )
        value = self._make(ent, {"flow": -0.0}).native_value
        assert value == 0.0
        assert str(value) == "0.0"
        assert self._make(ent, {"flow": -3.2}).native_value == 0.0
        assert self._make(ent, {"flow": 12.5}).native_value == 12.5

    def test_value_passed_through_unrounded(self) -> None:
        """Rounding is the coordinator's job; the sensor does not round again."""
        from custom_components.qube_heatpump.entity_defs import EntityDef

        ent = EntityDef(
            platform="sensor",
            name="Supply",
            address=1,
            vendor_id="temp_supply",
            unique_id="temp_supply",
            translation_key="temp_supply",
            precision=1,
        )
        assert self._make(ent, {"temp_supply": 21.37}).native_value == 21.37


class TestQubeInfoSensor:
    """Tests for QubeInfoSensor."""

    def test_info_sensor_attributes(self) -> None:
        """The info sensor is always 'ok' and exposes hub metadata."""
        from custom_components.qube_heatpump.sensor import QubeInfoSensor

        hub = _mock_hub()
        hub.err_connect = 2
        hub.err_read = 5
        coordinator = MagicMock()
        coordinator.config_entry.entry_id = "entry-1"
        coordinator.config_entry.runtime_data.version = "4.10"
        sensor = QubeInfoSensor(coordinator=coordinator, hub=hub, version="4.10")

        assert sensor.native_value == "ok"
        assert sensor.entity_id == "sensor.qube1_info"
        assert sensor.unique_id == "entry-1_info_sensor"
        attrs = sensor.extra_state_attributes
        assert attrs["firmware_version"] == "4.10"
        assert attrs["integration_version"] == "unknown"
        assert attrs["errors_connect"] == 2
        assert attrs["errors_read"] == 5
        assert not any(key.startswith("count_") for key in attrs)


def _make_scop_sensor(
    electric: dict[str, float], thermic: dict[str, float], scope: str = "total"
) -> Any:
    from custom_components.qube_heatpump.sensor import QubeSCOPSensor

    hub = MagicMock()
    hub.host = "1.2.3.4"
    hub.unit = 1
    hub.label = "qube1"
    hub.entry_id = "test_entry"

    electric_tracker = MagicMock()
    electric_tracker.tariffs = ["CH", "DHW"]
    electric_tracker.get_total = MagicMock(side_effect=electric.__getitem__)
    electric_tracker.reading_ok = True
    electric_tracker.partial_cycle = False

    thermic_tracker = MagicMock()
    thermic_tracker.tariffs = ["CH", "DHW"]
    thermic_tracker.get_total = MagicMock(side_effect=thermic.__getitem__)

    return QubeSCOPSensor(
        coordinator=MagicMock(),
        hub=hub,
        electric_tracker=electric_tracker,
        thermic_tracker=thermic_tracker,
        scope=scope,
        translation_key="scop_month",
        unique_base="qube_scop_monthly",
        version="1.0",
    )


class TestQubeSCOPSensor:
    """Tests for QubeSCOPSensor."""

    def test_state_class_is_measurement(self) -> None:
        """A ratio is a measurement, not a total."""
        from homeassistant.components.sensor import SensorStateClass

        sensor = _make_scop_sensor({"CH": 5.0, "DHW": 5.0}, {"CH": 15.0, "DHW": 15.0})
        assert sensor.state_class == SensorStateClass.MEASUREMENT

    @pytest.mark.parametrize(
        ("electric", "thermic"),
        [
            # No electric consumption yet: nothing to divide by.
            ({"CH": 0.0, "DHW": 0.0}, {"CH": 100.0, "DHW": 100.0}),
            # Below the minimum consumption: a few Wh would produce spikes.
            ({"CH": 0.02, "DHW": 0.02}, {"CH": 0.3, "DHW": 0.3}),
            # Implausibly high (40).
            ({"CH": 1.0, "DHW": 1.0}, {"CH": 40.0, "DHW": 40.0}),
            # Negative thermic yield.
            ({"CH": 10.0, "DHW": 10.0}, {"CH": -5.0, "DHW": -5.0}),
        ],
    )
    def test_scop_unknown_when_not_computable(
        self, electric: dict[str, float], thermic: dict[str, float]
    ) -> None:
        """SCOP is unknown (None), not 0, when it cannot be computed sensibly."""
        assert _make_scop_sensor(electric, thermic).native_value is None

    def test_scop_valid_calculation(self) -> None:
        """SCOP = thermic / electric over both tariffs."""
        sensor = _make_scop_sensor({"CH": 5.0, "DHW": 5.0}, {"CH": 15.0, "DHW": 15.0})
        assert sensor.native_value == 3.0

    def test_scop_single_tariff(self) -> None:
        """A tariff scope only uses that tariff's totals."""
        sensor = _make_scop_sensor(
            {"CH": 5.0, "DHW": 3.0}, {"CH": 20.0, "DHW": 12.0}, scope="CH"
        )
        assert sensor.native_value == 4.0

    def test_scop_at_minimum_electric(self) -> None:
        """Exactly the minimum consumption is enough to compute."""
        from custom_components.qube_heatpump.sensor import SCOP_MIN_ELECTRIC_KWH

        sensor = _make_scop_sensor(
            {"CH": SCOP_MIN_ELECTRIC_KWH, "DHW": 0.0},
            {"CH": SCOP_MIN_ELECTRIC_KWH * 3.5, "DHW": 0.0},
            scope="CH",
        )
        assert sensor.native_value == 3.5


class TestQubeComputedSensorStatusMappings:
    """Tests for QubeComputedSensor status mappings."""

    @pytest.mark.parametrize(
        ("kind", "expected_options"),
        [
            (
                "status",
                [
                    "standby",
                    "alarm",
                    "keyboard_off",
                    "compressor_startup",
                    "compressor_shutdown",
                    "cooling",
                    "heating",
                    "start_fail",
                    "heating_dhw",
                    "anti_legionella",
                    "unknown",
                ],
            ),
            ("drieweg", ["dhw", "ch"]),
            ("vierweg", ["heating", "cooling"]),
        ],
    )
    def test_computed_sensor_is_enum(
        self, kind: str, expected_options: list[str]
    ) -> None:
        """Computed sensors are ENUM sensors with a fixed options list."""
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import QubeComputedSensor

        source = EntityDef(
            platform="sensor", name="Source", address=1, unique_id="source"
        )
        sensor = QubeComputedSensor(
            coordinator=MagicMock(),
            hub=_mock_hub(),
            translation_key="status_heatpump",
            unique_suffix="status_full",
            kind=kind,
            source=source,
            version="1.0",
        )
        assert sensor.device_class is SensorDeviceClass.ENUM
        assert sensor.options == expected_options

    async def test_computed_sensor_status_non_numeric(
        self, hass: HomeAssistant
    ) -> None:
        """A non-numeric status code yields unknown rather than raising."""
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import (
            QubeComputedSensor,
            _entity_key,
        )

        source = EntityDef(platform="sensor", name="Status", address=38, unique_id="s")
        coordinator = MagicMock()
        coordinator.data = {_entity_key(source): "n/a"}
        sensor = QubeComputedSensor(
            coordinator=coordinator,
            hub=_mock_hub(),
            translation_key="status_heatpump",
            unique_suffix="status_full",
            kind="status",
            source=source,
            version="1.0",
        )
        assert sensor.native_value is None

    async def test_computed_sensor_status_standby(self, hass: HomeAssistant) -> None:
        """Test computed sensor returns standby for codes 1, 14, 18."""
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import (
            QubeComputedSensor,
            _entity_key,
        )

        hub = MagicMock()
        hub.host = "1.2.3.4"
        hub.unit = 1
        hub.label = "qube1"
        hub.entry_id = "test_entry"

        source = EntityDef(
            platform="sensor",
            name="Status",
            address=100,
            unique_id="test_status",
        )

        for code in [1, 14, 18]:
            coordinator = MagicMock()
            coordinator.data = {_entity_key(source): code}

            sensor = QubeComputedSensor(
                coordinator=coordinator,
                hub=hub,
                translation_key="status_heatpump",
                unique_suffix="status_full",
                kind="status",
                source=source,
                version="1.0",
            )

            assert sensor.native_value == "standby", f"Code {code} should be standby"

    async def test_computed_sensor_status_mappings(self, hass: HomeAssistant) -> None:
        """Test computed sensor status code mappings."""
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import (
            QubeComputedSensor,
            _entity_key,
        )

        hub = MagicMock()
        hub.host = "1.2.3.4"
        hub.unit = 1
        hub.label = "qube1"
        hub.entry_id = "test_entry"

        source = EntityDef(
            platform="sensor",
            name="Status",
            address=100,
            unique_id="test_status",
        )

        mappings = {
            2: "alarm",
            6: "keyboard_off",
            8: "compressor_startup",
            9: "compressor_shutdown",
            15: "cooling",
            16: "heating",
            17: "start_fail",
            22: "heating_dhw",
            99: "unknown",  # Unknown codes resolve to StatusCode.UNKNOWN
        }

        for code, expected in mappings.items():
            coordinator = MagicMock()
            coordinator.data = {_entity_key(source): code}

            sensor = QubeComputedSensor(
                coordinator=coordinator,
                hub=hub,
                translation_key="status_heatpump",
                unique_suffix="status_full",
                kind="status",
                source=source,
                version="1.0",
            )

            assert sensor.native_value == expected, f"Code {code} should be {expected}"

    async def test_computed_sensor_status_anti_legionella(
        self, hass: HomeAssistant
    ) -> None:
        """req_antileg_1 overrides the status code, except when ALARM."""
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import (
            QubeComputedSensor,
            _entity_key,
        )

        hub = MagicMock()
        hub.host = "1.2.3.4"
        hub.unit = 1
        hub.label = "qube1"
        hub.entry_id = "test_entry"

        source = EntityDef(
            platform="sensor",
            name="Status",
            address=100,
            unique_id="test_status",
        )

        cases = [
            # (status_code, antileg_active, expected)
            (16, True, "anti_legionella"),  # heating overridden
            (22, True, "anti_legionella"),  # heating_dhw overridden
            (1, True, "anti_legionella"),  # standby overridden
            (2, True, "alarm"),  # ALARM never masked
            (16, False, "heating"),  # antileg off, normal status
        ]

        for code, antileg, expected in cases:
            coordinator = MagicMock()
            coordinator.data = {
                _entity_key(source): code,
                "req_antileg_1": antileg,
            }

            sensor = QubeComputedSensor(
                coordinator=coordinator,
                hub=hub,
                translation_key="status_heatpump",
                unique_suffix="status_full",
                kind="status",
                source=source,
                version="1.0",
            )

            assert sensor.native_value == expected, (
                f"code={code} antileg={antileg} -> expected {expected}"
            )

    async def test_computed_sensor_drieweg(self, hass: HomeAssistant) -> None:
        """Test computed sensor drieweg (3-way valve) mapping."""
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import (
            QubeComputedSensor,
            _entity_key,
        )

        hub = MagicMock()
        hub.host = "1.2.3.4"
        hub.unit = 1
        hub.label = "qube1"
        hub.entry_id = "test_entry"

        source = EntityDef(
            platform="binary_sensor",
            name="Drieweg",
            address=4,
            unique_id="test_drieweg",
        )

        # DHW when True
        coordinator = MagicMock()
        coordinator.data = {_entity_key(source): True}

        sensor = QubeComputedSensor(
            coordinator=coordinator,
            hub=hub,
            translation_key="drieweg_status",
            unique_suffix="driewegklep_dhw_cv",
            kind="drieweg",
            source=source,
            version="1.0",
        )

        assert sensor.native_value == "dhw"

        # CH when False
        coordinator.data = {_entity_key(source): False}
        assert sensor.native_value == "ch"

    async def test_computed_sensor_vierweg(self, hass: HomeAssistant) -> None:
        """Test computed sensor vierweg (4-way valve) mapping."""
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import (
            QubeComputedSensor,
            _entity_key,
        )

        hub = MagicMock()
        hub.host = "1.2.3.4"
        hub.unit = 1
        hub.label = "qube1"
        hub.entry_id = "test_entry"

        source = EntityDef(
            platform="binary_sensor",
            name="Vierweg",
            address=2,
            unique_id="test_vierweg",
        )

        # Heating when True
        coordinator = MagicMock()
        coordinator.data = {_entity_key(source): True}

        sensor = QubeComputedSensor(
            coordinator=coordinator,
            hub=hub,
            translation_key="vierweg_status",
            unique_suffix="vierwegklep_verwarmen_koelen",
            kind="vierweg",
            source=source,
            version="1.0",
        )

        assert sensor.native_value == "heating"

        # Cooling when False
        coordinator.data = {_entity_key(source): False}
        assert sensor.native_value == "cooling"

    async def test_computed_sensor_none_value(self, hass: HomeAssistant) -> None:
        """Test computed sensor returns None when source value is None."""
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import QubeComputedSensor

        hub = MagicMock()
        hub.host = "1.2.3.4"
        hub.unit = 1
        hub.label = "qube1"
        hub.entry_id = "test_entry"

        source = EntityDef(
            platform="sensor",
            name="Status",
            address=100,
            unique_id="test_status",
        )

        coordinator = MagicMock()
        coordinator.data = {}  # No value

        sensor = QubeComputedSensor(
            coordinator=coordinator,
            hub=hub,
            translation_key="status_heatpump",
            unique_suffix="status_full",
            kind="status",
            source=source,
            version="1.0",
        )

        assert sensor.native_value is None


class TestQubeTotalEnergyWithStandby:
    """Tests for QubeTotalEnergyIncludingStandbySensor."""

    @staticmethod
    def _make(data: dict[str, Any]) -> Any:
        from custom_components.qube_heatpump.sensor import (
            QubeStandbyEnergySensor,
            QubeTotalEnergyIncludingStandbySensor,
        )

        coordinator = MagicMock()
        coordinator.data = data
        hub = _mock_hub()
        standby = QubeStandbyEnergySensor(coordinator, hub, "1.0")
        standby._energy_kwh = 1.25
        standby._last_update = dt_util.utcnow()
        return QubeTotalEnergyIncludingStandbySensor(coordinator, hub, "1.0", standby)

    def test_total_available_immediately(self, freezer: FrozenDateTimeFactory) -> None:
        """The value is computed on read, not cached from a coordinator update."""
        sensor = self._make({"energy_total_electric": 100.5})
        assert sensor.native_value == 101.75

    def test_total_none_without_base_value(self) -> None:
        """No meter reading means no total."""
        assert self._make({}).native_value is None
        assert self._make({"energy_total_electric": "n/a"}).native_value is None


class TestQubeIPAddressSensor:
    """Tests for QubeIPAddressSensor."""

    def test_ip_sensor(self) -> None:
        """The IP sensor is a plain diagnostic string sensor."""
        from custom_components.qube_heatpump.sensor import QubeIPAddressSensor
        from homeassistant.const import EntityCategory

        hub = _mock_hub()
        sensor = QubeIPAddressSensor(coordinator=MagicMock(), hub=hub, version="1.0")
        assert sensor.native_value == "1.2.3.4"
        assert sensor.device_class is None
        assert sensor.entity_category is EntityCategory.DIAGNOSTIC

        hub.resolved_ip = None
        hub.host = "qube.local"
        assert sensor.native_value == "qube.local"


class TestQubeSensorCOPThrottle:
    """Tests for the COP-sensor throttle logic.

    The throttle decision (30s window / 0.2 threshold) was moved out of the
    `native_value` property into `_handle_coordinator_update`, so that
    `native_value` is a pure read. These tests exercise the throttle math via
    `_compute_throttled_value` directly - the same call `_handle_coordinator_
    update` makes - since driving the real coordinator callback requires full
    entity-platform wiring (`self.hass`, `self.entity_id`, a registered
    platform) that these focused unit tests intentionally don't set up.
    """

    @staticmethod
    def _make_cop_sensor(coordinator: MagicMock) -> Any:
        from custom_components.qube_heatpump.entity_defs import EntityDef
        from custom_components.qube_heatpump.sensor import QubeSensor

        hub = MagicMock()
        hub.host = "1.2.3.4"
        hub.unit = 1
        hub.label = "qube1"
        hub.entry_id = "test_entry"

        ent = EntityDef(
            platform="sensor",
            name="COP",
            address=300,
            vendor_id="cop_calc",
            unique_id="cop_calc",
            translation_key="cop_calc",
        )

        return QubeSensor(coordinator=coordinator, hub=hub, version="1.0", ent=ent)

    def test_initial_value_is_available_immediately(self) -> None:
        """The first display value is computed at construction time.

        Before the refactor, the very first `native_value` read (which
        happens right after the entity is added to hass, before any
        coordinator update fires) both computed and cached the initial
        value. The stored-value approach must replicate that.
        """
        coordinator = MagicMock()
        coordinator.data = {"cop_calc": 3.5}
        sensor = self._make_cop_sensor(coordinator)

        assert sensor.native_value == 3.5

    def test_small_change_within_window_is_throttled(
        self, freezer: FrozenDateTimeFactory
    ) -> None:
        """A small value change inside the 30s window keeps the cached value."""
        coordinator = MagicMock()
        coordinator.data = {"cop_calc": 3.5}
        sensor = self._make_cop_sensor(coordinator)
        assert sensor.native_value == 3.5

        coordinator.data = {"cop_calc": 3.6}  # diff 0.1 < threshold 0.2
        freezer.tick(timedelta(seconds=10))  # < 30s window
        sensor._cop_display_value = sensor._compute_throttled_value()

        assert sensor.native_value == 3.5

    def test_value_updates_once_window_elapses(
        self, freezer: FrozenDateTimeFactory
    ) -> None:
        """Once the 30s window passes, a small delta is applied."""
        coordinator = MagicMock()
        coordinator.data = {"cop_calc": 3.5}
        sensor = self._make_cop_sensor(coordinator)
        assert sensor.native_value == 3.5

        coordinator.data = {"cop_calc": 3.6}
        freezer.tick(timedelta(seconds=31))
        sensor._cop_display_value = sensor._compute_throttled_value()

        assert sensor.native_value == 3.6

    def test_large_change_updates_immediately(
        self, freezer: FrozenDateTimeFactory
    ) -> None:
        """A change >= the 0.2 threshold updates immediately, window or not."""
        coordinator = MagicMock()
        coordinator.data = {"cop_calc": 3.5}
        sensor = self._make_cop_sensor(coordinator)
        assert sensor.native_value == 3.5

        coordinator.data = {"cop_calc": 4.0}  # diff 0.5 >= threshold
        freezer.tick(timedelta(seconds=5))
        sensor._cop_display_value = sensor._compute_throttled_value()

        assert sensor.native_value == 4.0

    def test_native_value_does_not_mutate_throttle_cache(self) -> None:
        """native_value must be a pure read for COP sensors.

        Repeated reads - without a coordinator update in between - must
        neither pick up new coordinator data nor mutate the throttle cache,
        proving the mutation moved out of the property entirely.
        """
        coordinator = MagicMock()
        coordinator.data = {"cop_calc": 3.5}
        sensor = self._make_cop_sensor(coordinator)
        assert sensor.native_value == 3.5

        coordinator.data = {"cop_calc": 9.9}
        assert sensor.native_value == 3.5
        assert sensor.native_value == 3.5
