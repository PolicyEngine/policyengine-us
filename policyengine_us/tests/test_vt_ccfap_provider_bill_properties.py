"""What a Vermont family owes each child care provider after CCFAP pays.

The state pays each child's provider the child's rate less the family share
assigned there, youngest child first (CCFAP-Family-Booklet, PDF page 10;
CDD.1050 B(2), PDF page 3). Each program's invoice takes that payment off that
program's tuition, and the program keeps what the state pays above it
(CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update, PDF pages 1, 2 and 7).

For generated eligible families with up to three children:

1. When the household enters each child's charge, the assigned share, the
   payment, the payment above each bill, the family's expense and the subsidy
   counted in household benefits match a separate month-by-month calculation.
2. That family owes each provider between nothing and its whole bill, and its
   expense plus the counted subsidy equals the bills.
3. When the household enters one bill for the unit, the family owes the bill
   less the subsidy, floored at zero. The subsidy leaves out what the state pays
   for a child in reported free care.
4. A family gets the same results alone and beside another family, whichever
   way each of them enters its charges.
5. With no subsidy, the family owes its whole bill.
"""

from calendar import monthrange

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

WEEKS = 52
MONTHS = 12
# Annual dollars, about two cents a week.
TOLERANCE = 1.0
PROVIDERS = ["LICENSED_CENTER", "REGISTERED_HOME"]
# gov.states.vt.dcf.ccfap.age_threshold.base
AGE_LIMIT = 13
# The day on which new state rates start inside a month. On December 17, 2023 the
# limit at the provider's charge ends too.
NEW_RATE_DAYS = {"2023-12": 17, "2024-06": 30}
YEARS = st.sampled_from([2023, 2024, 2026])
SHARES = st.integers(min_value=0, max_value=600)

children = st.lists(
    st.fixed_dictionaries(
        {
            "age": st.integers(min_value=0, max_value=17),
            "hours": st.sampled_from([0, 10, 35]),
            "provider": st.integers(min_value=0, max_value=1),
            # None leaves the charge out. 0 reports free care.
            "bill": st.none() | st.just(0) | st.integers(min_value=0, max_value=800),
            "after_school": st.sampled_from([0, 0, 0, 60]),
        }
    ),
    min_size=1,
    max_size=3,
)
itemizing = children.filter(lambda kids: any(kid["bill"] for kid in kids))


def kid(age, hours, provider, bill, after_school=0):
    return dict(
        age=age,
        hours=hours,
        provider=provider,
        bill=bill,
        after_school=after_school,
    )


def without_charges(kids):
    return [{**kid, "bill": None} for kid in kids]


def without_positive_charges(kids):
    """Free care or no entry for each child."""
    return [{**kid, "bill": 0 if kid["bill"] == 0 else None} for kid in kids]


def family(kids, weekly_share, unit_bill=0, subsidy=None):
    return dict(kids=kids, share=weekly_share, unit_bill=unit_bill, subsidy=subsidy)


def simulate(families, year):
    """The families in one simulation, each in a household of its own."""
    groups = {
        name: {}
        for name in ("tax_units", "spm_units", "families", "marital_units")
        + ("households",)
    }
    people = {}
    for i, entry in enumerate(families):
        parent = f"parent{i}"
        members = [parent]
        people[parent] = {"age": {year: 40}, "is_tax_unit_dependent": {year: False}}
        for j, child in enumerate(entry["kids"]):
            person = {
                "age": {year: child["age"]},
                "is_tax_unit_dependent": {year: True},
                "vt_ccfap_provider_type": {year: PROVIDERS[child["provider"]]},
                "childcare_hours_per_week": {year: child["hours"]},
                "after_school_expenses": {year: child["after_school"] * WEEKS},
            }
            if child["bill"] is not None:
                person["pre_subsidy_childcare_expenses"] = {year: child["bill"] * WEEKS}
            members.append(f"child{i}_{j}")
            people[members[-1]] = person
        spm_unit = {
            "members": members,
            "vt_ccfap_eligible": {year: True},
            "vt_ccfap_family_share": {year: entry["share"] * WEEKS},
            "spm_unit_pre_subsidy_childcare_expenses": {
                year: entry["unit_bill"] * WEEKS
            },
        }
        if entry["subsidy"] is not None:
            spm_unit["vt_child_care_subsidies"] = {year: entry["subsidy"]}
        groups["spm_units"][f"spm{i}"] = spm_unit
        groups["tax_units"][f"tax{i}"] = {"members": members}
        groups["families"][f"family{i}"] = {"members": members}
        groups["households"][f"household{i}"] = {
            "members": members,
            "state_name": {year: "VT"},
        }
        for member in members:
            groups["marital_units"][f"marital_{member}"] = {"members": [member]}
    return Simulation(situation={"people": people, **groups})


