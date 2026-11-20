"""
connection.py
Handles all communication between the project and an ArduPilot
vehicle through MAVLink.
Author: Emmanuel Ugwu
Project: DroneNEA
"""
import logging
import time
from pymavlink import mavutil
from drone.config import config
from drone.exceptions import ConnectionError as DroneConnectionError

# Configure module-specific logger
logger = logging.getLogger(__name__)

# Connection Class

class Connection:
    """
    Creates and manages a MAVLink connection to an ArduPilot vehicle.
    Responsibilities
    ----------------
    • Connect to the vehicle
    • Wait for a heartbeat
    • Disconnect safely
    • Reconnect if required
    • Provide access to the MAVLink master object
    • Display connection information
    """
    def __init__(self):
        """Initialise a new connection."""
        self.master = None
        self.connection_string = None
        self._connected = False

    def _check_connection(self):
        """
        Raises: DroneConnectionError If no connection exists.
        """
        if not self._connected:
            raise DroneConnectionError("Drone is not connected.")
        
    def connect(self, connection_string=None, baud=None, timeout=None) -> bool:
        """
        Connect to an ArduPilot vehicle.
        Parameters:
            connection_string: str MAVLink connection string.
            baud: int Serial baud rate (ignored for UDP/TCP).
            timeout: int Heartbeat timeout in seconds (uses config default if not provided).
        Returns: mavutil.mavfile Active MAVLink connection.
        Raises: DroneConnectionError If the connection cannot be established.
        """
        # Use config defaults if not provided
        if connection_string is None:
            connection_string = config.connection.get_default_connection()
        if baud is None:
            baud = config.connection.DEFAULT_BAUD
        if timeout is None:
            timeout = config.connection.HEARTBEAT_TIMEOUT

        if self._connected and self.master is not None:
            logger.warning("Already connected.")
            return self.master

        # Retry loop for MAVLink connection establishment only
        connection_attempt = 0
        for attempt in range(config.connection.MAX_RETRIES):
            try:
                logger.info("Connecting to ArduPilot...")
                logger.info(f"Using connection string: {connection_string} (attempt {attempt + 1}/{config.connection.MAX_RETRIES})")
                self.connection_string = connection_string
                self.master = mavutil.mavlink_connection(
                    connection_string,
                    baud=baud
                )
                logger.info("MAVLink connection established, waiting for heartbeat...")
                connection_attempt = attempt + 1
                break  # Connection established, exit retry loop

            except Exception as error:
                # Close failed connection and reset state before retry
                if self.master:
                    try:
                        self.master.close()
                    except Exception:
                        pass
                self.master = None
                self._connected = False
                self.connection_string = None

                logger.error(f"Connection failed: {type(error).__name__}: {error}")
                if attempt < config.connection.MAX_RETRIES - 1:
                    retry_delay = config.connection.RETRY_DELAY
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    time.sleep(retry_delay)
                else:
                    details = {
                        "attempts": config.connection.MAX_RETRIES,
                        "last_error": str(error)
                    }
                    raise DroneConnectionError(
                        f"Unable to establish MAVLink connection after {config.connection.MAX_RETRIES} attempts: {error}",
                        details=details
                    )
      
        heartbeat_timeout = config.connection.QUICK_FAIL_TIMEOUT if connection_attempt == 1 else timeout
        try:
            self.wait_for_heartbeat(heartbeat_timeout)
            if self._connected:
                logger.info("Connection established.")
            else:
                raise DroneConnectionError("Heartbeat not received.")

            self.print_connection_info()
            return self.master

        except DroneConnectionError as error:
            # Heartbeat failure - close connection and raise immediately (no retry)
            self.disconnect()
            logger.error(f"Heartbeat failed: {error}")
            raise

    def disconnect(self):
        """
        Close the MAVLink connection safely.
        """
        if self.master:
            self.master.close()
        self.master = None
        self.connection_string = None
        self._connected = False
        logger.info("Disconnected from ArduPilot.")

    def reconnect(self, connection_string=None, baud=None, timeout=None):
        """
        Disconnect then reconnect using the supplied settings.
        """
        # Use config defaults if not provided
        if connection_string is None:
            connection_string = config.connection.get_default_connection()
        if baud is None:
            baud = config.connection.DEFAULT_BAUD
        if timeout is None:
            timeout = config.connection.HEARTBEAT_TIMEOUT

        logger.info("Reconnecting...")
        self.disconnect()
        return self.connect(connection_string, baud, timeout)

    # Heartbeat

    def wait_for_heartbeat(self, timeout=None):
        """
        Wait until ArduPilot sends its first heartbeat.
        A heartbeat confirms that communication has been
        successfully established.
        Raises: DroneConnectionError If no heartbeat is received.
        """
        if timeout is None:
            timeout = config.connection.HEARTBEAT_TIMEOUT
        if self.master is None:
            raise DroneConnectionError("No MAVLink connection exists.")

        logger.info(f"Waiting for heartbeat (timeout: {timeout}s)...")
        start = time.time()
        try:
            Heartbeat = self.master.wait_heartbeat(timeout=timeout)
            if Heartbeat is None:
                raise DroneConnectionError(f"No heartbeat received within {timeout} seconds. Check connection.")
            self._connected = True
            elapsed = time.time() - start
            logger.info(
                "Heartbeat received "
                f"(System={self.master.target_system}, "
                f"Component={self.master.target_component})",
                f"Source System: {Heartbeat.get_srcSystem()}",
                f"Source Component: {Heartbeat.get_srcComponent()}",
                f"Autopilot: {Heartbeat.autopilot}",
                f"Vehicle Type: {Heartbeat.type}",
            )
            if config.logging.ENABLE_DEBUG:
                logger.info(f"Heartbeat received after {elapsed:.2f} seconds.")
                if elapsed > timeout:
                    logger.warning(f"Heartbeat took longer than expected ({timeout}s).")

            logger.info(f"Autopilot: {Heartbeat.autopilot}, Vehicle Type: {Heartbeat.type}")

            return Heartbeat
        except Exception as error:
            self._connected = False
            raise DroneConnectionError(f"Failed to receive heartbeat: {error}")

    # Utility Methods

    def get_master(self):
        #Return the active MAVLink connection.
        self._check_connection()
        return self.master
    
    def is_connected(self):
        #Returns bool: True if connected.
        return self._connected
    
    def print_connection_info(self):
        """
        Display information about the current connection.
        """
        self._check_connection()
        logger.info("\n" + "=" * 50)
        logger.info("Connection Information")
        logger.info("=" * 50)
        logger.info(f"Connection : {self.connection_string}")
        logger.info(f"System ID  : {self.master.target_system}")
        logger.info(f"Component  : {self.master.target_component}")
        logger.info(f"Mode       : {self.master.flightmode}")
        logger.info("=" * 50)

    # String Representation

    def __repr__(self):
        return (f"Connection("f"connected={self._connected}, "f"connection='{self.connection_string}')")

# Standalone Test

if __name__ == "__main__":
    connection = Connection()
    try:
        connection.connect()
    except ConnectionError as error:
        logger.error(error)
    finally:
        if connection.is_connected():
            connection.disconnect()