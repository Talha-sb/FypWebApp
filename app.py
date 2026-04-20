from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from collector import (
    connect_obd,
    disconnect_obd,
    get_connection_status,
    start_drive_logging,
    stop_drive_logging,
    get_drive_status,
)
from analysis import analyse_drive
from scorer import calculate_score, build_shift_breakdown
from feedback import build_drive_feedback


# Base folder of the project.
BASE_DIR = Path(__file__).resolve().parent

# Folder where saved drive logs are stored.
DRIVE_LOGS_DIR = BASE_DIR / "drive_logs"
DRIVE_LOGS_DIR.mkdir(exist_ok=True)


# This function loads all saved CSV logs and prepares summary data
# so the Performance View page can show comparisons and charts.
def load_all_performance_data():
    # Find all CSV files in the drive_logs folder.
    all_files = list(DRIVE_LOGS_DIR.glob("*.csv"))

    rows = []

    # Go through each CSV file and try to analyse it.
    for csv_file in sorted(all_files):
        try:
            summary_data = run_analysis_pipeline(csv_file)
            score_result = summary_data["score_result"]

            # Store the important values from each file.
            rows.append({
                "file_name": csv_file.name,
                "source": "drive_logs" if csv_file.parent.name == "drive_logs" else "sample_logs",
                "average_shift_rpm": score_result["average_shift_rpm"],
                "overall_score": score_result["score"],
                "fuel_efficiency_rate": score_result["score"],
                "total_shifts": score_result["total_shifts"],
                "upshifts": score_result["upshifts"],
                "downshifts": score_result["downshifts"],
                "ideal_shifts": score_result["ideal"],
                "early_shifts": score_result["early"],
                "late_shifts": score_result["late"],
            })
        except Exception as e:
            print(f"[PERFORMANCE VIEW] Failed to analyse {csv_file.name}: {e}")

    # If no data was found, return an empty DataFrame.
    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)

    # Try to turn the file name into a datetime
    # if the file name follows the obd_log_YYYYMMDD_HHMMSS.csv format.
    def extract_datetime(name):
        try:
            base = name.replace("obd_log_", "").replace(".csv", "")
            return pd.to_datetime(base, format="%Y%m%d_%H%M%S")
        except Exception:
            return pd.NaT

    df["drive_datetime"] = df["file_name"].apply(extract_datetime)
    df = df.sort_values(by=["drive_datetime", "file_name"], na_position="last").reset_index(drop=True)

    return df




# Set basic Streamlit page settings.
st.set_page_config(
    page_title="Manual Mind",
    page_icon="🚗",
    layout="wide",
)


