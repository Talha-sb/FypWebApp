import csv
from pathlib import Path


# RPM bands used to judge whether a shift
# was ideal, early or late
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


# Turn a CSV value into a float, unless the value is empty
def parse_float(value):
    if value in ("", None, "None"):
        return None
    return float(value)


# Turn a CSV value into an integer, unless the value is empty
def parse_int(value):
    if value in ("", None, "None"):
        return None
    return int(float(value))


# Decide whether a shift was early, late, ideal 
# based on the gear pair and the RPM where it happened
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


# Get the row immediately before the current shift event row
# This is used because the actual shift usually happens just before
# the next gear is recorded
def get_previous_row(rows, event_index):
    if event_index <= 0:
        return None
    return rows[event_index - 1]


# Main analysis function:
#   loads a drive log CSV
#   finds every shift event
#   works out which gear the driver shifted from and to
#   classifies the shift quality
#   optionally writes the analysed shifts to a new CSV
def analyse_drive(input_file, output_file=None):
    input_path = Path(input_file)

    # Read all rows from the input CSV file into memory
    rows = []
    with input_path.open("r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    # This will store all analysed shifts
    shifts = []

    # Go through every row in the log
    for i, row in enumerate(rows):

        # Get the timestamp if it exists
        event_ts = row.get("timestamp", "")

        # shift_event_gear tells us the new gear after a detected shift
        to_gear = parse_int(row["shift_event_gear"])

        # If there is no shift event on this row, skip it
        if to_gear is None:
            continue

        # Work backwards to find the last known gear before this event
        # That becomes the "from" gear
        from_gear = None
        for j in range(i - 1, -1, -1):
            prev_gear = parse_int(rows[j]["gear"])
            if prev_gear is not None and prev_gear != to_gear:
                from_gear = prev_gear
                break

        # If we still do not know the previous gear, skip this shift
        if from_gear is None:
            continue

        # Use the row just before the event row to estimate the actual
        # RPM and speed when the driver shifted
        prev_row = get_previous_row(rows, i)

        if prev_row is not None:
            actual_shift_ts = prev_row.get("timestamp", "")
            shift_rpm = parse_float(prev_row["rpm"])
            shift_speed = parse_float(prev_row["speed_kmh"])
        else:
            # use the current row if there is no previous row
            actual_shift_ts = event_ts
            shift_rpm = parse_float(row["rpm"])
            shift_speed = parse_float(row["speed_kmh"])

        # Work out whether this shift was ideal, early, late
        quality = classify_shift(from_gear, to_gear, shift_rpm)

        # Decide whether it was an upshift or downshift
        shift_type = "upshift" if to_gear > from_gear else "downshift"

        # Save the analysed shift into the results list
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

    # If the caller asked for an output CSV file,
    # write the analysed shifts into it.]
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

    # Return the analysed shifts so other parts of the app can use them
    return shifts