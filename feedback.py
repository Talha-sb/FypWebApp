def sustainability_feedback(score):
    if score >= 85:
        return (
            "Very sustainable driving pattern. Shift timing is generally close to the "
            "recommended bands, which can help reduce unnecessary engine strain, improve "
            "fuel economy and lower wear on clutch and transmission components."
        )

    if score >= 65:
        return (
            "Moderately sustainable driving pattern. Some shifts are well timed, but others "
            "could be improved. Better shift timing can help reduce clutch wear, improve "
            "gearbox smoothness and support better fuel efficiency."
        )

    return (
        "Less sustainable driving pattern. Frequent early or late shifts may increase wear "
        "on drivetrain components, reduce fuel efficiency and place the engine outside its "
        "most efficient operating range more often."
    )


def rate_clutch_control(score):
    if score >= 85:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 60:
        return "Fair"
    return "Needs Attention"


def rate_gear_shifting(score):
    if score >= 85:
        return "Excellent Shifting!"
    if score >= 75:
        return "Good Shifting"
    if score >= 60:
        return "Fair Shifting"
    return "Gear Shifting Needs Attention"


def rate_driving_smoothness(score):
    if score >= 85:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 60:
        return "Fair"
    return "Needs Attention"


def get_improvement_focus(score):
    if score >= 85:
        return [
            "Maintain consistent shift timing within the recommended RPM bands",
            "Continue smooth clutch release during moving-off and gear transitions",
            "Keep anticipating road conditions to avoid unnecessary harsh inputs",
        ]

    if score >= 65:
        return [
            "Aim to shift closer to the ideal RPM range more consistently",
            "Release the clutch more smoothly during lower-speed gear changes",
            "Reduce early or delayed shifts to improve fuel efficiency and smoothness",
        ]

    return [
        "Practice smoother clutch release when moving off",
        "Avoid holding gears longer than necessary at low to medium speeds",
        "Aim to upshift closer to the recommended RPM band",
    ]


def get_what_went_well(score):
    if score >= 85:
        return [
            "Most gear changes were close to the recommended RPM ranges",
            "Driving style supports good long-term vehicle sustainability",
            "Shift timing generally helped maintain smooth progress",
        ]

    if score >= 65:
        return [
            "Several gear changes were reasonably well timed",
            "Driving style showed some consistency during steady movement",
            "There were signs of improving shift control",
        ]

    return [
        "Some shifts were completed safely and under control",
        "The overall drive was completed without excessive aggression",
        "There is a foundation to improve from in future drives",
    ]


def get_next_drive_focus(score):
    if score >= 85:
        return (
            "Maintain the same smooth and efficient shifting approach, while aiming for even "
            "greater consistency across the full journey."
        )

    if score >= 65:
        return (
            "Focus on making each upshift closer to the ideal RPM band and aim for smoother "
            "clutch release during lower-speed driving."
        )

    return (
        "Practice smoother clutch release when moving off and try to shift earlier or later "
        "as needed to stay closer to the ideal RPM bands."
    )


def build_drive_feedback(score_result, shift_breakdown):
    score = score_result.get("score", 0)

    return {
        "sustainability_impact": sustainability_feedback(score),
        "clutch_control_rating": rate_clutch_control(score),
        "gear_shifting_rating": rate_gear_shifting(score),
        "driving_smoothness_rating": rate_driving_smoothness(score),
        "improvement_focus": get_improvement_focus(score),
        "what_went_well": get_what_went_well(score),
        "next_drive_focus": get_next_drive_focus(score),
        "shift_breakdown": shift_breakdown,
    }