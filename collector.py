import csv
import os
import threading
import time
from datetime import datetime
from pathlib import Path

import serial

from gear_tracker import GearTracker, estimate_gear_candidate


# The serial port path for the OBD adapter.
PORT = "/dev/cu.VEEPEAK"

# Baud rates to try when connecting to the adapter.
BAUDRATES = [38400, 9600, 115200, 57600]

# Base folder for this file.
BASE_DIR = Path(__file__).resolve().parent

# Folder where drive logs will be saved.
DRIVE_LOGS_DIR = BASE_DIR / "drive_logs"
DRIVE_LOGS_DIR.mkdir(exist_ok=True)



# The live serial connection object.
_ser = None

# The baud rate that successfully connected.
_connected_baudrate = None

# Message shown to the app about the connection state.
_connection_message = "Not connected"

# Background thread used for live logging.
_logging_thread = None

# Event used to stop the logging loop safely.
_stop_logging_event = threading.Event()

# Full path of the current log file being written.
_current_log_file = None

# True when a drive is currently being logged.
_is_logging = False

# Lock so the latest sample can be read safely while logging runs in another thread.
_status_lock = threading.Lock()

# Stores the most recent live sample.
_latest_sample = {
    "timestamp": None,
    "rpm": None,
    "speed_kmh": None,
    "gear": None,
    "shift_event_gear": None,
}

# Small buffer of recent samples for live display or future use.
_latest_samples_buffer = []

# Maximum number of recent samples to keep in memory.
MAX_BUFFER_SIZE = 50



# Open the serial adapter at a specific baud rate.
def open_adapter(baudrate: int):
    print(f"[OBD] Opening adapter on {PORT} at {baudrate} baud...")
    ser = serial.Serial(
        port=PORT,
        baudrate=baudrate,
        timeout=2,
        write_timeout=2,
        dsrdtr=False,
        rtscts=False,
        xonxoff=False,
        exclusive=False,
    )
    # Give the adapter a short moment to wake up after opening.
    time.sleep(3)
    print(f"[OBD] Serial port opened at {baudrate} baud")
    return ser


# Send a command to the OBD adapter and wait for a response.
def send_command(ser, cmd: str, delay: float = 0.4) -> str:
    print(f"[OBD] -> {cmd}")

    # Clear old buffered data before sending the next command.
    try:
        ser.reset_input_buffer()
        ser.reset_output_buffer()
    except Exception:
        pass

    # Send the command followed by carriage return, like an ELM327 expects
    ser.write((cmd + "\r").encode("ascii"))
    ser.flush()
    time.sleep(delay)

    # Read response bytes until timeout or prompt character is seen.
    data = b""
    end_time = time.time() + 2

    while time.time() < end_time:
        waiting = ser.in_waiting
        if waiting:
            data += ser.read(waiting)
            if b">" in data:
                break
        time.sleep(0.02)

    decoded = data.decode("ascii", errors="ignore").strip()
    print(f"[OBD] <- {decoded}")
    return decoded


# Clean up an adapter response by removing spaces, line breaks and prompt symbols
def clean_response(response: str) -> str:
    return (
        response.replace(" ", "")
        .replace("\r", "")
        .replace("\n", "")
        .replace(">", "")
        .upper()
    )


# Run the standard adapter initialisation sequence.
def try_initialise(ser):
    print("[OBD] Initialising adapter...")
    commands = [
        ("ATZ", 2.0),
        ("ATE0", 0.5),
        ("ATL0", 0.5),
        ("ATS0", 0.5),
        ("ATH0", 0.5),
        ("ATSP0", 1.0),
        ("0100", 1.0),
    ]

    results = []
    for cmd, delay in commands:
        resp = send_command(ser, cmd, delay)
        print(f"[OBD] Init result: {cmd} -> [{resp}]")
        results.append((cmd, resp))

    return results


# Check whether the adapter gave any response at all.
def adapter_talks(results) -> bool:
    for _, resp in results:
        if clean_response(resp):
            return True
    return False


# Check whether the ECU replied to PID 0100
def ecu_talks(results) -> bool:
    for cmd, resp in results:
        if cmd == "0100" and "41" in clean_response(resp):
            return True
    return False


