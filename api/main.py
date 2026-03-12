import sys
import os

# Add parent directory to path to import core modules when running this script directly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from core.vision import TrafficAnalyzer
from core.traffic_logic import TrafficController
from pydantic import BaseModel
import uvicorn
import time
import cv2
from typing import Dict, Any, Generator

app = FastAPI(title="Smart Traffic API", description="Backend API for the AI Traffic Flow Optimizer")

# Enable CORS for streamit/react frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize singletons for the backend vision pipeline and traffic logic
analyzer = TrafficAnalyzer()
controller = TrafficController()

class SystemStatusResponse(BaseModel):
    Lane_1: int
    Lane_2: int
    Lane_3: int
    Lane_4: int
    active_lane: str
    green_timer: int
    emergency_mode: bool

class EmergencyOverrideResponse(BaseModel):
    emergency_mode: bool

@app.on_event("startup")
async def startup_event() -> None:
    """Triggered when the FastAPI app starts. Begins the background YOLO processing thread."""
    analyzer.start()

@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Triggered when the FastAPI app shuts down. Safely stops the background vision thread."""
    analyzer.stop()

@app.get("/system-status", response_model=SystemStatusResponse)
def get_system_status() -> SystemStatusResponse:
    """
    Fetches the real-time lane densities from the vision pipeline, updates the signal 
    logic controller, and returns the current intersection status.
    """
    metrics = analyzer.get_metrics()
    
    # Update controller with latest metrics to calculate signal logic
    signal_status = controller.update(
        vehicle_counts=metrics["vehicle_counts"],
        emergency_active=metrics["emergency_detected"]
    )
    # Update vision analyzer's internal state so it can draw correct colors
    analyzer.northbound_green_active = ("Northbound" in signal_status["active_lane"])
    
    # Format according to spec
    return SystemStatusResponse(
        Lane_1=metrics["vehicle_counts"].get("Lane 1", 0),
        Lane_2=metrics["vehicle_counts"].get("Lane 2", 0),
        Lane_3=metrics["vehicle_counts"].get("Lane 3", 0),
        Lane_4=metrics["vehicle_counts"].get("Lane 4", 0),
        active_lane=signal_status["active_lane"],
        green_timer=signal_status["time_remaining"],
        emergency_mode=metrics["emergency_detected"]
    )

@app.post("/emergency/override", response_model=EmergencyOverrideResponse)
def trigger_emergency(active: bool) -> Dict[str, bool]:
    """
    Toggles the emergency vehicle override protocol.
    
    Args:
        active (bool): True to activate the continuous green corridor, False to resume normal operation.
    """
    analyzer.set_emergency(active)
    return {"emergency_mode": active}

def generate_frames() -> Generator[bytes, None, None]:
    """
    Generator function that continuously yields the latest annotated JPEG frame
    from the TrafficAnalyzer, formatted for multipart streaming.
    """
    while True:
        frame = analyzer.get_frame()
        if frame is not None:
            ret, buffer = cv2.imencode('.jpg', frame)
            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        else:
            time.sleep(0.1)

@app.get("/video-feed")
def video_feed() -> StreamingResponse:
    """
    Returns a multipart HTTP stream of the YOLO-annotated traffic video feed.
    """
    return StreamingResponse(generate_frames(), media_type="multipart/x-mixed-replace; boundary=frame")

if __name__ == "__main__":
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
