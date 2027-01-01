"""Colorado's Child Care Assistance Program pays no more than the county rate.

8 CCR 1403-1 3.125(FFF) pays the lesser of the provider's charge and the
county reimbursement rate. 3.130 sets that rate: a full-time daily rate by
county, provider type, age band and, for licensed providers, quality level,
paid in care units: part time through 5 hours a day at 55% of the full-time
rate, full time through 12 hours, full time plus part time through 17, and two
full-time units through 24. 3.124(K) and (L) take the parent fee from the
first dollars and never let it exceed the reimbursement.

These tests read the rate tables straight from the parameter files and
recompute each rate by the rule, apart from the model's formulas:

1. The model's full-time daily rate equals the table's cell for the child's
   county (Denver's for a county outside Colorado's list), provider type, age
   band and quality tier, on the date in force. One test checks every cell on
   every date a table or county plan changed a rate. The rate doesn't depend
   on which of the children report a monthly age.
2. Each regular care unit pays the full-time rate times the unit, rounded half up to
   the cent, as the county rate plans print it: a part-time day pays 55% of a
   full-time day, and two full-time units pay twice a full-time day.
3. Each eligible child's reimbursement is the lesser of the child's charges
   and the daily rate times the days of care, and the payment is the sum less
   the parent fee, never below zero. So the payment never exceeds the county
   rate for the care, nor the charges less the fee; the capped fee never
   exceeds the fee or the reimbursement; and the payment plus the capped fee
   equals the reimbursement.
4. At fixed rates, days and fee, raising the existing bill cannot lower
   payment. A higher fee cannot raise payment. Adding regular care can
   switch an after-school rate to a lower regular rate.
5. 3.128(T) bars a provider from charging a CCCAP family more than the daily
   reimbursement rate, so the provider absorbs each eligible child's charges
   above the county rate. `childcare_expenses` leaves after-school care out,
   along with the payment for it, so it comes to the parent fee, up to the
   reimbursement for the children's other care.
6. Where the county rate is below the charges, a lower rate that stays above
   the fee cuts the payment and raises the charges the provider absorbs by
   the same amount, so the family's expense stays at the fee, in a household
   and over a dataset, whose reported payment moves by the change in both.
   Where the lower rate still exceeds the charges, nothing moves.
7. The provider absorbs charges only while the program pays, and only for a
   program that child_care_subsidies counts. Repeal follows the switch Core
   reads: January's for the annual state total, each month's for the monthly
   payment. A program left off gov.hhs.ccdf.child_care_subsidy_programs
   leaves its write-off out with its payment, and a cleared switch leaves
   both in.

Without daily hours, the model spreads a child's weekly hours over the days
of care in a week: the larger of days a week and attending days a month x
12 / 52, else five weekdays. Without hours of care a child takes the full-time
unit, except that a child in grade 1 or above whose only care comes after
school takes the part-time unit, as the parent fee does. Without a weekly
schedule or attending days, a child takes a five-day week (5 x 52 / 12 days a
month), and no child takes more days than the month has.
"""

from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
import yaml
from hypothesis import example, given, settings
from hypothesis import strategies as st
from policyengine_core.reforms import Reform

import policyengine_us
from policyengine_us import Simulation

RATES = Path(policyengine_us.__file__).parent / ("parameters/gov/states/co/ccap/rates")
TOLERANCE = 0.01
CENT = Decimal("0.01")
WEEKS_IN_YEAR = 52
MONTHS_IN_YEAR = 12
DEFAULT_DAYS_PER_WEEK = 5
PARENT_AGE = 30
# PolicyEngine puts children aged 5 to 17 in school, and the model takes a
# child in school aged 6 or older to be in grade 1 or above.
FIRST_GRADE_MONTHS = 72
# A county outside Colorado's list reads Denver's rates.
FALLBACK_COUNTY = "DENVER_COUNTY_CO"
# The bands as CDEC's tables head them, in months of age.
CENTER_BANDS = (
    (18, "MONTHS_0_TO_18"),
    (36, "MONTHS_18_TO_36"),
    (72, "MONTHS_36_TO_YEARS_6"),
)
HOME_BANDS = ((24, "MONTHS_0_TO_24"), (72, "MONTHS_24_TO_YEARS_6"))
EXEMPT_BANDS = ((60, "UNDER_5"),)
SCHOOL_AGE = "SCHOOL_AGE"
EXEMPT_OLDER = "AGE_5_AND_OVER"
CENTER = "DCC_SACC"
HOME = "FDC_GFDC"
PROVIDER_GROUPS = [CENTER, HOME, "LE_GC", "LE_STD", "LE_ENH"]
# One age and one rating that land in each band and tier.
CENTER_AGES = {
    "MONTHS_0_TO_18": 12,
    "MONTHS_18_TO_36": 24,
    "MONTHS_36_TO_YEARS_6": 48,
    SCHOOL_AGE: 96,
}
HOME_AGES = {"MONTHS_0_TO_24": 12, "MONTHS_24_TO_YEARS_6": 48, SCHOOL_AGE: 96}
EXEMPT_AGES = {"UNDER_5": 12, EXEMPT_OLDER: 96}
TIER_RATINGS = {"TIER_1_2": 0, "TIER_3": 3, "TIER_4_5": 5}


