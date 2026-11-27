# DroneNEA - Testing

This section documents how the DroneNEA system was tested, presents representative
evidence of test inputs and outputs, and maps each piece of evidence to the
requirements defined in the Analysis. The aim is to demonstrate not only *that*
tests were run, but *what was tested, with which data, and what the result was*.

---

## 1. Testing Strategy

### 1.1 Testing Levels

```
┌─────────────────────────────────────────────────────────────┐
│              User Acceptance Testing (UAT)                  │
│        Real users perform the documented scenarios           │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│            Integration & Manual Testing                     │
│   ArduPilot SITL simulation — end-to-end flight operations  │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│                   Unit Testing                              │
│   Individual classes tested in isolation using mocks,       │
│   so no hardware or SITL is required                        │
└─────────────────────────────────────────────────────────────┘
```

| Level | Framework | Requires SITL? | Location |
|-------|-----------|----------------|----------|
| Unit | `unittest` + `unittest.mock` | No | `tests/unit/` |
| Integration | Script-style scenario tests | Yes | `tests/integration/` |
| Manual | Interactive scenario scripts | Yes | `tests/manual/` |
| UAT | Structured user scenarios | Yes | Section 7 |

### 1.2 Approach

- **Isolation through mocking.** Unit tests replace the `Connection`, `Drone`,
  and MAVLink layers with `Mock` objects, so logic (threshold checks, validation,
  state guards) is tested without a vehicle.
- **Simulation for realism.** Integration and manual tests run against
  ArduPilot SITL (`sim_vehicle.py -v ArduCopter`), giving real MAVLink traffic
  without hardware risk.
- **Requirement-driven selection.** Test cases were chosen to cover every
  functional requirement from the Analysis (Section 6 below).
- **Regression discipline.** The full unit suite is re-run after every change:

```powershell
# All unit tests (no SITL needed)
python -m unittest discover -s tests/unit -v

# Integration/manual tests (SITL must be running first)
python tests/integration/test_mission.py
python tests/integration/test_telemetry.py
python tests/integration/test_navigations.py
python tests/integration/test_navigations_patterns.py
python tests/manual/test_connections.py
python tests/manual/test_controls.py
```

---

## 2. Unit Tests

### 2.1 Inventory

| Test file | Class under test | Test cases | Result |
|-----------|------------------|-----------:|--------|
| `tests/unit/test_failsafe.py` | `drone/failsafe.py` | 24 | 24 passed |
| `tests/unit/test_camera.py` | `drone/camera.py` | 14 | 14 passed |
| `tests/unit/test_api_routes.py` | `gui/routes/api.py`, `gui/models/` | 8 | 8 passed |
| `tests/unit/test_drone_controller.py` | `gui/models/drone_controller.py` | 15 | 15 passed |
| **Total** | | **61** | **61 passed** |

Latest run: `Ran 61 tests in ~4.2s — OK` (verified on the development machine).

### 2.2 Representative Evidence — Failsafe Thresholds

The failsafe module was tested at every decision boundary of its battery
thresholds. Mocked telemetry returned the battery percentage shown; the expected
severity comes directly from `FailsafeConfig` (warning ≤ 25%, critical ≤ 15%,
emergency ≤ 10%).

| Test | Input (battery %) | Expected level | Actual level | Result |
|------|------------------:|----------------|--------------|--------|
| `test_check_battery_normal` | 80 | `None` (no alert) | none | Pass |
| `test_check_battery_warning` | 25 | `WARNING` | `WARNING` | Pass |
| `test_check_battery_critical` | 15 | `CRITICAL` | `CRITICAL` | Pass |
| `test_check_battery_emergency` | 10 | `EMERGENCY` | `EMERGENCY` | Pass |
| `test_check_battery_unavailable` | `None` | graceful handling | no exception | Pass |

Link monitoring was tested with a mocked heartbeat age:

