# Changelog

All notable changes to this project are documented in this file. This project uses semantic-style versioning aligned to the year.month.patch used by Home Assistant custom components.

## 2026.12.2 — 2026-12-25
- feat: New sensor `sensor.<name>_electric_consumption_month` ("Electric consumption total (month)"): the electricity used this month for space heating and hot water together, the same total the monthly SCOP is based on. With an external electricity meter it shows the measured value, like the other consumption sensors ([#77](https://github.com/MattieGit/qube_heatpump/issues/77)).
- fix: The total sensors `electric_consumption_day`, `thermic_yield_day` and `thermic_yield_month` no longer report 0 for a moment after a restart or reload. The long-term statistics can take that 0 for a meter reset and count the day's or month's energy again. Statistics recorded before this release are not corrected; adjust them under **Developer tools → Statistics** if they are too high.

## 2026.12.1 — 2026-12-22
- feat: Optional external electricity meter. In the options, select one or more energy sensors (kWh) of a meter that measures only the heat pump; for a three-phase meter select one sensor per phase and they are added up. The daily and monthly electric consumption (CH, DHW and total) and all six SCOP sensors then use the measured values instead of the Qube's calculated ones. Without a meter nothing changes.
- feat: These 11 sensors show "(measured)" in their name (Dutch: "gemeten"), keep their entity ids and get an `energy_source` attribute (`qube`, or the meter entities). When the source changes, the current day and month electric totals start again at 0 and the totals are not restored from another source; their `cycle_start` attribute still shows the start of the day or month.
- feat: Optional external power sensors add `sensor.<name>_cop_measured` ("COP (measured)"): the heat pump's thermal power divided by the measured electric power, unknown below 100 W or outside 0-10.
- change: With an energy meter the standby sensors (`standby_power`, `standby_energy`, `total_energy_incl_standby`) are no longer updated, because the meter includes standby. Existing entities stay as unavailable until you delete them and return when the option is cleared. The Qube's own power, energy, COP and thermal sensors keep their register values, and the integration's backup heater estimate stays as it is; that estimate is part of the measured total, not on top of it. If the Energy dashboard uses `total_energy_incl_standby`, switch it to the meter.
- fix: A meter that drops is only treated as reset after 3 consecutive lower readings, so a short dip to 0 books nothing; this also applies to the heat pump's own counters (a real reset is accepted about 45 seconds later). A meter step above 30 kW on average is not booked, so a meter that returns from 0 (or showed 0 at startup) does not add its lifetime total. A sensor that is unavailable, non-numeric or not in an energy (or power) unit makes the reading unavailable instead of 0.
- fix: The SCOP sensors are unknown while a meter sensor is unreadable or a reset is pending, and after a mid-cycle source switch until the next day or month starts.
- feat: The meter fields do not offer the integration's own energy and power sensors.
- feat: The diagnostics show the configured meter sensors, their state and unit and the summed value under `electric_meter`.
- docs: New wiki section [External electricity meter](https://github.com/MattieGit/qube_heatpump/tree/main/wiki#external-electricity-meter) and a Source column in the energy and SCOP tables.

## 2026.11.6 — 2026-11-23
- feat: Backup heater entities, split by the three-way valve: `binary_sensor.<name>_backup_heater_ch` ("Backup heater space heating") and `binary_sensor.<name>_backup_heater_dhw` ("Backup heater hot water") are on while a heater step runs with the valve on CH or DHW, and `sensor.<name>_heater_steps_active` ("Active heater steps") counts the steps that are on (0-3). They are unavailable while a heater step or the valve has no reading.
- feat: Optional estimate of the backup heater energy. Set **Backup heater step power** (watts per step) in the options to get `sensor.<name>_heater_energy_ch` and `sensor.<name>_heater_energy_dhw` (kWh, "(estimate)" in the name): the step power times the active steps, booked to CH or DHW by the valve at each poll. Gaps longer than 5 minutes and intervals with a missing reading are not booked, and the totals survive restarts. The heater's power is already part of the heat pump's own electric power and energy totals; these sensors only show its share.
- docs: How to find the step power: from the type plate, installer documents or invoice (for example "3 steps of 2.5 kW" means 2500), or from the jump in "Current electric power" when a heater step switches on. For steps of different power, enter the average. See [Finding the step power](https://github.com/MattieGit/qube_heatpump/tree/main/wiki#finding-the-step-power) in the wiki.
- docs: The wiki describes the backup heater entities and has a History stats example for the heater hours per night.

## 2026.11.5 — 2026-11-23
- fix: The CH and source pump sensors no longer read 100 % when the pumps are off. The heat pump drives its Wilo pumps with a PWM signal on which 100 % means stop and a low value means full speed, and the sensors showed that signal. They now show the demand behind it (100 % minus the signal) and are renamed to "User (CH) pump demand %" and "Source pump demand %" (Dutch: "Vraag gebruikerspomp (CV) %" and "Vraag bronpomp %"). Entity IDs stay the same; history recorded before this release reads the other way round ([#72](https://github.com/MattieGit/qube_heatpump/issues/72)).

## 2026.11.4 — 2026-11-08
- fix: The firmware version no longer stays *unknown* after a Home Assistant restart. The heat pump's mDNS record often cannot be found yet while Home Assistant starts, and the integration looked only once. It now looks again 30 seconds, 2 minutes and 10 minutes after Home Assistant has started, and fills in the firmware version (and the controller uuid) when it finds the record. A reload was the workaround.
- fix: Accepts python-qube-heatpump 1.17.0 again (`>=1.17.0`). On Home Assistant 2026.11 the built-in Qube integration pins 1.17.0, and discovering the heat pump makes Home Assistant install that version, even when the discovery is ignored. With `>=1.18.0` every restart installed 1.18.0 and the discovery put 1.17.0 back, and without internet access during startup the integration would not load. The integration works with both versions; 1.18.0 adds the shared Modbus transport and the block retry, which Home Assistant 2026.12 brings along.

## 2026.11.3 — 2026-11-08
- fix: No more deprecation warnings for the thermostat and the water heater on Home Assistant 2026.11 (`_attr_temperature_unit`, `current_temperature` and `target_temperature`, which stop working in 2027.11). On 2026.11 and later they use the new `native_*` temperature properties; older Home Assistant versions keep the old names. Nothing changes in the entities ([#69](https://github.com/MattieGit/qube_heatpump/issues/69)).
- chore: The integration ships its own icon (`brand/`), which Home Assistant 2026.3 and later show.
- Includes 2026.11.2, which was released as a pre-release only.

## 2026.11.2 — 2026-11-06
- fix: The room temperature shows as unknown instead of -999.9 °C when no room sensor is connected. The heat pump reports -999.9 for a missing sensor, and the check only caught exactly -999. The sensor stays disabled by default unless the heat pump reports a room sensor.

## 2026.11.1 — 2026-11-03
- change: Requires python-qube-heatpump 1.18.0, which talks to the heat pump through [modbus-connection](https://github.com/home-assistant-libs/modbus-connection) on tmodbus instead of pymodbus. This is the Modbus layer Home Assistant core now shares between integrations. Nothing changes in the integration's entities or settings.
- change: A block read whose response from the heat pump went missing is tried once more before the poll fails. Writes are never repeated.
- chore: The manifest names the `modbus_connection` and `tmodbus` loggers, so their debug logs can be enabled from the integration page.
- Includes 2026.10.11, which was not released on its own.

## 2026.10.11 — 2026-10-21
- chore: The manifest lists the integration's categories (heat pumps & air conditioning, thermostats & heating, water heaters), so Home Assistant can show it under those categories, like the core integration.

## 2026.10.10 — 2026-10-20
- fix: Connection and read errors during setup and polling are translated (English and Dutch), like the core integration. They still name the heat pump's address and the underlying error.
- change: Switches, numbers, the SG Ready select, the thermostat and the water heater send their writes to the heat pump one at a time (`PARALLEL_UPDATES = 1`), so a script that changes several entities at once no longer sends overlapping writes over the one Modbus connection.
- chore: Removed `quality_scale.yaml` and the manifest's `quality_scale` key. Home Assistant and hassfest ignore both for custom integrations; the quality scale is tracked in the core integration, which is platinum.

## 2026.10.9 — 2026-10-20
- feat: Water heater entity for domestic hot water (`water_heater.<label>_dhw`), like the core integration. It shows the DHW temperature and setpoint, sets the setpoint (40-65 °C), and starts or stops the forced DHW run with the `performance` and `heat_pump` operation modes. The existing DHW setpoint number and forced DHW switch stay.

## 2026.10.8 — 2026-10-19
- feat: When a room sensor is connected to the heat pump (`binary_sensor.<label>_roomprb_en` is on), the **Room temperature** sensor (`sensor.<label>_temp_room`) is enabled. It used to be disabled by default, so the room temperature only showed on the LinQ sensor, which stays at 0 without a LinQ (#53). Existing installations enable it on their next start, unless you disabled it yourself.

## 2026.10.7 — 2026-10-13
- fix: With two Qube heat pumps that report the same mDNS identifier, every Home Assistant start logged the warning "Heat pump at … is also configured as …; keeping the host-based id". That is expected with two heat pumps, so it is now a debug message. It stays a warning when both entries point to the same IP address (the same heat pump added twice) or the other entry's address cannot be resolved.

## 2026.10.6 — 2026-10-13
- fix: The device shows Qube by HR-energy as model and manufacturer, instead of Heat Pump by Qube.
- feat: The device page has a **Visit** link to the heat pump's web page (`http://<IP address>`). It uses the resolved IP address, so with two heat pumps each link shows which address belongs to which device.

## 2026.10.5 — 2026-10-12
- fix: With two Qube heat pumps that report the same mDNS identifier, rediscovery could still swap the two entries in 2026.10.4: an announcement from the second heat pump moved the first entry to the second heat pump's free address (#47). Rediscovery now only moves an entry to a new address when the heat pump no longer answers Modbus at the old one.
- fix: A disabled entry no longer blocks its address, so two swapped entries can be pointed back: disable one, reconfigure the other with its own address, then enable the first and reconfigure it as well. See "Two or more heat pumps on one network" in the documentation.

## 2026.10.4 — 2026-10-12
- fix: With two Qube heat pumps on one network, rediscovery could move one entry to the other heat pump's IP address, so both entries polled the same heat pump (#47). Both heat pumps announce the same mDNS name, so an announcement can pair one heat pump's address with the identifier the other entry is keyed on. Rediscovery now never moves an entry to an address another entry already uses. If you have two heat pumps and updated to 2026.10.3, check the IP address sensor of each and reconfigure the wrong entry with its own address.
- fix: Setup, reconfigure and the options host field no longer trust an mDNS identifier that another entry at a different address already uses, so pointing an entry back at its own heat pump is not refused as a "different heat pump", and a second heat pump that reports the same identifier can be added.
- fix: After a device name change, the alarm group (`group.qube_alarms_<device name>`) listed entity ids with the new prefix, which do not exist because entity ids keep the prefix they were created with. The group now looks the alarm sensors up in the entity registry by unique id, so it always lists the real entities.

## 2026.10.3 — 2026-10-07
- feat: Zeroconf discovery. A Qube heat pump on the same network appears under **Settings → Devices & services**; confirm it and choose a device name. The matcher requires the Carel vendor id and the Qube's project name in the mDNS record, like the core integration.
- feat: Entries are keyed on the controller's mDNS uuid instead of `host-port` when the heat pump answers mDNS. Existing entries switch on their next start; without mDNS (another VLAN) they keep the host-based id. The same heat pump can no longer be added twice under different addresses.
- feat: Rediscovery updates the host of an entry that uses an IP address; a host name such as `qube.local` is kept.
- feat: Reconfigure and the options host field refuse a host that is a different Qube heat pump (new `different_heat_pump` error) when the entry knows its controller uuid.

## 2026.10.2 — not released separately (included in 2026.10.3)
- feat: Adding a heat pump, reconfiguring it or changing its host now checks that the host answers Modbus and reads the Qube software-version register, instead of only checking that port 502 is open. Another device on that port is refused with a new "not a Qube heat pump" error. A register reading 0 (firmware 4.1.00) still counts as a Qube.
- chore: The host fields in the setup, reconfigure and options dialogs use a text selector.
- chore: Require python-qube-heatpump 1.17.0.

## 2026.10.1 — 2026-10-06
- fix: The device's software version now shows the version on the heat pump panel (for example 4.1.00). It is read from the controller's mDNS advertisement, because the Modbus software version register reads 0.0 on recent firmware. When mDNS is not reachable (for example across VLANs without an mDNS reflector) the register value is used as before; setup waits at most 3 s for the lookup.
- feat: The diagnostics download includes the controller's mDNS record (`mdns`): panel software version, controller firmware, project name and UUID.
- chore: Require python-qube-heatpump 1.16.0; the integration now depends on Home Assistant's `zeroconf` integration.

## 2026.10.0 — 2026-10-01
- chore: Require python-qube-heatpump 1.15.0.
- fix: When the heat pump stops answering, a poll now gives up after two Modbus requests instead of retrying every register (a silent device held a poll for about 96 s, now about 24 s), and the client reconnects on the next poll.
- fix: Setpoint writes outside the supported range (DHW 40-65 °C, heating 20-65 °C, cooling 7-25 °C) or non-numeric values are refused by the library before anything is sent; through the `write_register` service they raise the existing write error.
- fix: SG Ready mode is written to both coils in one request, so a failed write no longer leaves a half-applied mode.

## 2026.9.5 — unreleased
- fix: `binary_sensor.<label>_energy_totals_stale` now watches the controller's raw counters instead of the clamped values, so a counter that stepped back slightly and is climbing again (the clamp holding the old maximum for Home Assistant) is no longer reported as stalled.
- feat: The diagnostics download shows `raw_data`, `coordinator_data` and `monotonic_cache` side by side, plus the stale flag, so a frozen controller counter can be told apart from the clamp without guessing.

## 2026.9.4 — 2026-09-17
- fix: Device and entity identifiers are keyed on the config entry instead of `host:unit`. Changing the host (options or reconfigure) now keeps the device, its area, custom names, disabled flags and long-term statistics; previously the device was deleted and re-created. Existing installs are migrated in place on first start (config entry version 2): unique ids are rewritten, the device keeps its id, entity ids do not change. Downgrading to an older release after the migration is not supported (Home Assistant refuses to load a newer entry version).
- chore: The legacy SG Ready switch registry rows are removed during the migration instead of on every setup.

## 2026.9.3 — unreleased
Quality pass based on a full code review against the Home Assistant core integration. No new features; several long-standing bugs fixed.
- fix: Daily and monthly energy/SCOP cycles reset at **local** midnight and on the 1st (local), not at 00:00 UTC; totals restored after a restart across a cycle boundary are discarded instead of carried into the new cycle; the reset also happens when the heat pump is idle at midnight.
- fix: Virtual thermostat heat/cool mode no longer short-cycles (the deadband keeps hysteresis); heating/cooling flags only change after a successful Modbus write (failed writes are retried); `bms_summerwinter` is only written when it differs; control passes are serialised; the sensor timeout also trips when no reading ever arrived; `hvac_action` follows the real `modbus_demand` coil; the timeout binary sensor is only created when a thermostat exists; unloading an idle thermostat no longer writes `modbus_demand`.
- fix: Entities become **unavailable** when the heat pump stops answering (every register None) and recover automatically; the connection repair issue is created after 5 failed polls and always cleared on recovery or reload (it no longer offers a fix button that did nothing).
- fix: Connect and firmware-version read happen in the coordinator's setup step; an unreachable device now retries setup instead of loading with version "unknown".
- fix: `compressor_speed` keeps its 0-decimal precision; `%` sensors no longer carry the `power_factor` device class; `L/min` sensors get `volume_flow_rate`; the raw `status_code` register is no longer an enum; device and state classes are proper HA enums.
- fix: Number entity ranges per register: DHW 40-65 °C, heating 20-65 °C, **cooling 7-25 °C** (was 20-65 for all); temperature device class.
- fix: Failed writes from number, select, switch and the `write_register` service raise translated errors instead of a raw traceback; `write_register` rejects fractional coil values and unknown addresses; the SG Ready select shows *unknown* while a coil is unreadable instead of the last assumed mode.
- fix: SCOP sensors are measurements (not totals) and report *unknown* instead of 0 before 0.1 kWh has been used in the cycle or when the ratio is implausible.
- fix: Reconfigure and options flows share one host validator (TCP probe + duplicate check); reconfigure uses HA's standard success abort; the legacy `unit_id` option is no longer dropped by the options flow.
- fix: Removing the integration deletes its `.storage/qube_heatpump_monotonic_<entry_id>` file; unloading flushes a pending cache save.
- change: Status and valve sensors gain `device_class: enum` with an `options` list; error-counter sensors are `total_increasing`; the info sensor loses its count attributes; six library alias sensors (`flow_rate`, `setpoint_room_*`, `setpoint_dhw`) are disabled by default for new installs.
- change: `group` is a manifest dependency; `PARALLEL_UPDATES = 0` on all platforms; `quality_scale.yaml` now lists every rule honestly.
- chore: Sensor platform rewritten around entity descriptions and tables (1268 → ~900 lines); tariff sensor classes merged; dead code, dead fallbacks, orphan translations and icons removed; Dutch translations completed with consistent SWW/instelpunt terminology; docs corrected (15 s polling, real entity IDs, GPL-3.0 license, removal instructions, changelog backfill).
- chore: Repo hygiene: the stray copy of Home Assistant core's `pyproject.toml` replaced by this repo's own tooling config; `template_sensors.yaml` and planning documents removed; CI tests against Home Assistant 2026.9 on Python 3.14 (pinned test framework; was HA 2025.1) and runs ruff; test suite rebuilt on a stateful fake device with per-platform snapshots (324 tests, ~1,500 lines of pasted mocks and vacuous assertions removed).

## 2026.9.2 — 2026-09-16
- feat: DHW schedule visibility. `binary_sensor.<label>_dhw_schedule` (diagnostic) is on when the schedule option is enabled and carries start, end, setpoint source, fixed setpoint, window state and last start/end as attributes; `sensor.<label>_dhw_schedule_next_start` (timestamp) shows the next scheduled start. Both update when the scheduler fires.
- feat: One INFO line at setup states whether the DHW schedule is enabled, its window and its setpoint source.
- feat: `switch.<label>_dhw_schedule_enabled` (configuration) toggles the schedule option at runtime; the integration reloads to apply it.
- chore: `runtime_data.dhw_schedule` holds the scheduler state; the scheduler itself is unchanged apart from recording it.

## 2026.9.1 — 2026-09-16
- feat: Monotonic clamp now detects counter resets (library 1.14.0): a drop of more than 1 kWh that persists for 3 consecutive polls becomes the new baseline and logs "Counter reset detected"; sub-threshold jitter is still clamped.
- feat: Add `button.<label>_clear_monotonic_cache` to forget the cached maximums (memory and `.storage/qube_heatpump_monotonic_<entry_id>`).
- feat: Add diagnostic problem sensor `binary_sensor.<label>_energy_totals_stale`, on when registers 69/71 have not advanced for 15 minutes while electric power is above 300 W.
- feat: DHW schedule option "Use the controller's Modbus setpoint" (default on). The schedule no longer writes register 173 before a forced run unless this option is turned off.
- feat: `switch.<label>_tapw_timeprogram_bms_forced` exposes a `pending_request` attribute while an acknowledged turn-off is held by the controller.
- change: DHW setpoint sensor names follow the controller display: "DHW setpoint (user)" (reg 44), "DHW setpoint (time program, Linq min.)" (reg 46), "DHW setpoint (Modbus)" (reg 173, sensor and number), "Active DHW setpoint" (reg 47). Entity IDs are unchanged.
- docs: Document the ~2 h compressor hold after a cold power-on, that `modbus_roomtemp` is ignored when LinQ room control is disabled, and that the electric power/energy registers exclude standby.
- chore: Require python-qube-heatpump >= 1.14.0.

## 2026.8.1 — 2026-08-05
- fix: Virtual thermostat resumes heating after a temperature-sensor timeout; previously demand stayed off until an unrelated too-warm reading.
- fix: `write_register` and `reconfigure` services survive reloads and raise proper errors; the non-functional `data_type` field was removed. Tariff/SCOP day and month sensors no longer depend on a broken deduplication token; DNS resolution no longer runs on every poll.
- chore: Code-quality release (#31): ~1,900 lines of dead code removed, shared base entity, entity and unique IDs pinned by a snapshot test, new thermostat/DHW scheduler test coverage, diagnostics download extended. No entity ID changes.

## 2026.7.1 — 2026-07-06
- feat: Fetch all values via batched block reads (about 7 Modbus transactions per poll instead of 94; requires python-qube-heatpump >= 1.12.0). Fixes the intermittent "No response received after 3 retries" errors seen after 2026.6.2.
- fix: Transient read failures are logged once as a warning and then at debug level; a rejected block read falls back to individual register reads.

## 2026.6.2 — 2026-06-15
- fix: Show firmware version "0.00" instead of unknown when register 77 reads 0.0 (the register does not match the firmware shown on the display; reported to HR Energy).

## 2026.6.1 — 2026-06-15
- fix: Remove the unused Dutch `object_base` strings from the computed valve and status sensors; entity IDs generated by the code are English. Requires python-qube-heatpump >= 1.11.1.

## 2026.4.1 — 2026-04-13
- feat: Unify anti-legionella into `sensor.qube_status_heatpump` (#29): the status shows "Anti-legionella" while a cycle runs and overrides every state except Alarm; `binary_sensor.qube_req_antileg_1` stays as a diagnostic trigger. Requires python-qube-heatpump >= 1.9.0.
- refactor: Delegate monotonic clamping to the library.
- docs: Update the wiki with community feedback.

## 2026.3.4 — 2026-03-18
- feat: Device info shows the heat pump firmware version read from register 77 instead of the integration version; the info sensor splits `version` into `firmware_version` and `integration_version`. Requires python-qube-heatpump >= 1.6.0 (auto-reconnect with backoff).
- fix: Coordinator overrides `_async_update_data` instead of passing `update_method`.

## 2026.3.3 — 2026-03-06
- fix: Require python-qube-heatpump >= 1.5.4, which reverts the compressor speed unit from RPS back to RPM.

## 2026.3.2 — 2026-03-06
- fix: Require python-qube-heatpump >= 1.5.3 so the compressor speed is displayed as an integer.

## 2026.3.1 — 2026-03-06
- change: Scan interval 10 s → 15 s.
- fix: Apply core review feedback: remove the reserved "unknown" state from the status sensor (unmapped codes return None), rename the flow sensors to "Measured PVT flow", "Compressor start up" → "Compressor startup". Requires python-qube-heatpump >= 1.5.2.

## 2026.2.5 — 2026-02-23
- docs: Update the Dutch valve entity IDs to English in the example dashboard and the wiki.

## 2026.2.4 — 2026-02-12
- fix: Persist the monotonic-clamping cache to disk (`.storage/qube_heatpump_monotonic_<entry_id>`, saved every 5 minutes and restored before the first refresh) and keep it on the coordinator instead of a per-cycle dict, so `total_increasing` sensors no longer report a tiny decrease after a Home Assistant restart (#27).

## 2025.12.6 — 2025-12-18
- feat: Add daily SCOP sensors (total, CH, DHW) that reset each day and use thermic/electric daily totals.
- note: Daily SCOP starts as 0/unknown until new post-midnight energy deltas arrive; no historical backfill is applied.

## 2025.12.5 — 2025-12-18
- feat: Add monthly SCOP sensors (total, CH, DHW) derived from thermic/electric energy totals.
- note: SCOP sensors start at 0/unknown until new month-to-date data is collected; historical months are not backfilled.

## 2025.12.4 — 2025-12-18
- fix: Add translations for the thermic monthly energy sensors (CH/DHW).

## 2025.12.3 — 2025-12-18
- feat: Add monthly thermic energy sensors split by CV/SWW based on `generalmng_acumulatedthermic` and tariff state.

## 2025.12.2 — 2025-12-18
- fix: Align computed sensor entity IDs with the “Add hub label to entity IDs” option so the `qube_` prefix is only kept when the option (or multi-device) requires it.

## 2025.12.1 — 2025-12-17
- fix: Keep working-hours (Bedrijfsuren) sensors monotonic so transient zero reads never drop counters.
- fix: Convert BLDC EVD pump speed from RPS to RPM by scaling the Modbus value by 60.

## 2025.11.3 — 2025-11-22
- chore: Re-issue the pre-release after updating GitHub publishing credentials; no functional code changes.

## 2025.11.1 — 2025-11-01
- fix: Load translation files via the executor to avoid blocking I/O warnings in Home Assistant 2025.10+.

## 2025.10.69 — 2025-10-30
- feat: Surface an SG Ready mode select that keeps the underlying Modbus coils in sync.
- chore: Hide the legacy SG Ready coil switches by default and treat them as configuration helpers.
- docs: Update the dashboard sample and guidance to use the consolidated SG Ready control.

## 2025.10.68 — 2025-10-27
- feat: Add an options-flow selector to switch entity-friendly names between Dutch and English with automatic reload.
- feat: Apply translation-aware friendly names across computed metrics, diagnostics, and helper entities.

## 2025.10.67 — 2025-10-27
- feat: Convert the warm demand and surplus PV coils to binary sensors so they surface as read-only status indicators with new naming.
- fix: Drop the obsolete heat/cool demand inversion switch and allow binary sensors to read from coils/registers for broader Modbus compatibility.

## 2025.10.66 — 2025-10-26
- fix: Clamp total_increasing sensors so multi-device setups never report a lower reading due to rounding jitter.

## 2025.10.65 — 2025-10-22
- fix: Copy the incoming service data before validation to avoid ReadOnlyDict errors in the write_register service.

## 2025.10.64 — 2025-10-22
- fix: Ensure the write_register service handles validated data by copying the schema output before use.

## 2025.10.63 — 2025-10-22
- feat: Expose a write_register service to set holding registers (uint16/int16/float32) directly via Home Assistant.
- feat: Add generic register write helper in the hub so future switches/services can reuse it.

## 2025.10.62 — 2025-10-22
- fix: Remove the Modbus tapwater trigger switch and treat its register as a standard sensor so it behaves like other DHW setpoint readings.
- docs: Drop the switch from the dashboard example controls.

## 2025.10.61 — 2025-10-22
- fix: Treat the Modbus tapwater trigger register as float32 and encode/decode 32-bit values when toggling from Home Assistant.

## 2025.10.60 — 2025-10-22
- feat: Allow Modbus switches backed by holding registers (register write/read) and map tapwater trigger to the new register.
- fix: Treat switch register reads as booleans with fallback addressing, so register-backed controls stay in sync.

## 2025.10.59 — 2025-10-22
- feat: Expose Modbus demand/tapwater coils (addresses 67 and 173) as switches and surface them in the dashboard sample.
- fix: Increase the Linq room temperature sensor precision to 0.1 °C for clearer readings.

## 2025.10.58 — 2025-10-22
- feat: Surface `binary_sensor.qube_alarm_sensors` so dashboards can react to alarm status without group entity limitations.
- docs: Update the example dashboard visibility conditions to use the new helper sensor.

## 2025.10.57 — 2025-10-22
- fix: Ensure the alarm helper group uses supported service fields and initialise the group integration before creation.

## 2025.10.56 — 2025-10-22
- feat: Auto-create a helper group that aggregates all Qube alarm binary sensors for dashboard filtering.
- docs: Expand the example dashboard with a system snapshot picture card and refreshed image asset.

## 2025.10.55 — 2025-10-21
- fix: Remove the manual tariff select entity and rely on automation-driven tracking while keeping diagnostics accurate.

## 2025.10.54 — 2025-10-21
- fix: Restore CV/SWW monthly energy sensors when Home Assistant no longer exposes `last_reset` on saved states.

## 2025.10.53 — 2025-10-21
- fix: Link the integration UI and manifest to the new wiki and tighten diagnostic sensor counting.
- docs: Add internal guidance covering the wiki link to AGENTS.md.

## 2025.10.52 — 2025-10-21
- docs: Refresh the README with a concise overview and move deep-dive material into a structured wiki.
- docs: Document computed sensors, diagnostics tooling, multi-hub behaviour, and error handling in the repository wiki.

## 2025.10.51 — 2025-10-21
- fix: Keep diagnostics sensor totals accurate and provide a tariff select so CV/SWW energy stays available.
- test: Exercise the tariff tracker, select entity, and ensure computed sensors remain counted site-wide.

## 2025.10.50 — 2025-10-21
- feat: Default additional hub setups to an empty host field and expose full entity counts in diagnostics.
- test: Cover host default behaviour and ensure computed sensors contribute to the diagnostic tallies.

## 2025.10.49 — 2025-10-21
- feat: Track CV vs. SWW consumption with dedicated tariff sensors and rename energy entities for clarity.
- test: Validate tariff splitting alongside the standby integration logic.

## 2025.10.48 — 2025-10-20
- feat: Provide native sensors for standby power, integrated standby energy, and a combined total energy including standby usage.
- test: Cover label-aware identifiers and energy integration maths for the new computed sensors.

## 2025.10.47 — 2025-10-20
- fix: Keep the hub-label helper guidance visible by folding it into the dialog description while preserving checkbox alignment.
- test: Confirm the streamlined options flow passes without helper selector rows.

## 2025.10.46 — 2025-10-20
- fix: Render the hub-label helper text as a separate row beneath the checkbox for clearer alignment in the options form.
- test: Keep options flow coverage passing with the new selector field.

## 2025.10.45 — 2025-10-20
- fix: Keep the “Add hub label to entity IDs” option in sync with automatic label suffixing in multi-device setups.
- chore: Nudge the options helper copy onto its own line for clearer checkbox alignment.
- test: Extend multi-hub coverage to assert option state updates.

## 2025.10.44 — 2025-10-20
- chore: Reformat the options dialog description to separate guidance from the current IP for readability.

## 2025.10.43 — 2025-10-13
- fix: Ensure all hubs gain label-suffixed entity IDs automatically once multiple devices are configured.
- fix: Simplify the options dialog by dropping the unused unit ID field and clarifying that the hub label toggle targets entity IDs.
- test: Cover multi-hub label enforcement and the streamlined options flow.

## 2025.10.42 — 2025-10-13
- fix: Increase precision for plant setpoint and total energy Modbus sensors for finer readings.

## 2025.10.41 — 2025-10-13
- fix: Shorten total energy sensor names to remove redundant \"in kWh\" suffix.

## 2025.10.40 — 2025-10-13
- feat: Expose the LINQ room temperature sensor (register 75) from the Modbus map.
- test: Ensure setup registers the new room temperature sensor definition.

## 2025.10.39 — 2025-10-13
- fix: Keep friendly names free of hub labels while still letting the options toggle control label suffixes for entity IDs.
- fix: Only append label suffixes to entity IDs when the “Add hub label” option is enabled.
- test: Add coverage for naming rules across sensors, switches, and buttons.

## 2025.10.38 — 2025-10-13
- fix: Clarify the options flow connection error message to guide IP troubleshooting.

## 2025.10.37 — 2025-10-13
- fix: Remove stale hub devices when the host changes so no phantom entries remain.

## 2025.10.36 — 2025-10-13
- feat: Show the resolved IP in the options dialog and allow updating the host with live connectivity checks.
- fix: Reject option updates that would duplicate an existing hub IP or fail to connect to the device.
- test: Cover config and options flows for duplicate IP detection and host updates.

## 2025.10.35 — 2025-10-13
- fix: Prevent adding duplicate hubs when the host resolves to an IP address already in use.
- fix: Surface a clear error during config and reconfigure flows when a duplicate IP is detected.
- test: Add config flow coverage for duplicate host/IP validation.

## 2025.10.34 — 2025-10-13
- feat: Add a diagnostic “Qube IP address” sensor so the resolved Modbus host address is visible on the device page.
- fix: Refresh hostname resolution on each coordinator update to keep the IP sensor current.

## 2025.10.33 — 2025-10-13
- feat: Expose the resolved heat pump IP address in the diagnostics sensor to help verify hostname resolution.
- chore: Set `asyncio_default_fixture_loop_scope` for pytest to avoid deprecation warnings during tests.

## 2025.10.32 — 2025-10-10
- fix: Stop marking enum-based status sensors as measurement state class to satisfy Home Assistant validation.
- fix: Read the integration manifest version via Home Assistant integration APIs to avoid blocking file I/O during setup.

## 2025.10.21 — 2025-10-05
- fix: Match registry entries back to Modbus definitions, falling back to friendly names only for lookups while still slugs based on the Modbus unique_id.

## 2025.10.20 — 2025-10-05
- fix: Wait for recorder statistics to be cleared during entity recreation so renames can proceed without collisions.

## 2025.10.19 — 2025-10-05
- fix: Wait for recorder statistics to be cleared during entity recreation so renames can proceed without collisions.

## 2025.10.18 — 2025-10-05
- fix: Clear conflicting statistics IDs during entity recreation and drop the last vendor-name references so regenerated entity_ids reliably use the Modbus unique IDs.

## 2025.10.17 — 2025-10-05
- fix: Add detailed logging to the entity recreation service and resolve Modbus-unique-id lookups case-insensitively to ensure preview/apply slugs use the expected identifiers.

## 2025.10.16 — 2025-10-05
- fix: Recreate entities now always slug from the Modbus unique_id (case-insensitive lookup) and we removed the vendor-name option from the Configure flow.

## 2025.10.15 — 2025-10-05
- fix: Remove the vendor-name toggle from the options flow and keep recreated entity_ids aligned with Modbus unique_ids by default.

## 2025.10.14 — 2025-10-05
- fix: Ensure entity recreation always slugs from Modbus unique IDs, avoiding a fallback to friendly names.

## 2025.10.13 — 2025-10-05
- fix: Recreate entity IDs now bases entity_id slugs directly on the Modbus unique_ids (optionally suffixed with the hub label), keeping names aligned with vendor documentation.

## 2025.10.12 — 2025-10-05
- fix: Recreate entity IDs service now restores vendor-based entity IDs (with optional hub suffix) instead of using friendly names.

## 2025.10.11 — 2025-10-05
- fix: Drop hub labels from unique_ids when a single heat pump exists, migrate existing entities to host/unit-based IDs, and keep label suffixes only when explicitly enabled or required.

## 2025.10.10 — 2025-10-05
- fix: Drop hub labels from unique_ids when a single heat pump exists, migrate existing entities to host/unit-based IDs, and keep label suffixes only when explicitly enabled or required.

## 2025.10.9 — 2025-10-05
- feat: Refine the options form with clearer descriptions, a text input for the heat pump ID, and guidance on vendor-name and label suffix behaviour.

## 2025.10.8 — 2025-10-05
- fix: Clear statistics via the Recorder task queue to avoid thread-safety errors when dropping legacy enum data.

## 2025.10.7 — 2025-10-05
- feat: Expand the options flow with Modbus unit ID and vendor-name toggles so the integration exposes a Configure cog in the UI.

## 2025.10.6 — 2025-10-05
- fix: Make Recorder cleanup optional by importing it lazily to avoid setup errors when Recorder internals differ.

## 2025.10.5 — 2025-10-05
- fix: Declare Recorder as an `after_dependency` to satisfy hassfest validation when clearing statistics.

## 2025.10.4 — 2025-10-05
- fix: Auto-clear long-term statistics for enum sensors when the state class is removed to avoid Recorder warnings.

## 2025.10.3 — 2025-10-05
- fix: Skip assigning a `state_class` on enum sensors to satisfy Home Assistant validation.

## 2025.10.2 — 2025-10-05
- fix: Replace deprecated `async_add_job` usage in the diagnostics sensor and cache the integration version asynchronously.

## 2025.10.1 — 2025-10-05
- fix: Align the computed status sensors with the label-aware naming logic so multi-hub setups get the hub suffix when enabled.

## 2025.10.0 — 2025-10-02
- fix: Offload YAML, translation, and manifest reads to the executor and reuse the cached version to avoid blocking calls in async handlers.

## 2025.9.76 — 2025-09-16
- cleanup: Remove legacy Qube info button that posted notifications; keep the diagnostic Qube info sensor instead.

## 2025.9.75 — 2025-09-16
- feat: Add a diagnostic Qube info sensor per device; clicking it opens the more-info dialog with version, host, label, unit, error counters, and entity counts.

## 2025.9.74 — 2025-09-16
- change: Remove the device-level "Migrate IDs" button per request.
- fix: Qube info now falls back to reading manifest.json to display the actual version when integration loader does not expose it.

## 2025.9.73 — 2025-09-16
- fix: Include `enforce_label_suffix` and `label` in migrate_registry service schema; Qube info now resolves version via loaded or integration manifest.

## 2025.9.72 — 2025-09-16
- feat: Add device-level "Migrate IDs" button to enforce label suffix on entity IDs via the existing migration service.
- feat: Enhance Qube info content with integration version and recent error counters (connect/read).

## 2025.9.71 — 2025-09-16
- change: Remove Unit ID number entity per request; keep Reload and Qube info buttons.
- feat: Mark Reload as config and Qube info as diagnostic so they appear prominently on the device page.

## 2025.9.70 — 2025-09-16
- feat: Add device-level "Qube info" button (creates a persistent notification with hub details).
- feat: Add reconfigure flow (host/port) and `reconfigure` service to trigger it (modal appears if supported by HA frontend).

## 2025.9.69 — 2025-09-16
- change: Remove options flow and related services; provide per‑device configuration entities instead.
- feat: Add number entity to adjust Unit/Slave ID live; add button to reload the entry from the device page.

## 2025.9.67 — 2025-09-16
- fix: Always use label suffix (e.g., `vendor_id_qube2`) for adopting legacy unique_ids; never use host/IP.
- fix: Repairs issue only created if legacy unique_ids are active in the registry; marked non‑fixable to avoid broken Fix button; auto‑cleared when no legacy IDs present.
- fix: Migration service uses provided label (not YAML data) when enforcing suffix.

## 2025.9.66 — 2025-09-16
- revert: Remove device `configuration_url` again per request (tile cog was not useful). Use `set_options` service to update options reliably while we analyze HA UI Configure behavior.

## 2025.9.65 — 2025-09-16
- feat: Add `set_options` service to update options (unit_id, label, vendor-name display, show label in names) and auto-reload; improve debug for `open_options`.

## 2025.9.64 — 2025-09-16
- fix: Register `open_options` with a simple schema (no entity/device/area required) so it can be called from Developer Tools directly.

## 2025.9.63 — 2025-09-16
- feat: Re-add device configuration_url using the instance base URL (via `get_url(hass)`) so a valid Configure link appears on device pages.

## 2025.9.62 — 2025-09-16
- fix: Remove invalid `configuration_url` (must be an http/https URL) to prevent entity setup errors and restore sensor updates.

## 2025.9.61 — 2025-09-16
- feat: Add service `open_options` to start the options flow programmatically; add `configuration_url` on devices to provide a Configure link on the device page.

## 2025.9.60 — 2025-09-16
- fix: Expose `async_get_options_flow` at module import (re-export from `config_flow`) to ensure HA detects the Configure hook without lazy import.

## 2025.9.59 — 2025-09-16
- fix: Make hub.close robust to sync/async implementations (avoid TypeError on unload when client is None or `close()` is synchronous).

## 2025.9.58 — 2025-09-16
- fix: Add `async_get_options_flow` hook in `__init__` and debug log when invoked to ensure the Configure button is registered by HA.

## 2025.9.57 — 2025-09-16
- chore: Add debug logs in options flow (init and step) to verify handler invocation and submitted options.

## 2025.9.56 — 2025-09-16
- fix: Align with common core integrations (ESPHome style) by exposing options flow from `config_flow` only and subclassing `OptionsFlow` with an explicit `config_entry`.

## 2025.9.55 — 2025-09-16
- fix: Use `OptionsFlowWithConfigEntry` and `config_entry` attribute per latest HA docs to ensure options flow reliability.

## 2025.9.54 — 2025-09-16
- fix: Restore `async_get_options_flow` in `__init__` to register the Options button (imports the handler from `config_flow`).

## 2025.9.53 — 2025-09-16
- fix: Ensure Options Flow is exposed via `config_flow` only so the Configure button appears.

## 2025.9.51 — 2025-09-16
- feat: Do not include hub label in friendly names by default; add option “Show hub label in entity names”. Entity IDs continue to include the label for uniqueness.

## 2025.9.50 — 2025-09-16
- fix: Do not await `async_update_entry` (synchronous API) when persisting the auto‑assigned hub label during setup.

## 2025.9.49 — 2025-09-16
- feat: Always include hub label in entity names and entity_ids; persist per‑entry label and allow editing in Options.
- feat: Migration service/Repairs flow supports enforcing label suffix on entity_ids.

## 2025.9.48 — 2025-09-16
- feat: Add Repairs flow for entity registry migration (invokes `migrate_registry`); create fixable issue when legacy suffixed unique_ids are detected.

## 2025.9.47 — 2025-09-16
- feat: Add connection backoff and per‑read timeouts; throttle repeated read warnings per cycle.
- feat: Options Flow applies `unit_id` live; reload only when display mode changes.
- feat: Add diagnostics endpoint exporting redacted hub metadata and entity sample.
- docs: Document diagnostics, multi‑hub labels, naming behavior, and error handling.

## 2025.9.46 — 2025-09-16
- feat: Short hub labels (qube1/qube2/...) for multi‑hub setups; device names show the label.
- feat: Entity_id conflict fallback uses short label instead of IP/unit for readability.
- fix: Unique_id adoption checks that base UID belongs to this entry; otherwise prefers legacy UID to avoid cross‑entry collisions.

## 2025.9.45 — 2025-09-16
- fix(yaml): set address 61 (`GeneralMng_EletricPwr`) to `device_class: power`, `unit_of_measurement: W`, and `state_class: measurement`; address 63 (`GeneralMng_TotalThermic_computed`) is already set to power/W/measurement.

## 2025.9.44 — 2025-09-16
- chore(yaml): set a distinct vendor unique_id for sensor at address 46 (`TapW_TimeProgram_DHWS_prog`) to avoid collisions with address 44.

## 2025.9.43 — 2025-09-16
- fix(yaml): revert `GeneralMng_EletricPwr` (addr 61) to energy semantics: `device_class: energy`, `unit_of_measurement: kWh`, `state_class: total` per user validation.

## 2025.9.42 — 2025-09-16
- fix(yaml): update sensor at address 61 (`GeneralMng_EletricPwr`) to `device_class: power`, `unit_of_measurement: W`, and `state_class: measurement`.

## 2025.9.41 — 2025-09-16
- chore: Add `services.yaml` and service schema for `migrate_registry` to satisfy Hassfest validation.

## 2025.9.40 — 2025-09-16
- feat: Adopt legacy suffixed unique_ids from the registry when present to avoid creating duplicates; prefer vendor-only otherwise.
- feat: Add a maintenance service `qube_heatpump.migrate_registry` with `dry_run` and `prefer_vendor_only` to rename entity_ids and update unique_ids where safe.

## 2025.9.39 — 2025-09-16
- fix: Prevent duplicate unique_id collisions within a single hub by de-duplicating vendor IDs per platform during load (suffix with `<host>_<unit>` only when needed). This avoids the platform ignoring entities when two entries share the same vendor ID in YAML (e.g., addresses 44 and 46).

## 2025.9.38 — 2025-09-16
- fix: Suggest vendor-only entity_ids (no IP/unit) on first create; keep conflict fallback logic.
- feat: Set `suggested_display_precision` from YAML `precision` so kWh totals (precision 0) render without decimals.

## 2025.9.37 — 2025-09-16
- fix: Build entity unique_ids from vendor IDs without host+unit by default; add host+unit only when a conflict exists in the registry. Avoids unnecessary suffixes for single‑hub setups and reduces duplicate‑UID errors.

## 2025.9.36 — 2025-09-16
- fix: When `precision: 0`, return integer values (not floats) after rounding so kWh totals render without decimals in the UI.

## 2025.9.35 — 2025-09-16
- feat: Make host+unit prefix optional for entity_ids — try vendor-only first, fall back to `<vendor>_<host>_<unit>` only if there’s a conflict.

## 2025.9.34 — 2025-09-16
- feat: Actively align entity_id with vendor unique_id by updating the registry on first add (uses `<vendor_id>_<host>_<unit>`). Display names remain from YAML/translations.

## 2025.9.33 — 2025-09-16
- fix: Dataclass field order in `EntityDef` (place non-default fields before default). Resolves setup error on Python 3.13.

## 2025.9.32 — 2025-09-16
- feat: Suggest entity_ids based on vendor unique_id (lowercased) with host+unit prefix via `suggested_object_id`; display names remain from YAML or translations.

## 2025.9.31 — 2025-09-16
- fix(yaml): update energy total sensors (addresses 69 and 71) to `state_class: total_increasing` with `device_class: energy` and `unit_of_measurement: kWh`.

## 2025.9.30 — 2025-09-16
- feat: Keep friendly YAML names for display by default; base unique_ids on vendor IDs (lowercased) and namespace with `<host>_<unit>` for multi‑hub.
- feat(options): Add toggle "Use vendor names for display"; reloading entry applies display mode.
- feat(i18n): Add entity name translations (en/nl) resolved by vendor ID; defaults to English.
- fix: Automatically lowercase vendor `unique_id` values from YAML on load (no manual edits required).

## 2025.9.29 — 2025-09-16
- feat: Add per-entity `min_value` clamp in hub; configured `Gemeten Flow` with `min_value: 0` to report 0 instead of slight negative values when idle.

## 2025.9.28 — 2025-09-16
- fix: Avoid sensor collisions across multiple hubs by namespacing YAML-defined sensor unique_ids with `<host>_<unit>`.
  - Note: sensors may re-register with new unique_ids; clean up old registry entries if duplicates appear.

## 2025.9.27 — 2025-09-16
- revert: Remove vendor/original name attribute exposure and extra metadata on entities, restoring the prior entity model.

## 2025.9.26 — 2025-09-16
- feat: Preserve vendor/original names alongside friendly names; expose `vendor_name` and addressing metadata as entity attributes for sensors, binary_sensors and switches.

## 2025.9.25 — 2025-09-16
- fix: Support multiple hubs/devices in parallel by including host+unit in entity unique_ids and device identifiers to prevent collisions.
  - Note: existing entities may re-register with new unique_ids; if duplicates appear in the registry, remove the older entries once verified.

## 2025.9.24 — 2025-09-16
- feat: Add computed/template sensors (status, driewegklep DHW/CV, vierwegklep heat/cool) with automatic source detection independent of entity_id suffixes.
- docs/chore: Relocate `modbus_probe.py` into integration directory and update README usage.
- fix: Ensure Options/Configure is visible by exposing options flow in `__init__`.

## 2025.9.23 — 2025-09-16
- feat: Expose Options Flow in `__init__` so Configure/Options appears in UI.
- chore: Move `modbus_probe.py` into integration directory for visibility.
- docs: Update README with probe usage and tips.

## 2025.9.22 — 2025-09-16
- feat: Add Options Flow to set Modbus Unit/Slave ID with restart-less apply; includes translations and live coordinator refresh.

## 2025.9.21 — 2025-09-16
- fix: Align hub Modbus calls with the probe script by trying `slave` then `unit` kwargs (and fallback) for maximum pymodbus 3.x compatibility.

## 2025.9.20 — 2025-09-16
- chore: Add `scripts/modbus_probe.py` to test Modbus/TCP reads from the HA terminal (helps diagnose addressing/endianness and connectivity).

## 2025.9.19 — 2025-09-15
- fix: Support both `slave` and `unit` kwargs across `pymodbus` versions via runtime signature detection.
- fix: Improve connection checks and error logging for easier diagnostics.
- feat: Add 1-based addressing fallback (retry `address-1`) when a register read fails.

## 2025.9.18 — 2025-09-15
- fix: Restore working config flow by relaxing dependency to `pymodbus>=3.9.0,<4` (compatible with Python 3.13) so HA can install requirements during flow.

## 2025.9.17 — 2025-09-15
- fix: Correct pymodbus calls to use `slave=` kwarg for reads/writes; add `isError()` checks and logging to diagnose read failures.
- chore: Restore `pymodbus==3.6.6` manifest requirement to ensure dependency availability in HA.

## 2025.9.16 — 2025-09-15
- fix: Sensors no longer show Unknown by passing correct Modbus `unit_id` on all reads/writes (default 1; configurable via YAML).
- refactor: Strip leading "WP-Qube"/"WP Qube" prefix from entity names for clarity.

## 2025.9.15 — 2025-09-15
- fix: Resolve setup error by avoiding `pymodbus.payload` import and manually decoding Modbus registers (big‑endian). Prevents `ModuleNotFoundError` on certain pymodbus versions.

## 2025.9.14 — 2025-09-14
- chore: Bump version to calendar date for config flow simplification and connectivity validation.

## 2025.9.3 — 2025-09-12
- fix: Address config flow error by lazy‑importing the hub in `__init__.py` so the flow loads before optional deps are installed.
- chore: Add `pymodbus==3.6.6` to `manifest.json` requirements.

## 2025.9.2 — 2025-09-12
- updated domain from wp_qube to qube_heatpump to align with Home Assistant brand

## 2025.9.1 — 2025-09-10
- feat: Load entities from `modbus.yaml` and override host/port from the config flow (no hardcoded IP).
- fix: Align integration domain to `wp_qube` to match directory and code constant.
- chore: Declare `config_flow: true` in `manifest.json`.
- docs: Add HACS installation instructions to `README.md` and note about YAML host override.
- docs: Add GitHub release template at `.github/release_template.md`.
- chore: Enable HACS README rendering via `hacs.json`.
- chore: Bump version to `2025.9.1`.

## 2025.9.0 — 2025-09-09
- feat: Initial public version of the WP Qube Heatpump integration.
- feat: Basic Modbus/TCP hub, sensors, binary_sensors, and switches.
- docs: Initial documentation.
