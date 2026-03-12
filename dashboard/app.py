import streamlit as st
import requests
import time

API_URL = "http://localhost:8000"

st.set_page_config(
    page_title="AI Traffic Optimizer",
    page_icon="🚥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for UI aesthetics including glassmorphism and animations
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Background Gradient via stApp */
    .stApp {
        background: radial-gradient(circle at 15% 50%, #161b2a, #0b0f19);
        color: #e2e8f0;
    }
    
    /* Hide some default Streamlit elements for cleaner UI */
    #MainMenu {visibility: hidden;}
    header {visibility: hidden;}
    footer {visibility: hidden;}
    
    .glass-card {
        background: rgba(30, 41, 59, 0.4);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 16px;
        padding: 20px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
        margin-bottom: 16px;
        transition: transform 0.3s ease, box-shadow 0.3s ease;
    }
    
    .glass-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 40px 0 rgba(0, 0, 0, 0.5);
    }
    
    .glass-card.active-lane {
        border: 1px solid rgba(0, 255, 136, 0.4);
        background: rgba(0, 255, 136, 0.05);
        box-shadow: 0 0 25px rgba(0, 255, 136, 0.15);
    }
    
    .metric-title {
        color: #94a3b8;
        font-size: 1rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        margin-bottom: 8px;
    }
    
    .metric-value {
        font-size: 2rem;
        font-weight: 800;
        background: linear-gradient(90deg, #00ff88, #00b8ff);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    
    .emergency-alert {
        background: linear-gradient(90deg, #ff0055, #ff4000);
        color: white;
        padding: 16px;
        border-radius: 16px;
        text-align: center;
        font-weight: 800;
        font-size: 1.2rem;
        letter-spacing: 2px;
        box-shadow: 0 0 30px rgba(255, 0, 85, 0.6);
        animation: pulse 1.5s infinite;
        margin-bottom: 24px;
        border: 1px solid rgba(255, 255, 255, 0.2);
    }
    
    @keyframes pulse {
        0% { box-shadow: 0 0 20px rgba(255, 0, 85, 0.5); }
        50% { box-shadow: 0 0 45px rgba(255, 0, 85, 0.8); }
        100% { box-shadow: 0 0 20px rgba(255, 0, 85, 0.5); }
    }
    
    img.video-stream, img[data-testid="stImage"] {
        width: 100%;
        border-radius: 20px;
        border: 1px solid rgba(255, 255, 255, 0.15);
        box-shadow: 0 20px 50px rgba(0,0,0,0.5);
    }
    
    .signal-green {
        color: #00ff88;
        font-weight: 800;
        text-shadow: 0 0 15px rgba(0, 255, 136, 0.6);
    }
</style>
""", unsafe_allow_html=True)

st.title("🚥 Dynamic AI Traffic Flow Optimizer")
st.markdown("Real-time traffic management using computer vision and dynamic signal priority.")

# Sidebar for controls
with st.sidebar:
    st.header("Control Panel")
    
    st.subheader("Emergency Trigger")
    
    # We maintain emergency state in session state to show the right button
    if "emergency" not in st.session_state:
        st.session_state.emergency = False
        
    def toggle_emergency() -> None:
        """Callback to toggle the emergency override state on the backend API."""
        st.session_state.emergency = not st.session_state.emergency
        try:
            requests.post(f"{API_URL}/emergency/override?active={str(st.session_state.emergency).lower()}")
        except Exception as e:
            st.error(f"API Error: {e}")
            
    btn_label = "Deactivate Emergency" if st.session_state.emergency else "Trigger Ambulance Override"
    st.button(btn_label, on_click=toggle_emergency, use_container_width=True)
    
    st.markdown("---")
    st.write("**Simulation Info**")
    st.info("The system tracks vehicle density across 4 lanes and dynamically allocates green light time (10s to 45s). Selecting 'Ambulance Override' forces the active lane green immediately to establish a continuous corridor.")

col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("Live Traffic Feed & Vision Pipeline")
    # Stream the MJPEG natively via st.image referencing the stream URL
    st.image(f"{API_URL}/video-feed", use_column_width=True)

with col2:
    st.subheader("System Status")
    
    # Placeholders for dynamic content
    alert_placeholder = st.empty()
    active_lane_placeholder = st.empty()
    time_remaining_placeholder = st.empty()
    
    st.markdown("---")
    st.markdown("#### Current: Northbound (Camera View)")
    camera_light_status = st.empty()
    st.markdown("---")
    
    st.markdown("#### Vehicle Density")
    total_density_placeholder = st.empty()
    st.markdown("#### Lane Vehicle Density")
    density_placeholder = st.empty()

# Polling and UI update loop
try:
    # Fetch real-time status from the FastAPI backend
    response = requests.get(f"{API_URL}/system-status")
    if response.status_code == 200:
        data = response.json()
        
        is_emergency = data.get("emergency_mode", False)
        
        if is_emergency:
            alert_placeholder.markdown('<div class="emergency-alert">🚨 EMERGENCY MODE ACTIVE<br/>GREEN CORRIDOR: NORTHBOUND 🚨</div>', unsafe_allow_html=True)
        else:
            alert_placeholder.empty()
            
        active_lane = data.get("active_lane", "N/A")
        northbound_is_green = ("Northbound" in active_lane)
        
        active_lane_placeholder.markdown(f"**Current Green Light:** <span class='signal-green' style='color:#00b8ff;'>{active_lane}</span>", unsafe_allow_html=True)
        
        rem = data.get("green_timer", 0)
        if "EMERGENCY" in active_lane:
            time_remaining_placeholder.markdown("### Next Change In: **N/A (HELD)**")
            camera_light_status.markdown("##### Current Light Status: <span style='color:#00ff88; font-weight:bold;'>Green (Emergency)</span>", unsafe_allow_html=True)
        else:
            color = "green" if rem > 5 else "red"
            time_remaining_placeholder.markdown(f"### Next Change In: <span style='color:{color}'>{rem}s</span>", unsafe_allow_html=True)
            
            if northbound_is_green:
                camera_light_status.markdown("##### Current Light Status: <span style='color:#00ff88; font-weight:bold;'>Green</span>", unsafe_allow_html=True)
            else:
                camera_light_status.markdown("##### Current Light Status: <span style='color:#ff0055; font-weight:bold;'>Red</span>", unsafe_allow_html=True)
        
        # Density metrics dictionary
        lanes = {
            "Lane 1": data.get("Lane_1", 0),
            "Lane 2": data.get("Lane_2", 0),
            "Lane 3": data.get("Lane_3", 0),
            "Lane 4": data.get("Lane_4", 0)
        }
        
        # Display Total Density at the top level
        total_density = sum(lanes.values())
        total_density_placeholder.markdown(f"**Total Intersection Vehicle Density on Northbound:** <span class='metric-value' style='font-size:1.5rem;'>{total_density}</span>", unsafe_allow_html=True)
        
        # Build HTML cards for each lane
        html_lanes = "<div>"
        for l, count in lanes.items():
            active_class = "active-lane" if (l == active_lane) else ""
            html_lanes += f"<div class='glass-card {active_class}'>"
            html_lanes += f"<div style='display:flex; justify-content:space-between; align-items:center;'>"
            html_lanes += f"<span class='metric-title'>{l}</span>"
            html_lanes += f"<span class='metric-value'>{count}</span>"
            html_lanes += "</div></div>"
        html_lanes += "</div>"
        density_placeholder.markdown(html_lanes, unsafe_allow_html=True)
        
except requests.exceptions.ConnectionError:
    alert_placeholder.error("API is offline. Ensure FastAPI is running on port 8000.")
    
# Sleep briefly before Streamlit reruns the script to continue polling
time.sleep(1)
st.rerun()