def table(name):
    """A rate table keyed county first: county, band[, tier], date. The files
    put the county last (band[, tier], county, date), so their breakdown
    covers only the band and tier and Core doesn't fill the table out with
    every county in the country."""
    tree = yaml.safe_load((RATES / f"{name}.yaml").read_text())
    by_county = {}

    def walk(node, path):
        for key, value in node.items():
            if isinstance(key, str) and key.endswith("_CO"):
                cell = by_county.setdefault(key, {})
                for step in path[:-1]:
                    cell = cell.setdefault(step, {})
                if path:
                    cell[path[-1]] = value
                else:
                    by_county[key] = value
            elif isinstance(value, dict):
                walk(value, path + [key])

    walk({k: v for k, v in tree.items() if k not in ("description", "metadata")}, [])
    return by_county


CENTER_RATES = table("licensed_center")
HOME_RATES = table("licensed_home")
EXEMPT_RATES = table("qualified_exempt")
COUNTIES = sorted(EXEMPT_RATES)


def effective_dates(node):
    if isinstance(node, dict):
        dates = set()
        for key, value in node.items():
            dates |= {key} if isinstance(key, date) else effective_dates(value)
        return dates
    return set()


EFFECTIVE_DATES = sorted(
    effective_dates(CENTER_RATES)
    | effective_dates(HOME_RATES)
    | effective_dates(EXEMPT_RATES)
)


def in_force(values, instant):
    """The value on `instant`. Before the first date, the first value, which
    CountryTaxBenefitSystem backdates."""
    starts = sorted(values)
    value = values[starts[0]]
    for start in starts:
        if start <= instant:
            value = values[start]
    return Decimal(str(value))


def band(age_months, bands, oldest):
    for limit, name in bands:
        if age_months < limit:
            return name
    return oldest


def tier(rating):
    if rating >= 4:
        return "TIER_4_5"
    if rating == 3:
        return "TIER_3"
    return "TIER_1_2"


def full_time_rate(county, provider, age_months, rating, instant):
    """3.130: the table cell for the child's care."""
    county = county if county in EXEMPT_RATES else FALLBACK_COUNTY
    if provider == CENTER:
        cell = CENTER_RATES[county][band(age_months, CENTER_BANDS, SCHOOL_AGE)]
        return in_force(cell[tier(rating)], instant)
    if provider == HOME:
        cell = HOME_RATES[county][band(age_months, HOME_BANDS, SCHOOL_AGE)]
        return in_force(cell[tier(rating)], instant)
    # Colorado pays license-exempt care through qualified exempt providers.
    cell = EXEMPT_RATES[county][band(age_months, EXEMPT_BANDS, EXEMPT_OLDER)]
    return in_force(cell, instant)


def care_hours(child):
    """The child's daily hours, else weekly hours over the days of care."""
    if child["hours"] > 0:
        return child["hours"]
    reported_days = max(
        child["days_per_week"],
        child["attending_days"] * MONTHS_IN_YEAR / WEEKS_IN_YEAR,
    )
    days_in_a_week = reported_days if reported_days > 0 else DEFAULT_DAYS_PER_WEEK
    return child["weekly_hours"] / days_in_a_week


def after_school_only(child):
    """A child in grade 1 or above with no hours or days of care whose only
    charge comes after school."""
    return (
        child["age_months"] >= FIRST_GRADE_MONTHS
        and care_hours(child) == 0
        and child["days_per_week"] == 0
        and child["attending_days"] == 0
        and child["after_school"] > 0
        and child["charge"] == 0
    )