UNIT_RESULTS = (
    "child_care_subsidies",
    "childcare_expenses",
    "household_child_care_subsidies",
    "child_care_subsidies_above_provider_bills",
)


def unit_results(simulation, year, index=0):
    return {
        name: float(simulation.calculate(name, year)[index]) for name in UNIT_RESULTS
    }


def month_parts(simulation, year, month):
    """First day, share of the month and weekly state rates of each part."""

    def weekly_rates(period):
        return np.array(simulation.calculate("vt_ccfap_state_rate", period)[1:], float)

    period = f"{year}-{month:02d}"
    average = weekly_rates(period)
    if period not in NEW_RATE_DAYS:
        return [(f"{period}-01", 1, average)]
    day = NEW_RATE_DAYS[period]
    before = (day - 1) / monthrange(year, month)[1]
    # The month's rate is the average by days, and the month before has the old rates.
    old = weekly_rates(f"{year}-{month - 1:02d}")
    new = (average - before * old) / (1 - before)
    return [(f"{period}-01", before, old), (f"{period}-{day}", 1 - before, new)]


def expected_payments(simulation, kids, weekly_share, year):
    """Each child's yearly assigned share and payment, from the state's rates."""
    share_paid = np.zeros(len(kids))
    payment = np.zeros(len(kids))
    parts = [
        part
        for month in range(1, MONTHS + 1)
        for part in month_parts(simulation, year, month)
    ]
    for day, weight, state_rates in parts:
        parameters = simulation.tax_benefit_system.parameters(day)
        rates = parameters.gov.states.vt.dcf.ccfap.rates
        remaining = weekly_share
        for i in sorted(range(len(kids)), key=lambda i: (kids[i]["age"], i)):
            child = kids[i]
            attends = child["hours"] > 0 or (child["bill"] or 0) > 0
            if child["age"] >= AGE_LIMIT or not attends:
                continue
            rate = float(state_rates[i])
            # An after-school bill leaves a zero charge unknown.
            known = child["bill"] or (child["bill"] == 0 and not child["after_school"])
            if known and not rates.pays_above_provider_charge:
                rate = min(rate, child["bill"])
            taken = min(remaining, rate)
            remaining -= taken
            share_paid[i] += weight * taken * WEEKS / MONTHS
            payment[i] += weight * (rate - taken) * WEEKS / MONTHS
    return share_paid, payment


@settings(max_examples=25, deadline=None)
# Centers charging 360 and 325 with a 200 share: the family owes 65.
@example(kids=[kid(0, 35, 0, 360), kid(3, 35, 0, 325)], weekly_share=200, year=2026)
# The memo's 350 tuition and 300 share beside a sibling's part-time care.
@example(kids=[kid(3, 35, 0, 350), kid(7, 10, 0, 150)], weekly_share=300, year=2026)
# The share fills the infant's rate and spills onto the next provider.
@example(kids=[kid(3, 35, 0, 300), kid(0, 10, 1, 200)], weekly_share=300, year=2026)
# A charge left out, free care, and a teenager's own bill.
@example(
    kids=[kid(0, 35, 0, None), kid(3, 35, 1, 0), kid(15, 0, 0, 90)],
    weekly_share=50,
    year=2024,
)
# Children of one age, and an after-school bill beside a small charge.
@example(kids=[kid(6, 10, 0, 40, 60), kid(6, 10, 1, 500)], weekly_share=90, year=2024)
# The rate stops at the 3-year-old's charge through December 16, 2023.
@example(kids=[kid(0, 35, 0, 400), kid(3, 35, 0, 300)], weekly_share=380, year=2023)
@given(kids=itemizing, weekly_share=SHARES, year=YEARS)
def test_each_provider_nets_its_own_payment(kids, weekly_share, year):
    simulation = simulate([family(kids, weekly_share)], year)
    got = unit_results(simulation, year)
    share, payment = expected_payments(simulation, kids, weekly_share, year)
    care = np.array([(child["bill"] or 0) * WEEKS for child in kids], dtype=float)
    after_school = np.array([child["after_school"] * WEEKS for child in kids])
    above = np.maximum(payment - care, 0)

    def children_of(name):
        return np.array(simulation.calculate(name, year)[1:], dtype=float)

    # 1. Each child's amounts match the separate calculation.
    for name, expected in (
        ("vt_ccfap_assigned_family_share", share),
        ("vt_ccfap_child_payment", payment),
        ("vt_ccfap_payment_above_bill", above),
    ):
        assert children_of(name) == pytest.approx(expected, abs=TOLERANCE), name
    counted = np.minimum(payment, care + after_school)
    assert got["child_care_subsidies"] == pytest.approx(payment.sum(), abs=TOLERANCE)
    assert got["household_child_care_subsidies"] == pytest.approx(
        counted.sum(), abs=TOLERANCE
    )
    # 2. No provider's balance pays for another's.
    owed = np.maximum(care - payment, 0)
    assert got["childcare_expenses"] == pytest.approx(owed.sum(), abs=TOLERANCE)
    if not after_school.any():
        assert got["childcare_expenses"] + got[
            "household_child_care_subsidies"
        ] == pytest.approx(care.sum(), abs=TOLERANCE)


