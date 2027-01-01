"""An array of weekly hours set after the situation is everybody's attendance."""

from policyengine_us import Simulation


def test_an_array_of_weekly_hours_is_everybodys_attendance():
    schedule = {
        "age": {"2026": 3},
        "childcare_hours_per_day": {"2026": 8},
        "childcare_days_per_week": {"2026": 5},
    }
    people = {
        "parent": {"age": {"2026": 30}},
        "not_attending": schedule,
        "part_time": schedule,
        "long_week": schedule,
    }
    home = {"home": {"members": list(people)}}
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": home,
            "spm_units": home,
            "families": home,
            "households": {
                "home": {"members": list(people), "state_code": {"2026": "NE"}}
            },
        }
    )
    simulation.set_input("childcare_hours_per_week", 2026, [0, 0, 20, 50])
    # 392 NAC 3-004.01(A) pays by attendance. A reported zero is no care, even beside
    # a schedule of 8 x 5 = 40 hours, and that schedule caps the 50 hours.
    hours = simulation.calculate(
        "ne_child_care_subsidy_authorized_weekly_hours", "2026-01"
    )
    assert hours.tolist() == [0, 0, 20, 40]
