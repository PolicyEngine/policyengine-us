"""Missouri child care aid reads an income entered for one month.

A month can be written with or without its leading zero or as its first day, as
Core accepts all three.
"""

import pytest

from policyengine_us import Simulation

MONTH = "2026-09"
# A licensed center in Howard County gets $90 a day for an infant, here for 20
# days. At no income the fee is $1 a year: 20 x $90 - $1 / 12 = $1,799.9167.
NO_INCOME = 1_799.9167
# At $2,644, the limit for two, the fee is $5 a day: 20 x ($90 - $5).
AT_LIMIT = 1_700


def simulate(entries, **settings):
    """One family for each entry: a parent of 30 and an infant.

    The parent earned $36,000 earlier in the year, or $3,000 a month, and now
    studies full time without work.
    """
    people, spm_units, households = {}, {}, {}
    for i, entry in enumerate(entries):
        parent, child = members = [f"parent_{i}", f"child_{i}"]
        people[parent] = {
            "age": {"2026": 30},
            "immigration_status": {"2026": "CITIZEN"},
            "employment_income": {"2026": 36_000},
            "is_full_time_student": {"2026": True},
        }
        people[child] = {
            "age": {"2026": 1},
            "immigration_status": {"2026": "CITIZEN"},
            "is_tax_unit_dependent": {"2026": True},
            "childcare_hours_per_day": {"2026": 8},
            "childcare_attending_days_per_month": {"2026": 20},
            "mo_ccs_provider_type": {MONTH: "LICENSED_CENTER"},
            "mo_ccs_continuing_provider": {MONTH: True},
        }
        spm_units[f"unit_{i}"] = {
            "members": members,
            "spm_unit_pre_subsidy_childcare_expenses": {"2026": 30_000},
            **entry,
        }
        households[f"home_{i}"] = {
            "members": members,
            "state_code": {"2026": "MO"},
            "county": {"2026": "HOWARD_COUNTY_MO"},
        }
    tax_units = {
        name.replace("unit", "return"): {"members": unit["members"]}
        for name, unit in spm_units.items()
    }
    return Simulation(
        situation={
            "people": people,
            "tax_units": tax_units,
            "spm_units": spm_units,
            "households": households,
        },
        **settings,
    )


@pytest.mark.parametrize("month", ["2026-09", "2026-9", "2026-09-01"])
@pytest.mark.parametrize("name", ["mo_ccs_countable_income", "mo_ccs_adjusted_income"])
@pytest.mark.parametrize(
    "income, aid",
    [(0, NO_INCOME), (2_644, AT_LIMIT), (2_645, 0), (3_000, 0)],
)
def test_the_entered_month_replaces_the_wages(name, month, income, aid):
    simulation = simulate([{name: {month: income}}])
    eligible = simulation.calculate("mo_ccs_income_eligible", MONTH)
    assert eligible.tolist() == [aid > 0]
    result = simulation.calculate("mo_ccs", MONTH).tolist()
    assert result == pytest.approx([aid], abs=0.01)


@pytest.mark.parametrize("month", ["2026-09", "2026-9", "2026-09-01"])
@pytest.mark.parametrize("name", ["mo_ccs_countable_income", "mo_ccs_adjusted_income"])
@pytest.mark.parametrize("entered_first", [True, False])
def test_the_entry_counts_for_its_own_family_only(name, month, entered_first):
    # The other family keeps its $3,000 a month, above the limit.
    entries, aid = [{name: {month: 0}}, {}], [NO_INCOME, 0]
    if not entered_first:
        entries, aid = entries[::-1], aid[::-1]
    result = simulate(entries).calculate("mo_ccs", MONTH).tolist()
    assert result == pytest.approx(aid, abs=0.01)


@pytest.mark.parametrize("name", ["mo_ccs_countable_income", "mo_ccs_adjusted_income"])
@pytest.mark.parametrize("entered_first", [True, False])
def test_an_entry_for_another_month_leaves_the_wages(name, entered_first):
    # One family enters no income for September, the other for August. In
    # September the other still has its $3,000 a month, above the limit.
    entries, aid = [{name: {MONTH: 0}}, {name: {"2026-08-01": 0}}], [NO_INCOME, 0]
    if not entered_first:
        entries, aid = entries[::-1], aid[::-1]
    result = simulate(entries).calculate("mo_ccs", MONTH).tolist()
    assert result == pytest.approx(aid, abs=0.01)


@pytest.mark.parametrize("months", [["2026-08", "2026-09"], ["2026-09", "2026-08"]])
def test_an_entry_without_a_month_counts_for_the_default_month_only(months):
    # A number without a month belongs to the calculation's default month, here
    # August. A family that earns $3,000 a month is above September's limit.
    name = "mo_ccs_adjusted_income"
    entries = [{name: 2_000 if month == "2026-08" else {month: 0}} for month in months]
    simulation = simulate(entries, default_input_period="2026-08")
    eligible = simulation.calculate("mo_ccs_income_eligible", MONTH).tolist()
    assert eligible == [month == MONTH for month in months]
