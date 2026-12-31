"""
waypoint.py
Waypoint data class shared by navigation and survey pattern modules.
Author: Emmanuel Ugwu
Project: DroneNEA
"""

from typing import Tuple


class Waypoint:
    """Represents a single waypoint in a mission."""
    def __init__(self, latitude: float, longitude: float, altitude: float,
                 hold_time: float = 0, acceptance_radius: float = 5,
                 camera_action: str = "none", camera_delay: float = 0):
        """
        Initialize a waypoint.
        Parameters:
            latitude: float - Latitude in decimal degrees
            longitude: float - Longitude in decimal degrees
            altitude: float - Altitude in meters
            hold_time: float - Time to hold at waypoint in seconds
            acceptance_radius: float - Radius in meters to consider waypoint reached
            camera_action: str - Camera action ("none", "photo", "video_start", "video_stop")
            camera_delay: float - Additional delay after camera action in seconds
        """
        self.latitude = latitude
        self.longitude = longitude
        self.altitude = altitude
        self.hold_time = hold_time
        self.acceptance_radius = acceptance_radius
        self.camera_action = camera_action
        self.camera_delay = camera_delay
        self.pattern = None

    @classmethod
    def from_dict(cls, data):
        return cls(
                latitude=data["latitude"],
                longitude=data['longitude'],
            altitude=data['altitude'],
            hold_time=data.get('hold_time', 0),
            acceptance_radius=data.get('acceptance_radius', 5),
            camera_action=data.get('camera_action', 'none'),
            camera_delay=data.get('camera_delay', 0),
        )

    def to_dict(self) -> dict:
        """Convert waypoint to dictionary representation."""
        return {
            "latitude": self.latitude,
            "longitude": self.longitude,
            "altitude": self.altitude,
            "hold_time": self.hold_time,
            "acceptance_radius": self.acceptance_radius,
            "camera_action": self.camera_action,
            "camera_delay": self.camera_delay
        }

    def to_tuple(self) -> Tuple[float, float, float]:
        """Convert waypoint to tuple representation (lat, lon, alt)."""
        return (self.latitude, self.longitude, self.altitude)

    def __repr__(self):
        return (f"Waypoint(lat={self.latitude:.7f}, lon={self.longitude:.7f}, "
                f"alt={self.altitude:.1f}m, hold={self.hold_time}s)")
