"""One household's Indiana child care result doesn't depend on another's entries.

When one household enters a variable, Core gives the others its default and
skips its formula. Each case adds a household with one entry.
"""

import pytest

from policyengine_us import Simulation

GROUPS = ("tax_units", "spm_units", "families", "marital_units")
MONTHS = ("2024-02", "2025-10", "2026-11", "2027-05")


def every_year(value):
    return {year: value for year in range(2024, 2028)}


BILL = "spm_unit_pre_subsidy_childcare_expenses"
CHARGE = "pre_subsidy_childcare_expenses"
# Each home's children and county.
HOMES = {
    "infant": ([{"age": 0.5}], {"county": "JASPER_COUNTY_IN"}),
    "ages_four_and_five": ([{"age": 4}, {"age": 5}], {"county_fips": "18089"}),
    "six": ([{"age": 6}], {}),
    "six_not_in_school": ([{"age": 6, "is_in_k12_school": False}], {}),
    "six_not_started": ([{"age": 6, "in_ccdf_school_status": "NOT_STARTED"}], {}),
    "eight_with_evening_care": (
        [{"age": 8, "in_ccdf_has_nontraditional_care": True}],
        {"county_str": "MARION_COUNTY_IN"},
    ),
    "part_time_voucher": ([{"age": 2, "in_ccdf_has_part_time_voucher": True}], {}),
    "level_4_home": (
        [
            {
                "age": 1,
                "in_ccdf_provider_type": "LICENSED_HOME",
                "in_ccdf_ptq_level": "PTQ_4",
                "childcare_provider_county": "HAMILTON_COUNTY_IN",
            }
        ],
        {"county": "BENTON_COUNTY_IN"},
    ),
    "charge_for_each_child": (
        [{"age": 0.5, CHARGE: 23_000}, {"age": 8, CHARGE: 1_000}],
        {},
    ),
    "free_care_for_one_child": ([{"age": 2}, {"age": 8, CHARGE: 0}], {}),
    "charge_for_one_child": ([{"age": 2, CHARGE: 20_800}, {"age": 4}], {}),
}
CHILD_ENTRIES = [
    ("in_ccdf_age_group", "TODDLER"),
    ("in_ccdf_rate_region", "RURAL"),
    ("in_ccdf_county_rate_category", "EXEMPT_HOME"),
    ("in_ccdf_school_status", "IN_SCHOOL"),
    ("in_ccdf_school_status", "UNKNOWN"),
    ("is_in_k12_school", True),
    ("is_in_k12_school", False),
    ("birth_year", 2020),
    ("in_ccdf_has_nontraditional_care", True),
    ("in_ccdf_has_part_time_voucher", True),
    ("in_ccdf_provider_type", "EXEMPT_HOME"),
    ("in_ccdf_ptq_level", "PTQ_3"),
    ("childcare_provider_county", "ALLEN_COUNTY_IN"),
    (CHARGE, 6_000),
    (CHARGE, 0),
    ("is_child", True),
    ("monthly_age", {month: 5.9 for month in MONTHS}),
    ("age_in_month", {month: 0.5 for month in MONTHS}),
    ("age_in_month", {month: 0 for month in MONTHS}),
    ("age", 12),
]
HOUSEHOLD_ENTRIES = [
    ("county", "ALLEN_COUNTY_IN"),
    ("county_str", "ALLEN_COUNTY_IN"),
    ("county_fips", "18003"),
]


def simulate(homes):
    people, units, households = {}, {}, {}
    for name, (children, household) in homes.items():
        members = [f"{name}_parent"]
        people[members[0]] = {"age": every_year(30)}
        for i, child in enumerate(children):
            members.append(f"{name}_child_{i}")
            people[members[-1]] = {
                key: v if isinstance(v, dict) else every_year(v)
                for key, v in child.items()
            }
        units[name] = {"members": members}
        households[name] = {
            "members": members,
            "state_code": every_year("IN"),
            **{key: every_year(v) for key, v in household.items()},
        }
    spm_units = {
        name: {
            **unit,
            "in_ccdf_eligible": every_year(True),
            "in_ccdf_copay": every_year(100),
            BILL: every_year(24_000),
        }
        for name, unit in units.items()
    }
    situation = {group: units for group in GROUPS}
    situation.update(people=people, spm_units=spm_units, households=households)
    simulation = Simulation(situation=situation)
    return {
        name: [float(simulation.calculate("in_ccdf", month)[i]) for month in MONTHS]
        for i, name in enumerate(homes)
    }


@pytest.fixture(scope="module")
def alone():
    return {name: simulate({name: home})[name] for name, home in HOMES.items()}


def test_every_home_gets_a_payment(alone):
    assert all(max(amounts) > 0 for amounts in alone.values())


@pytest.mark.parametrize(
    "where, name, value",
    [("child", *entry) for entry in CHILD_ENTRIES]
    + [("household", *entry) for entry in HOUSEHOLD_ENTRIES],
)
def test_another_households_entry_changes_nothing(alone, where, name, value):
    child = {"age": 5}
    household = {}
    (child if where == "child" else household)[name] = value
    together = simulate({**HOMES, "neighbor": ([child], household)})
    for home, amounts in alone.items():
        assert together[home] == pytest.approx(amounts, abs=0.01), home
