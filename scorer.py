# RPM bands used to judge each shift
# They cover both upshifts and downshifts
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

# These are the points given to each shift type
# Ideal shifts get the most points
SCORES = {
    "ideal": 100,
    "early": 60,
    "late": 40,
    "unknown": 50,
}


# This function calculates the overall score for a whole drive.
# It counts how many ideal / early / late shifts there were,
# and also works out the average shift RPM.
def calculate_score(shifts):
    # If there are no shifts at all, return a blank result.
    if not shifts:
        return {
            "total_shifts": 0,
            "upshifts": 0,
            "downshifts": 0,
            "ideal": 0,
            "early": 0,
            "late": 0,
            "unknown": 0,
            "score": 0,
            "average_shift_rpm": 0,
        }

    # Set up counters and totals for the scoring process.
    counts = {"ideal": 0, "early": 0, "late": 0, "unknown": 0}
    total_points = 0
    rpm_values = []
    upshift_count = 0
    downshift_count = 0

    # Go through every analysed shift in the drive.
    for shift in shifts:
        # Get the shift quality and normalise the text.
        quality = str(shift.get("shift_quality", "unknown")).strip().lower()
        if quality not in counts:
            quality = "unknown"

        # Add to the quality counters and total score.
        counts[quality] += 1
        total_points += SCORES[quality]

        # Count whether the shift was an upshift or downshift.
        shift_type = shift.get("shift_type")
        if shift_type == "upshift":
            upshift_count += 1
        elif shift_type == "downshift":
            downshift_count += 1

        # Store RPM values so we can later calculate the average shift RPM.
        rpm = shift.get("rpm")
        if rpm is not None:
            try:
                rpm_values.append(float(rpm))
            except Exception:
                pass

    # Average score across all shifts.
    score = round(total_points / len(shifts), 1)

    # Average RPM across all valid shift RPM values.
    average_shift_rpm = round(sum(rpm_values) / len(rpm_values), 1) if rpm_values else 0

    # Return all summary results in one dictionary.
    return {
        "total_shifts": len(shifts),
        "upshifts": upshift_count,
        "downshifts": downshift_count,
        "ideal": counts["ideal"],
        "early": counts["early"],
        "late": counts["late"],
        "unknown": counts["unknown"],
        "score": score,
        "average_shift_rpm": average_shift_rpm,
    }


# This function builds a sentence explaining whether a single shift
# was ideal, too early or too late.
def get_shift_advice(from_gear, to_gear, rpm):
    # Find the correct RPM band for this gear change.
    band = SHIFT_BANDS.get((from_gear, to_gear))

    # If no band is found or RPM is missing, return a fallback message.
    if band is None or rpm is None:
        return "No recommended band available for this shift."

    low, high = band

    # Decide whether to call it an upshift or downshift.
    shift_label = "downshift" if to_gear < from_gear else "upshift"

    # Compare the actual RPM to the recommended band.
    if rpm < low:
        diff = round(low - rpm, 1)
        return (
            f"You completed this {shift_label} at {rpm} rpm. "
            f"For an ideal {shift_label}, the target range is {low}-{high} rpm. "
            f"This was {diff} rpm too early."
        )
    elif rpm > high:
        diff = round(rpm - high, 1)
        return (
            f"You completed this {shift_label} at {rpm} rpm. "
            f"For an ideal {shift_label}, the target range is {low}-{high} rpm. "
            f"This was {diff} rpm too late."
        )
    else:
        return (
            f"You completed this {shift_label} at {rpm} rpm. "
            f"The ideal range for this {shift_label} is {low}-{high} rpm. "
            f"This was an ideal shift."
        )


# This function prepares a clean shift-by-shift breakdown
# that the app can display on the Drive Summary page.
def build_shift_breakdown(shifts):
    breakdown = []

    # Go through every analysed shift.
    for shift in shifts:
        # Try to convert gear numbers safely into integers.
        try:
            from_gear = int(float(shift["from_gear"]))
            to_gear = int(float(shift["to_gear"]))
        except Exception:
            from_gear = shift.get("from_gear")
            to_gear = shift.get("to_gear")

        # Get the rest of the useful shift details.
        rpm = shift.get("rpm")
        speed = shift.get("speed_kmh")
        quality = str(shift.get("shift_quality", "unknown")).strip().lower()
        shift_type = shift.get("shift_type", "unknown")

        # Convert RPM into a float if possible.
        try:
            rpm = float(rpm) if rpm is not None else None
        except Exception:
            rpm = None

        # Convert speed into a float if possible.
        try:
            speed = float(speed) if speed is not None else None
        except Exception:
            speed = None

        # Add the finished shift breakdown entry to the list.
        breakdown.append({
            "from_gear": from_gear,
            "to_gear": to_gear,
            "shift_type": shift_type,
            "rpm": rpm,
            "speed_kmh": speed,
            "shift_quality": quality,
            "advice": get_shift_advice(from_gear, to_gear, rpm),
        })

    # Return the full shift-by-shift breakdown list.
    return breakdown