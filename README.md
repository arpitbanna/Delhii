# Dynamic AI Traffic Flow Optimizer & Emergency Grid

Real-time urban traffic management powered by computer vision and dynamic right-of-way logic to streamline intersection bottlenecks and guarantee rapid emergency vehicle clearance.

## Problem Statement
City intersections are plagued by outdated, hardcoded traffic light schedules that ignore real-time vehicle densities. This causes severe congestion and significantly delays emergency responders like ambulances. 

## Solution Overview
This prototype implements an **AI-driven traffic controller** that:
- Uses **YOLOv8** to actively detect and count vehicles across 4 distinct lanes.
- Drives a simulated **directional signal cycle** dynamically routing `Green` and `Red` states automatically.
- Integrates a real-time **Streamlit Dashboard** for monitoring the global intersection status and live camera inference.
- Provides an **Ambulance Override Protocol** that freezes standard rotation to create an immediate green corridor.

---

## System Architecture

The project follows a modular, microservice-style layout:

```text
project-root/
│
├── api/
│   └── main.py                 # FastAPI backend managing signal states and routing the video feed
│
├── core/
│   ├── vision.py               # Background OpenCV/YOLO thread analyzing lane density in real-time
│   └── traffic_logic.py        # Controller that tracks global cycle state (Northbound > Southbound...)
│
├── dashboard/
│   └── app.py                  # Streamlit UI showing density cards and the live video stream
│
├── config/
│   └── lane_config.json        # Holds precise polygon map arrays for camera perspective geometry
│
├── data/
│   └── traffic.mp4             # Sample video input simulating a camera feed 
│
└── utils/
    └── helpers.py              # Download utilities for bootstrapping missing sample media
```

---

## Tech Stack

- **Python 3.10+**: Core programming environment
- **OpenCV**: Video frame manipulation and graphic overlay processing
- **YOLOv8 (Ultralytics)**: State-of-the-art vehicle object detection framework
- **FastAPI**: Asynchronous REST backend hosting the metric endpoints and MJPEG video stream
- **Streamlit**: Interactive frontend displaying dynamic stats and controls

---

## Features

- **Real-time Vehicle Detection:** Draws dynamic bounding boxes and perspective lane trapezoids directly onto the live feed.
- **Dynamic Traffic Signal Simulation:** Shifts the "Current Green Light" across Northbound, Southbound, Eastbound, and Westbound directions based on a structured rotational timer.
- **Lane-level Traffic Density Monitoring:** Automatically slices overall density out into `Lane 1`, `Lane 2`, `Lane 3`, and `Lane 4`.
- **Emergency Ambulance Override:** Dashboard button halts all regular traffic rotation to instantly prioritize a selected corridor.

---

## How to Run the Project

### 1. Install Dependencies
Make sure you are in the project root and have activated your virtual environment:
```bash
pip install -r requirements.txt
```

*(Note: YOLOv8 will automatically download its initial model weights on first run.)*

### 2. Run the FastAPI Backend Server
Open a terminal, activate your environment, and spin up the backend API thread:
```bash
python api/main.py
```
*(Leave this terminal running in the background).*

### 3. Run the Streamlit Dashboard
Open a second terminal, activate the same environment, and execute the frontend script:
```bash
streamlit run dashboard/app.py
```
Your active dashboard will automatically open at `http://localhost:8501`.
