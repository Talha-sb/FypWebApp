from __future__ import annotations


# This function gives a rough guess of what gear the car might be in
# by comparing RPM to road speed.
# It is only a candidate/estimate, not the final decision.
def estimate_gear_candidate(rpm, speed_kmh):
    # If there is no RPM, no speed or the car is moving too slowly,
    # it cannot make a useful gear estimate.
    if rpm is None or speed_kmh is None or speed_kmh < 3:
        return None

    # Ratio between RPM and speed.
    # Lower gears usually have a higher ratio.
    ratio = rpm / speed_kmh

    # Use simple thresholds to guess the gear.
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
        # The gear we currently think the car is in
        self.current_gear = None

        # Previous RPM reading, used to measure RPM drop or gain
        self.last_rpm = None

        # Previous speed reading, used to measure change in speed
        self.last_speed = None

        # Stores the last shift event gear so we do not repeat the same event
        self.last_shift_event_gear = None

        # Counts how many times we have seen very low RPM while still moving
        # This helps detect clutch-in / neutral while rolling.
        self.low_rpm_rolling_count = 0

        # Short delay after a shift so we do not detect multiple shifts too quickly
        self.shift_cooldown = 0

    def reset(self):
        # Reset all internal state back to the beginning
        self.current_gear = None
        self.last_rpm = None
        self.last_speed = None
        self.last_shift_event_gear = None
        self.low_rpm_rolling_count = 0
        self.shift_cooldown = 0

    def update(self, rpm, speed, candidate):
        # If we do not have valid RPM or speed, do nothing
        if rpm is None or speed is None:
            return self.current_gear, None

        # If the car is basically stopped, clear the gear state
        if speed < 3:
            self.current_gear = None
            self.last_shift_event_gear = None
            self.low_rpm_rolling_count = 0
            self.shift_cooldown = 0
            self.last_rpm = rpm
            self.last_speed = speed
            return self.current_gear, None

        # If the car is still moving but RPM is very low
        # count that as possible clutch-in / neutral
        if speed > 3 and rpm < 950:
            self.low_rpm_rolling_count += 1
        else:
            self.low_rpm_rolling_count = 0

        # If low rolling RPM has happened several times in a row,
        # assume the car is not in a proper gear at that moment.
        if self.low_rpm_rolling_count >= 3:
            self.current_gear = None
            self.last_shift_event_gear = None
            self.shift_cooldown = 0
            self.last_rpm = rpm
            self.last_speed = speed
            return self.current_gear, None

        # If we do not currently know the gear, make an initial best guess
        # based on speed only.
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

        # Work out how much RPM has dropped since the last reading
        rpm_drop = 0 if self.last_rpm is None else (self.last_rpm - rpm)

        # Work out how much RPM has increased since the last reading
        rpm_gain = 0 if self.last_rpm is None else (rpm - self.last_rpm)

        # Work out how much speed has changed since the last reading
        speed_change = 0 if self.last_speed is None else abs(speed - self.last_speed)

        # These will hold the next detected gear and any shift event
        next_gear = None
        shift_event_gear = None

        # After a shift is detected, wait briefly before allowing another one
        if self.shift_cooldown > 0:
            self.shift_cooldown -= 1
            self.last_rpm = rpm
            self.last_speed = speed
            return self.current_gear, None

        # 1 -> 2 upshift detection
        if self.current_gear == 1:
            if speed >= 14 and rpm_drop > 180 and speed_change < 12:
                next_gear = 2
                print(
                    f"gear 2 upshift calculated with speed {speed}, "
                    f"rpm drop {rpm_drop}, speed change {speed_change}, candidate {candidate}"
                )

        # 2 -> 3 upshift OR 2 -> 1 downshift detection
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

        # 3 -> 4 upshift OR 3 -> 2 downshift detection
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

        # 4 -> 5 upshift OR 4 -> 3 downshift detection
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

        # 5 -> 6 upshift OR 5 -> 4 downshift detection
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

        # 6 -> 5 downshift detection
        elif self.current_gear == 6:
            if speed <= 100 and rpm_gain > 100 and speed_change < 16:
                next_gear = 5
                print(
                    f"gear 5 downshift calculated with speed {speed}, "
                    f"rpm gain {rpm_gain}, speed change {speed_change}, candidate {candidate}"
                )

        # If a valid new gear is found and it is not a repeated event,
        # register it as a shift event
        if next_gear is not None and self.last_shift_event_gear != next_gear:
            shift_event_gear = next_gear
            self.last_shift_event_gear = next_gear
            self.current_gear = next_gear
            self.shift_cooldown = 2

        # Once the car is now settled in that gear,
        # clear the "last shift event" lock
        if self.current_gear == self.last_shift_event_gear:
            self.last_shift_event_gear = None

        # Save current RPM and speed for the next update cycle
        self.last_rpm = rpm
        self.last_speed = speed

        # Return the detected current gear and any shift event
        return self.current_gear, shift_event_gear