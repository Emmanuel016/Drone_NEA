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

            except Exception as e:
                logger.error(f"Telemetry update error: {e}")

            time.sleep(0.5)  # Update every 500ms
        logger.info("TelemetryManager loop ended")
    
    def _get_telemetry_snapshot(self):
        """Build a snapshot that distinguishes unavailable and stale values."""
        is_connected = self.drone.is_connected()
        telemetry_data = {
            'connected': is_connected,
            'stale': True,
            'position': {'latitude': None, 'longitude': None, 'altitude': None},
            'attitude': {'roll': None, 'pitch': None, 'yaw': None},
            'battery': None,
            'speed': None,
            'gps': {'satellites': None, 'fix_type': None},
            'armed': None,
            'mode': 'Unknown',
            'last_heartbeat_age': None,
            'field_status': {}
        }
        if not is_connected or not getattr(self.drone, 'message_receiver', None):
            return telemetry_data

        try:
            receiver = self.drone.message_receiver
            now = time.monotonic()
            timestamps = receiver.get_all_message_timestamps()
            cached = receiver.get_all_cached_messages()

            def fresh_message(message_type):
                stamp = timestamps.get(message_type)
                age = None if stamp is None else max(0.0, now - stamp)
                fresh = age is not None and age <= self.heartbeat_timeout
                telemetry_data['field_status'][message_type] = {
                    'available': message_type in cached,
                    'age_seconds': age,
                    'fresh': fresh
                }
                return cached.get(message_type) if fresh else None

            hb_age = None if timestamps.get('HEARTBEAT') is None else max(0.0, now - timestamps['HEARTBEAT'])
            telemetry_data['last_heartbeat_age'] = hb_age
            telemetry_data['stale'] = hb_age is None or hb_age > self.heartbeat_timeout

            pos = fresh_message('GLOBAL_POSITION_INT')
            if pos:
                telemetry_data['position'] = {
                    'latitude': pos.lat / 1e7,
                    'longitude': pos.lon / 1e7,
                    'altitude': pos.relative_alt / 1000
                }
                vx, vy, vz = pos.vx / 100, pos.vy / 100, pos.vz / 100
                telemetry_data['speed'] = (vx * vx + vy * vy + vz * vz) ** 0.5

            att = fresh_message('ATTITUDE')
            if att:
                telemetry_data['attitude'] = {'roll': att.roll, 'pitch': att.pitch, 'yaw': att.yaw}

            battery = fresh_message('SYS_STATUS')
            if battery and getattr(battery, 'battery_remaining', -1) >= 0:
                telemetry_data['battery'] = battery.battery_remaining

            gps = fresh_message('GPS_RAW_INT')
            if gps:
                telemetry_data['gps'] = {
                    'satellites': gps.satellites_visible,
                    'fix_type': gps.fix_type
                }

            # Vehicle state is shown only when a recent heartbeat exists.
            if not telemetry_data['stale'] and hasattr(self.drone, 'telemetry'):
                telemetry_data['armed'] = self.drone.telemetry.is_armed()
                telemetry_data['mode'] = self.drone.telemetry.get_flight_mode() or 'Unknown'
        except Exception as e:
            logger.error(f"Error building telemetry snapshot: {e}")
        return telemetry_data
