import cv2
import json
import os
import sys

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
CONFIG_FILE = os.path.join(CONFIG_DIR, "lane_config.json")

# Create config dir if it doesn't exist
os.makedirs(CONFIG_DIR, exist_ok=True)

points = []

def mouse_callback(event, x, y, flags, param):
    global points
    if event == cv2.EVENT_LBUTTONDOWN:
        if len(points) < 4:
            points.append([x, y])
            print(f"Point registered: ({x}, {y})")

def calibrate(video_source):
    global points
    
    print(f"Loading video source: {video_source}")
    cap = cv2.VideoCapture(video_source)
    if not cap.isOpened():
        print("Error: Could not open video source.")
        return
        
    ret, frame = cap.read()
    cap.release()
    
    if not ret:
        print("Error: Could not read frame from video.")
        return
        
    clone = frame.copy()
    cv2.namedWindow("Calibration")
    cv2.setMouseCallback("Calibration", mouse_callback)
    
    print("--------------------------------------------------")
    print("LANE CALIBRATION INSTRUCTIONS:")
    print("Click exactly 4 points on the road in this order:")
    print("1. Bottom-Left corner")
    print("2. Bottom-Right corner")
    print("3. Top-Right corner")
    print("4. Top-Left corner")
    print("Press 'c' to clear points. Press 'q' or 'ESC' to abort.")
    print("The script will automatically finish when 4 points are clicked.")
    print("--------------------------------------------------")
    
    while True:
        display = clone.copy()
        
        # Draw selected points and connecting lines
        for i, pt in enumerate(points):
            cv2.circle(display, tuple(pt), 5, (0, 0, 255), -1)
            cv2.putText(display, str(i + 1), (pt[0] + 10, pt[1] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            if i > 0:
                cv2.line(display, tuple(points[i - 1]), tuple(pt), (255, 0, 0), 2)
                
        if len(points) == 4:
            # Draw final closing line
            cv2.line(display, tuple(points[3]), tuple(points[0]), (255, 0, 0), 2)
            cv2.imshow("Calibration", display)
            cv2.waitKey(500) # Briefly show completed polygon before saving
            
            # Save config
            config = {
                "road_polygon": points
            }
            with open(CONFIG_FILE, "w") as f:
                json.dump(config, f, indent=4)
            print(f"Calibration saved successfully to {CONFIG_FILE}!")
            break
            
        cv2.imshow("Calibration", display)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord('c'):
            points = []
            print("Points cleared.")
        elif key == 27 or key == ord('q'):
            print("Calibration aborted.")
            break
            
    cv2.destroyAllWindows()

if __name__ == "__main__":
    # Resolve the youtube video source dynamically using identical logic to vision.py
    import subprocess
    try:
        import streamlink
        streams = streamlink.streams("https://www.youtube.com/watch?v=1xl0hX-nF2E")
        stream_url = streams["best"].url
        calibrate(stream_url)
    except Exception as e:
        print(f"Could not resolve youtube stream: {e}")
        print("Using local fallback data/traffic.mp4")
        calibrate("data/traffic.mp4")
