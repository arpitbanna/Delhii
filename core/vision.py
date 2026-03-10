import cv2
import numpy as np
import threading
import torch
import streamlink
from ultralytics import YOLO

# Fix for PyTorch 2.6+ weights_only security change
# Force torch.load to use weights_only=False globally inside this script
_original_load = torch.load
def _safe_load(*args, **kwargs):
    kwargs["weights_only"] = False
    return _original_load(*args, **kwargs)
torch.load = _safe_load

def get_live_stream_url(youtube_url):
    try:
        streams = streamlink.streams(youtube_url)
        return streams["best"].url if "best" in streams else streams[list(streams.keys())[0]].url
    except Exception as e:
        print(f"Failed to extract live stream: {e}")
        return "data/traffic.mp4" # fallback
        
class TrafficAnalyzer:
    # Use the new Fresno US Live Cam specified by user
    def __init__(self, video_source="https://www.youtube.com/watch?v=1xl0hX-nF2E"):
        # Resolve the raw m3u8 stream url from youtube
        self.raw_source = video_source
        self.video_source = get_live_stream_url(video_source)
        self.model = YOLO("yolov8n.pt")
        
        # COCO Classes: car(2), motorcycle(3), bus(5), truck(7)
        self.target_classes = [2, 3, 5, 7]
        
        self.current_frame = None
        self.annotated_frame = None
        self.frame_ready = threading.Event()
        
        self.lane_counts = {"Northbound": 0, "Southbound": 0, "Eastbound": 0, "Westbound": 0}
        
        # Simulation override for demo purposes
        self.force_emergency = False 
        
        self.running = False
        self.thread = None
        
        # Define perspective lane polygons (approximate for typical intersections)
        # Using [x, y] coordinates
        self.lane_polygons = {
            "Northbound": np.array([[300, 300], [500, 300], [450, 150], [350, 150]], np.int32),
            "Southbound": np.array([[600, 300], [800, 300], [700, 150], [620, 150]], np.int32),
            "Eastbound": np.array([[100, 450], [350, 450], [300, 350], [150, 350]], np.int32),
            "Westbound": np.array([[700, 450], [950, 450], [900, 350], [750, 350]], np.int32)
        }
        self.polygons_scaled = False

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._process_video, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()

    def set_emergency(self, state: bool):
        self.force_emergency = state

    def _process_video(self):
        cap = cv2.VideoCapture(self.video_source)
        if not cap.isOpened():
            print(f"Failed to open video source {self.video_source}")
            return
            
        while self.running:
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
            
            counts = {lane: 0 for lane in self.lane_polygons}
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
                    if cv2.pointPolygonTest(poly, (cx, cy), False) >= 0:
                        counts[lane] += 1
                        break # Vehicle belongs to only one lane
                
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (255, 255, 255), 1)

            # Draw polygon overlays
            overlay = annotated.copy()
            for lane, poly in self.lane_polygons.items():
                count = counts[lane]
                
                # Congestion color logic
                if count > 20:
                    color = (0, 0, 255) # BGR Red
                elif count >= 8:
                    color = (0, 165, 255) # BGR Orange
                else:
                    color = (0, 255, 0) # BGR Green
                    
                # Fill polygon
                cv2.fillPoly(overlay, [poly], color)
                cv2.polylines(annotated, [poly], True, (255,255,255), 2)
                
                # Draw text roughly at center of polygon
                M = cv2.moments(poly)
                cx_poly = int(M['m10']/M['m00']) if M['m00'] != 0 else poly[0][0]
                cy_poly = int(M['m01']/M['m00']) if M['m00'] != 0 else poly[0][1]
                
                cv2.putText(annotated, str(count), (cx_poly - 10, cy_poly), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)

            # alpha blend
            annotated = cv2.addWeighted(overlay, 0.25, annotated, 0.75, 0)
            
            self.lane_counts = counts
            
            if self.force_emergency:
                cv2.putText(annotated, "EMERGENCY OVERRIDE", (30, 50), 
                            cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 4)
            
            self.annotated_frame = annotated
            self.frame_ready.set()
            
            # small sleep to avoid maxing out CPU unnecessarily for file
            cv2.waitKey(1)

        cap.release()

    def get_latest_frame_bytes(self):
        self.frame_ready.wait()
        if self.annotated_frame is not None:
            ret, buffer = cv2.imencode('.jpg', self.annotated_frame)
            return buffer.tobytes() if ret else None
        return None
        
    def get_metrics(self):
        return {
            "lane_counts": self.lane_counts,
            "emergency_detected": self.force_emergency,
            "total_vehicles": sum(self.lane_counts.values())
        }
