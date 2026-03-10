import time

def calculate_signal_timing(lane_counts: dict) -> dict:
    """
    Given the vehicles in each lane, return the allotted green time.
    Logic:
    If vehicles < 10 -> green time = 10s
    < 20 -> 20s
    < 40 -> 30s
    >= 40 -> 45s
    """
    timing_plan = {}
    for lane, count in lane_counts.items():
        if count < 10:
            timing_plan[lane] = 10
        elif count < 20:
            timing_plan[lane] = 20
        elif count < 40:
            timing_plan[lane] = 30
        else:
            timing_plan[lane] = 45
    return timing_plan

class TrafficController:
    def __init__(self):
        self.current_green_lane = "Northbound"
        self.last_switch_time = time.time()
        self.green_duration = 10 # default
        
        self.lanes = ["Northbound", "Southbound", "Eastbound", "Westbound"]
        
    def update(self, lane_counts: dict, emergency_active: bool):
        if emergency_active:
            # Emergency override: create green corridor
            # We assume ambulance is passing through the current lane
            # For prototype, we freeze the signal on "ALL RED" or force "EMERGENCY OVERRIDE"
            return {
                "active_lane": "EMERGENCY OVERRIDE",
                "time_remaining": 99,
                "lane_timings": {l: 0 for l in self.lanes}
            }
            
        timings = calculate_signal_timing(lane_counts)
        elapsed = time.time() - self.last_switch_time
        
        # If time is up, switch to next lane
        if elapsed >= self.green_duration:
            current_idx = self.lanes.index(self.current_green_lane)
            next_idx = (current_idx + 1) % len(self.lanes)
            self.current_green_lane = self.lanes[next_idx]
            self.green_duration = timings[self.current_green_lane]
            self.last_switch_time = time.time()
            elapsed = 0
            
        return {
            "active_lane": self.current_green_lane,
            "time_remaining": max(0, int(self.green_duration - elapsed)),
            "lane_timings": timings
        }
