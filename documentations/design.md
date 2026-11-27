# DroneNEA System Design Document

## Table of Contents
1. [System Architecture](#system-architecture)
2. [Module Management](#module-management)
3. [Web Application Layer](#web-application-layer)
4. [Flowchart Logics](#flowchart-logics)
5. [Data Flow](#data-flow)
6. [Data Model](#data-model)
7. [Key Algorithms](#key-algorithms)
8. [Configuration Management](#configuration-management)
9. [Safety Systems](#safety-systems)
10. [System State Management](#system-state-management)
11. [Extension Points](#extension-points)
12. [Development Guidelines](#development-guidelines)

---

## System Architecture

### High-Level Architecture

```
┌───────────────────────────────────────────────────────────── ──┐
│                        DroneNEA Framework                      │
│                                                                │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    drone.py (Main Interface)            │   │
│  │  ┌───────────────────────────────────────────────────┐  │   │
│  │  │  • System initialization & startup                │  │   │
│  │  │  • Subsystem creation & management                │  │   │
│  │  │  • Failsafe callback handling                     │  │   │
│  │  │  • System status reporting                        │  │   │
│  │  └───────────────────────────────────────────────────┘  │   │
│  └─────────────────────────────────────────────────────────┘   │
│                           │                                    │
│        ┌──────────────────┼──────────────────┐                 │
│        │                  │                  │                 │
│        ▼                  ▼                  ▼                 │
│  ┌──────────┐      ┌──────────┐      ┌──────────┐              │
│  │ Connection│     │  Config  │      │  Logging │              │
│  │  Module  │      │  Module  │      │  System  │              │
│  └──────────┘      └──────────┘      └──────────┘              │
│        │                  │                  │                 │
│        └──────────────────┼──────────────────┘                 │
│                           │                                    │
│    ┌──────────────────────┼──────────────────────┐             │
│    │                      │                      │             │
│    ▼                      ▼                      ▼             │
│ ┌────────┐          ┌──────────┐          ┌──────────┐         │
│ │Control │          │Telemetry │          │Navigation│         │
│ │ Module │          │  Module  │          │  Module  │         │
│ └────────┘          └──────────┘          └──────────┘         │
│    │                      │                      │             │
│    └──────────────────────┼──────────────────────┘             │
│                           │                                    │
│    ┌──────────────────────┼──────────────────────┐             │
│    │                      │                      │             │
│    ▼                      ▼                      ▼             │
│ ┌──────────┐        ┌──────────┐          ┌──────────┐         │
│ │ Mission  │        │  Camera  │          │ Failsafe │         │
│ │ Planner  │        │  Module  │          │  Module  │         │
│ └──────────┘        └──────────┘          └──────────┘         │
└────────────────────────────────────────────────────────────────┘
```

### Module Dependency Graph

```
config.py (Configuration)
    │
    ├── connection.py (MAVLink Connection)
    │       │
    │       ├── message_receiver.py (Pub/Sub distributor)
    │       │       │
    │       │       ├── telemetry.py (Telemetry Reading)
    │       │       │       │
    │       │       │       ├── control.py (Flight Control)
    │       │       │       │
    │       │       │       ├── navigations.py (Navigation)
    │       │       │       │       │
    │       │       │       │       ├── mission.py (Mission Planning)
    │       │       │       │       │
    │       │       │       │       └── camera.py (Camera Control)
    │       │       │       │
    │       │       │       └── failsafe.py (Safety Monitoring)
    │       │       │
    │       │       └── drone.py (Main Interface)
    │       │
    │       └── [All modules depend on connection]
    │
    └── [All modules depend on config]
```

---

## Module Management

### 1. Main Interface Module (`drone.py`)

**Purpose**: Central high-level interface to the entire DroneNEA framework

**Responsibilities**:
- Create and manage all subsystems
- Handle system startup and shutdown procedures
- Provide system status information
- Manage failsafe callback handling
- Coordinate subsystem interactions

**Key Methods**:
- `__init__()`: Initialize Drone interface without connecting
- `Start()`: Startup drone system and initialize all subsystems
- `shutdown()`: Safely shutdown drone system
- `status()`: Get comprehensive system status
- `emergency_stop()`: Immediate emergency stop

**Subsystem Creation Order** (as implemented in `Drone.Start()`):
1. Connection (independent)
2. Message Receiver (depends on Connection)
3. Telemetry (depends on Connection, Message Receiver)
4. Control (depends on Connection, Telemetry, Message Receiver)
5. Camera (depends on Connection, Telemetry, Message Receiver)
6. Failsafe (depends on Connection, Control, Telemetry, Message Receiver)
7. Navigation (depends on Connection, Control, Telemetry, Camera)
8. Mission Planner (depends on Navigation)

### 2. Connection Module (`connection.py`)

**Purpose**: Creates and manages MAVLink connection to ArduPilot vehicle

**Responsibilities**:
- Establish MAVLink connections (TCP, UDP, Serial)
- Handle connection retries and timeouts
- Monitor heartbeat status
- Provide safe disconnection
- Connection state management

**Key Methods**:
- `connect()`: Establish connection with retry logic
- `disconnect()`: Safely close connection
- `reconnect()`: Disconnect and reconnect
- `wait_for_heartbeat()`: Wait for vehicle heartbeat
- `get_master()`: Return MAVLink master object
- `is_connected()`: Check connection status

**Configuration**:
- `DEFAULT_TCP`: "tcp:127.0.0.1:5760"
- `DEFAULT_UDP`: "udpin:0.0.0.0:14560"
- `DEFAULT_BAUD`: 115200
- `DEFAULT_TIMEOUT`: 30 seconds
- `MAX_RETRIES`: 3 attempts

### 3. Control Module (`control.py`)

**Purpose**: High-level flight control commands

**Responsibilities**:
- Arm/disarm motors
- Flight mode management
- Takeoff and landing
- Return to launch (RTL)
- Emergency landing
- Position hold
- Velocity movement
- Yaw control

**Key Methods**:
- `arm()`: Arm drone motors
- `disarm()`: Disarm drone motors
- `set_mode()`: Change flight mode
- `takeoff(altitude)`: Takeoff to specified altitude
- `land()`: Land at current location
- `rtl()`: Return to launch
- `hold_position()`: Hold current position (LOITER mode)
- `emergency_land(reason)`: Emergency landing with safety adaptations
- `brake()`: Immediate braking

**Safety Features**:
- Connection checks before commands
- Mode change confirmation
- Battery-aware emergency landing
- Altitude-aware landing procedures

### 4. Telemetry Module (`telemetry.py`)

**Purpose**: Read and interpret telemetry data from vehicle

**Responsibilities**:
- Read MAVLink messages
- Parse flight data
- Provide position information
- Monitor battery status
- Track GPS quality
- Wait for specific conditions

**Key Methods**:
- `get_flight_mode()`: Current flight mode
- `is_armed()`: Motor armed status
- `get_altitude()`: Current altitude
- `get_position()`: Latitude, longitude, altitude
- `get_battery()`: Battery percentage
- `get_velocity()`: Velocity components
- `get_attitude()`: Roll, pitch, yaw
- `get_gps()`: GPS information and satellite count
- `get_heading()`: Current heading
- `wait_until_altitude()`: Wait for target altitude
- `wait_until_landed()`: Wait for landing confirmation

**Important**: This module NEVER controls the drone, only reads data.

### 5. Navigation Module (`navigations.py`)

**Purpose**: Waypoint management and autonomous navigation

**Responsibilities**:
- Waypoint creation and management
- Distance calculations (Haversine formula)
- Mission execution
- Pattern flight operations
- Camera action integration
- Mission state management

**Key Classes**:
- `Waypoint`: Represents single waypoint with:
  - Latitude, longitude, altitude
  - Hold time
  - Acceptance radius
  - Camera action
  - Camera delay

**Key Methods**:
- `add_waypoint()`: Add waypoint to mission
- `remove_waypoint()`: Remove waypoint by index
- `edit_waypoint()`: Edit waypoint parameters
- `clear_waypoints()`: Clear all waypoints
- `execute_mission()`: Execute waypoint mission
- `abort_mission()`: Abort current mission
- `get_distance_to_waypoint()`: Calculate distance to waypoint
- `calculate_distance()`: Distance between waypoints
- `fly_pattern()`: Execute flight patterns (circle, spiral, etc.)

**Pattern Types**:
- Circle: Circular flight around center point
- Spiral: Expanding spiral pattern
- Grid: Grid search pattern
- Figure-8: Figure-8 pattern

### 6. Mission Planner Module (`mission.py`)

**Purpose**: Mission file management and validation

**Responsibilities**:
- Load missions from JSON files
- Save missions to JSON files
- Mission validation
- Mission metadata management
- CSV export support

**Key Methods**:
- `load_mission(filename)`: Load mission from file
- `save_mission(filename, metadata)`: Save mission to file
- `create_mission_from_dict()`: Create mission from dictionary
- `validate_mission()`: Validate mission configuration
- `list_missions()`: List available mission files
- `delete_mission()`: Delete mission file
- `export_to_csv()`: Export mission to CSV format

**Validation Checks**:
- Latitude/longitude ranges
- Altitude limits
- Waypoint distances
- Camera action validity
- Hold time and delay values

### 7. Camera Module (`camera.py`)

**Purpose**: MAVLink camera control

**Responsibilities**:
- Photo capture
- Video recording control
- Camera mode switching
- Camera status monitoring
- Camera information queries

**Key Methods**:
- `take_photo()`: Trigger single photo capture
- `start_video()`: Start video recording
- `stop_video()`: Stop video recording
- `set_camera_mode()`: Set camera mode (PHOTO/VIDEO)
- `get_camera_status()`: Get current camera status
- `get_camera_info()`: Query camera capabilities

**Camera Actions**:
- Integration with waypoint camera actions
- Automatic photo/video at waypoints
- Location metadata saving

### 8. Failsafe Module (`failsafe.py`)

**Purpose**: Safety monitoring and response system

**Responsibilities**:
- Background monitoring of critical parameters
- On-demand safety checks
- Configurable response levels
- Callback-based alert system
- Emergency response coordination

**Failsafe Levels**:
- `WARNING`: Log only, continue mission
- `CAUTION`: Pause mission, alert user
- `CRITICAL`: Abort mission, land
- `EMERGENCY`: Immediate RTL or emergency land

**Monitoring Systems**:
- **Background (Critical)**:
  - Battery level (every 5 seconds)
  - Connection/heartbeat status (every 2 seconds)

- **On-Demand (Non-critical)**:
  - GPS quality
  - Altitude limits
  - Manual trigger via `check_all()`

**Key Methods**:
- `start_monitoring()`: Start background monitoring
- `stop_monitoring()`: Stop background monitoring
- `set_callbacks()`: Set failsafe event callbacks
- `check_battery()`: Check battery status
- `check_link()`: Check connection status
- `check_gps()`: Check GPS quality
- `check_altitude()`: Check altitude limits
- `check_all()`: Comprehensive safety check

### 9. Message Receiver Module (`message_receiver.py`)

**Purpose**: Central MAVLink message receiver and distributor using a publish-subscribe pattern

**Responsibilities**:
- Run a single listener loop that receives all MAVLink messages
- Distribute messages to registered subscribers based on message type
- Eliminate message contention between modules (only one `recv_match` loop)
- Provide thread-safe subscription management

**Key Methods**:
- `subscribe(message_type, callback)`: Register a callback for a MAVLink message type
- `unsubscribe(message_type, callback)`: Remove a subscription
- `start()`: Start the background receive loop
- `stop()`: Stop the receive loop cleanly
- `get_latest(message_type)`: Retrieve the most recent message of a type

**Design Rationale**: Without this module, every subsystem would independently call
`recv_match()` on the shared MAVLink master, causing race conditions where one module
consumes messages intended for another. The publish-subscribe design guarantees each
message is delivered to every interested subscriber exactly once.

### 10. Follow-Me Module (`follow_me.py`)

**Purpose**: Track a moving target and keep the drone at a configured follow distance

**Responsibilities**:
- Accept target GPS updates (from a companion device or ground station)
- Continuously compute the offset waypoint that maintains follow distance/altitude
- Run the follow loop in a background thread with configurable update rate
- Stop cleanly on command or failsafe event

**Key Methods**:
- `start_following(target_provider)`: Begin tracking using a callable that returns target position
- `stop_following()`: End follow mode and release control
- `update_target(lat, lon, alt)`: Push a new target position manually
- `set_follow_distance(distance)`: Configure standoff distance in metres

### 11. Survey Patterns Module (`survey_patterns.py`)

**Purpose**: Generate and execute systematic survey/mapping flight patterns

**Responsibilities**:
- Lawnmower/grid survey pattern generation for area mapping
- Spiral search pattern generation
- Automatic photo triggering at calculated waypoints
- Parameter validation (area bounds, altitude, spacing)

**Key Classes**:
- `SurveyPattern`: Base class defining the pattern interface
- `GridSurveyPattern`: Lawnmower/boustrophedon coverage pattern
- `SpiralPattern`: Expanding spiral search pattern

**Key Methods**:
- `generate_waypoints(...)`: Compute the waypoint list for the pattern
- `execute()`: Upload the generated waypoints and run the mission
- `estimate_photo_count()`: Predict number of photos for mission planning

### 12. Exceptions Module (`exceptions.py`)

**Purpose**: Custom exception hierarchy for consistent error handling

**Exception Classes**:
- `DroneNEAError`: Base exception for all framework errors
- `ConnectionError`: MAVLink connection failures
- `MissionError`: Mission load/validation/execution failures
- `SafetyError`: Failsafe-triggered aborts
- `ValidationError`: Invalid parameters or configuration

All modules raise these typed exceptions so callers (GUI controllers, API routes)
can distinguish failure categories without parsing message strings.

### 13. Configuration Module (`config.py`)

**Purpose**: Centralized configuration management

**Configuration Classes**:
- `ConnectionConfig`: Connection parameters
- `FlightConfig`: Flight safety limits
- `NavigationConfig`: Navigation parameters
- `TelemetryConfig`: Telemetry settings
- `MissionConfig`: Mission planning settings
- `CameraConfig`: Camera operation settings
- `FailsafeConfig`: Safety monitoring settings
- `LoggingConfig`: Logging configuration

**Directory Structure**:
```
DroneNEA/
├── logs/              # Log files
│   ├── drone.log
│   └── camera/
├── missions/          # Mission files
└── research/          # Research data
```

---

## Web Application Layer

The DroneNEA framework is fronted by a Flask web application (`gui/`) that exposes
the drone backend to a browser-based interface and a REST API.

### Layered Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Browser (index.html)                    │
│   • Mission planning UI    • Telemetry dashboard            │
│   • Flight controls        • Camera controls                │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP REST + WebSocket (SocketIO)
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                  Flask Application (gui/)                   │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────┐  │
│  │ routes/api.py   │  │ routes/main.py  │  │ extensions  │  │
│  │ REST endpoints  │  │ page serving    │  │ SocketIO    │  │
│  │ + auth/rate limit│ │                │  │             │  │
│  └────────┬────────┘  └─────────────────┘  └──────┬──────┘  │
│           │                                      │         │
│  ┌────────▼──────────────────────────────────────▼──────┐  │
│  │              models/ (business layer)               │  │
│  │  drone_controller.py   telemetry_manager.py         │  │
│  └────────┬───────────────────────────────┬────────────┘  │
└───────────┼───────────────────────────────┼───────────────┘
            │                               │ telemetry_update
            ▼                               │ (emit every interval)
┌───────────────────────┐          ┌────────▼───────────────┐
│   drone/Drone (NEA)   │◀─────────│  TelemetryManager      │
│   subsystem facade    │          │  background thread     │
└───────────────────────┘          └────────────────────────┘
```

### Components

**`gui/routes/api.py`** — REST API blueprint (`api_bp`) exposing ~20 endpoints:
- Connection: `POST /api/connect`, `POST /api/disconnect`, `GET /api/status`
- Flight control: `POST /api/arm`, `/api/disarm`, `/api/takeoff`, `/api/land`,
  `/api/rtl`, `/api/guided`, `/api/mode`
- Missions: `GET /api/mission/list`, `POST /api/mission/load`, `POST /api/mission/start`
- Camera: `POST /api/camera/photo`, `/api/camera/video/start`,
  `/api/camera/video/stop`, `GET /api/camera/status`
- Failsafe: `GET /api/failsafe/status`, `POST /api/failsafe/check`,
  `POST /api/failsafe/reset`, `POST /api/failsafe/trigger`

**Security decorators** (applied per endpoint):
- `@require_auth`: API-key authentication via `X-API-Key` header or
  `Authorization: Bearer <key>`; uses `hmac.compare_digest` for constant-time
  comparison to resist timing attacks; disabled only when `DEBUG=True`.
- `@rate_limit`: sliding-window rate limiter (default 60 requests/minute per IP)
  implemented with a `threading.Lock`-protected `defaultdict`.
- `@handle_error`: converts `DroneNEAError` exceptions into consistent JSON
  error responses with appropriate HTTP status codes.

**`gui/models/drone_controller.py`** — `DroneController` facade that owns the
single `Drone` instance, guards every operation behind a `connected` property
(derived from `drone.is_connected()`), and translates backend exceptions into
user-facing errors. This is the only object routes are allowed to touch.

**`gui/models/telemetry_manager.py`** — `TelemetryManager` runs a daemon thread
that polls `drone.status()`/telemetry at a fixed interval and emits a
`telemetry_update` SocketIO event, giving the browser live data without polling.

**`gui/routes/main.py`** — serves `templates/index.html` (single-page UI).

### Request Flow

```
Browser fetch('/api/takeoff', {altitude: 10})
        │
        ▼
rate_limit decorator ──exceeded──▶ 429 JSON error
        │ allowed
        ▼
require_auth decorator ──bad/missing key──▶ 401/403 JSON error
        │ valid
        ▼
Route handler (api.py)
        │ calls
        ▼
DroneController.takeoff(10)
        │ checks self.connected
        ▼
Drone.control.takeoff(10)  →  MAVLink COMMAND_LONG
        │
        ▼
JSON response {success, data|message}
        │
        ▼
Browser updates UI; SocketIO telemetry_update events keep dashboard live
```

---

## Flowchart Logics

### System Startup Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    System Startup Sequence                  │
└─────────────────────────────────────────────────────────────┘

User calls drone.Start()
        │
        ▼
┌───────────────────────┐
│ Check if initialized  │──Yes──▶ Log warning, return True
└───────────────────────┘
        │ No
        ▼
┌───────────────────────┐
│ Establish Connection  │
│ (with retry logic)    │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Create Subsystems:    │
│ 1. Control            │
│ 2. Telemetry          │
│ 3. Camera             │
│ 4. Failsafe           │
│ 5. Navigation         │
│ 6. Mission Planner    │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Set Failsafe Callbacks│
│ - on_caution          │
│ - on_critical         │
│ - on_emergency        │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Start Background      │
│ Failsafe Monitoring   │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Mark Initialized      │
│ Return True           │
└───────────────────────┘
```

### Mission Execution Flow

```
┌─────────────────────────────────────────────────────────────┐
│                  Mission Execution Flow                     │
└─────────────────────────────────────────────────────────────┘

User calls navigation.execute_mission()
        │
        ▼
┌───────────────────────┐
│ Check Connection      │──Fail──▶ Raise ConnectionError
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Validate Waypoints    │──Fail──▶ Log error, return False
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Set GUIDED Mode       │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Arm & Takeoff         │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ For Each Waypoint:    │
│ 1. Navigate to WP     │
│ 2. Wait for arrival   │
│ 3. Execute camera     │
│ 4. Hold if required   │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Mission Complete      │
│ Return to Launch      │
└───────────────────────┘
```

### Failsafe Response Flow

```
┌─────────────────────────────────────────────────────────────┐
│                   Failsafe Response Flow                    │
└─────────────────────────────────────────────────────────────┘

Background Monitor Detects Issue
        │
        ▼
┌───────────────────────┐
│ Determine Severity    │
│ Level                 │
└───────────────────────┘
        │
        ├───────── WARNING
        │        │
        │        ▼
        │ ┌─────────────────┐
        │ │ Log warning     │
        │ │ Continue mission│
        │ └─────────────────┘
        │
        ├───────── CAUTION
        │        │
        │        ▼
        │ ┌─────────────────┐
        │ │ Log caution     │
        │ │ Call callback   │
        │ │ Pause mission   │
        │ │ Alert user      │
        │ └─────────────────┘
        │
        ├───────── CRITICAL
        │        │
        │        ▼
        │ ┌─────────────────┐
        │ │ Log critical    │
        │ │ Call callback   │
        │ │ Abort mission   │
        │ │ Execute land    │
        │ └─────────────────┘
        │
        └───────── EMERGENCY
                 │
                 ▼
         ┌─────────────────┐
         │ Log emergency   │
         │ Call callback   │
         │ Abort mission   │
         │ Execute RTL/    │
         │ Emergency land  │
         └─────────────────┘
```

### Emergency Landing Flow

```
┌─────────────────────────────────────────────────────────────┐
│                 Emergency Landing Flow                      │
└─────────────────────────────────────────────────────────────┘

Emergency Land Called
        │
        ▼
┌───────────────────────┐
│ Get Current Telemetry │
│ - Altitude            │
│ - Battery             │
│ - Current Mode        │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Battery < 15% AND     │──Yes──▶ Use RTL first
│ Altitude > 20m?       │
└───────────────────────┘
        │ No
        ▼
┌───────────────────────┐
│ Altitude > 50m?       │──Yes──▶ Descend to 50m first
└───────────────────────┘
        │ No
        ▼
┌───────────────────────┐
│ Set LAND Mode         │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Wait for Landing      │
│ (with timeout)        │
└───────────────────────┘
        │
        ▼
┌───────────────────────┐
│ Confirm Landing       │
│ Log emergency context │
└───────────────────────┘
```

### Camera Action Integration Flow

```
┌─────────────────────────────────────────────────────────────┐
│              Camera Action Integration Flow                 │
└─────────────────────────────────────────────────────────────┘

Waypoint Reached During Mission
        │
        ▼
┌───────────────────────┐
│ Check Camera Action   │
└───────────────────────┘
        │
        ├───────── "none"
        │        │
        │        ▼
        │ ┌─────────────────┐
        │ │ Skip camera     │
        │ │ Continue hold   │
        │ └─────────────────┘
        │
        ├───────── "photo"
        │        │
        │        ▼
        │ ┌─────────────────┐
        │ │ Take photo      │
        │ │ Wait delay      │
        │ └─────────────────┘
        │
        ├───────── "video_start"
        │        │
        │        ▼
        │ ┌─────────────────┐
        │ │ Start video     │
        │ │ Wait delay      │
        │ └─────────────────┘
        │
        └───────── "video_stop"
                 │
                 ▼
         ┌─────────────────┐
         │ Stop video      │
         │ Wait delay      │
         └─────────────────┘
```

---

## Data Flow

### Telemetry Data Flow

```
ArduPilot Vehicle
        │
        │ MAVLink Messages
        ▼
Connection Module
        │
        │ recv_match()
        ▼
Telemetry Module
        │
        │ Parsed Data
        ├─────────────▶ Control Module (for safety checks)
        ├─────────────▶ Navigation Module (position updates)
        ├─────────────▶ Failsafe Module (monitoring)
        └─────────────▶ Camera Module (location metadata)
```

### Command Data Flow

```
User/Application
        │
        │ High-level Command
        ▼
Drone Main Interface
        │
        │ Delegate to appropriate module
        ├─────────────▶ Control Module
        ├─────────────▶ Navigation Module
        ├─────────────▶ Mission Planner
        └─────────────▶ Camera Module
        │
        │ MAVLink Commands
        ▼
Connection Module
        │
        │ MAVLink Protocol
        ▼
ArduPilot Vehicle
```

### Configuration Data Flow

```
config.py
        │
        │ Configuration Classes
        ├─────────────▶ Connection Module
        ├─────────────▶ Control Module
        ├─────────────▶ Telemetry Module
        ├─────────────▶ Navigation Module
        ├─────────────▶ Mission Planner
        ├─────────────▶ Camera Module
        ├─────────────▶ Failsafe Module
        └─────────────▶ Logging System
```

---

## Data Model

### Waypoint Class (`drone/navigations.py`)

The core data structure representing a single mission point.

```
Waypoint
├── latitude          float    Decimal degrees (-90 to 90)
├── longitude         float    Decimal degrees (-180 to 180)
├── altitude          float    Metres above home (validated vs FlightConfig limits)
├── hold_time         float    Seconds to loiter at waypoint (0 = no hold)
├── acceptance_radius float    Metres; distance within which waypoint counts as reached
├── camera_action     str      One of: "none", "photo", "video_start", "video_stop"
└── camera_delay      float    Seconds to wait after camera action
```

Validation rules enforced at construction/load time:
- `-90 <= latitude <= 90`, `-180 <= longitude <= 180`
- `MIN_ALTITUDE <= altitude <= MAX_ALTITUDE` (0.5 m – 300 m)
- `acceptance_radius` within `MIN_ACCEPTANCE_RADIUS`–`MAX_ACCEPTANCE_RADIUS`
- `camera_action` must be a member of the allowed action set
- `hold_time <= MAX_HOLD_TIME`, `camera_delay >= 0`

### Mission File Format (JSON)

Mission files stored in `missions/` follow this schema:

```json
{
  "waypoints": [
    {
      "latitude": -35.363262,
      "longitude": 149.165237,
      "altitude": 20.0,
      "hold_time": 2.0,
      "acceptance_radius": 5.0,
      "camera_action": "photo",
      "camera_delay": 1.0
    }
  ],
  "metadata": {
    "name": "Survey Mission",
    "author": "DroneNEA",
    "created": "2026-11-27",
    "description": "Optional free text"
  }
}
```

`metadata` is optional. `MissionPlanner.load_mission()` validates the `waypoints`
key exists, is a list, and that each entry can construct a valid `Waypoint`;
`save_mission()` serialises the current navigation waypoint list plus optional
metadata via `json.dump(..., indent=2)`.

### Telemetry Data Structure

`Telemetry` getters return plain dictionaries/values parsed from MAVLink:

| Getter | Fields |
|--------|--------|
| `get_position()` | latitude, longitude, altitude (relative & absolute) |
| `get_attitude()` | roll, pitch, yaw (radians/degrees) |
| `get_velocity()` | vx, vy, vz (NED frame, m/s) |
| `get_battery()` | percentage remaining |
| `get_gps()` | fix type, satellites visible, eph/epv |
| `get_system_status()` | armed state, flight mode, system id |

### Failsafe Severity Model

```
FailsafeLevel (ordered enum)
WARNING < CAUTION < CRITICAL < EMERGENCY
```

Each check returns `(level, message, data)`; `Failsafe.check_all()` takes the
maximum severity across all checks, so the most dangerous condition always wins.

---

## Key Algorithms

All algorithms below are implemented in Python in the named modules; they are
presented here in structured English so the design can be understood without
reading the source code.

### Algorithm 1: Great-Circle Distance (Haversine)

**Module:** `drone/navigations.py` — `calculate_distance()`

Computes the shortest distance between two GPS coordinates on a spherical Earth.

```
FUNCTION calculate_distance(lat1, lon1, lat2, lon2)
    R  ← EARTH_RADIUS                      // 6,371,000 m
    φ1 ← radians(lat1);  φ2 ← radians(lat2)
    Δφ ← radians(lat2 - lat1)
    Δλ ← radians(lon2 - lon1)
    a  ← sin²(Δφ/2) + cos(φ1) × cos(φ2) × sin²(Δλ/2)
    c  ← 2 × atan2(√a, √(1−a))
    RETURN R × c
END FUNCTION
```

Used for waypoint spacing validation, acceptance-radius checks, and mission
reports. Accuracy ~0.5% — sufficient for waypoint acceptance (radii ≥ 1 m).

### Algorithm 2: Waypoint Reached Check

**Module:** `drone/navigations.py` — mission execution loop

```
FUNCTION is_waypoint_reached(current_pos, waypoint)
    d ← calculate_distance(current_pos.lat, current_pos.lon,
                           waypoint.latitude, waypoint.longitude)
    altitude_ok ← |current_pos.alt − waypoint.altitude| ≤ ALTITUDE_TOLERANCE
    RETURN d ≤ waypoint.acceptance_radius AND altitude_ok
END FUNCTION
```

### Algorithm 3: Mission Execution

**Module:** `drone/navigations.py` — `execute_mission()`

```
FUNCTION execute_mission()
    ASSERT connection.is_connected()  ELSE raise ConnectionError
    ASSERT waypoints not empty        ELSE log error, RETURN False
    control.set_mode("GUIDED")
    FOR EACH waypoint IN waypoints DO
        SEND guided position-target (lat, lon, alt) to vehicle
        LOOP until is_waypoint_reached() OR WAYPOINT_TIMEOUT expires
            IF failsafe level ≥ CRITICAL THEN abort_mission(); RETURN False
        END LOOP
        IF waypoint.camera_action ≠ "none" THEN
            camera.execute_action(waypoint.camera_action)
            sleep(waypoint.camera_delay)
        END IF
        IF waypoint.hold_time > 0 THEN sleep(waypoint.hold_time) END IF
    END FOR
    control.rtl()                       // return to launch
    RETURN True
END FUNCTION
```

### Algorithm 4: Failsafe Severity Evaluation

**Module:** `drone/failsafe.py` — `check_all()`

```
FUNCTION check_all()
    results ← []
    APPEND check_battery()      // thresholds: 25% warn, 15% crit, 10% emerg
    APPEND check_link()         // heartbeat age > HEARTBEAT_TIMEOUT → EMERGENCY
    APPEND check_gps()          // sats < 6 or fix < 3D → CRITICAL
    APPEND check_altitude()     // >100 m warn, >120 m crit, <1 m warn
    worst ← result with maximum FailsafeLevel
    IF worst.level ≥ CAUTION THEN trigger callbacks AND auto-respond:
        CAUTION   → pause mission, alert user
        CRITICAL  → abort mission, land
        EMERGENCY → abort mission, RTL / emergency land
    END IF
    RETURN worst
END FUNCTION
```

Background threads re-run `check_battery()` every `BATTERY_CHECK_INTERVAL` (5 s)
and `check_link()` every link-check interval; GPS/altitude are evaluated
on-demand via `check_all()`.

### Algorithm 5: Emergency Landing Decision

**Module:** `drone/control.py` — `emergency_land()`

```
FUNCTION emergency_land(reason)
    telemetry ← telemetry.get_all()
    IF battery ≤ MIN_BATTERY_EMERGENCY AND altitude > 20 m THEN
        control.rtl(); RETURN                        // preserve energy, go home
    END IF
    IF altitude > 50 m THEN
        control.set_mode("GUIDED"); descend to 50 m  // stabilise first
    END IF
    control.set_mode("LAND")
    telemetry.wait_until_landed(timeout)
    LOG emergency context (reason, battery, position)
END FUNCTION
```

### Algorithm 6: Connection Establishment with Retry

**Module:** `drone/connection.py` — `connect()`

```
FUNCTION connect(connection_string, baud, timeout)
    FOR attempt ← 1 TO MAX_RETRIES DO
        TRY
            master ← mavutil.mavlink_connection(connection_string, baud=baud)
            WAIT for heartbeat ≤ HEARTBEAT_TIMEOUT
            _connected ← True; RETURN True
        CATCH timeout/network error
            LOG warning; sleep(RETRY_DELAY)
        END TRY
    END FOR
    _connected ← False; RETURN False
END FUNCTION
```

### Algorithm 7: MAVLink Message Distribution (Publish–Subscribe)

**Module:** `drone/message_receiver.py` — `MessageReceiver`

```
// Single producer loop; many consumer callbacks
FUNCTION receive_loop()
    WHILE running DO
        msg ← master.recv_match(type=MAVLINK_MESSAGE_TYPES, blocking=True)
        FOR EACH subscriber IN subscribers[msg.get_type()] DO
            subscriber.callback(msg)
        END FOR
        STORE msg in latest_messages[msg.get_type()]
    END WHILE
END FUNCTION
```

Guarantees: one socket read per message, fan-out to all subscribers,
thread-safe subscription via lock.

### Algorithm 8: Lawnmower Survey Generation

**Module:** `drone/survey_patterns.py` — `GridSurveyPattern.generate_waypoints()`

```
FUNCTION generate_waypoints(corners, altitude, spacing, camera_interval)
    waypoints ← []
    rows ← split survey area into parallel legs `spacing` metres apart
    FOR i ← 0 TO len(rows)−1 DO
        leg ← rows[i]  (reversed direction on alternate rows — boustrophedon)
        FOR EACH point IN leg.step(camera_interval) DO
            APPEND Waypoint(lat, lon, altitude, camera_action="photo")
        END FOR
    END FOR
    RETURN waypoints
END FUNCTION
```

The alternating-direction (boustrophedon) path minimises transit distance
between coverage legs — a classic coverage-path-planning optimisation.

### Algorithm 9: Sliding-Window Rate Limiter

**Module:** `gui/routes/api.py` — `RateLimiter.is_allowed()`

```
FUNCTION is_allowed(key, limit_per_minute)
    LOCK requests
    REMOVE timestamps older than 60 s for key
    IF count ≥ limit THEN RETURN False
    APPEND current_time; RETURN True
END FUNCTION
```

O(n) per request where n = requests in the last minute; bounded by the limit.

---

## Configuration Management

### Configuration Hierarchy

```
config.py
├── Base Paths
│   ├── BASE_DIR
│   ├── LOG_DIR
│   ├── MISSION_DIR
│   ├── RESEARCH_DIR
│   └── CAMERA_DIR
│
├── ConnectionConfig
│   ├── DEFAULT_TCP
│   ├── DEFAULT_UDP
│   ├── DEFAULT_BAUD
│   ├── DEFAULT_TIMEOUT
│   ├── HEARTBEAT_TIMEOUT
│   ├── MESSAGE_TIMEOUT
│   ├── MAX_RETRIES
│   └── RETRY_DELAY
│
├── FlightConfig
│   ├── MIN_ALTITUDE
│   ├── MAX_ALTITUDE
│   ├── DEFAULT_TAKEOFF_ALTITUDE
│   ├── MAX_HORIZONTAL_SPEED
│   ├── MAX_VERTICAL_SPEED
│   ├── DEFAULT_CRUISE_SPEED
│   ├── MIN_BATTERY_WARNING
│   ├── MIN_BATTERY_CRITICAL
│   ├── MIN_BATTERY_EMERGENCY
│   ├── MAX_FLIGHT_TIME
│   ├── DEFAULT_LOITER_TIME
│   └── MODE_CHANGE_TIMEOUT
│
├── NavigationConfig
│   ├── DEFAULT_ACCEPTANCE_RADIUS
│   ├── MIN_ACCEPTANCE_RADIUS
│   ├── MAX_ACCEPTANCE_RADIUS
│   ├── MIN_WAYPOINT_DISTANCE
│   ├── MAX_WAYPOINTS_PER_MISSION
│   ├── EARTH_RADIUS
│   ├── DEFAULT_PATTERN_ALTITUDE
│   ├── DEFAULT_PATTERN_SPEED
│   ├── METERS_PER_DEGREE
│   ├── DEFAULT_HOLD_TIME
│   ├── MAX_HOLD_TIME
│   ├── RTL_ALTITUDE
│   └── RTL_LOITER_TIME
│
├── TelemetryConfig
│   ├── TELEMETRY_UPDATE_INTERVAL
│   ├── POSITION_UPDATE_INTERVAL
│   ├── LANDING_THRESHOLD
│   ├── ALTITUDE_TOLERANCE
│   ├── MIN_GPS_SATELLITES
│   ├── MIN_GPS_FIX_TYPE
│   ├── LOG_ALL_MESSAGES
│   └── LOG_MESSAGE_TYPES
│
├── MissionConfig
│   ├── MISSION_FILE_FORMAT
│   ├── CSV_EXPORT_ENABLED
│   ├── DEFAULT_MISSION_NAME
│   ├── DEFAULT_MISSION_AUTHOR
│   ├── VALIDATE_ON_LOAD
│   ├── VALIDATE_ON_SAVE
│   ├── MISSION_RETRY_ATTEMPTS
│   └── WAYPOINT_TIMEOUT
│
├── CameraConfig
│   ├── CAMERA_SYSTEM_ID
│   ├── CAMERA_COMPONENT_ID
│   ├── CAMERA_COMMAND_TIMEOUT
│   ├── CAMERA_STATUS_TIMEOUT
│   ├── CAMERA_STORAGE_PATH
│   ├── PHOTO_PREFIX
│   ├── VIDEO_PREFIX
│   ├── PHOTO_CAPTURE_DELAY
│   ├── VIDEO_START_DELAY
│   ├── VIDEO_STOP_DELAY
│   ├── DEFAULT_CAMERA_MODE
│   └── DEFAULT_PHOTO_INTERVAL
│
├── FailsafeConfig
│   ├── BATTERY_CHECK_INTERVAL
│   ├── LINK_CHECK_INTERVAL
│   ├── HEARTBEAT_TIMEOUT
│   ├── BATTERY_WARNING
│   ├── BATTERY_CRITICAL
│   ├── BATTERY_EMERGENCY
│   ├── MIN_GPS_SATELLITES
│   ├── MIN_GPS_FIX_TYPE
│   ├── MAX_ALTITUDE_WARNING
│   ├── MAX_ALTITUDE_CRITICAL
│   ├── MIN_ALTITUDE_WARNING
│   ├── FAILSAFE_LEVELS
│   ├── AUTO_RESPONSE_ENABLED
│   ├── PAUSE_ON_CAUTION
│   ├── RTL_ON_CRITICAL
│   ├── EMERGENCY_LAND_ON_EMERGENCY
│   ├── GEOFENCE_ENABLED
│   ├── GEOFENCE_RADIUS
│   └── GEOFENCE_MAX_ALTITUDE
│
└── LoggingConfig
    ├── LOG_DIR
    ├── MISSION_DIR
    ├── RESEARCH_DIR
    ├── LOG_LEVEL
    ├── CONSOLE_LOG_LEVEL
    ├── FILE_LOG_LEVEL
    ├── LOG_FORMAT
    ├── DATE_FORMAT
    ├── LOG_TO_FILE
    ├── LOG_TO_CONSOLE
    └── MAX_LOG_SIZE
```

### Logging System

```
setup_logging()
        │
        ▼
┌───────────────────────┐
│ Configure Root Logger │
└───────────────────────┘
        │
        ├─────────────▶ File Handler (logs/drone.log)
        │                   │
        │                   ▼
        │           ┌───────────────┐
        │           │ File Logging  │
        │           │ (FILE_LEVEL)  │
        │           └───────────────┘
        │
        └─────────────▶ Console Handler
                            │
                            ▼
                    ┌────────────────┐
                    │ Console Output │
                    │ (CONSOLE_LEVEL)│
                    └────────────────┘

All modules use: logger = logging.getLogger(__name__)
```

---

## Safety Systems

### Multi-Layer Safety Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Safety Systems Overview                  │
└─────────────────────────────────────────────────────────────┘

Layer 1: Pre-flight Checks
├── Connection validation
├── GPS quality check
├── Battery level check
└── System status verification

Layer 2: In-Flight Monitoring
├── Background failsafe monitoring
│   ├── Battery level (continuous)
│   └── Connection/heartbeat (continuous)
├── On-demand safety checks
│   ├── GPS quality
│   ├── Altitude limits
│   └── Manual trigger

Layer 3: Emergency Response
├── WARNING level: Log only
├── CAUTION level: Pause mission
├── CRITICAL level: Abort & land
└── EMERGENCY level: Immediate RTL

Layer 4: Hardware Safeguards
├── ArduPilot internal failsafes
├── Radio link failsafe
├── Battery voltage failsafe
└── GPS failsafe
```


### Failsafe Trigger Conditions

```
Battery-Based Triggers:
├── Battery ≤ 25%: WARNING
├── Battery ≤ 15%: CRITICAL (land)
└── Battery ≤ 10%: EMERGENCY (RTL)

Connection-Based Triggers:
├── Heartbeat timeout > 30s: EMERGENCY
└── Connection lost: EMERGENCY

GPS-Based Triggers:
├── Satellites < 6: CRITICAL
└── Fix type < 3D: CRITICAL

Altitude-Based Triggers:
├── Altitude > 100m: WARNING
├── Altitude > 120m: CRITICAL
└── Altitude < 1m (in flight): WARNING
```

### Emergency Response Priorities

```
Priority 1: Maintain Vehicle Safety
├── Prevent crashes
├── Avoid unsafe maneuvers
└── Protect people/property

Priority 2: Preserve Vehicle
├── Emergency landing over crash
├── RTL over random landing
└── Controlled descent

Priority 3: Mission Integrity
├── Save mission data
├── Log emergency context
└── Preserve telemetry

Priority 4: Recovery
├── Safe landing location
├── Maintains GPS lock
└── Allows manual takeover
```

---

## System State Management

### System States

```
┌─────────────────────────────────────────────────────────────┐
│                    System State Machine                     │
└─────────────────────────────────────────────────────────────┘

UNINITIALIZED
        │
        │ drone.Start()
        ▼
INITIALIZING
        │
        │ Connection established
        ▼
CONNECTED
        │
        │ Subsystems created
        ▼
READY
        │
        ├─────────────────┐
        │                 │
        │ Mission Active  │ Manual Control
        │                 │
        ▼                 ▼
MISSION_RUNNING     MANUAL_CONTROL
        │                 │
        │                 │
        │ Mission Complete│
        │                 │
        └────────┬────────┘
                 │
                 ▼
            SHUTTING_DOWN
                 │
                 │ Cleanup complete
                 ▼
            SHUTDOWN
```

### Mission States

```
IDLE
        │
        │ execute_mission()
        ▼
ARMING
        │
        │ Armed
        ▼
TAKING_OFF
        │
        │ Altitude reached
        ▼
NAVIGATING
        │
        ├─────────────┐
        │             │
        │ Waypoint    │
        │ Reached     │
        │             │
        ▼             ▼
HOLDING    NEXT_WAYPOINT
        │             │
        │ Hold time   │
        │ elapsed     │
        │             │
        └─────────────┘
                 │
                 │ All waypoints complete
                 ▼
RETURNING
        │
        │ Home reached
        ▼
LANDING
        │
        │ Landed
        ▼
COMPLETE
```

---

## Extension Points

### Future Module Integration

```
Planned Modules:
├── Geofence Module
│   ├── Circular geofence
│   ├── Polygonal geofence
│   ├── Altitude ceiling
│   └── Geofence breach response
│
├── Path Planning Module
│   ├── Obstacle avoidance
│   ├── Path optimization
│   ├── Dynamic replanning
│   └── Traffic management
│
├── Data Logging Module
│   ├── High-frequency logging
│   ├── Flight data recording
│   ├── Mission logging
│   └── Data export
│
├── Communication Module
│   ├── Ground station link
│   ├── Remote monitoring
│   ├── Command relay
│   └── Status broadcasting
│
└── AI/ML Module
    ├── Object detection
    ├── Autonomous decision making
    ├── Predictive maintenance
    └── Adaptive flight patterns
```

---

## Development Guidelines

### Module Development Rules

1. **Single Responsibility**: Each module has one clear purpose
2. **Dependency Injection**: Pass dependencies via constructor
3. **Configuration First**: All parameters configurable via config.py
4. **Error Handling**: Comprehensive error handling with logging
5. **State Validation**: Check prerequisites before operations
6. **Safety First**: Never compromise safety for functionality
7. **Logging**: Log all significant operations and errors
8. **Type Hints**: Use type hints for better code clarity
9. **Documentation**: Comprehensive docstrings for all classes/methods
10. **Testing**: Each module should be independently testable

### Integration Guidelines

1. **Order Matters**: Initialize modules in dependency order
2. **Clean Shutdown**: Implement proper cleanup in reverse order
3. **Error Propagation**: Allow errors to propagate to main interface
4. **State Consistency**: Maintain consistent state across modules
5. **Thread Safety**: Use proper synchronization for shared resources
6. **Resource Management**: Properly manage connections and resources
7. **Callback Handling**: Implement robust callback mechanisms
8. **Configuration Validation**: Validate configuration on startup

---

This design document provides a comprehensive overview of the DroneNEA system architecture, module management, flowchart logics, and safety systems. All modules are designed to work together while maintaining loose coupling and high cohesion for maintainability and extensibility.