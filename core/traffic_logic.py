import time
from typing import Dict, Any, List

def calculate_signal_timing(lane_counts: Dict[str, int]) -> Dict[str, int]:
    """
    Deprecated function. The system now relies on fixed signal timing 
    cycling through all four intersection directions.
    """
    return {}


class TrafficController:
    """
    Manages the state and switching logic of the global traffic signals at an intersection.
    It tracks the currently active green direction, how long it has been active, and 
    handles normal rotational switching as well as emergency overrides.
    """
    
    def __init__(self) -> None:
        """
        Initializes the traffic controller with default values.
        """
        self.current_green_direction: str = "Northbound"
        self.last_switch_time: float = time.time()
        self.signal_cycle_timer: int = 15  # fixed green time for all directions
        self.time_in_current_state: float = 0.0
        
        self.lanes: List[str] = ["Northbound", "Southbound", "Eastbound", "Westbound"]
        
    def update(self, vehicle_counts: Dict[str, int], emergency_active: bool) -> Dict[str, Any]:
        """
        Updates the traffic signal state. The single camera tracks only Northbound density,
        but the global controller cycles through all 4 intersection directions.
        """
        if emergency_active:
            # Emergency override: create a green corridor on Northbound
            return {
                "active_lane": "EMERGENCY OVERRIDE - Northbound",
                "time_remaining": 99,
                "lane_timings": {lane: 0 for lane in self.lanes}
            }
            
        elapsed: float = time.time() - self.last_switch_time
        
        # If time is up, switch to next direction in rotation
        if elapsed >= self.signal_cycle_timer:
            current_idx: int = self.lanes.index(self.current_green_direction)
            next_idx: int = (current_idx + 1) % len(self.lanes)
            
            self.current_green_direction = self.lanes[next_idx]
            self.last_switch_time = time.time()
            elapsed = 0.0
            
        return {
            "active_lane": self.current_green_direction,
            "time_remaining": max(0, int(self.signal_cycle_timer - elapsed)),
            "lane_timings": {lane: self.signal_cycle_timer for lane in self.lanes}
        }