# This function injects custom CSS so the app looks more modern/styled.
def inject_css():
    st.markdown(
        """
        <style>
        .stApp {
            background: #f6f8fb;
        }

        /* Sidebar */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0f172a 0%, #111827 100%);
            border-right: 1px solid rgba(255,255,255,0.06);
        }

        section[data-testid="stSidebar"] .stRadio > div {
            gap: 0.65rem;
        }

        section[data-testid="stSidebar"] label[data-baseweb="radio"] {
            background: rgba(255,255,255,0.06);
            border: 1px solid rgba(255,255,255,0.08);
            border-radius: 16px;
            padding: 14px 16px;
            min-height: 58px;
            align-items: center;
            transition: all 0.2s ease;
            margin-bottom: 6px;
        }

        section[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {
            background: rgba(255,255,255,0.10);
            border-color: rgba(255,255,255,0.16);
            transform: translateY(-1px);
        }

        section[data-testid="stSidebar"] label[data-baseweb="radio"] p {
            color: white !important;
            font-size: 1rem !important;
            font-weight: 600 !important;
        }

        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] span,
        section[data-testid="stSidebar"] div {
            color: white !important;
        }

        /* MAIN PAGE TEXT - force dark */
        main .block-container,
        main .block-container *:not(button):not(button *):not([data-testid="stSidebar"]):not([data-testid="stSidebar"] *) {
            color: #0f172a !important;
        }

        /* Metric text */
        [data-testid="stMetricLabel"] *,
        [data-testid="stMetricValue"] *,
        [data-testid="stMetricDelta"] * {
            color: #0f172a !important;
        }

        /* Markdown / normal text */
        [data-testid="stMarkdownContainer"] *,
        [data-testid="stText"] *,
        [data-testid="stCaptionContainer"] * {
            color: #0f172a !important;
        }

        /* Buttons stay readable */
        div.stButton > button,
        div.stButton > button *,
        button[kind="primary"],
        button[kind="primary"] * {
            color: white !important;
        }

        /* Alerts keep readable text */
        [data-testid="stAlertContainer"] * {
            color: inherit !important;
        }

        .page-title {
            font-size: 2.1rem;
            font-weight: 800;
            color: #0f172a !important;
            margin-bottom: 0.2rem;
        }

        .page-subtitle {
            color: #1e293b !important;
            font-size: 1rem;
            margin-bottom: 1.5rem;
        }

        .summary-card {
            background: white;
            border-radius: 20px;
            padding: 20px;
            box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
            border: 1px solid #e5e7eb;
        }

        .hero-card {
            background: white;
            border-radius: 22px;
            padding: 26px;
            box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
            border: 1px solid #e5e7eb;
            min-height: 220px;
        }

        .hero-title {
            font-size: 1.25rem;
            font-weight: 800;
            color: #0f172a !important;
            margin-bottom: 0.5rem;
        }

        .hero-text {
            color: #475569 !important;
            line-height: 1.6;
            margin-bottom: 1rem;
        }

        .status-pill {
            display: inline-block;
            padding: 8px 12px;
            background: #eef2ff;
            color: #3730a3 !important;
            border-radius: 999px;
            font-size: 0.85rem;
            font-weight: 700;
            margin-bottom: 0.9rem;
        }

        div.stButton > button {
            border-radius: 14px;
            font-weight: 700;
            padding: 0.75rem 1rem;
            border: none;
        }

        .metric-box {
            background: white;
            border-radius: 18px;
            padding: 18px;
            border: 1px solid #e5e7eb;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# This function makes sure session state variables exist
# before the app starts using them.
def init_state():
    defaults = {
        "summary_data": None,
        "last_log_file": None,
        "selected_page": "Home",
        "shift_event_feed": [],
        "last_seen_shift_ts": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


# Helper function to change page and rerun the app.
def go_to(page_name: str):
    st.session_state.selected_page = page_name
    st.rerun()


# This function runs the full post-drive analysis pipeline
# for one CSV file.
def run_analysis_pipeline(csv_file):
    shifts = analyse_drive(csv_file)
    score_result = calculate_score(shifts)
    shift_breakdown = build_shift_breakdown(shifts)
    feedback_result = build_drive_feedback(score_result, shift_breakdown)

    return {
        "csv_file": str(csv_file),
        "shifts": shifts,
        "score_result": score_result,
        "shift_breakdown": shift_breakdown,
        "feedback": feedback_result,
    }


# Home page.
def render_home():
    st.markdown('<div class="page-title">Drive Sustainability App</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Monitor OBD connection, log drives and review gear-shift and sustainability feedback</div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns(2, gap="large")

    with left:
        st.markdown(
            """
            <div class="hero-card">
                <div class="status-pill">Live Vehicle Mode</div>
                <div class="hero-title">Connect to Your Vehicle</div>
                <div class="hero-text">
                    Use your device and OBD adapter to connect to the vehicle, begin a live drive
                    and capture RPM, speed, gear changes and shift events in real time
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Go to Connect OBD", use_container_width=True, key="home_connect_obd"):
            go_to("Connect OBD")

    with right:
        st.markdown(
            """
            <div class="hero-card">
                <div class="status-pill">Demo Mode</div>
                <div class="hero-title">Run a Demo Drive</div>
                <div class="hero-text">
                    Load one of your saved CSV logs and view the same journey summary, shift analysis
                    and sustainability feedback without needing the real OBD device connected
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Go to Demo Mode", use_container_width=True, key="home_demo_mode"):
            go_to("History/Demo Mode")


# Connect OBD page
def render_connect_obd():
    st.markdown('<div class="page-title">Connect to Vehicle</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Connect your device to the OBD adapter and confirm communication before starting a drive</div>',
        unsafe_allow_html=True,
    )

    # Get live connection state from collector.py
    status = get_connection_status()

    c1, c2 = st.columns([1, 1])

    with c1:
        st.markdown('<div class="summary-card">', unsafe_allow_html=True)
        st.write(f"**Status:** {'Connected' if status['connected'] else 'Not connected'}")
        st.write(f"**Message:** {status['message']}")
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        # Try to connect to the OBD adapter
        if st.button("Connect OBD", use_container_width=True):
            result = connect_obd()
            if result["connected"]:
                st.success(result["message"])
            else:
                st.error(result["message"])
            st.rerun()

        # Disconnect from the OBD adapter
        if st.button("Disconnect OBD", use_container_width=True):
            result = disconnect_obd()
            st.info(result["message"])
            st.rerun()

        # Move to the New Drive page
        if st.button("Go to New Drive", use_container_width=True):
            go_to("New Drive")


# New Drive page
def render_new_drive():
    st.markdown('<div class="page-title">New Drive</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Start live logging, monitor vehicle data and end the drive to generate a summary</div>',
        unsafe_allow_html=True,
    )

    # Read current connection state and drive logging state
    connection = get_connection_status()
    drive_status = get_drive_status()

    # Auto-refresh while logging so the page updates live
    if drive_status["is_logging"]:
        st_autorefresh(interval=1000, key="drive_live_refresh")

    latest = drive_status["latest_sample"]

    # Detect new shift events and add them to the visible feed
    if latest and latest.get("timestamp") and latest.get("shift_event_gear") is not None:
        latest_ts = latest.get("timestamp")
        new_gear = latest.get("shift_event_gear")
        current_gear = latest.get("gear")

        # Only process this shift event once
        if latest_ts != st.session_state.last_seen_shift_ts:
            direction = "Shift Detected"

            try:
                if current_gear is not None and new_gear is not None:
                    if int(float(new_gear)) > int(float(current_gear)) - 1:
                        direction = "Shifted Up"
                    else:
                        direction = "Shifted Down"
            except Exception:
                direction = "Shift Detected"

            # Better direction detection using feed history if available
            if st.session_state.shift_event_feed:
                last_known_gear = st.session_state.shift_event_feed[0].get("to_gear")
                try:
                    if last_known_gear is not None and new_gear is not None:
                        if int(float(new_gear)) > int(float(last_known_gear)):
                            direction = "Shifted Up"
                        elif int(float(new_gear)) < int(float(last_known_gear)):
                            direction = "Shifted Down"
                except Exception:
                    pass

            # Save the shift event into session state so it can be shown live.
            event_entry = {
                "timestamp": latest_ts,
                "label": direction,
                "to_gear": new_gear,
                "rpm": latest.get("rpm"),
                "speed_kmh": latest.get("speed_kmh"),
            }

            st.session_state.shift_event_feed.insert(0, event_entry)
            st.session_state.shift_event_feed = st.session_state.shift_event_feed[:12]
            st.session_state.last_seen_shift_ts = latest_ts

    top1, top2 = st.columns(2)
    with top1:
        st.markdown('<div class="summary-card">', unsafe_allow_html=True)
        st.write(f"**OBD Status:** {'Connected' if connection['connected'] else 'Not connected'}")
        st.markdown("</div>", unsafe_allow_html=True)

    with top2:
        st.markdown('<div class="summary-card">', unsafe_allow_html=True)
        st.write(f"**Drive Logging:** {'Running' if drive_status['is_logging'] else 'Stopped'}")
        st.markdown("</div>", unsafe_allow_html=True)

    col1, col2 = st.columns(2)

    with col1:
        # Start live drive logging.
        if st.button("BEGIN DRIVE", use_container_width=True):
            result = start_drive_logging()
            if result["started"]:
                st.session_state.shift_event_feed = []
                st.session_state.last_seen_shift_ts = None
                st.success(result["message"])
            else:
                st.warning(result["message"])
            st.rerun()

    with col2:
        # Stop logging, analyse the saved file and move to Drive Summary.
        if st.button("END DRIVE", use_container_width=True):
            result = stop_drive_logging()
            if result["stopped"]:
                st.success(result["message"])
                log_file = result["filename"]
                st.session_state.last_log_file = log_file
                if log_file:
                    st.session_state.summary_data = run_analysis_pipeline(log_file)
                    st.session_state.selected_page = "Drive Summary"
            else:
                st.warning(result["message"])
            st.rerun()

    st.subheader("Latest Live Sample")

    # Show the latest live telemetry values if available.
    if latest and latest.get("timestamp") is not None:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("RPM", latest.get("rpm"))
        m2.metric("Speed (km/h)", latest.get("speed_kmh"))
        m3.metric("Gear", latest.get("gear"))
        m4.metric("Shift Event", latest.get("shift_event_gear"))
    else:
        st.info("No live sample available yet")


# About page
def render_about():
    st.markdown('<div class="page-title">About This Application</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Introduction, purpose, significance and user instructions for the Drive Sustainability App</div>',
        unsafe_allow_html=True,
    )

    st.markdown("## Introduction")
    st.write(
        "The Drive Sustainability App is a vehicle-driving analysis system designed to monitor "
        "gear shifting behaviour, clutch-related driving smoothness and overall driving efficiency. "
        "It uses live OBD data from the vehicle, together with post-drive analysis to generate "
        "feedback about how a journey was completed"
    )

    st.markdown("## Purpose")
    st.write(
        "The purpose of this application is to help drivers better understand how their gear "
        "changes and driving style affect vehicle efficiency, drivetrain stress and long-term "
        "sustainability. By analysing RPM, speed, gear transitions and shift timing, the system "
        "provides practical feedback that can encourage smoother and more efficient driving habits"
    )

    st.markdown("## What the Application Does")
    st.write(
        "This application can connect to a vehicle through an OBD device, collect live RPM and "
        "speed data, estimate gear changes, detect upshifts and downshifts and analyse how those "
        "shifts compare to recommended RPM ranges. It then generates a journey summary showing "
        "metrics such as shift smoothness, fuel efficiency rate and ratings for clutch control and "
        "driving smoothness"
    )

    st.markdown("## Significance")
    st.write(
        "This project is significant because driving style has a direct effect on fuel usage, "
        "component wear and the general health of the vehicle. Poor shift timing and inconsistent "
        "clutch control can increase wear on the clutch, gearbox and engine, while smoother and "
        "more efficient driving can improve fuel economy and reduce long-term maintenance demands. "
        "The application therefore supports both driver improvement and wider vehicle sustainability."
    )

    st.markdown("## Instruction Manual")

    st.markdown("### 1. Connect the OBD Device")
    st.write(
        "Plug the OBD adapter into the vehicle and ensure the ignition is on. Open the application "
        "and navigate to the **Connect OBD** page. Press **Connect OBD** and wait for the connection "
        "status to confirm that the adapter has connected successfully."
    )

    st.markdown("### 2. Start a Live Drive")
    st.write(
        "Go to the **New Drive** page. Once the vehicle is connected, press **BEGIN DRIVE** to start "
        "live data logging. The application will begin capturing RPM, speed and gear-shift data."
    )

    st.markdown("### 3. End the Drive")
    st.write(
        "At the end of the journey, press **END DRIVE**. The application will stop logging, save the "
        "journey data, analyse the drive and generate a summary page automatically."
    )

    st.markdown("### 4. Review the Drive Summary")
    st.write(
        "The **Drive Summary** page presents key results from the journey, including average shift RPM, "
        "overall score, fuel efficiency rate, clutch control rating and a shift-by-shift analysis. "
        "This page also highlights improvement areas and what was done well during the drive."
    )

    st.markdown("### 5. Use Demo Mode")
    st.write(
        "If no live OBD device is connected, the **Demo Mode** page can be used to analyse saved CSV "
        "journey logs. This is useful for demonstrations and testing purposes without needing "
        "a live vehicle connection"
    )

    st.markdown("### 6. Use Performance View")
    st.write(
        "The **Performance View** page provides graphical comparisons across all saved logs. It allows "
        "the user to view trends in fuel efficiency, shift quality, average shift RPM and other "
        "journey statistics over time"
    )

    st.markdown("## Intended Outcome")
    st.write(
        "The overall aim of the application is to help drivers develop smoother, more sustainable and "
        "more mechanically sympathetic driving behaviour through clear visual feedback and post-drive analysis"
    )


# Demo mode page
def render_demo_mode():
    st.markdown('<div class="page-title">Demo Mode</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Load a saved drive log and generate the same summary and feedback without using the live OBD connection</div>',
        unsafe_allow_html=True,
    )

    # Demo mode currently loads CSVs from the drive_logs folder
    sample_files = sorted(DRIVE_LOGS_DIR.glob("*.csv"))
    options = [f.name for f in sample_files]

    if not options:
        st.info("No demo CSV files found in sample_logs/.")
        return

    selected = st.selectbox("Select a sample drive log", options)

    # Analyse the selected CSV and move to Drive Summary
    if st.button("Run Demo Analysis", use_container_width=True):
        csv_path = DRIVE_LOGS_DIR / selected
        st.session_state.summary_data = run_analysis_pipeline(csv_path)
        st.session_state.last_log_file = str(csv_path)
        st.session_state.selected_page = "Drive Summary"
        st.success(f"Demo analysis completed for {selected}")
        st.rerun()


# Performance View page
def render_performance_view():
    st.markdown('<div class="page-title">Performance View</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Visual performance trends across all saved drive logs and demo logs.</div>',
        unsafe_allow_html=True,
    )

    df = load_all_performance_data()

    if df.empty:
        st.info("No CSV logs found in drive_logs/ or sample_logs/.")
        return

    # Show top summary metrics across all logs
    top = st.columns(4)
    top[0].metric("Total Logs", len(df))
    top[1].metric("Avg Overall Score", round(df["overall_score"].mean(), 1))
    top[2].metric("Avg Shift RPM", round(df["average_shift_rpm"].mean(), 1))
    top[3].metric("Avg Fuel Efficiency", f"{round(df['fuel_efficiency_rate'].mean(), 1)}%")

    # Show a table of all analysed logs
    st.subheader("Performance Table")
    st.dataframe(df, use_container_width=True)

    # Show charts for trends across logs
    st.subheader("Overall Score Trend")
    score_chart = df.set_index("file_name")[["overall_score"]]
    st.line_chart(score_chart, use_container_width=True)

    st.subheader("Fuel Efficiency Trend")
    fuel_chart = df.set_index("file_name")[["fuel_efficiency_rate"]]
    st.line_chart(fuel_chart, use_container_width=True)

    st.subheader("Average Shift RPM Trend")
    rpm_chart = df.set_index("file_name")[["average_shift_rpm"]]
    st.line_chart(rpm_chart, use_container_width=True)

    st.subheader("Shift Type Breakdown")
    shift_type_chart = df.set_index("file_name")[["upshifts", "downshifts"]]
    st.bar_chart(shift_type_chart, use_container_width=True)

    st.subheader("Shift Quality Breakdown")
    quality_chart = df.set_index("file_name")[["ideal_shifts", "early_shifts", "late_shifts"]]
    st.bar_chart(quality_chart, use_container_width=True)

    st.subheader("Total Shifts Per Log")
    total_shift_chart = df.set_index("file_name")[["total_shifts"]]
    st.bar_chart(total_shift_chart, use_container_width=True)


# Drive Summary page
def render_drive_summary():
    st.markdown('<div class="page-title">Drive Summary</div>', unsafe_allow_html=True)

    # Read analysed summary data from session state
    summary_data = st.session_state.get("summary_data")

    if not summary_data:
        st.info("No drive summary available yet")
        return

    score_result = summary_data["score_result"]
    feedback = summary_data["feedback"]
    shift_breakdown = summary_data["shift_breakdown"]

    # Top row of journey metrics
    row1 = st.columns(5)
    row1[0].metric("Average Shift RPM", score_result["average_shift_rpm"])
    row1[1].metric("Overall Score", f"{score_result['score']}%")
    row1[2].metric("Clutch Control", feedback["clutch_control_rating"])
    row1[3].metric("Fuel Efficiency Rate", f"{score_result['score']}%")
    row1[4].metric("Total Shifts", score_result["total_shifts"])

    # Second row of shift counts
    row2 = st.columns(5)
    row2[0].metric("Upshifts", score_result["upshifts"])
    row2[1].metric("Downshifts", score_result["downshifts"])
    row2[2].metric("Ideal Shifts", score_result["ideal"])
    row2[3].metric("Early Shifts", score_result["early"])
    row2[4].metric("Late Shifts", score_result["late"])

    st.subheader("Journey Summary")
    st.write(feedback["sustainability_impact"])

    a, b, c = st.columns(3)
    a.write(f"**Clutch Control:** {feedback['clutch_control_rating']}")
    b.write(f"**Gear Shifting:** {feedback['gear_shifting_rating']}")
    c.write(f"**Driving Smoothness:** {feedback['driving_smoothness_rating']}")

    st.subheader("Improvement Focus")
    for item in feedback["improvement_focus"]:
        st.write(f"- {item}")

    st.subheader("What You Did Well")
    for item in feedback["what_went_well"]:
        st.write(f"- {item}")

    st.subheader("Next Drive Focus")
    st.write(feedback["next_drive_focus"])

    # Show full shift-by-shift analysis
    st.subheader("Shift-by-Shift Analysis")
    for shift in shift_breakdown:
        st.markdown(
            f"""
            **{shift['from_gear']} → {shift['to_gear']}** at {shift['speed_kmh']} km/h  
            {shift['advice']}  
            **Classification:** {shift['shift_quality']}
            """
        )
        st.divider()


# Main app entry point
def main():
    init_state()
    inject_css()

    # Sidebar page list
    pages = ["Home", "Connect OBD", "New Drive", "Drive Summary", "Performance View", "About", "History/Demo Mode"]

    page = st.sidebar.radio(
        "Navigation",
        pages,
        index=pages.index(st.session_state.selected_page),
    )

    st.session_state.selected_page = page

    # Route to the selected page
    if page == "Home":
        render_home()
    elif page == "Connect OBD":
        render_connect_obd()
    elif page == "New Drive":
        render_new_drive()
    elif page == "Drive Summary":
        render_drive_summary()
    # elif page == "History":
    #     render_history()
    elif page == "About":
        render_about()
    elif page == "History/Demo Mode":
        render_demo_mode()
    elif page == "Performance View":
        render_performance_view()


# Run the app when this file is executed directly
if __name__ == "__main__":
    main()