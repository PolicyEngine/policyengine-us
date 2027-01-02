"""South Dakota CCA hours when a simulation holds no entered rows.

BEES section 10.1.1 converts 79 / 4.3 = 18.372093... weekly hours to 79 monthly
hours. The stored 32-bit number rounds up to 80, so the entered number decides.
A simulation without entered rows, such as a dataset, keeps the stored hours.
"""

from policyengine_us import Simulation


def _in_eligible_activity(with_entries):
    sim = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {"2026": 30},
                    "weekly_hours_worked": {"2026": 18.372093},
                    "employment_income": {"2026": 12_000},
                }
            },
            "households": {
                "home": {"members": ["parent"], "state_code": {"2026": "SD"}}
            },
        }
    )
    if not with_entries:
        sim.situation_input = None
        sim._ltss_builder_input = None
    return bool(sim.calculate("sd_cca_parent_in_eligible_activity", "2026-08")[0])


def test_entered_hours_decide_at_the_whole_hour():
    assert not _in_eligible_activity(with_entries=True)


def test_stored_hours_count_without_entered_rows():
    assert _in_eligible_activity(with_entries=False)
