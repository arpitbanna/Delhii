import cv2
import os
import json
import numpy as np
import threading
import torch
import streamlink
from ultralytics import YOLO
from typing import Dict, Any, Optional, List

# Fix for PyTorch 2.6+ weights_only security change
# Force torch.load to use weights_only=False globally inside this script
_original_load = torch.load
def _safe_load(*args: Any, **kwargs: Any) -> Any:
    """Safely loads PyTorch models by forcing weights_only=False due to YOLOv8 compatibility."""
    kwargs["weights_only"] = False
    return _original_load(*args, **kwargs)
torch.load = _safe_load

def get_live_stream_url(youtube_url: str) -> str:
    """
    Extracts raw m3u8 video stream URL from a YouTube live link.
    
    Args:
        youtube_url (str): The URL of the YouTube live stream.
        
    Returns:
        str: The raw stream URL or a fallback local path if extraction fails.
    """
    try:
        streams = streamlink.streams(youtube_url)
        return streams["best"].url if "best" in streams else streams[list(streams.keys())[0]].url
    except Exception as e:
        print(f"Failed to extract live stream: {e}")
        return "data/traffic.mp4" # fallback
        
class TrafficAnalyzer:
    """
    Handles real-time traffic video processing using YOLOv8.
    Detects vehicles mapping them to intersection lanes and outputs annotated frames.
    """
    def __init__(self, video_source: str = "https://www.youtube.com/watch?v=1xl0hX-nF2E") -> None:
        """
        Initializes the TrafficAnalyzer with a given stream source and loads the YOLOv8 model.
        """
        # Resolve the raw m3u8 stream url from youtube
        self.raw_source: str = video_source
        self.video_source: str = get_live_stream_url(video_source)
        
        # Ensure fallback path is absolute
        if self.video_source == "data/traffic.mp4":
            self.video_source = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "traffic.mp4")
            
        self.model: YOLO = YOLO("yolov8n.pt")
        
        # COCO Classes: car(2), motorcycle(3), bus(5), truck(7)
        self.target_classes: List[int] = [2, 3, 5, 7]
        
        self.current_frame: Optional[np.ndarray] = None
        self.annotated_frame: Optional[np.ndarray] = None
        self.frame_ready: threading.Event = threading.Event()
        
        self.vehicle_counts: Dict[str, int] = {"Lane 1": 0, "Lane 2": 0, "Lane 3": 0, "Lane 4": 0}
        self.northbound_green_active: bool = True
        
        # Simulation override for demo purposes
        self.force_emergency: bool = False 
        
        self.running: bool = False
        self.thread: Optional[threading.Thread] = None
        
        self.lane_labels: Dict[str, str] = {
            "Lane 1": "Lane 1",
            "Lane 2": "Lane 2",
            "Lane 3": "Lane 3",
            "Lane 4": "Lane 4"
        }
        self.lane_keys = ["Lane 1", "Lane 2", "Lane 3", "Lane 4"]
        self.lane_polygons: Dict[str, np.ndarray] = {}
        self.polygons_scaled: bool = False
        
        self._load_lane_config()

    def _load_lane_config(self) -> None:
        """Disabled in favor of direct user-mapped integer coordinates."""
        
        self.lane_polygons = {
            "Lane 1": np.array([
                [26, 848], [49, 988], [1089, 643], [818, 637]
            ], dtype=np.int32),
        
            "Lane 2": np.array([
                [17, 998], [507, 1058], [1375, 637], [1097, 639]
            ], dtype=np.int32),
        
            "Lane 3": np.array([
                [504, 1054], [1169, 1070], [1628, 648], [1370, 637]
            ], dtype=np.int32),
        
            "Lane 4": np.array([
                [1176, 1069], [1845, 1064], [1912, 659], [1627, 641]
            ], dtype=np.int32)
        }
        
        # User calibrated direct to 1920x1080 source
        self.polygons_scaled = True

    def start(self) -> None:
        """Starts the background video processing thread."""
        self.running = True
        self.thread = threading.Thread(target=self._process_video, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        """Stops the background video processing thread and releases resources."""
        self.running = False
        if self.thread:
            self.thread.join()

    def set_emergency(self, state: bool) -> None:
        """
        Manually trigger or untrigger emergency override.
        
        Args:
            state (bool): True to activate emergency protocol, False to deactivate.
        """
        self.force_emergency = state

    def _process_video(self) -> None:
        """
        Internal loop that continuously reads frames, detects vehicles, 
        assigns them to lanes, and updates the annotated frame buffer.
        """
        cap = cv2.VideoCapture(self.video_source)
        if not cap.isOpened():
            print(f"CRITICAL: Failed to open video source {self.video_source}")
            # Set a blank frame so the API doesn't hang
            if self.annotated_frame is None:
                self.annotated_frame = np.zeros((480, 640, 3), dtype=np.uint8)
            cv2.putText(self.annotated_frame, "VIDEO SOURCE ERROR", (50, 240), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            self.frame_ready.set()
            return
            
        while self.running:
            try:
                ret, frame = cap.read()
                if not ret:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                    
                h, w, _ = frame.shape
                
                # Scale polygons to video dimensions on first frame
                if not self.polygons_scaled:
                    # Assuming base reference dimensions were 1000x600 for the approx coordinates
                    base_w, base_h = 1000, 600
                    scale_x = w / base_w
                    scale_y = h / base_h
                    for lane in self.lane_polygons:
                        self.lane_polygons[lane] = np.int32(self.lane_polygons[lane] * [scale_x, scale_y])
                    self.polygons_scaled = True
                
                results = self.model.predict(frame, classes=self.target_classes, verbose=False)
                
                counts: Dict[str, int] = {lane: 0 for lane in self.lane_polygons}
                annotated = frame.copy()
                
                # Process detections first so we know counts
                for box in results[0].boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                    
                    # Check center of bottom edge (where tires touch ground) 
                    # Better than center for perspective intersections
                    cx = (x1 + x2) // 2
                    cy = y2
                    
                    # Check point against each polygon
                    for lane, poly in self.lane_polygons.items():
                        if cv2.pointPolygonTest(poly, (int(cx), int(cy)), False) >= 0:
                            counts[lane] += 1
                            break # Vehicle belongs to only one lane
                    
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), (255, 255, 255), 1)
    
                # Draw polygon overlays
                overlay = annotated.copy()
                for lane, poly in self.lane_polygons.items():
                    color = (0, 255, 0) if (self.northbound_green_active or self.force_emergency) else (0, 0, 255)
                    cv2.fillPoly(overlay, [poly], color)
                    
                # alpha blend
                annotated = cv2.addWeighted(overlay, 0.2, annotated, 0.8, 0)
    
                # Draw lines and text after alpha blend to make them crisp
                for lane, poly in self.lane_polygons.items():
                    count = counts[lane]
                    color = (0, 255, 0) if (self.northbound_green_active or self.force_emergency) else (0, 0, 255)
                    cv2.polylines(annotated, [poly], True, color, 2)
                    
                    # Draw text roughly at center of polygon
                    M = cv2.moments(poly)
                    cx_poly = int(M['m10']/M['m00']) if M['m00'] != 0 else poly[0][0]
                    cy_poly = int(M['m01']/M['m00']) if M['m00'] != 0 else poly[0][1]
                    
                    # Lane Label
                    label = self.lane_labels.get(lane, lane)
                    cv2.putText(annotated, label, (cx_poly - 40, cy_poly - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    # Count
                    cv2.putText(annotated, str(count), (cx_poly - 10, cy_poly + 30), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
                
                self.vehicle_counts = counts
                
                if self.force_emergency:
                    cv2.putText(annotated, "EMERGENCY OVERRIDE", (30, 50), 
                                cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 4)
                
                self.annotated_frame = annotated
                self.frame_ready.set()
                self.frame_ready.clear() # clear it so that we don't speed-loop the generator
                
                # small sleep to avoid maxing out CPU unnecessarily for file
                cv2.waitKey(1)
            except Exception as e:
                import traceback
                print("CRASH IN BACKGROUND THREAD:", e)
                traceback.print_exc()
                import time
                time.sleep(1)

        cap.release()

    def get_frame(self) -> Optional[np.ndarray]:
        """
        Retrieves the latest annotated frame.
        
        Returns:
            Optional[np.ndarray]: The annotated numpy frame, or None if unavailable.
        """
        # Timeout wait to prevent hanging if streamer dies
        if self.frame_ready.wait(timeout=2.0):
            return self.annotated_frame
        return None
        
    def get_metrics(self) -> Dict[str, Any]:
        """
        Fetches the latest calculated metrics for API consumption.
        
        Returns:
            Dict[str, Any]: Payload containing vehicle counts, emergency status, and total density.
        """
        return {
            "vehicle_counts": self.vehicle_counts.copy(),
            "emergency_detected": self.force_emergency,
            "total_density": sum(self.vehicle_counts.values())
        }