@settings(max_examples=15, deadline=None)
@example(
    kids=[kid(0, 35, 0, None), kid(3, 35, 0, None)],
    weekly_share=200,
    unit_bill=685,
    year=2026,
)
@example(
    kids=[kid(3, 0, 0, None), kid(15, 0, 0, None)],
    weekly_share=50,
    unit_bill=300,
    year=2026,
)
@given(
    kids=children.map(without_charges),
    weekly_share=SHARES,
    unit_bill=st.integers(min_value=1, max_value=1_500),
    year=YEARS,
)
def test_one_bill_for_the_unit_nets_the_whole_subsidy(
    kids, weekly_share, unit_bill, year
):
    kids = [{**child, "after_school": 0} for child in kids]
    simulation = simulate([family(kids, weekly_share, unit_bill)], year)
    got = unit_results(simulation, year)
    bill = unit_bill * WEEKS
    subsidies = got["child_care_subsidies"]
    assert got["child_care_subsidies_above_provider_bills"] == 0
    assert got["childcare_expenses"] == pytest.approx(
        max(bill - subsidies, 0), abs=TOLERANCE
    )
    assert got["household_child_care_subsidies"] == pytest.approx(
        min(subsidies, bill), abs=TOLERANCE
    )


@settings(max_examples=15, deadline=None)
# The three-year-old's center takes $439 a week, and the four-year-old's bills 600.
@example(
    kids=[kid(3, 35, 0, 0), kid(4, 35, 0, None)],
    weekly_share=0,
    unit_bill=600,
    year=2026,
)
@given(
    kids=children.map(without_positive_charges).filter(
        lambda kids: {kid["bill"] for kid in kids} == {0, None}
    ),
    weekly_share=SHARES,
    unit_bill=st.integers(min_value=1, max_value=1_500),
    year=YEARS,
)
def test_free_care_leaves_a_siblings_bill_alone(kids, weekly_share, unit_bill, year):
    kids = [{**child, "after_school": 0} for child in kids]
    simulation = simulate([family(kids, weekly_share, unit_bill)], year)
    got = unit_results(simulation, year)
    payments = simulation.calculate("vt_ccfap_child_payment", year)[1:]
    free = np.array([child["bill"] == 0 for child in kids])
    bill, pays = unit_bill * WEEKS, float(payments[~free].sum())
    assert got["child_care_subsidies_above_provider_bills"] == pytest.approx(
        float(payments[free].sum()), abs=TOLERANCE
    )
    assert got["childcare_expenses"] == pytest.approx(
        max(bill - pays, 0), abs=TOLERANCE
    )
    assert got["household_child_care_subsidies"] == pytest.approx(
        min(pays, bill), abs=TOLERANCE
    )


@settings(max_examples=20, deadline=None)
# One bill for the unit beside a family that enters its child's charge.
@example(
    first=family([kid(4, 0, 0, None)], 0, 100),
    second=family([kid(8, 0, 0, 23)], 0),
    year=2026,
)
@example(
    first=family([kid(4, 35, 0, None), kid(9, 0, 1, None)], 190, 700),
    second=family([kid(3, 35, 0, 500), kid(0, 35, 0, None)], 60),
    year=2023,
)
@given(
    first=st.builds(
        family,
        children.map(without_positive_charges),
        SHARES,
        st.integers(min_value=0, max_value=1_500),
    ),
    second=st.builds(family, children, SHARES, st.sampled_from([0, 400])),
    year=YEARS,
)
def test_another_familys_entries_change_nothing(first, second, year):
    together = simulate([first, second], year)
    for index, entry in enumerate((first, second)):
        alone = unit_results(simulate([entry], year), year)
        beside = unit_results(together, year, index)
        assert beside == pytest.approx(alone, abs=TOLERANCE)


@settings(max_examples=10, deadline=None)
@example(kids=[kid(0, 35, 0, 360), kid(3, 35, 0, 325)], weekly_share=200, year=2026)
@given(kids=itemizing, weekly_share=SHARES, year=YEARS)
def test_without_the_subsidy_the_family_owes_its_whole_bill(kids, weekly_share, year):
    got = unit_results(simulate([family(kids, weekly_share, subsidy=0)], year), year)
    bill = sum((child["bill"] or 0) * WEEKS for child in kids)
    assert got["child_care_subsidies_above_provider_bills"] == 0
    assert got["childcare_expenses"] == pytest.approx(bill, abs=TOLERANCE)
    assert got["household_child_care_subsidies"] == 0
