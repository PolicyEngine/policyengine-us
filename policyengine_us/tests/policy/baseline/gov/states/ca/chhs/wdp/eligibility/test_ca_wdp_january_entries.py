"""Exercise the simulation builder's axes and numeric expression inputs."""

import pytest

from policyengine_us import Simulation


def _eligible(january, wages, later, *, teen=False, zero=None, axes=None, added=None):
    worker = {
        "age": {"2026": 17 if teen else 35},
        "is_full_time_student": {"2026": False},
        "meets_ssi_disability_criteria": {"2026": True},
        "employment_income": {"2026": wages},
        "ssi_earned_income": {
            f"2026-{month:02}": pay
            for month, pay in enumerate([january, *later], 1)
            if pay is not None
        },
    }
    people = {"worker": worker}
    members = ["worker"]
    if teen:
        worker["monthly_age"] = {month: 17 for month in worker["ssi_earned_income"]}
        people["parent"] = {"age": {"2026": 47}}
        members.append("parent")
    households = {"home": {"members": members, "state_code": {"2026": "CA"}}}
    if zero:
        people["other"] = {"age": {"2026": 45}, "ssi_earned_income": {"2026": 0}}
        households["other_home"] = {"members": ["other"], "state_code": {"2026": "CA"}}
        if zero == "first":
            people = dict(reversed(people.items()))
            households = dict(reversed(households.items()))
    situation = {
        "people": people,
        "households": households,
        "tax_units": {f"tax_{p}": {"members": [p]} for p in people},
        "marital_units": {f"marital_{p}": {"members": [p]} for p in people},
    }
    if axes:
        situation["axes"] = [axes]
    simulation = Simulation(situation=situation)
    if added is not None:
        pay = [added if name == "worker" else 0 for name in people]
        simulation.set_input("ssi_earned_income", "2026-01", pay)
    result = simulation.calculate("ca_wdp_eligible", 2026)
    return result[list(people).index("worker") :: len(people)].tolist()


def _axis(name, period, low, high):
    return dict(name=name, period=period, min=low, max=high, count=3, index=0)


@pytest.mark.parametrize(
    "teen,entry,low,high,expected",
    [
        # Six months at $882.50 pass. Paid January adds a seventh.
        (False, 0, 0, 1000, [False, True, True]),
        # Only January can start continuous coverage for this child.
        (True, 0, 0, 1000, [False, True, True]),
        (True, 500, 0, 1000, [False, True, True]),
        # ($6,735 - $85) / 2 = $3,325, exactly the excluded limit.
        (True, 6734.99, 6734.99, 6735.01, [True, False, False]),
    ],
)
def test_january_axis(teen, entry, low, high, expected):
    later = [12000] * 11 if teen else [1850] * 6 + [12200] * 5
    total = sum(later)
    axes = [
        _axis("ssi_earned_income", "2026-01", low, high),
        _axis("employment_income", "2026", total + low, total + high),
    ]
    assert _eligible(entry, total + entry, later, teen=teen, axes=axes) == expected


def test_wage_axis_keeps_reported_january():
    axes = [_axis("employment_income", "2026", 57000.49, 59000.49)]
    later = [2000] * 6 + [9000] * 5
    assert _eligible(0.49, 57000.49, later, zero="last", axes=axes) == [True] * 3


@pytest.mark.parametrize("zero", [None, "first", "last"])
@pytest.mark.parametrize("entry", ["0.10 + 0.05", 0.15])
def test_january_expression(entry, zero):
    # January's 15 cents and six months at $1,850 make seven.
    later = [1850] * 6 + [12200] * 5
    assert _eligible(entry, 72100.15, later, zero=zero) == [True]


@pytest.mark.parametrize("zero", [None, "first", "last"])
@pytest.mark.parametrize(
    "wages,june,expected",
    [
        # $12,600 - 6 x $1,800 = $1,800 of June pay is left out. By law the
        # seven months from June on pass, at ($1,800 - $85) / 2 = $857.50.
        (12600, None, True),
        # June is entered as unpaid and $0.50 is a rounded total. Only the
        # six months from July on pass.
        (10800.50, 0, False),
        # $0.51 is above it, so the model still estimates January pay and
        # all twelve months pass. By law six do.
        (10800.51, 0, True),
    ],
)
def test_january_zero_set_after_the_build(wages, june, expected, zero):
    later = [0] * 4 + [june] + [1800] * 6
    assert _eligible(None, wages, later, zero=zero, added=0) == [expected]


def test_january_payment_set_after_the_build():
    # The $0.25 starts the count, and all twelve months pass.
    later = [0] * 5 + [1800] * 6
    assert _eligible(None, 10800.25, later, added=0.25) == [True]