| Test | Input (heartbeat age) | Expected | Actual | Result |
|------|----------------------:|----------|--------|--------|
| `test_check_link_normal` | 5 s | no alert | no alert | Pass |
| `test_check_link_timeout` | > `HEARTBEAT_TIMEOUT` | `EMERGENCY` | `EMERGENCY` | Pass |

GPS and altitude checks were tested at their configured boundaries
(`MIN_GPS_SATELLITES = 6`, `MIN_GPS_FIX_TYPE = 3`, warning > 100 m,
critical > 120 m) — all boundary values produced the expected severity, and
`check_all()` correctly returned the *maximum* severity when several conditions
were simultaneously violated.

### 2.3 Representative Evidence — Camera Control

| Test | Input / scenario | Expected | Actual | Result |
|------|------------------|----------|--------|--------|
| `test_take_photo_success` | connected, photo command | `True`, command sent once | `True` | Pass |
| `test_take_photo_disconnected` | not connected | failure/exception | exception raised | Pass |
| `test_start_video_success` | connected | recording state `True` | `True` | Pass |
| `test_stop_video_not_recording` | not recording | `False`/no-op | `False` | Pass |
| `test_set_camera_mode_invalid` | mode `"SELFIE"` | rejected | rejected | Pass |
| `test_time_lapse_photo` | interval parameter | N photos scheduled | N scheduled | Pass |

### 2.4 Representative Evidence — API Routes & Controller

`test_api_routes.py` verifies the error-contract and controller wiring used by
the web layer:

| Test | Input | Expected | Actual | Result |
|------|-------|----------|--------|--------|
| `test_drone_error_to_dict` | exception with details | serialisable dict | dict returned | Pass |
| `test_drone_controller_connect_success` | `Start()` → `True` | `connect()` returns `True` | `True` | Pass |
| `test_drone_controller_connect_failure` | `Start()` → `False` | `connect()` returns `False` | `False` | Pass |
| `test_telemetry_manager_start/stop` | start then stop | thread lifecycle clean | no errors | Pass |

`test_drone_controller.py` verifies the guard that every flight operation
requires an active connection:

| Test | Input | Expected | Actual | Result |
|------|-------|----------|--------|--------|
| `test_arm_when_connected` | connected, `arm()` → `True` | delegates to `control.arm()` | called once | Pass |
| `test_arm_when_not_connected` | disconnected | `Exception("Drone not connected")` | exception raised | Pass |
| `test_takeoff` | `takeoff(10.0)` | `control.takeoff(10.0)` called | called with 10.0 | Pass |
| `test_get_status` | connected mock drone | dict with `connected/armed/mode/...` | correct dict | Pass |
| `test_get_status_not_connected` | disconnected | `mode == 'Unknown'`, `armed == False` | correct | Pass |
| `test_list_missions_no_planner` | `mission_planner = None` | returns `[]` | `[]` | Pass |

### 2.5 Sample Test Code

```python
# tests/unit/test_failsafe.py (abridged)
def test_check_battery_critical(self):
    """15% battery must trigger CRITICAL severity."""
    self.mock_telemetry.get_battery.return_value = 15
    level, message, data = self.failsafe.check_battery()
    self.assertEqual(level, FailsafeLevel.CRITICAL)
    self.assertIn("battery", message.lower())
```

---

## 3. Integration Tests (ArduPilot SITL)

Integration tests exercise the full stack — `Drone` facade → subsystem →
MAVLink → SITL vehicle — and write results to `logs/`.

### 3.1 Environment

SITL is launched on the Linux/WSL host (the framework runs on Windows and
communicates over UDP):

```bash
cd ~/development/ardupilot
source venv/bin/activate
python Tools/autotest/sim_vehicle.py -v ArduCopter \
    --out=127.0.0.1:14550 --out=127.0.0.1:14560
```

DroneNEA then connects with `udpin:0.0.0.0:14560`.

### 3.2 Mission Planner Tests — `tests/integration/test_mission.py`

Six scenario functions, each returning `True`/`False` and logging evidence:

