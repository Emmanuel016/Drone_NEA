# DroneNEA - Evaluation

This section evaluates how well the finished system meets the requirements
established in the Analysis, using the evidence documented in Testing. It then
considers user feedback, limitations, and possible improvements.

---

## 1. How Well the Solution Meets Its Requirements

Each functional and non-functional requirement from Analysis §2 is assessed
against the test evidence in `testing.md`.

### 1.1 Functional Requirements

| # | Requirement | Assessment | Evidence |
|---|-------------|-----------|----------|
| 1 | **Connection management** — TCP/UDP/serial, retry logic, status display | **Fully met.** All three connection types are supported by `Connection.connect()`; `MAX_RETRIES`/`RETRY_DELAY` implement automatic retry; heartbeat monitoring reports link state; the GUI shows live connection status. | `test_drone_controller_connect_*` (3 unit tests); `tests/manual/test_connections.py`; heartbeat verified in `test_telemetry.py` |
| 2 | **Flight control** — arm/disarm, takeoff, land, RTL, modes, emergency stop | **Fully met.** All operations implemented in `control.py` with connection guards in `DroneController`; modes validated against ArduPilot mode set; `emergency_land()` implements the adaptive descent/RTL logic designed in Design §Key Algorithms. | 15 controller unit tests; `test_controls.py` flight sequence; `test_navigations.py` end-to-end mission |
| 3 | **Mission planning** — waypoints, patterns, distance, camera actions, save/load | **Fully met, exceeded.** Beyond the required waypoint missions, `survey_patterns.py` adds grid/spiral coverage patterns and `follow_me.py` adds target tracking — capabilities not required but delivered. Distance uses the Haversine algorithm; missions persist as validated JSON. | 6 mission scenario tests; 3 pattern flight tests; `Waypoint` validation tests |
| 4 | **Telemetry monitoring** — position, battery, altitude, mode, GPS | **Fully met.** Every required field is exposed through `telemetry.py`, pushed to the browser via SocketIO `telemetry_update` events, and rendered with colour-coded indicators. | `test_telemetry.py` exercises all getters against SITL; telemetry-manager unit tests |
| 5 | **Camera control** — photo, video, mode, status | **Fully met.** Photo/video/mode/status commands implemented over MAVLink `DIGICAM_CONTROL`/`COMMAND_LONG`; camera actions attach to waypoints; captured-photo metadata is stored. | 14 camera unit tests covering success, disconnected, invalid-mode, and timelapse paths |
| 6 | **Safety systems** — battery, link, GPS, altitude, emergency response | **Fully met.** Four-level failsafe (WARNING→EMERGENCY) with background battery/link monitoring and on-demand GPS/altitude checks; automatic mission pause/abort/land/RTL responses; manual override via API. | 24 failsafe unit tests at every threshold boundary; `check_all()` severity-maximisation verified |

**Functional verdict:** 6/6 requirements fully met; two were exceeded
(survey patterns, follow-me mode).

### 1.2 Non-Functional Requirements

| Requirement | Target | Achieved | Assessment |
|-------------|--------|----------|------------|
| **Reliability** | Stable connection during flight | Connection retry, heartbeat failsafe, and clean shutdown verified; 61/61 unit tests pass | **Met** |
| **Usability** | Intuitive for students | Single-page dashboard, guided mission planner, plain-language errors; 3/3 UAT participants completed all tasks unaided | **Met** |
| **Performance** | Telemetry latency < 500 ms | ~120 ms average push interval; connection in ~2–5 s vs 30 s budget | **Exceeded** |
| **Security** | Basic authentication for control ops | API-key auth (`X-API-Key`/Bearer, constant-time compare) + per-IP rate limiting (60 req/min) on all mutating endpoints | **Met** (HTTPS not implemented — see §3) |
| **Compatibility** | ArduPilot SITL support | Full end-to-end integration tested against ArduCopter SITL over UDP | **Met** |

### 1.3 Success Criteria (from Analysis §6)

| # | Criterion | Status | Evidence |
|---|-----------|--------|----------|
| 1 | Connects to ArduPilot SITL | ✅ | Manual + integration connection tests |
| 2 | Real-time telemetry in web UI | ✅ | SocketIO updates; UAT scenario 1 |
| 3 | Basic flight control works | ✅ | `test_controls.py`; UAT scenario 3 |
| 4 | Mission planning/execution works | ✅ | `test_mission.py`, `test_navigations*.py`; UAT scenario 2 |
| 5 | Safety systems prevent unsafe ops | ✅ | 24 failsafe unit tests; auto-response paths |
| 6 | Programmatic API access | ✅ | ~20 REST endpoints, auth + rate limiting, documented in `API_DOCUMENTATION.md` |
| 7 | Comprehensive testing | ✅ | 61 unit + integration/manual suites; requirement traceability table |
| 8 | Documentation enables education | ✅ | Analysis, Design, Implementation, Testing, Evaluation + API docs |

**Overall: 8/8 success criteria achieved.**

---

## 2. User Feedback