def care_unit(hours, after_school_care_only=False):
    """3.130(C); without hours, the full-time unit, or the part-time unit for
    after-school care alone."""
    if hours <= 0:
        return Decimal("0.55") if after_school_care_only else Decimal("1")
    if hours <= 5:
        return Decimal("0.55")
    if hours <= 12:
        return Decimal("1")
    if hours <= 17:
        return Decimal("1.55")
    return Decimal("2")


def care_rate(child, county, instant, full_time, unit):
    # Adams County Rate Plan, October 2025, Center, After School.
    if (
        instant >= date(2025, 10, 1)
        and county == "ADAMS_COUNTY_CO"
        and (child["days_per_week"] > 0 or child["attending_days"] > 0)
        and child["provider"] == CENTER
        and child["rating"] <= 2
        and FIRST_GRADE_MONTHS <= child["age_months"] < 18 * MONTHS_IN_YEAR
        and child["after_school"] > 0
        and child["charge"] == 0
    ):
        return Decimal("22.95")
    return daily_rate(full_time, unit)


def daily_rate(full_time, unit):
    return (full_time * unit).quantize(CENT, rounding=ROUND_HALF_UP)


def days_of_care(days_per_week, attending_days, instant):
    days = max(days_per_week * WEEKS_IN_YEAR / MONTHS_IN_YEAR, attending_days)
    if days <= 0:
        days = DEFAULT_DAYS_PER_WEEK * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    return min(days, monthrange(instant.year, instant.month)[1])


def county_rate(child, county, instant):
    """The most the county pays for the child's care in the month."""
    full_time = full_time_rate(
        county, child["provider"], child["age_months"], child["rating"], instant
    )
    unit = care_unit(care_hours(child), after_school_only(child))
    daily = care_rate(child, county, instant, full_time, unit)
    days = days_of_care(child["days_per_week"], child["attending_days"], instant)
    return float(daily) * days


def child_charges(child):
    return child["charge"] + child["after_school"]


def simulate(period, units, variables, months=None):
    """`variables` for `period`, with each unit one Colorado household, SPM
    unit and tax unit of a parent and the unit's children, eligible and owing
    its fee in each of `months` (by default, the month `period` names).

    Returns each variable's values by person, or by SPM unit for SPM unit
    variables, in the order of `units` and their children."""
    year = int(period[:4])
    months = months or [period]
    people, households, spm_units, tax_units, families, marital_units = (
        {},
        {},
        {},
        {},
        {},
        {},
    )
    for u, unit in enumerate(units):
        parent = f"parent_{u}"
        # College meets the activity requirement in 3.111(G)(4).
        people[parent] = {
            "age": {year: PARENT_AGE},
            "is_full_time_college_student": {year: True},
        }
        marital_units[f"marital_unit_{parent}"] = {"members": [parent]}
        members = [parent]
        for c, child in enumerate(unit["children"]):
            name = f"child_{u}_{c}"
            members.append(name)
            marital_units[f"marital_unit_{name}"] = {"members": [name]}
            people[name] = {
                "age": {year: child["age_months"] / MONTHS_IN_YEAR},
                "is_tax_unit_dependent": {year: True},
                "childcare_provider_type_group": {year: child["provider"]},
                "co_quality_rating_of_child_care_facility": {year: child["rating"]},
                "childcare_hours_per_day": {year: child["hours"]},
                "childcare_hours_per_week": {year: child["weekly_hours"]},
                "childcare_days_per_week": {year: child["days_per_week"]},
                "childcare_attending_days_per_month": {year: child["attending_days"]},
                "pre_subsidy_childcare_expenses": {
                    year: child["charge"] * MONTHS_IN_YEAR
                },
                "after_school_expenses": {year: child["after_school"] * MONTHS_IN_YEAR},
            }
            if child.get("reports_monthly_age"):
                people[name]["monthly_age"] = {
                    month: child["age_months"] / MONTHS_IN_YEAR for month in months
                }
        households[f"household_{u}"] = {
            "members": members,
            "state_code": {year: "CO"},
            "county": {year: unit["county"]},
        }
        spm_units[f"spm_unit_{u}"] = {
            "members": members,
            "co_ccap_eligible": {month: True for month in months},
            "co_ccap_parent_fee": {month: unit["fee"] for month in months},
        }
        tax_units[f"tax_unit_{u}"] = {"members": members}
        families[f"family_{u}"] = {"members": members}
    simulation = Simulation(
        situation={
            "people": people,
            "households": households,
            "spm_units": spm_units,
            "tax_units": tax_units,
            "families": families,
            "marital_units": marital_units,
        }
    )
    results = {}
    for variable in variables:
        values = simulation.calculate(variable, period)
        if simulation.tax_benefit_system.variables[variable].entity.key == "person":
            # Drop the parents, leaving the children in order.
            children = [i for i, name in enumerate(people) if name.startswith("child_")]
            values = values[children]
        results[variable] = [float(value) for value in values]
    return results