# Parse engine RPM from a 010C response.
def parse_rpm(response: str):
    cleaned = clean_response(response)
    idx = cleaned.find("410C")
    if idx == -1 or len(cleaned) < idx + 8:
        return None

    try:
        a = int(cleaned[idx + 4:idx + 6], 16)
        b = int(cleaned[idx + 6:idx + 8], 16)
        return ((a * 256) + b) / 4.0
    except Exception:
        return None


# Parse vehicle speed from a 010D response.
def parse_speed(response: str):
    cleaned = clean_response(response)
    idx = cleaned.find("410D")
    if idx == -1 or len(cleaned) < idx + 6:
        return None

    try:
        a = int(cleaned[idx + 4:idx + 6], 16)
        return float(a)
    except Exception:
        return None




# Try to connect to the OBD adapter by testing different baud rates.
def connect_obd():
    global _ser, _connected_baudrate, _connection_message

    print("[OBD] Connect request received")

    # If already connected, just return the existing connection info
    if _ser is not None and _ser.is_open:
        print(f"[OBD] Already connected at {_connected_baudrate} baud")
        return {
            "connected": True,
            "baudrate": _connected_baudrate,
            "message": _connection_message,
        }

    last_error = None

    # Try each possible baud rate until one works.
    for baudrate in BAUDRATES:
        try:
            print(f"[OBD] Trying baudrate {baudrate}...")
            ser = open_adapter(baudrate)
            results = try_initialise(ser)

            # If the adapter responded, keep this serial connection.
            if adapter_talks(results):
                print(f"[OBD] Adapter responded at {baudrate} baud")
                _ser = ser
                _connected_baudrate = baudrate

                # Check whether the ECU also responded.
                if ecu_talks(results):
                    _connection_message = f"OBD Connected at {baudrate} baud"
                    print("[OBD] ECU replied successfully")
                else:
                    _connection_message = (
                        f"Adapter responded at {baudrate} baud, but ECU did not reply yet"
                    )
                    print("[OBD] Adapter responded, but ECU did not reply")

                return {
                    "connected": True,
                    "baudrate": _connected_baudrate,
                    "message": _connection_message,
                }

            # If not useful, close that serial connection and try the next baud rate.
            print(f"[OBD] No valid adapter response at {baudrate}, closing port")
            ser.close()

        except Exception as e:
            last_error = e
            print(f"[OBD] Baudrate {baudrate} failed: {e}")

    # If all baud rates fail, clear connection state.
    _ser = None
    _connected_baudrate = None
    _connection_message = f"Connection failed: {last_error}" if last_error else "Connection failed"

    print(f"[OBD] Connection failed. Last error: {_connection_message}")

    return {
        "connected": False,
        "baudrate": None,
        "message": _connection_message,
    }


# Disconnect the adapter and stop any active drive logging
def disconnect_obd():
    global _ser, _connected_baudrate, _connection_message

    print("[OBD] Disconnect request received")

    # Stop logging first so the logging thread is not using the serial port.
    stop_drive_logging()

    try:
        if _ser is not None and _ser.is_open:
            _ser.close()
            print("[OBD] Serial port closed")
    except Exception as e:
        print(f"[OBD] Error while closing serial port: {e}")

    _ser = None
    _connected_baudrate = None
    _connection_message = "Disconnected"

    print("[OBD] Disconnected successfully")

    return {"connected": False, "message": _connection_message}


# Return the current connection status for the Streamlit app.
def get_connection_status():
    connected = _ser is not None and _ser.is_open
    return {
        "connected": connected,
        "baudrate": _connected_baudrate,
        "message": _connection_message if connected else "Not connected",
    }




# Save the latest sample into shared state and recent buffer.
def _append_latest_sample(sample: dict):
    global _latest_sample, _latest_samples_buffer

    with _status_lock:
        _latest_sample = sample
        _latest_samples_buffer.append(sample)
        if len(_latest_samples_buffer) > MAX_BUFFER_SIZE:
            _latest_samples_buffer.pop(0)


