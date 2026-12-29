"""Exercise the simulation builder's axes and numeric expression inputs."""

import pytest

from policyengine_us import Simulation


def _eligible(january, wages, later, *, teen=False, zero=None, axes=None):
    worker = {
        "age": {"2026": 17 if teen else 35},
        "is_full_time_student": {"2026": False},
        "meets_ssi_disability_criteria": {"2026": True},
        "employment_income": {"2026": wages},
        "ssi_earned_income": {
            f"2026-{month:02}": pay for month, pay in enumerate([january, *later], 1)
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
    result = Simulation(situation=situation).calculate("ca_wdp_eligible", 2026)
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