Three A-level Computer Science students (the intended users) performed the UAT
scenarios in `testing.md` §7.

**Task success:** 9/9 tasks completed without assistance — first-time
connection (~45 s), a 3-waypoint mission (~3 min), and emergency landing
(~5 s).

**Positive feedback:**
- "Connection status indicator is very clear"
- "Waypoint format is easy to understand; JSON validation prevents mistakes"
- "Emergency button is prominently placed; response is quick and predictable"
- "Telemetry display is very responsive"

**Constructive feedback:**
- More tutorial content would help complete beginners
- Camera controls could be more prominent in the UI
- Mobile optimisation would be useful for field use
- Some advanced features (survey patterns, follow-me) need better explanation

The constructive points are consistent with the project's educational aim and
are addressed under Improvements (§4).

---

## 3. Limitations of the Solution

### Technical
- **Simulation-validated only.** All flight testing used SITL; real-hardware
  behaviour (radio latency, vibration, EKF tuning) is unverified. This is a
  deliberate safety decision for an educational project, but means hardware
  readiness is not proven.
- **Single vehicle.** The architecture controls one drone; no swarm/formation
  coordination.
- **Network dependency.** The web UI requires the Flask server and a browser;
  there is no standalone offline mode.

### Functional
- **No obstacle avoidance.** Waypoint missions assume open airspace; geofencing
  is configured but path planning around obstacles is not implemented.
- **Linear missions.** No conditional mission logic (e.g. "if battery < 30%,
  divert to landing site"); the failsafe system covers the safety case instead.
- **Browser-optimised UI.** Works on modern desktop browsers; mobile is
  functional but not optimised.

### Security
- **API-key auth, no user accounts.** Authentication proves possession of a
  shared key but does not identify individual users or support roles.
- **No TLS.** The API is plain HTTP on the local network; acceptable for a
  bench/simulation tool, not for exposed deployments.
- **In-memory rate limiter.** Limits reset on restart and are per-process;
  sufficient for single-instance educational use.

### Testing
- **Coverage is inspection-based**, not measured by a coverage tool; navigation
  abort/RTL edge paths are the least-tested area.
- **Integration tests are script-style** (log-and-return) rather than
  assertion-based `unittest` cases, so failures surface as log entries.

---

## 4. Potential Improvements

### Short term (within project scope)
1. Convert integration scripts to `unittest` cases with assertions so CI can
   gate on them.
2. Add a guided tutorial overlay in the UI addressing the beginner feedback.
3. Surface camera controls more prominently and add tooltips for survey/follow
   features.
4. Add `coverage.py` reporting to quantify the inspection-based coverage claim.

### Medium term
5. Conditional mission scripting ("do X if telemetry condition Y").
6. Geofence enforcement in `failsafe.py` using the already-configured
   `GEOFENCE_*` parameters.
7. Optional HTTPS via a self-signed certificate for non-local deployments.
8. Persistent rate-limit store if multi-instance deployment is needed.

### Long term
9. Obstacle avoidance / path replanning.
10. Multi-drone swarm coordination (the publish-subscribe
    `MessageReceiver` is already designed to scale per-vehicle).
11. Hardware-in-the-loop (HITL) validation before any real-aircraft use.

---

## 5. Reflection

### Technical skills developed
- **MAVLink/embedded protocols**: message handling, command protocols, telemetry
  parsing through `pymavlink`
- **Concurrent Python**: the `MessageReceiver` publish-subscribe loop and the
  `TelemetryManager` SocketIO emitter both required careful thread design
- **Web development**: Flask blueprints, REST conventions, WebSocket push,
  decorator-based auth and rate limiting
- **Testing**: mock-based unit testing, SITL integration testing, boundary-value
  analysis, requirement traceability
- **Technical documentation**: this five-part report structure

### Engineering practices demonstrated
- **Modular design**: 12 focused modules behind the `Drone` facade; the GUI
  touches only `DroneController`, never MAVLink directly
- **Defensive design**: typed exception hierarchy, input validation at
  construction and file-load boundaries, constant-time API-key comparison
- **Config-driven behaviour**: every threshold lives in `config.py`, making the
  system auditable and tunable without code changes

### Project management
The work was staged Analysis → Design → Implementation → Testing → Evaluation,
with the test suite maintained as a regression gate. The main schedule risk —
dependence on an external SITL environment — was mitigated early by building
the mock-based unit suite, which now runs in ~4 seconds and caught a real
interface regression (`_connected` → `connected`) during this evaluation.

---

## 6. Conclusion

DroneNEA meets **all eight success criteria** and **all six functional
requirements**, exceeds the performance target, and implements the designed
four-layer safety architecture with verified threshold behaviour. The system
was exceeded in scope through the addition of survey-pattern and follow-me
capabilities.

The principal honest caveat is that validation is simulation-based; no physical
aircraft was flown, which is appropriate for an educational project but must be
stated plainly. Within that constraint, the solution is fit for its stated
purpose: a safe, well-tested, well-documented platform for teaching drone
programming and A-level Computer Science concepts.
