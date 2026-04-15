import time
import csv
from datetime import datetime
import serial


PORT = "/dev/cu.VEEPEAK"
BAUDRATES = [38400, 9600, 115200, 57600]


def open_adapter(baudrate):
    print(f"Opening adapter on {PORT} at {baudrate} baud...")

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

    time.sleep(3)
    return ser


def send_command(ser, cmd, delay=0.4):
    try:
        ser.reset_input_buffer()
        ser.reset_output_buffer()
    except Exception:
        pass

    ser.write((cmd + "\r").encode("ascii"))
    ser.flush()
    time.sleep(delay)

    data = b""
    end_time = time.time() + 2

    while time.time() < end_time:
        waiting = ser.in_waiting
        if waiting:
            data += ser.read(waiting)
            if b">" in data:
                break
        time.sleep(0.02)

    return data.decode("ascii", errors="ignore").strip()


def clean_response(response):
    return (
        response.replace(" ", "")
        .replace("\r", "")
        .replace("\n", "")
        .replace(">", "")
        .upper()
    )


def try_initialise(ser):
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
        print(f"{cmd} -> [{resp}]")
        results.append((cmd, resp))

    return results


def adapter_talks(results):
    for cmd, resp in results:
        if clean_response(resp):
            return True
    return False


def ecu_talks(results):
    for cmd, resp in results:
        if cmd == "0100" and "41" in clean_response(resp):
            return True
    return False


def find_working_connection():
    last_error = None

    for baudrate in BAUDRATES:
        try:
            ser = open_adapter(baudrate)
            results = try_initialise(ser)

            if adapter_talks(results):
                print(f"\nAdapter responded at {baudrate} baud.\n")
                return ser, baudrate, results

            ser.close()

        except Exception as e:
            last_error = e
            print(f"Baud {baudrate} failed: {e}\n")

    raise Exception(
        "No adapter response on any tested baud rate."
    ) from last_error


def parse_rpm(response):
    cleaned = clean_response(response)
    idx = cleaned.find("410C")
    if idx == -1 or len(cleaned) < idx + 8:
        return None

    a = int(cleaned[idx + 4:idx + 6], 16)
    b = int(cleaned[idx + 6:idx + 8], 16)
    return ((a * 256) + b) / 4.0


def parse_speed(response):
    cleaned = clean_response(response)
    idx = cleaned.find("410D")
    if idx == -1 or len(cleaned) < idx + 6:
        return None

    a = int(cleaned[idx + 4:idx + 6], 16)
    return float(a)


def estimate_gear_candidate(rpm, speed_kmh):
    if rpm is None or speed_kmh is None or speed_kmh < 3:
        return None

    ratio = rpm / speed_kmh

    # Candidate only - not trusted as final truth
    if ratio > 220:
        return 1
    elif ratio > 120:
        return 2
    elif ratio > 80:
        return 3
    elif ratio > 58:
        return 4
    elif ratio > 45:
        return 5
    elif ratio > 35:
        return 6
    else:
        return 7