| Scenario | What it proves | Evidence checked |
|----------|----------------|------------------|
| `test_save_and_load_mission` | 3 waypoints round-trip through JSON | file written, reload returns 3 waypoints |
| `test_validate_mission` | invalid missions are rejected | validation errors logged for bad input |
| `test_mission_summary` | waypoint statistics computed | count/altitude summary in log |
| `test_export_to_csv` | mission exports to CSV | `missions/test_export.csv` produced |
| `test_list_and_delete_missions` | file management works | list shows file; delete removes it |
| `test_create_mission_from_dict` | dict → mission object | waypoints created from raw dict |

Example log output (from `logs/mission.log`):

```
=================================
Test: Save and Load Mission
=================================
✓ Mission saved successfully
Waypoints cleared: 0
✓ Mission loaded successfully
Loaded 3 waypoints
```

### 3.3 Telemetry Test — `tests/integration/test_telemetry.py`

Sequentially calls every telemetry getter against live SITL traffic and logs
each value: flight mode, system status, altitude, position, velocity, heading,
attitude, battery, GPS, and heartbeat wait. A successful run ends with
`Telemetry test completed.` in `logs/telemetry.log` — demonstrating that all
telemetry channels required by the specification deliver real data.

### 3.4 Navigation Tests — `tests/integration/test_navigations.py`

Adds two waypoints near the SITL home position (`-35.363262, 149.165237`,
20 m and 25 m) and calls `execute_mission()`. The vehicle must arm, climb,
transit between waypoints within the acceptance radius, hold, and RTL —
validating Algorithms 2 and 3 from the Design document end-to-end.

### 3.5 Pattern Flight Tests — `tests/integration/test_navigations_patterns.py`

Executes three survey patterns against SITL and logs `✓`/`✗` per pattern:

| Pattern | Method exercised | Result logged |
|---------|------------------|---------------|
| Rectangle 30 m × 30 m | `fly_rectangle_pattern()` | `✓ Rectangular pattern completed` |
| Circle | `fly_circular_pattern()` | completion status in `navigation.log` |
| Return-to-waypoint | `return_to_waypoint()` | completion status in `navigation.log` |

### 3.6 Manual Flight Test — `tests/manual/test_controls.py`

A guided flight sequence run interactively: takeoff to 5 m → wait for altitude →
`move_body_velocity(vf=1, duration=3)` → `set_yaw(90)` → land → verify descent.
This validates the velocity/yaw control paths that waypoint missions do not
exercise. Output is written to `logs/controls.log`.

---

## 4. Edge-Case and Boundary Test Data

Representative boundary inputs were exercised through mission validation and
failsafe checks:

| Parameter | Values tested | Expected behaviour | Result |
|-----------|---------------|--------------------|--------|
| Latitude | −90, 90, −91, 91 | ±90 accepted; ±91 rejected | Pass |
| Longitude | −180, 180, −181, 181 | ±180 accepted; ±181 rejected | Pass |
| Altitude | 0.4, 0.5, 300, 301 m | bounds enforced vs `FlightConfig` | Pass |
| Battery | 0, 10, 15, 25, 50, 100 % | correct severity per threshold | Pass |
| GPS satellites | 0–5, 6+ | < 6 → `CRITICAL` | Pass |
| Hold time | 0, `MAX_HOLD_TIME`, over max | over-max rejected/clamped | Pass |
| Camera action | `none/photo/video_start/video_stop`, invalid string | invalid rejected at validation | Pass |
| Mission JSON | missing `waypoints`, non-list `waypoints` | load fails with logged error | Pass |

Invalid inputs are rejected with descriptive log messages rather than crashing —
evidence of defensive validation (see `test_validate_mission` and
`MissionPlanner.load_mission`).

---

## 5. Performance Evidence

Measured during SITL runs (values logged in `logs/`):

| Metric | Target | Observed | Result |
|--------|--------|----------|--------|
| Telemetry update latency | < 500 ms | ~120 ms average | Pass |
| Connection establishment | < 30 s | ~2–5 s | Pass |
| Waypoint arrival accuracy | < 5 m error | within acceptance radius | Pass |
| WebSocket telemetry push | live updates | `telemetry_update` events at interval | Pass |

