import pytest

from policyengine_us import Simulation

SCHEDULE_INPUTS = (
    "childcare_hours_per_day",
    "childcare_days_per_week",
    "childcare_attending_days_per_month",
)


def simulate_family(schedule, enter_defaults):
    people = {
        "parent": {
            "age": {"2025": 28},
            "employment_income": {"2025": 24_000},
            "weekly_hours_worked": {"2025": 20},
        },
        "child": {
            "age": {"2025": 1},
            "is_tax_unit_dependent": {"2025": True},
            **{name: {"2025": value} for name, value in schedule.items()},
        },
    }
    if enter_defaults:
        for person in people.values():
            for name in SCHEDULE_INPUTS:
                person.setdefault(name, {"2025": 0})
    members = list(people)
    return Simulation(
        situation={
            "people": people,
            "tax_units": {"family": {"members": members}},
            "spm_units": {
                "family": {
                    "members": members,
                    "tanf": {"2025": 0},
                    "spm_unit_pre_subsidy_childcare_expenses": {"2025": 12_000},
                }
            },
            "households": {
                "home": {
                    "members": members,
                    "state_code": {"2025": "SC"},
                    "sc_ccap_geography": {"2025": "URBAN"},
                }
            },
        }
    )


# The website enters the default for every input that a household leaves out.
@pytest.mark.parametrize("enter_defaults", [False, True])
@pytest.mark.parametrize(
    "schedule, eligible, benefit",
    [
        # No schedule: the family passes, and no child in care is paid for.
        ({}, True, 0),
        # Attendance with unknown hours is paid full time: $213 * 52 / 12.
        ({"childcare_days_per_week": 5}, True, 923),
        ({"childcare_attending_days_per_month": 20}, True, 923),
        # 3 * 5 = 15 hours are paid half time: $140 * 52 / 12.
        (
            {"childcare_hours_per_day": 3, "childcare_days_per_week": 5},
            True,
            606.67,
        ),
        # 2 * 5 = 10 hours are below the minimum.
        ({"childcare_hours_per_day": 2, "childcare_days_per_week": 5}, False, 0),
        # 7 * 10 * 12 / 52 = 16.2 hours are half time.
        (
            {"childcare_hours_per_day": 7, "childcare_attending_days_per_month": 10},
            True,
            606.67,
        ),
        # 8 * 2 * 12 / 52 = 3.7 hours are below the minimum.
        (
            {"childcare_hours_per_day": 8, "childcare_attending_days_per_month": 2},
            False,
            0,
        ),
        # 20 days a month are 5 days a week: 5 * 5 = 25 hours are full time.
        (
            {"childcare_hours_per_day": 5, "childcare_attending_days_per_month": 20},
            True,
            923,
        ),
    ],
)
def test_entered_defaults_do_not_change_the_award(
    schedule, eligible, benefit, enter_defaults
):
    simulation = simulate_family(schedule, enter_defaults)
    assert simulation.calculate("sc_ccap_eligible", "2025-11").tolist() == [eligible]
    assert simulation.calculate("sc_ccap", "2025-11")[0] == pytest.approx(
        benefit, abs=0.01
    )
