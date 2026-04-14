from __future__ import annotations


def estimate_gear_candidate(rpm, speed_kmh):
    if rpm is None or speed_kmh is None or speed_kmh < 3:
        return None

    ratio = rpm / speed_kmh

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

    def reset(self):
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