def instant_of(month):
    year, month_number = month.split("-")
    return date(int(year), int(month_number), 1)


months = st.builds(
    lambda year, month: f"{year}-{month:02d}",
    st.integers(min_value=2023, max_value=2027),
    st.integers(min_value=1, max_value=12),
)
hours = st.one_of(
    st.integers(min_value=0, max_value=24),
    st.sampled_from([5, 5.5, 12, 12.5, 17, 17.5]),
)
# Whole hours a week, with the amounts that land on 5, 12 and 17 hours a day
# over five weekdays.
weekly_hours = st.one_of(
    st.integers(min_value=0, max_value=120),
    st.sampled_from([25, 26, 60, 61, 85, 86]),
)
children = st.fixed_dictionaries(
    dict(
        # Children under 13, whose care 3.132(D) covers.
        age_months=st.integers(min_value=0, max_value=155),
        provider=st.sampled_from(PROVIDER_GROUPS),
        rating=st.integers(min_value=0, max_value=5),
        hours=hours,
        weekly_hours=weekly_hours,
        days_per_week=st.integers(min_value=0, max_value=7),
        attending_days=st.integers(min_value=0, max_value=31),
        charge=st.one_of(st.just(0), st.integers(min_value=0, max_value=4_000)),
        after_school=st.one_of(st.just(0), st.integers(min_value=0, max_value=1_000)),
    )
)
units = st.fixed_dictionaries(
    dict(
        county=st.sampled_from([*COUNTIES, "UNKNOWN"]),
        fee=st.integers(min_value=0, max_value=2_000),
        children=st.lists(children, min_size=1, max_size=3),
    )
)


def child(**overrides):
    base = dict(
        age_months=0,
        provider=CENTER,
        rating=0,
        hours=0,
        weekly_hours=0,
        days_per_week=0,
        attending_days=0,
        charge=0,
        after_school=0,
    )
    return {**base, **overrides}


@pytest.mark.parametrize("effective", EFFECTIVE_DATES, ids=str)
def test_every_cell_matches_its_table(effective):
    month = f"{effective.year}-{effective.month:02d}"
    county_cells = [
        *[
            (CENTER, age, rating)
            for age in CENTER_AGES.values()
            for rating in TIER_RATINGS.values()
        ],
        *[
            (HOME, age, rating)
            for age in HOME_AGES.values()
            for rating in TIER_RATINGS.values()
        ],
        *[("LE_STD", age, 0) for age in EXEMPT_AGES.values()],
    ]
    cells = [(county, *cell) for county in COUNTIES for cell in county_cells]
    units = [
        dict(
            county=county,
            fee=0,
            children=[
                child(age_months=age, provider=provider, rating=rating)
                for provider, age, rating in county_cells
            ],
        )
        for county in COUNTIES
    ]
    rates = simulate(month, units, ["co_ccap_full_time_daily_rate"])
    model = rates["co_ccap_full_time_daily_rate"]
    expected = [
        float(full_time_rate(county, provider, age, rating, effective))
        for county, provider, age, rating in cells
    ]
    assert len(model) == len(expected)
    mismatches = [
        (cell, got, want)
        for cell, got, want in zip(cells, model, expected)
        if abs(got - want) > TOLERANCE / 10
    ]
    assert not mismatches, mismatches[:5]


