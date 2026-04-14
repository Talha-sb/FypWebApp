from pathlib import Path

import streamlit as st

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


BASE_DIR = Path(__file__).resolve().parent
SAMPLE_LOGS_DIR = BASE_DIR / "sample_logs"
SAMPLE_LOGS_DIR.mkdir(exist_ok=True)


st.set_page_config(
    page_title="Drive Sustainability App",
    page_icon="🚗",
    layout="wide",
)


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


def init_state():
    defaults = {
        "summary_data": None,
        "last_log_file": None,
        "selected_page": "Home",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def go_to(page_name: str):
    st.session_state.selected_page = page_name
    st.rerun()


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


def render_home():
    st.markdown('<div class="page-title">Drive Sustainability App</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Monitor OBD connection, log drives, and review gear-shift and sustainability feedback.</div>',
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
                    Use your laptop and OBD adapter to connect to the vehicle, begin a live drive,
                    and capture RPM, speed, gear changes, and shift events in real time.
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
                <div class="status-pill">Examiner / Demo Mode</div>
                <div class="hero-title">Run a Demo Drive</div>
                <div class="hero-text">
                    Load one of your saved CSV logs and view the same journey summary, shift analysis,
                    and sustainability feedback without needing the real OBD device connected.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Go to Demo Mode", use_container_width=True, key="home_demo_mode"):
            go_to("Demo Mode")


def render_connect_obd():
    st.markdown('<div class="page-title">Connect to Vehicle</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Connect your laptop to the OBD device and confirm communication before starting a drive.</div>',
        unsafe_allow_html=True,
    )

    status = get_connection_status()

    c1, c2 = st.columns([1, 1])

    with c1:
        st.markdown('<div class="summary-card">', unsafe_allow_html=True)
        st.write(f"**Status:** {'Connected' if status['connected'] else 'Not connected'}")
        st.write(f"**Message:** {status['message']}")
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        if st.button("Connect OBD", use_container_width=True):
            result = connect_obd()
            if result["connected"]:
                st.success(result["message"])
            else:
                st.error(result["message"])
            st.rerun()

        if st.button("Disconnect OBD", use_container_width=True):
            result = disconnect_obd()
            st.info(result["message"])
            st.rerun()

        if st.button("Go to New Drive", use_container_width=True):
            go_to("New Drive")


def render_new_drive():
    st.markdown('<div class="page-title">New Drive</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Start live logging, monitor vehicle data, and end the drive to generate a summary.</div>',
        unsafe_allow_html=True,
    )

    connection = get_connection_status()
    drive_status = get_drive_status()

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
        if st.button("BEGIN DRIVE", use_container_width=True):
            result = start_drive_logging()
            if result["started"]:
                st.success(result["message"])
            else:
                st.warning(result["message"])
            st.rerun()

    with col2:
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
    latest = drive_status["latest_sample"]

    if latest and latest.get("timestamp") is not None:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("RPM", latest.get("rpm"))
        m2.metric("Speed (km/h)", latest.get("speed_kmh"))
        m3.metric("Gear", latest.get("gear"))
        m4.metric("Shift Event", latest.get("shift_event_gear"))
    else:
        st.info("No live sample available yet.")


def render_drive_summary():
    st.markdown('<div class="page-title">Drive Summary</div>', unsafe_allow_html=True)

    summary_data = st.session_state.get("summary_data")

    if not summary_data:
        st.info("No drive summary available yet.")
        return

    score_result = summary_data["score_result"]
    feedback = summary_data["feedback"]
    shift_breakdown = summary_data["shift_breakdown"]

    row1 = st.columns(5)
    row1[0].metric("Average Shift RPM", score_result["average_shift_rpm"])
    row1[1].metric("Overall Score", f"{score_result['score']}%")
    row1[2].metric("Clutch Control", feedback["clutch_control_rating"])
    row1[3].metric("Fuel Efficiency Rate", f"{score_result['score']}%")
    row1[4].metric("Total Shifts", score_result["total_shifts"])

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


def render_history():
    st.markdown('<div class="page-title">History</div>', unsafe_allow_html=True)
    st.write("Drive history storage can be added next.")

    if st.session_state.get("last_log_file"):
        st.write(f"Latest analysed log: `{st.session_state.last_log_file}`")


def render_about():
    st.markdown('<div class="page-title">About</div>', unsafe_allow_html=True)
    st.write(
        "This project analyses clutch control, gear shifting behaviour, and vehicle "
        "sustainability using live OBD data and post-drive feedback."
    )


def render_demo_mode():
    st.markdown('<div class="page-title">Demo Mode</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-subtitle">Load a saved drive log and generate the same summary and feedback without using the live OBD connection.</div>',
        unsafe_allow_html=True,
    )

    sample_files = sorted(SAMPLE_LOGS_DIR.glob("*.csv"))
    options = [f.name for f in sample_files]

    if not options:
        st.info("No demo CSV files found in sample_logs/.")
        return

    selected = st.selectbox("Select a sample drive log", options)

    if st.button("Run Demo Analysis", use_container_width=True):
        csv_path = SAMPLE_LOGS_DIR / selected
        st.session_state.summary_data = run_analysis_pipeline(csv_path)
        st.session_state.last_log_file = str(csv_path)
        st.session_state.selected_page = "Drive Summary"
        st.success(f"Demo analysis completed for {selected}")
        st.rerun()


def main():
    init_state()
    inject_css()

    pages = ["Home", "Connect OBD", "New Drive", "Drive Summary", "History", "About", "Demo Mode"]

    page = st.sidebar.radio(
        "Navigation",
        pages,
        index=pages.index(st.session_state.selected_page),
    )

    st.session_state.selected_page = page

    if page == "Home":
        render_home()
    elif page == "Connect OBD":
        render_connect_obd()
    elif page == "New Drive":
        render_new_drive()
    elif page == "Drive Summary":
        render_drive_summary()
    elif page == "History":
        render_history()
    elif page == "About":
        render_about()
    elif page == "Demo Mode":
        render_demo_mode()


if __name__ == "__main__":
    main()