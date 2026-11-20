"""
TelemetryManager for managing background telemetry updates and WebSocket emissions.
"""

import threading
import time
import logging

logger = logging.getLogger(__name__)


class TelemetryManager:
    """Manages background telemetry updates and WebSocket emissions."""

    def __init__(self, socketio, drone):
        self.socketio = socketio
        self.drone = drone
        self.running = False
        self.thread = None
        self.heartbeat_timeout = 5.0  # seconds before telemetry is considered stale
    
    def start(self):
        """Start the background telemetry thread."""
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._telemetry_loop, daemon=True)
            self.thread.start()
            logger.info("TelemetryManager thread started")
        else:
            logger.warning("TelemetryManager thread already running")
    
    def stop(self):
        """Stop the background telemetry thread."""
        self.running = False
        logger.info("Stopping TelemetryManager thread")
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=5)
            if self.thread.is_alive():
                logger.warning("TelemetryManager thread did not stop gracefully")
            else:
                logger.info("TelemetryManager thread stopped gracefully")
        else:
            logger.info("TelemetryManager thread was not running")
    
    def _telemetry_loop(self):
        """Background thread to emit telemetry updates to connected clients."""
        logger.info("TelemetryManager loop started")
        while self.running:
            try:
                telemetry_data = self._get_telemetry_snapshot()
                logger.debug(f"Emitting telemetry: connected={telemetry_data['connected']}, "
                           f"stale={telemetry_data['stale']}, battery={telemetry_data.get('battery')}")
                self.socketio.emit('telemetry_update', telemetry_data)

                # Update failsafe heartbeat timestamp when receiving fresh telemetry
                if telemetry_data['connected'] and not telemetry_data['stale']:
                    if hasattr(self.drone, 'failsafe') and self.drone.failsafe:
                        self.drone.failsafe.update_heartbeat()
            except Exception as e:
                logger.error(f"Telemetry update error: {e}")

            time.sleep(0.5)  # Update every 500ms
        logger.info("TelemetryManager loop ended")
    
    def _get_telemetry_snapshot(self):
        """
        Build a single telemetry snapshot from cached messages.
        Reads latest cached messages once per update to avoid repeated requests.
        Tracks heartbeat timestamp to detect stale telemetry.
        """
        is_connected = self.drone.is_connected()
        telemetry_data = {
            'connected': is_connected,
            'stale': False,
            'position': {'latitude': 0.0, 'longitude': 0.0, 'altitude': 0.0},
            'attitude': {'roll': 0.0, 'pitch': 0.0, 'yaw': 0.0},
            'battery': 0.0,
            'speed': 0.0,
            'gps': {'satellites': 0, 'fix_type': 0},
            'armed': False,
            'mode': 'Unknown',
            'last_heartbeat_age': None
        }

        if not is_connected or not hasattr(self.drone, 'message_receiver') or not self.drone.message_receiver:
            return telemetry_data

        try:
            receiver = self.drone.message_receiver
            current_time = time.monotonic()

            # Get heartbeat timestamp first to determine staleness
            heartbeat_timestamp = receiver.get_message_timestamp('HEARTBEAT')
            if heartbeat_timestamp:
                telemetry_data['last_heartbeat_age'] = current_time - heartbeat_timestamp
                telemetry_data['stale'] = telemetry_data['last_heartbeat_age'] > self.heartbeat_timeout

            # Build snapshot from cached messages (single read per message type)
            cached_messages = receiver.get_all_cached_messages()

            # Position from GLOBAL_POSITION_INT
            pos_msg = cached_messages.get('GLOBAL_POSITION_INT')
            if pos_msg:
                telemetry_data['position'] = {
                    'latitude': pos_msg.lat / 1e7,
                    'longitude': pos_msg.lon / 1e7,
                    'altitude': pos_msg.relative_alt / 1000
                }

            # Attitude from ATTITUDE
            att_msg = cached_messages.get('ATTITUDE')
            if att_msg:
                telemetry_data['attitude'] = {
                    'roll': att_msg.roll,
                    'pitch': att_msg.pitch,
                    'yaw': att_msg.yaw
                }

            # Battery from SYS_STATUS
            batt_msg = cached_messages.get('SYS_STATUS')
            if batt_msg:
                telemetry_data['battery'] = batt_msg.battery_remaining if batt_msg.battery_remaining >= 0 else 0

            # Speed from GLOBAL_POSITION_INT
            if pos_msg:
                v_forward = pos_msg.vx / 100
                v_right = pos_msg.vy / 100
                v_up = pos_msg.vz / 100
                telemetry_data['speed'] = (v_forward**2 + v_right**2 + v_up**2)**0.5

            # GPS from GPS_RAW_INT
            gps_msg = cached_messages.get('GPS_RAW_INT')
            if gps_msg:
                telemetry_data['gps'] = {
                    'satellites': gps_msg.satellites_visible,
                    'fix_type': gps_msg.fix_type
                }

            # Armed status from master
            telemetry_data['armed'] = self.drone.telemetry.is_armed() if hasattr(self.drone, 'telemetry') else False

            # Flight mode from master
            telemetry_data['mode'] = self.drone.telemetry.get_flight_mode() if hasattr(self.drone, 'telemetry') else 'Unknown'

        except Exception as e:
            logger.error(f"Error building telemetry snapshot: {e}")

        return telemetry_data