# Background loop that continuously reads RPM and speed,
# detects gear state and writes rows to the CSV file.
def _logging_loop(filename: str):
    global _is_logging, _current_log_file

    # New gear tracker instance for this drive.
    gear_tracker = GearTracker()

    _current_log_file = filename
    _is_logging = True

    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "rpm", "speed_kmh", "gear", "shift_event_gear"])

        # Keep logging until a stop request is sent.
        while not _stop_logging_event.is_set():
            ts = datetime.now().isoformat(timespec="seconds")

            try:
                # Ask the adapter for RPM and speed.
                rpm_resp = send_command(_ser, "010C", 0.15)
                speed_resp = send_command(_ser, "010D", 0.15)

                # Parse the raw replies.
                rpm = parse_rpm(rpm_resp)
                speed = parse_speed(speed_resp)

                # Estimate current gear and detect any shift event
                gear_candidate = estimate_gear_candidate(rpm, speed)
                gear, shift_event_gear = gear_tracker.update(rpm, speed, gear_candidate)

                # Build one sample row.
                sample = {
                    "timestamp": ts,
                    "rpm": rpm,
                    "speed_kmh": speed,
                    "gear": gear,
                    "shift_event_gear": shift_event_gear,
                }

                # Update latest live state.
                _append_latest_sample(sample)

                # Print live values to the terminal for debugging.
                print(
                    f"{ts} | RPM: {rpm} | Speed: {speed} km/h | "
                    f"Gear: {gear} | ShiftEvent: {shift_event_gear}"
                )

                # Write the sample into the CSV log.
                writer.writerow([ts, rpm, speed, gear, shift_event_gear])
                f.flush()

            except Exception as e:
                # If something goes wrong during a loop cycle, store an error sample.
                sample = {
                    "timestamp": ts,
                    "rpm": None,
                    "speed_kmh": None,
                    "gear": None,
                    "shift_event_gear": None,
                    "error": str(e),
                }
                _append_latest_sample(sample)
                print(f"{ts} | Logging error: {e}")

            # Small delay so we do not poll too aggressively.
            time.sleep(0.05)

    _is_logging = False


# Start live drive logging in a background thread.
def start_drive_logging():
    global _logging_thread, _stop_logging_event, _current_log_file, _is_logging, _latest_samples_buffer

    # Cannot start logging if there is no active OBD connection.
    if _ser is None or not _ser.is_open:
        return {
            "started": False,
            "message": "OBD is not connected",
            "filename": None,
        }

    # Prevent starting a second logging thread while one is already active.
    if _is_logging:
        return {
            "started": False,
            "message": "Drive logging is already running",
            "filename": _current_log_file,
        }

    # Reset the in-memory recent samples and clear any previous stop request.
    _latest_samples_buffer = []
    _stop_logging_event.clear()

    # Create a new unique CSV file for this drive.
    filename = DRIVE_LOGS_DIR / f"obd_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    # Start the logging loop in the background.
    _logging_thread = threading.Thread(
        target=_logging_loop,
        args=(str(filename),),
        daemon=True,
    )
    _logging_thread.start()

    return {
        "started": True,
        "message": "Drive logging started",
        "filename": str(filename),
    }


# Stop the current drive logging thread.
def stop_drive_logging():
    global _logging_thread, _is_logging

    # If logging is not running, return that information
    if not _is_logging:
        return {
            "stopped": False,
            "message": "Drive logging is not running",
            "filename": _current_log_file,
        }

    # Signal the background thread to stop.
    _stop_logging_event.set()

    # Wait briefly for the thread to finish cleanly.
    if _logging_thread is not None and _logging_thread.is_alive():
        _logging_thread.join(timeout=5)

    _logging_thread = None

    return {
        "stopped": True,
        "message": "Drive logging stopped",
        "filename": _current_log_file,
    }


# Return the current live drive status for the app.
def get_drive_status():
    return {
        "is_logging": _is_logging,
        "current_log_file": _current_log_file,
        "latest_sample": get_latest_sample(),
    }


# Safely return the latest sample.
def get_latest_sample():
    with _status_lock:
        return dict(_latest_sample)


# Safely return the last few samples.
def get_latest_samples(limit: int = 20):
    with _status_lock:
        return _latest_samples_buffer[-limit:]


# Return the current log file path.
def get_current_log_file():
    return _current_log_file