@settings(max_examples=15, deadline=None)
# Adams County's infant rate in January 2025: $73.90 a day, $40.65 part time.
@example(
    month="2025-01", unit=dict(county="ADAMS_COUNTY_CO", fee=0, children=[child()])
)
# Weld County's qualified exempt plan of February 1, 2025.
@example(
    month="2025-02",
    unit=dict(
        county="WELD_COUNTY_CO",
        fee=0,
        children=[child(age_months=48, provider="LE_GC")],
    ),
)
# A county outside Colorado's list, at the age band boundaries.
@example(
    month="2026-06",
    unit=dict(
        county="UNKNOWN",
        fee=0,
        children=[
            child(age_months=18, provider=CENTER, rating=3),
            child(age_months=24, provider=HOME, rating=4),
            child(age_months=60, provider="LE_ENH"),
        ],
    ),
)
@given(month=months, unit=units)
def test_each_care_unit_pays_its_share_of_the_full_time_rate(month, unit):
    instant = instant_of(month)
    # Price each child's care at each unit: 4, 8, 14 and 20 hours a day.
    unit_hours = [4, 8, 14, 20]
    copies = dict(
        county=unit["county"],
        fee=0,
        children=[
            {**kid, "hours": hours_a_day}
            for kid in unit["children"]
            for hours_a_day in unit_hours
        ],
    )
    rates = simulate(
        month, [copies], ["co_ccap_full_time_daily_rate", "co_ccap_daily_rate"]
    )
    full_time = rates["co_ccap_full_time_daily_rate"]
    daily = rates["co_ccap_daily_rate"]
    for k, kid in enumerate(unit["children"]):
        expected = full_time_rate(
            unit["county"], kid["provider"], kid["age_months"], kid["rating"], instant
        )
        part, full, full_and_part, two_full = daily[4 * k : 4 * k + 4]
        assert full_time[4 * k] == pytest.approx(float(expected), abs=TOLERANCE / 10)
        for actual, share in zip(
            (part, full, full_and_part, two_full), ("0.55", "1", "1.55", "2")
        ):
            rate = care_rate(kid, unit["county"], instant, expected, Decimal(share))
            assert actual == pytest.approx(float(rate), abs=TOLERANCE / 10)


@settings(max_examples=15, deadline=None)
# Core gives the 8-year-old a monthly age of zero, an infant's, when only the
# 3-year-old reports one.
@example(
    month="2026-01",
    unit=dict(
        county="DENVER_COUNTY_CO",
        fee=0,
        children=[child(age_months=36), child(age_months=96)],
    ),
    reports=[True, False, False],
)
@given(
    month=months,
    unit=units,
    reports=st.lists(st.booleans(), min_size=3, max_size=3),
)
def test_the_rate_does_not_depend_on_who_reports_a_monthly_age(month, unit, reports):
    kids = [
        {**kid, "reports_monthly_age": reported}
        for kid, reported in zip(unit["children"], reports)
    ]
    rates = simulate(
        month, [{**unit, "children": kids}], ["co_ccap_full_time_daily_rate"]
    )
    expected = [
        float(
            full_time_rate(
                unit["county"],
                kid["provider"],
                kid["age_months"],
                kid["rating"],
                instant_of(month),
            )
        )
        for kid in kids
    ]
    assert rates["co_ccap_full_time_daily_rate"] == pytest.approx(
        expected, abs=TOLERANCE / 10
    )