class GearTracker:
    def __init__(self):
        self.current_gear = None
        self.last_rpm = None
        self.last_speed = None
        self.last_shift_event_gear = None
        self.low_rpm_rolling_count = 0
        self.shift_cooldown = 0

    def update(self, rpm, speed, candidate):
        if rpm is None or speed is None:
            return self.current_gear, None

        # fully stopped
        if speed < 3:
            self.current_gear = None
            self.last_shift_event_gear = None
            self.low_rpm_rolling_count = 0
            self.shift_cooldown = 0
            self.last_rpm = rpm
            self.last_speed = speed
            return self.current_gear, None

        # neutral / clutch-in while rolling
        if speed > 3 and rpm < 950:
            self.low_rpm_rolling_count += 1
        else:
            self.low_rpm_rolling_count = 0

        if self.low_rpm_rolling_count >= 3:
            self.current_gear = None
            self.last_shift_event_gear = None
            self.shift_cooldown = 0
            self.last_rpm = rpm
            self.last_speed = speed
            return self.current_gear, None

        # re-engaging while moving
        if self.current_gear is None:
            if speed >= 80:
                self.current_gear = 5
            elif speed >= 60:
                self.current_gear = 4
            elif speed >= 38:
                self.current_gear = 3
            elif speed >= 20:
                self.current_gear = 2
            else:
                self.current_gear = 1

            self.last_rpm = rpm
            self.last_speed = speed
            return self.current_gear, None

        rpm_drop = 0 if self.last_rpm is None else (self.last_rpm - rpm)
        rpm_gain = 0 if self.last_rpm is None else (rpm - self.last_rpm)
        speed_change = 0 if self.last_speed is None else abs(speed - self.last_speed)

        next_gear = None
        shift_event_gear = None

        # short cooldown to stop staircase jumps
        if self.shift_cooldown > 0:
            self.shift_cooldown -= 1
            self.last_rpm = rpm
            self.last_speed = speed
            return self.current_gear, None

        # ----------------------
        # UPSHIFTS
        # ----------------------

        # 1 -> 2
        if self.current_gear == 1:
            if speed >= 14 and rpm_drop > 180 and speed_change < 12:
                next_gear = 2
                print(
                    f"gear 2 upshift calculated with speed {speed}, "
                    f"rpm drop {rpm_drop}, speed change {speed_change}, candidate {candidate}"
                )

        # 2 -> 3  OR  2 -> 1
        elif self.current_gear == 2:
            if speed >= 24 and rpm_drop > 160 and speed_change < 12:
                next_gear = 3
                print(
                    f"gear 3 upshift calculated with speed {speed}, "
                    f"rpm drop {rpm_drop}, speed change {speed_change}, candidate {candidate}"
                )

            elif speed <= 25 and rpm_gain > 120 and speed_change < 16:
                next_gear = 1
                print(
                    f"gear 1 downshift calculated with speed {speed}, "
                    f"rpm gain {rpm_gain}, speed change {speed_change}, candidate {candidate}"
                )

        # 3 -> 4  OR  3 -> 2
        elif self.current_gear == 3:
            if speed >= 38 and rpm_drop > 140 and speed_change < 12:
                next_gear = 4
                print(
                    f"gear 4 upshift calculated with speed {speed}, "
                    f"rpm drop {rpm_drop}, speed change {speed_change}, candidate {candidate}"
                )

            elif speed <= 42 and rpm_gain > 140 and speed_change < 16:
                next_gear = 2
                print(
                    f"gear 2 downshift calculated with speed {speed}, "
                    f"rpm gain {rpm_gain}, speed change {speed_change}, candidate {candidate}"
                )

        # 4 -> 5  OR  4 -> 3
        elif self.current_gear == 4:
            if speed >= 60 and rpm_drop > 120 and speed_change < 14:
                next_gear = 5
                print(
                    f"gear 5 upshift calculated with speed {speed}, "
                    f"rpm drop {rpm_drop}, speed change {speed_change}, candidate {candidate}"
                )

            elif speed <= 62 and rpm_gain > 150 and speed_change < 16:
                next_gear = 3
                print(
                    f"gear 3 downshift calculated with speed {speed}, "
                    f"rpm gain {rpm_gain}, speed change {speed_change}, candidate {candidate}"
                )

        # 5 -> 6  OR  5 -> 4
        elif self.current_gear == 5:
            if speed >= 75 and rpm_drop > 100 and speed_change < 14:
                next_gear = 6
                print(
                    f"gear 6 upshift calculated with speed {speed}, "
                    f"rpm drop {rpm_drop}, speed change {speed_change}, candidate {candidate}"
                )

            elif speed <= 82 and rpm_gain > 130 and speed_change < 16:
                next_gear = 4
                print(
                    f"gear 4 downshift calculated with speed {speed}, "
                    f"rpm gain {rpm_gain}, speed change {speed_change}, candidate {candidate}"
                )

        # 6 -> 5
        elif self.current_gear == 6:
            if speed <= 100 and rpm_gain > 100 and speed_change < 16:
                next_gear = 5
                print(
                    f"gear 5 downshift calculated with speed {speed}, "
                    f"rpm gain {rpm_gain}, speed change {speed_change}, candidate {candidate}"
                )

        if next_gear is not None and self.last_shift_event_gear != next_gear:
            shift_event_gear = next_gear
            self.last_shift_event_gear = next_gear
            self.current_gear = next_gear
            self.shift_cooldown = 2

        if self.current_gear == self.last_shift_event_gear:
            self.last_shift_event_gear = None

        self.last_rpm = rpm
        self.last_speed = speed
        return self.current_gear, shift_event_gear



def main():
    ser, baudrate, results = find_working_connection()

    if not ecu_talks(results):
        print(
            "\nAdapter is responding, but ECU is not replying yet.\n"
            "Try engine running, no other device connected and retry.\n"
        )

    gear_tracker = GearTracker()

    filename = f"sample_drive:----{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "rpm", "speed_kmh", "gear", "shift_event_gear"])

        print(f"Logging started using baud rate {baudrate}. Press Ctrl+C to stop.\n")

        try:
            while True:
                ts = datetime.now().isoformat(timespec="seconds")

                rpm_resp = send_command(ser, "010C", 0.15)
                speed_resp = send_command(ser, "010D", 0.15)

                rpm = parse_rpm(rpm_resp)
                speed = parse_speed(speed_resp)

                gear_candidate = estimate_gear_candidate(rpm, speed)
                gear, shift_event_gear = gear_tracker.update(rpm, speed, gear_candidate)

                print(
                    f"{ts} | RPM: {rpm} | Speed: {speed} km/h | "
                    f"Gear: {gear} | ShiftEvent: {shift_event_gear}"
                )

                writer.writerow([ts, rpm, speed, gear, shift_event_gear])
                f.flush()

                time.sleep(0.05)

        except KeyboardInterrupt:
            print("\nStopped logging.")

        finally:
            ser.close()

    print(f"\nSaved to {filename}")


if __name__ == "__main__":
    main()