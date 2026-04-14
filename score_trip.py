import csv

INPUT_FILE = "shift_summary.csv"

# Recommended sustainable upshift RPM bands
SHIFT_BANDS = {
    (1, 2): (1800, 2000),
    (2, 3): (1800, 2000),
    (3, 4): (1900, 2000),
    (4, 5): (1850, 2000),
    (5, 6): (1750, 1950),
}

# Points for each shift classification
SCORES = {
    "ideal": 100,
    "early": 60,
    "late": 40,
    "unknown": 50,
}


def load_shifts(filename):
    shifts = []
    with open(filename, "r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            shifts.append(row)
    return shifts


def calculate_score(shifts):
    if not shifts:
        return {
            "total_shifts": 0,
            "ideal": 0,
            "early": 0,
            "late": 0,
            "unknown": 0,
            "score": 0,
        }

    counts = {"ideal": 0, "early": 0, "late": 0, "unknown": 0}
    total_points = 0

    for shift in shifts:
        quality = shift["shift_quality"].strip().lower()
        if quality not in counts:
            quality = "unknown"

        counts[quality] += 1
        total_points += SCORES[quality]

    score = round(total_points / len(shifts), 1)

    return {
        "total_shifts": len(shifts),
        "ideal": counts["ideal"],
        "early": counts["early"],
        "late": counts["late"],
        "unknown": counts["unknown"],
        "score": score,
    }


def sustainability_feedback(results):
    score = results["score"]

    if score >= 85:
        return (
            "Very sustainable driving pattern. Shift timing is generally close to the "
            "recommended bands, which can help reduce unnecessary engine strain, improve "
            "fuel economy, and lower wear on clutch and transmission components."
        )

    if score >= 65:
        return (
            "Moderately sustainable driving pattern. Some shifts are well timed, but others "
            "could be improved. Better shift timing can help reduce clutch wear, improve "
            "gearbox smoothness, and support better fuel efficiency."
        )

    return (
        "Less sustainable driving pattern. Frequent early or late shifts may increase wear "
        "on drivetrain components, reduce fuel efficiency, and place the engine outside its "
        "most efficient operating range more often."
    )


def get_shift_advice(from_gear, to_gear, rpm):
    band = SHIFT_BANDS.get((from_gear, to_gear))

    if band is None or rpm is None:
        return "No recommended band available for this shift."

    low, high = band

    if rpm < low:
        diff = round(low - rpm, 1)
        return (
            f"You shifted at {rpm} rpm. "
            f"For an ideal shift, you should have shifted between {low}-{high} rpm. "
            f"This shift was {diff} rpm too early."
        )
    elif rpm > high:
        diff = round(rpm - high, 1)
        return (
            f"You shifted at {rpm} rpm. "
            f"For an ideal shift, you should have shifted between {low}-{high} rpm. "
            f"This shift was {diff} rpm too late."
        )
    else:
        return (
            f"You shifted at {rpm} rpm. "
            f"The ideal range for this shift is {low}-{high} rpm. "
            f"This was an ideal shift."
        )


def print_shift_breakdown(shifts):
    print("SHIFT-BY-SHIFT ANALYSIS")
    print("-" * 30)

    for shift in shifts:
        from_gear = int(float(shift["from_gear"]))
        to_gear = int(float(shift["to_gear"]))
        speed = float(shift["speed_kmh"])
        rpm = float(shift["rpm"])
        quality = shift["shift_quality"].strip().lower()

        print(f"{from_gear} -> {to_gear} at {speed} km/h")
        print(get_shift_advice(from_gear, to_gear, rpm))
        print(f"Classification: {quality}")
        print()


def print_report(results):
    print("\nSHIFT EFFICIENCY REPORT")
    print("-" * 30)
    print(f"Total shifts: {results['total_shifts']}")
    print(f"Ideal shifts: {results['ideal']}")
    print(f"Early shifts: {results['early']}")
    print(f"Late shifts: {results['late']}")
    print(f"Unknown shifts: {results['unknown']}")
    print(f"Efficiency score: {results['score']}/100")
    print("\nSUSTAINABILITY IMPACT")
    print("-" * 30)
    print(sustainability_feedback(results))
    print()


def main():
    shifts = load_shifts(INPUT_FILE)
    results = calculate_score(shifts)
    print_report(results)
    print_shift_breakdown(shifts)


if __name__ == "__main__":
    main()