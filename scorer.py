SHIFT_BANDS = {
    # Upshifts
    (1, 2): (1800, 2000),
    (2, 3): (1800, 2000),
    (3, 4): (1900, 2000),
    (4, 5): (1850, 2000),
    (5, 6): (1750, 1950),

    # Downshifts
    (6, 5): (1600, 2200),
    (5, 4): (1650, 2300),
    (4, 3): (1700, 2400),
    (3, 2): (1700, 2400),
    (2, 1): (1500, 2200),
}

SCORES = {
    "ideal": 100,
    "early": 60,
    "late": 40,
    "unknown": 50,
}


def calculate_score(shifts):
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

    counts = {"ideal": 0, "early": 0, "late": 0, "unknown": 0}
    total_points = 0
    rpm_values = []
    upshift_count = 0
    downshift_count = 0

    for shift in shifts:
        quality = str(shift.get("shift_quality", "unknown")).strip().lower()
        if quality not in counts:
            quality = "unknown"

        counts[quality] += 1
        total_points += SCORES[quality]

        shift_type = shift.get("shift_type")
        if shift_type == "upshift":
            upshift_count += 1
        elif shift_type == "downshift":
            downshift_count += 1

        rpm = shift.get("rpm")
        if rpm is not None:
            try:
                rpm_values.append(float(rpm))
            except Exception:
                pass

    score = round(total_points / len(shifts), 1)
    average_shift_rpm = round(sum(rpm_values) / len(rpm_values), 1) if rpm_values else 0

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


def get_shift_advice(from_gear, to_gear, rpm):
    band = SHIFT_BANDS.get((from_gear, to_gear))

    if band is None or rpm is None:
        return "No recommended band available for this shift."

    low, high = band
    shift_label = "downshift" if to_gear < from_gear else "upshift"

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


def build_shift_breakdown(shifts):
    breakdown = []

    for shift in shifts:
        try:
            from_gear = int(float(shift["from_gear"]))
            to_gear = int(float(shift["to_gear"]))
        except Exception:
            from_gear = shift.get("from_gear")
            to_gear = shift.get("to_gear")

        rpm = shift.get("rpm")
        speed = shift.get("speed_kmh")
        quality = str(shift.get("shift_quality", "unknown")).strip().lower()
        shift_type = shift.get("shift_type", "unknown")

        try:
            rpm = float(rpm) if rpm is not None else None
        except Exception:
            rpm = None

        try:
            speed = float(speed) if speed is not None else None
        except Exception:
            speed = None

        breakdown.append({
            "from_gear": from_gear,
            "to_gear": to_gear,
            "shift_type": shift_type,
            "rpm": rpm,
            "speed_kmh": speed,
            "shift_quality": quality,
            "advice": get_shift_advice(from_gear, to_gear, rpm),
        })

    return breakdown