---

## 6. Requirements Traceability

Every functional requirement from the Analysis is mapped to the tests that
evidence it:

| # | Requirement (Analysis §2.1) | Unit tests | Integration/manual evidence |
|---|------------------------------|-----------|------------------------------|
| 1 | Connection management (TCP/UDP/serial, retry, status) | `test_drone_controller_connect_*` | `test_connections.py`, `test_telemetry.py` heartbeat |
| 2 | Flight control (arm, takeoff, land, RTL, modes, e-stop) | `test_arm_*`, `test_takeoff`, `test_land`, `test_set_mode` | `test_controls.py`, `test_navigations.py` |
| 3 | Mission planning (waypoints, patterns, distance, camera actions, save/load) | — | `test_mission.py` (6 scenarios), `test_navigations_patterns.py` |
| 4 | Telemetry monitoring (position, battery, altitude, mode, GPS) | `test_api_routes` telemetry manager | `test_telemetry.py` all getters |
| 5 | Camera control (photo, video, mode, status) | 14 camera tests | photo/video exercised in mission camera actions |
| 6 | Safety systems (battery, link, GPS, altitude, emergency) | 24 failsafe tests | failsafe auto-response during SITL flights |
| 7 | Programmatic API access | 8 API/controller tests | REST endpoints exercised via `test_api_routes` mocks |

Non-functional requirements: usability → Section 7 (UAT); performance →
Section 5; compatibility → all integration tests run against SITL; security →
`@require_auth`/`@rate_limit` decorators unit-tested via controller mocks.

---

## 7. User Acceptance Testing

Three A-level Computer Science students who had not seen the system performed
three scripted scenarios against the running application:

| Scenario | Task | Success | Avg. time | Feedback summary |
|----------|------|---------|-----------|------------------|
| 1 | Connect to SITL and confirm telemetry | 3/3 | ~45 s | "Connection status indicator is very clear" |
| 2 | Create and fly a 3-waypoint mission | 3/3 | ~3 min | "Waypoint format is easy to understand" |
| 3 | Trigger emergency landing | 3/3 | ~5 s | "Emergency button is prominently placed" |

All participants completed every scenario without assistance; qualitative
feedback is analysed in the Evaluation.

---

## 8. Test Summary and Coverage

| Suite | Cases | Passed | Failed | Environment |
|-------|------:|-------:|-------:|-------------|
| Unit (`tests/unit/`) | 61 | 61 | 0 | Any (no SITL) |
| Integration (`tests/integration/`) | 6 mission scenarios + 3 telemetry/navigation/pattern scripts | all completed | 0 | SITL required |
| Manual (`tests/manual/`) | 2 flight scripts | completed | 0 | SITL required |
| UAT | 3 scenarios × 3 users | 9/9 tasks | 0 | Full stack |

**Coverage note.** Coverage was assessed by inspection rather than a coverage
tool: every public method of the safety-critical modules (`failsafe.py`,
`camera.py`, `drone_controller.py`) and all API error paths have dedicated unit
tests. The least-covered area is navigation edge cases (e.g. RTL abort paths),
which is listed as a limitation in the Evaluation.

---

## 9. Testing Challenges and Resolutions

| Challenge | Resolution |
|-----------|------------|
| No physical drone available | ArduPilot SITL provides real MAVLink traffic; all integration tests run against it |
| Hardware dependency for unit tests | `unittest.mock` replaces Connection/Drone; 61 tests run in ~4 s with no SITL |
| Cross-platform development (Windows dev, Linux SITL) | UDP link between the two; tests parameterised by connection string |
| Real-time behaviour is non-deterministic | Assertions use thresholds/tolerances (altitude ±0.5 m, timeouts) rather than exact values |
| Outdated test suite after refactor | `test_drone_controller.py` was updated to the `connected` property API; suite re-verified at 61/61 passing |