@settings(max_examples=20, deadline=None)
# An infant's $2,000 in an Adams County center against $1,662.05, less $100.
@example(
    month="2026-01",
    many=[dict(county="ADAMS_COUNTY_CO", fee=100, children=[child(charge=2_000)])],
)
# A fee above the reimbursement.
@example(
    month="2026-01",
    many=[dict(county="ADAMS_COUNTY_CO", fee=2_000, children=[child(charge=2_000)])],
)
# Weekly hours alone, at each edge of a care unit over five weekdays.
@example(
    month="2026-01",
    many=[
        dict(
            county="ADAMS_COUNTY_CO",
            fee=0,
            children=[
                child(weekly_hours=25, charge=4_000),
                child(weekly_hours=26, charge=4_000),
                child(weekly_hours=60, charge=4_000),
                child(weekly_hours=61, charge=4_000),
                child(weekly_hours=85, charge=4_000),
                child(weekly_hours=86, charge=4_000),
            ],
        )
    ],
)
# Two children, one capped and one below the cap, with schedules.
@example(
    month="2025-03",
    many=[
        dict(
            county="BOULDER_COUNTY_CO",
            fee=50,
            children=[
                child(age_months=96, hours=4, days_per_week=3, charge=400),
                child(
                    age_months=30,
                    provider=HOME,
                    rating=5,
                    hours=13,
                    attending_days=25,
                    days_per_week=5,
                    charge=4_000,
                ),
            ],
        )
    ],
)
# A school child whose only care comes after school, at the part-time unit,
# beside a kindergartner and a child with a schedule, who take full time.
@example(
    month="2026-02",
    many=[
        dict(
            county="DENVER_COUNTY_CO",
            fee=0,
            children=[
                child(age_months=96, after_school=1_000),
                child(age_months=66, after_school=1_000),
                child(age_months=96, days_per_week=5, after_school=1_000),
                child(age_months=96, days_per_week=7, charge=4_000),
            ],
        )
    ],
)
@given(month=months, many=st.lists(units, min_size=1, max_size=4))
def test_the_payment_is_the_capped_charges_less_the_fee(month, many):
    instant = instant_of(month)
    results = simulate(
        month,
        many,
        [
            "co_ccap_maximum_monthly_payment",
            "co_ccap_reimbursement",
            "co_ccap_capped_parent_fee",
            "co_ccap_subsidy",
            "co_ccap_charges_above_rate",
        ],
    )
    caps = iter(results["co_ccap_maximum_monthly_payment"])
    for u, unit in enumerate(many):
        rates = [county_rate(kid, unit["county"], instant) for kid in unit["children"]]
        for rate in rates:
            assert next(caps) == pytest.approx(rate, abs=TOLERANCE)
        charges = [child_charges(kid) for kid in unit["children"]]
        reimbursement = sum(min(c, r) for c, r in zip(charges, rates))
        above_rate = sum(max(c - r, 0) for c, r in zip(charges, rates))
        fee = unit["fee"]
        model_reimbursement = results["co_ccap_reimbursement"][u]
        capped_fee = results["co_ccap_capped_parent_fee"][u]
        paid = results["co_ccap_subsidy"][u]
        assert model_reimbursement == pytest.approx(reimbursement, abs=TOLERANCE)
        assert capped_fee == pytest.approx(min(fee, reimbursement), abs=TOLERANCE)
        assert paid == pytest.approx(max(reimbursement - fee, 0), abs=TOLERANCE)
        # The bounds and the identity the rule implies.
        assert -TOLERANCE <= paid <= sum(rates) + TOLERANCE
        assert paid <= max(sum(charges) - fee, 0) + TOLERANCE
        assert capped_fee <= min(fee, model_reimbursement) + TOLERANCE
        assert paid + capped_fee == pytest.approx(model_reimbursement, abs=TOLERANCE)
        # 3.128(T): the provider absorbs the charges above the county rate.
        model_above_rate = results["co_ccap_charges_above_rate"][u]
        assert model_above_rate == pytest.approx(above_rate, abs=TOLERANCE)
        assert model_reimbursement + model_above_rate == pytest.approx(
            sum(charges), abs=TOLERANCE
        )


@settings(max_examples=15, deadline=None)
@example(
    month="2026-01",
    unit=dict(county="ADAMS_COUNTY_CO", fee=100, children=[child(charge=1_600)]),
    more_charge=200,
    more_fee=50,
)
@given(
    month=months,
    unit=units,
    more_charge=st.integers(min_value=1, max_value=2_000),
    more_fee=st.integers(min_value=1, max_value=1_000),
)
def test_more_charges_never_lower_the_payment_and_a_higher_fee_never_raises_it(
    month, unit, more_charge, more_fee
):
    first, *others = unit["children"]
    bill = "after_school" if first["after_school"] and not first["charge"] else "charge"
    costlier = dict(
        unit, children=[{**first, bill: first[bill] + more_charge}, *others]
    )
    pricier_fee = dict(unit, fee=unit["fee"] + more_fee)
    paid = simulate(month, [unit, costlier, pricier_fee], ["co_ccap_subsidy"])[
        "co_ccap_subsidy"
    ]
    base, with_more_charge, with_more_fee = paid
    assert with_more_charge >= base - TOLERANCE
    assert with_more_fee <= base + TOLERANCE


