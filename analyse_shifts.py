import csv
from pathlib import Path

INPUT_FILE = "obd_log_20260414_000853.csv"
OUTPUT_FILE = "shift_summary.csv"

# Recommended sustainable upshift RPM bands
SHIFT_BANDS = {
    (1, 2): (1800, 2000),
    (2, 3): (1800, 2000),
    (3, 4): (1900, 2000),
    (4, 5): (1850, 2000),
    (5, 6): (1750, 1950),
}


def parse_float(value):
    if value in ("", None, "None"):
        return None
    return float(value)


def parse_int(value):
    if value in ("", None, "None"):
        return None
    return int(float(value))


def classify_shift(from_gear, to_gear, rpm):
    band = SHIFT_BANDS.get((from_gear, to_gear))
    if band is None or rpm is None:
        return "unknown"

    low, high = band

    if rpm < low:
        return "early"
    elif rpm > high:
        return "late"
    else:
        return "ideal"


def get_pre_shift_row(rows, event_index):
    if event_index <= 0:
        return None
    return rows[event_index - 1]


def main():
    input_path = Path(INPUT_FILE)
    output_path = Path(OUTPUT_FILE)

    rows = []
    with input_path.open("r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    shifts = []

    for i, row in enumerate(rows):
        event_ts = row["timestamp"]
        event_gear = parse_int(row["shift_event_gear"])
        event_gear_state = parse_int(row["gear"])

        if event_gear is None:
            continue

        # Find the previous known gear before this event row
        from_gear = None
        for j in range(i - 1, -1, -1):
            prev_gear = parse_int(rows[j]["gear"])
            if prev_gear is not None:
                from_gear = prev_gear
                break

        to_gear = event_gear

        if from_gear is None or to_gear is None or from_gear == to_gear:
            continue

        # Use the highest RPM from the last few rows BEFORE the event
        prev_row = get_pre_shift_row(rows, i)

        if prev_row is not None:
            shift_rpm = parse_float(prev_row["rpm"])
            shift_speed = parse_float(prev_row["speed_kmh"])
            actual_shift_ts = prev_row["timestamp"]
        else:
            shift_rpm = parse_float(row["rpm"])
            shift_speed = parse_float(row["speed_kmh"])
            actual_shift_ts = event_ts

        quality = classify_shift(from_gear, to_gear, shift_rpm)

        shifts.append({
            "event_timestamp": event_ts,
            "actual_shift_timestamp": actual_shift_ts,
            "from_gear": from_gear,
            "to_gear": to_gear,
            "speed_kmh": shift_speed,
            "rpm": shift_rpm,
            "shift_quality": quality,
        })

    with output_path.open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "event_timestamp",
                "actual_shift_timestamp",
                "from_gear",
                "to_gear",
                "speed_kmh",
                "rpm",
                "shift_quality",
            ],
        )
        writer.writeheader()
        writer.writerows(shifts)

    print(f"Saved shift summary to {output_path.resolve()}")


if __name__ == "__main__":
    main()