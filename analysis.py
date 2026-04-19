import csv
from pathlib import Path


SHIFT_BANDS = {
    # Upshifts
    (1, 2): (1800, 2000),
    (2, 3): (1800, 2000),
    (3, 4): (1900, 2000),
    (4, 5): (1850, 2000),
    (5, 6): (1750, 1950),

    # Downshifts
    (6, 5): (1400, 1800),
    (5, 4): (1350, 1700),
    (4, 3): (1200, 1500),
    (3, 2): (1100, 1350),
    (2, 1): (900, 1200),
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


def get_previous_row(rows, event_index):
    if event_index <= 0:
        return None
    return rows[event_index - 1]


def analyse_drive(input_file, output_file=None):
    input_path = Path(input_file)

    rows = []
    with input_path.open("r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    shifts = []

    for i, row in enumerate(rows):
        event_ts = row.get("timestamp", "")
        to_gear = parse_int(row["shift_event_gear"])

        if to_gear is None:
            continue

        from_gear = None
        for j in range(i - 1, -1, -1):
            prev_gear = parse_int(rows[j]["gear"])
            if prev_gear is not None and prev_gear != to_gear:
                from_gear = prev_gear
                break

        if from_gear is None:
            continue

        prev_row = get_previous_row(rows, i)

        if prev_row is not None:
            actual_shift_ts = prev_row.get("timestamp", "")
            shift_rpm = parse_float(prev_row["rpm"])
            shift_speed = parse_float(prev_row["speed_kmh"])
        else:
            actual_shift_ts = event_ts
            shift_rpm = parse_float(row["rpm"])
            shift_speed = parse_float(row["speed_kmh"])

        quality = classify_shift(from_gear, to_gear, shift_rpm)

        shift_type = "upshift" if to_gear > from_gear else "downshift"

        shifts.append({
            "event_timestamp": event_ts,
            "actual_shift_timestamp": actual_shift_ts,
            "from_gear": from_gear,
            "to_gear": to_gear,
            "shift_type": shift_type,
            "speed_kmh": shift_speed,
            "rpm": shift_rpm,
            "shift_quality": quality,
        })

    if output_file is not None:
        output_path = Path(output_file)
        with output_path.open("w", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "event_timestamp",
                    "actual_shift_timestamp",
                    "from_gear",
                    "to_gear",
                    "shift_type",
                    "speed_kmh",
                    "rpm",
                    "shift_quality",
                ],
            )
            writer.writeheader()
            writer.writerows(shifts)

    return shifts