@settings(max_examples=6, deadline=None)
# An infant's $2,000 a month in an Adams County center against $1,662.05: the
# family pays its $100 fee, and the provider absorbs $337.95.
@example(
    year=2026,
    unit=dict(county="ADAMS_COUNTY_CO", fee=100, children=[child(charge=2_000)]),
)
# A fee above the reimbursement: the family pays the reimbursement.
@example(
    year=2026,
    unit=dict(county="ADAMS_COUNTY_CO", fee=2_000, children=[child(charge=2_000)]),
)
@given(year=st.integers(min_value=2024, max_value=2026), unit=units)
def test_the_family_pays_only_the_capped_fee(year, unit):
    months_of_year = [f"{year}-{m:02d}" for m in range(1, MONTHS_IN_YEAR + 1)]
    results = simulate(
        str(year),
        [unit],
        ["childcare_expenses", "child_care_charges_providers_absorb"],
        months=months_of_year,
    )
    above_rate = 0
    expense = 0
    for month in months_of_year:
        instant = instant_of(month)
        rates = [county_rate(kid, unit["county"], instant) for kid in unit["children"]]
        charges = [child_charges(kid) for kid in unit["children"]]
        above_rate += sum(max(c - r, 0) for c, r in zip(charges, rates))
        # childcare_expenses leaves after-school care out, so the family pays
        # the fee up to the reimbursement for the rest of its care.
        other_care = sum(
            min(kid["charge"], r) for kid, r in zip(unit["children"], rates)
        )
        expense += min(unit["fee"], other_care)
    # A month's rounding in each of 12 months.
    tolerance = MONTHS_IN_YEAR * TOLERANCE
    assert results["child_care_charges_providers_absorb"][0] == pytest.approx(
        above_rate, abs=tolerance
    )
    assert results["childcare_expenses"][0] == pytest.approx(expense, abs=tolerance)


def full_time_family(unit_bill, child_bill=None):
    """A parent earning $30,000 and a 3-year-old in full-time care, with no
    county, so the household reads Adams County's rate. The SPM unit carries
    `unit_bill`; `child_bill`, if given, sets the child's own charges."""
    year = 2026
    members = ["parent", "child"]
    child = {
        "age": {year: 3},
        "childcare_hours_per_day": {year: 8},
        "childcare_days_per_week": {year: 5},
        "childcare_attending_days_per_month": {year: 21},
        "is_tax_unit_dependent": {year: True},
    }
    if child_bill is not None:
        child["pre_subsidy_childcare_expenses"] = {year: child_bill}
    return {
        "people": {
            "parent": {
                "age": {year: 30},
                "employment_income": {year: 30_000},
                "weekly_hours_worked": {year: 40},
                "is_tax_unit_head": {year: True},
                "is_household_head": {year: True},
            },
            "child": child,
        },
        "tax_units": {"tax_unit": {"members": members}},
        "families": {"family": {"members": members}},
        "spm_units": {
            "spm_unit": {
                "members": members,
                "spm_unit_pre_subsidy_childcare_expenses": {year: unit_bill},
            }
        },
        "households": {"household": {"members": members, "state_code": {year: "CO"}}},
    }


def test_a_lower_county_rate_moves_the_payment_cut_onto_the_provider():
    # 6. Adams County pays $44.24 a day for this care, $11,502.40 over 260
    # weekdays, so a $14,000 bill leaves the $1,518 fee to the family, $9,984.40
    # to the county and $2,497.60 to the provider. At $40 a day the county pays
    # $10,400 - $1,518 = $8,882, and the provider absorbs $1,102.40 more.
    # The dataset reports the $1,518 the family paid, and the child's charges
    # stay at the $14,000 price the program reads.
    rate = (
        "gov.states.co.ccap.rates.licensed_center.MONTHS_36_TO_YEARS_6"
        ".TIER_1_2.ADAMS_COUNTY_CO"
    )
    reform = Reform.from_dict({rate: {"2026-01-01.2026-12-31": 40}}, country_id="us")
    household = Simulation(situation=full_time_family(14_000), reform=reform)
    dataset = Simulation(situation=full_time_family(1_518, 14_000), reform=reform)
    dataset.is_over_dataset = True
    dataset.baseline.is_over_dataset = True
    for simulation in (household, dataset):
        for arm, subsidy, absorbed in (
            (simulation.baseline, 9_984.40, 2_497.60),
            (simulation, 8_882, 3_600),
        ):
            values = {
                name: float(arm.calculate(name, 2026)[0])
                for name in (
                    "child_care_subsidies",
                    "child_care_charges_providers_absorb",
                    "childcare_expenses",
                    "spm_unit_capped_work_childcare_expenses",
                )
            }
            assert values["child_care_subsidies"] == pytest.approx(
                subsidy, abs=TOLERANCE
            )
            assert values["child_care_charges_providers_absorb"] == pytest.approx(
                absorbed, abs=TOLERANCE
            )
            assert values["childcare_expenses"] == pytest.approx(1_518, abs=TOLERANCE)
            assert values["spm_unit_capped_work_childcare_expenses"] == pytest.approx(
                1_518, abs=TOLERANCE
            )


