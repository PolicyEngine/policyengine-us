"""An array of school entries set after the situation is everybody's answer."""

from policyengine_us import Simulation


def test_an_array_of_school_entries_answers_for_everybody():
    people = {
        "parent": {"age": {"2026": 40}},
        "pupil": {"age": {"2026": 16}},
        "leaver": {"age": {"2026": 16}},
    }
    home = {"home": {"members": list(people)}}
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": home,
            "spm_units": home,
            "families": home,
            "households": {
                "home": {"members": list(people), "state_code": {"2026": "WY"}}
            },
        }
    )
    simulation.set_input("is_full_time_student", 2026, [False, True, False])
    # W.S. 42-2-202(d)(iii): the wages of a full-time student under 18 don't count.
    exempt = simulation.calculate("wy_power_student_earnings_exempt", "2026-03")
    assert exempt.tolist() == [False, True, False]
