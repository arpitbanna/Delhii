import sys
import os

# Add parent directory to path to import core
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from core.vision import TrafficAnalyzer
from core.traffic_logic import TrafficController
import uvicorn
import time

app = FastAPI(title="Smart Traffic API")

# Enable CORS for streamit/react
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize singletons for the backend
analyzer = TrafficAnalyzer()
controller = TrafficController()

@app.on_event("startup")
async def startup_event():
    analyzer.start()

@app.on_event("shutdown")
async def shutdown_event():
    analyzer.stop()

@app.get("/system-status")
def get_system_status():
    metrics = analyzer.get_metrics()
    
    # Update controller with latest metrics to calculate signal logic
    signal_status = controller.update(
        lane_counts=metrics["lane_counts"],
        emergency_active=metrics["emergency_detected"]
    )
    
    # Format according to spec
    return {
        "Northbound": metrics["lane_counts"].get("Northbound", 0),
        "Southbound": metrics["lane_counts"].get("Southbound", 0),
        "Eastbound": metrics["lane_counts"].get("Eastbound", 0),
        "Westbound": metrics["lane_counts"].get("Westbound", 0),
        "active_lane": signal_status["active_lane"],
        "green_timer": signal_status["time_remaining"],
        "emergency_mode": metrics["emergency_detected"]
    }

@app.post("/emergency/override")
def trigger_emergency(active: bool):
    analyzer.set_emergency(active)
    return {"emergency_mode": active}

def video_streamer():
    while True:
        frame_bytes = analyzer.get_latest_frame_bytes()
        if frame_bytes:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        else:
            time.sleep(0.1)

@app.get("/video-feed")
def get_video_feed():
    return StreamingResponse(video_streamer(), media_type="multipart/x-mixed-replace; boundary=frame")

if __name__ == "__main__":
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