ANNUAL_SWITCH = "gov.abolitions.co_child_care_subsidies"
MONTHLY_SWITCH = "gov.abolitions.co_ccap_subsidy"
FIRST_HALF = "2026-01-01.2026-06-30"
SECOND_HALF = "2026-07-01.2026-12-31"
WHOLE_YEAR = "2026-01-01.2026-12-31"
PROGRAMS = "gov.hhs.ccdf.child_care_subsidy_programs"


def programs_without_colorado():
    programs = Simulation(situation=full_time_family(14_000)).tax_benefit_system
    listed = programs.parameters("2026-01-01").gov.hhs.ccdf.child_care_subsidy_programs
    return [program for program in listed if program != "co_child_care_subsidies"]


@pytest.mark.parametrize(
    "change, absorbed, expense",
    [
        # The annual state total reads January's switch all year, as Core does
        # for the payment, so a July repeal leaves both and a January one
        # removes both.
        ({ANNUAL_SWITCH: {SECOND_HALF: True}}, 2_497.60, 1_518),
        ({ANNUAL_SWITCH: {FIRST_HALF: True}}, 0, 14_000),
        # The monthly payment reads each month's switch: six months of
        # $208.13 above the $958.53 monthly rate stay.
        ({MONTHLY_SWITCH: {FIRST_HALF: True}}, 1_248.80, 7_750),
        ({MONTHLY_SWITCH: {SECOND_HALF: True}}, 1_248.80, 7_768),
        # Off the shared list, the program's payment and write-off both drop
        # out of the family's expense.
        ({PROGRAMS: {WHOLE_YEAR: "drop Colorado"}}, 0, 14_000),
        # A cleared switch leaves the program paying, as Core does.
        ({ANNUAL_SWITCH: {WHOLE_YEAR: None}}, 2_497.60, 1_518),
    ],
)
def test_the_write_off_follows_the_program(change, absorbed, expense):
    # 7. The $14,000 family above, at Adams County's $44.24 a day.
    if PROGRAMS in change:
        change = {PROGRAMS: {WHOLE_YEAR: programs_without_colorado()}}
    simulation = Simulation(situation=full_time_family(14_000))
    simulation.apply_reform(Reform.from_dict(change, country_id="us"))
    assert float(
        simulation.calculate("child_care_charges_providers_absorb", 2026)[0]
    ) == pytest.approx(absorbed, abs=TOLERANCE)
    for name in ("childcare_expenses", "spm_unit_capped_work_childcare_expenses"):
        assert float(simulation.calculate(name, 2026)[0]) == pytest.approx(
            expense, abs=TOLERANCE
        )


def test_one_cent_of_regular_care_switches_the_adams_after_school_rate():
    # Compare both bills in one simulation with the same actual income and fee.
    people, homes, units = {}, {}, {}
    for name, annual_regular in (("after", 0), ("both", 0.12)):
        parent, pupil = f"parent_{name}", f"pupil_{name}"
        people[parent] = {"age": {2026: 32}, "employment_income": {2026: 12_000}}
        people[pupil] = {
            "age": {2026: 9},
            "is_tax_unit_dependent": {2026: True},
            "childcare_hours_per_day": {2026: 3},
            "childcare_attending_days_per_month": {2026: 16},
            "co_quality_rating_of_child_care_facility": {2026: 1},
            "after_school_expenses": {2026: 5_760},
            "pre_subsidy_childcare_expenses": {2026: annual_regular},
        }
        units[name] = {"members": [parent, pupil]}
        homes[name] = {
            **units[name],
            "state_code": {2026: "CO"},
            "county": {2026: "ADAMS_COUNTY_CO"},
        }
    simulation = Simulation(
        situation={
            "people": people,
            "households": homes,
            "spm_units": units,
            "tax_units": units,
            "families": units,
        }
    )
    # 16 x $22.95 - $5 = $362.20 versus 16 x $20.53 - $5 = $323.48.
    after, both = simulation.calculate("co_child_care_subsidies", 2026)
    assert after == pytest.approx(4_346.40, abs=TOLERANCE)
    assert both == pytest.approx(3_881.76, abs=TOLERANCE)
    assert after - both == pytest.approx(464.64, abs=TOLERANCE)
