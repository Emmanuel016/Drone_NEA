"""
Mission Planner Module
This module provides functionality for planning, loading, saving, and validating
drone missions. It integrates with the Navigation system to manage waypoint-based
flight operations.
"""
import csv
import json
import logging
import math
import re
from pathlib import Path
from typing import List, Dict, Optional, Any
from datetime import datetime

from drone.navigations import Waypoint, Navigation
from drone.config import config

# Configure module-specific logger
logger = logging.getLogger(__name__)

class MissionPlanner:
    """
    Mission Planner for managing drone flight missions.    
    Handles loading, saving, validating, and managing waypoint missions.
    """
    def __init__(self, navigation: Navigation):
        """
        Initialize the Mission Planner.
        Parameters: navigation: Navigation - Navigation system instance
        """
        self.navigation = navigation
        self.mission_dir = config.logging.MISSION_DIR
        self.mission_dir.mkdir(exist_ok=True)
        self.current_mission_file: Optional[Path] = None

    def _mission_path(self, filename: str, suffix: str = ".json") -> Optional[Path]:
        """Resolve a mission filename safely inside the mission directory."""
        if not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", filename):
            logger.error("Invalid mission filename")
            return None
        base = self.mission_dir.resolve()
        candidate = (base / f"{filename}{suffix}").resolve()
        if candidate.parent != base:
            logger.error("Mission path resolved outside mission directory")
            return None
        return candidate

    def _validate_waypoints(self, waypoints: List[Waypoint]) -> Dict[str, Any]:
        """Validate a candidate waypoint collection without mutating live state."""
        errors, warnings = [], []
        maximum = config.navigation.MAX_WAYPOINTS_PER_MISSION
        if not waypoints:
            errors.append("No waypoints in mission")
        if len(waypoints) > maximum:
            errors.append(f"Mission exceeds maximum waypoint count ({maximum})")
        valid_actions = {"none", "photo", "video_start", "video_stop"}
        for i, wp in enumerate(waypoints):
            values = {
                "latitude": wp.latitude, "longitude": wp.longitude,
                "altitude": wp.altitude, "hold time": wp.hold_time,
                "acceptance radius": wp.acceptance_radius, "camera delay": wp.camera_delay
            }
            numeric_ok = True
            for field, value in values.items():
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    errors.append(f"Waypoint {i+1}: {field} must be a finite number")
                    numeric_ok = False
            if not numeric_ok:
                continue
            if not config.flight.MIN_LATITUDE <= wp.latitude <= config.flight.MAX_LATITUDE:
                errors.append(f"Waypoint {i+1}: Invalid latitude {wp.latitude}")
            if not config.flight.MIN_LONGITUDE <= wp.longitude <= config.flight.MAX_LONGITUDE:
                errors.append(f"Waypoint {i+1}: Invalid longitude {wp.longitude}")
            if wp.altitude < 0 or wp.altitude > config.flight.MAX_ALTITUDE:
                errors.append(f"Waypoint {i+1}: Altitude outside permitted data range")
            if wp.hold_time < 0:
                errors.append(f"Waypoint {i+1}: Negative hold time")
            if wp.acceptance_radius <= 0:
                errors.append(f"Waypoint {i+1}: Invalid acceptance radius")
            if not isinstance(wp.camera_action, str) or wp.camera_action not in valid_actions:
                errors.append(f"Waypoint {i+1}: Invalid camera action")
            if wp.camera_delay < 0:
                errors.append(f"Waypoint {i+1}: Negative camera delay")
        if not errors:
            for i in range(len(waypoints) - 1):
                distance = self.navigation.calculate_distance(waypoints[i], waypoints[i + 1])
                if not math.isfinite(distance):
                    errors.append(f"Waypoints {i+1} and {i+2}: Invalid distance")
                elif distance < 2:
                    errors.append(f"Waypoints {i+1} and {i+2} are too close ({distance:.1f}m)")
        return {"valid": not errors, "errors": errors, "warning": warnings, "waypoint_count": len(waypoints)}
    
    def create_mission_from_dict(self, mission_data: Dict[str, Any]) -> bool:
        """Validate a complete candidate mission before replacing current waypoints."""
        try:
            if not isinstance(mission_data, dict) or not isinstance(mission_data.get("waypoints"), list):
                logger.error("Mission data must contain a waypoint list")
                return False
            candidate = [Waypoint.from_dict(item) for item in mission_data["waypoints"]]
            result = self._validate_waypoints(candidate)
            if not result["valid"]:
                logger.warning("Mission creation rejected: %s", result["errors"])
                return False
            self.navigation.waypoints[:] = candidate
            logger.info("Mission created with %s waypoints", len(candidate))
            return True
        except (KeyError, TypeError, ValueError) as exc:
            logger.error("Invalid mission data format: %s", exc)
            return False

    def load_mission(self, filename: str) -> bool:
        """Load and validate a mission transactionally; preserve current state on failure."""
        mission_file = self._mission_path(filename)
        if mission_file is None or not mission_file.is_file():
            logger.error("Mission file not found or invalid")
            return False
        try:
            with mission_file.open("r", encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, dict) or not isinstance(data.get("waypoints"), list):
                logger.error("Mission file must contain a waypoint list")
                return False
            candidate = [Waypoint.from_dict(item) for item in data["waypoints"]]
            if config.mission.VALIDATE_ON_LOAD:
                result = self._validate_waypoints(candidate)
                if not result["valid"]:
                    logger.warning("Mission validation failed: %s", result["errors"])
                    return False
            self.navigation.waypoints[:] = candidate
            self.current_mission_file = mission_file
            logger.info("Mission loaded from %s with %s waypoints", mission_file, len(candidate))
            return True
        except (json.JSONDecodeError, KeyError, TypeError, ValueError, OSError) as exc:
            logger.error("Error loading mission: %s", exc)
            return False

    def save_mission(self, filename: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Save the current mission to a JSON file.
        Parameters:
            filename: str - Name for the mission file (without extension)
            metadata: Optional[Dict] - Additional mission metadata
        Returns:
            bool - True if mission saved successfully, False otherwise
        """
        if not self.navigation.waypoints:
            logger.warning("No waypoints to save")
            return False
        mission_file = self._mission_path(filename)
        if mission_file is None:
            return False
        try:
            # Convert waypoints to dictionary format
            waypoints_data = []
            for waypoint in self.navigation.waypoints:
                waypoints_data.append(waypoint.to_dict())
            
            # Create mission data structure
            mission_data = {
                'name': filename,
                'created': datetime.now().isoformat(),
                'waypoints': waypoints_data,
                'total_waypoints': len(waypoints_data)
            }
            # Add metadata if provided
            if metadata:
                mission_data['metadata'] = metadata
            if config.mission.VALIDATE_ON_SAVE:
                validation_result = self._validate_waypoints(self.navigation.waypoints)
                if not validation_result['valid']:
                    logger.warning(f"Mission has validation issues: {validation_result['errors']}")
                    return False
            # Save to file
            with open(mission_file, 'w') as f:
                json.dump(mission_data, f, indent=2)
            self.current_mission_file = mission_file
            logger.info(f"Mission saved to: {mission_file}")
            return True

        except Exception as e:
            logger.error(f"Error saving mission: {e}")
            return False
    
    def list_missions(self) -> List[str]:
        """
        List all available mission files.
        Returns: List[str] - List of mission filenames (without extension)
        """
        missions = []
        for file in self.mission_dir.glob("*.json"):
            missions.append(file.stem)
        return sorted(missions)
    
    def delete_mission(self, filename: str) -> bool:
        """
        Delete a mission file.
        Parameters:
            filename: str - Name of the mission file (without extension)
        Returns:
            bool - True if mission deleted successfully, False otherwise
        """
        mission_file = self._mission_path(filename)
        if mission_file is None or not mission_file.exists():
            logger.error(f"Mission file not found: {mission_file}")
            return False
        
        try:
            mission_file.unlink()
            logger.info(f"Mission deleted: {mission_file}")
            # Clear current mission file reference if it was the deleted one
            if self.current_mission_file == mission_file:
                self.current_mission_file = None
            return True
            
        except Exception as e:
            logger.error(f"Error deleting mission: {e}")
            return False
    
    def validate_mission(self) -> Dict[str, Any]:
        """Validate the currently selected mission without changing it."""
        return self._validate_waypoints(self.navigation.waypoints)
    
    def get_mission_summary(self) -> Dict[str, Any]:
        """
        Get a summary of the current mission.
        Returns:
            Dict - Mission summary information
        """
        if not self.navigation.waypoints:
            return {
                'waypoint_count': 0,
                'total_distance': 0,
                'min_altitude': 0,
                'max_altitude': 0,
                'estimated_time': 0
            }
        
        # Calculate mission statistics
        total_distance = 0
        min_altitude = float('inf')
        max_altitude = float('-inf')
        
        for i, waypoint in enumerate(self.navigation.waypoints):
            # Track altitude range
            min_altitude = min(min_altitude, waypoint.altitude)
            max_altitude = max(max_altitude, waypoint.altitude)
            
            # Calculate distance between consecutive waypoints
            if i > 0:
                previous = self.navigation.waypoints[i-1]
                total_distance += self.navigation.calculate_distance(previous, waypoint)
        
        # Estimate flight time (assuming 5 m/s average speed)
        estimated_time = total_distance / 5  # seconds
        return {
            'waypoint_count': len(self.navigation.waypoints),
            'total_distance': round(total_distance, 1),
            'min_altitude': round(min_altitude, 1) if min_altitude != float('inf') else 0,
            'max_altitude': round(max_altitude, 1) if max_altitude != float('-inf') else 0,
            'estimated_time': round(estimated_time, 1),
            'current_file': self.current_mission_file.name if self.current_mission_file else None
        }
    
    def export_mission_to_csv(self, filename: str) -> bool:
        """
        Export the current mission to a CSV file.
        Parameters:
            filename: str - Name for the CSV file (without extension)
        Returns:
            bool - True if export successful, False otherwise
        """
        
        csv_file = self._mission_path(filename, suffix=".csv")
        if csv_file is None:
            return False
        
        if not self.navigation.waypoints:
            logger.warning("No waypoints to export")
            return False
        try:
            with open(csv_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['Waypoint', 'Latitude', 'Longitude', 'Altitude', 'Hold Time', 'Acceptance Radius'])
                for i, waypoint in enumerate(self.navigation.waypoints):
                    writer.writerow([
                        i + 1,
                        waypoint.latitude,
                        waypoint.longitude,
                        waypoint.altitude,
                        waypoint.hold_time,
                        waypoint.acceptance_radius
                    ])
            
            logger.info(f"Mission exported to CSV: {csv_file}")
            return True
        except Exception as e:
            logger.error(f"Error exporting mission to CSV: {e}")
            return False

# Standalone test
if __name__ == "__main__":
    import sys
    sys.path.append(str(Path(__file__).resolve().parent.parent))
    
    from drone.connection import Connection
    from drone.control import Control
    from drone.telemetry import Telemetry
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s, %(levelname)s: %(message)s'
    )
    
    # Create mock navigation for testing
    class MockNavigation:
        def __init__(self):
            self.waypoints = []
        
        def clear_waypoints(self):
            self.waypoints.clear()
        
        def add_waypoint(self, waypoint):
            self.waypoints.append(waypoint)
        
        def calculate_distance(self,wp1, wp2):
            return 10.0  # Mock distance
    
    # Test mission planner
    mock_nav = MockNavigation()
    planner = MissionPlanner(mock_nav)
    
    # Create a test mission
    from drone.navigations import Waypoint
    mock_nav.add_waypoint(Waypoint(-35.3632620, 149.1652370, 10.0, hold_time=2))
    mock_nav.add_waypoint(Waypoint(-35.3632700, 149.1652450, 15.0))
    mock_nav.add_waypoint(Waypoint(-35.3632800, 149.1652550, 20.0, hold_time=5))
    
    # Test save
    print("Testing save mission...")
    planner.save_mission("second_mission")
    
    # Test list
    print(f"Available missions: {planner.list_missions()}")
    
    # Test validation
    print("Testing validation...")
    validation = planner.validate_mission()
    print(f"Valid: {validation['valid']}")
    if validation['errors']:
        print(f"Errors: {validation['errors']}")
    
    # Test summary
    print("Testing mission summary...")
    summary = planner.get_mission_summary()
    print(f"Summary: {summary}")
    
    # Test export
    print("Testing CSV export...")
    planner.export_mission_to_csv("test_mission")
    
    # Test load
    print("Testing load mission...")
    mock_nav.clear_waypoints()
    planner.load_mission("test_mission")
    print(f"Loaded {len(mock_nav.waypoints)} waypoints")
    
    print("Mission planner tests completed!")