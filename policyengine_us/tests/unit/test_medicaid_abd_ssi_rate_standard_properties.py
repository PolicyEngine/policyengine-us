"""Properties of the Medicaid income standard for aged, blind, and disabled
people who do not receive SSI, in states that set it at the SSI rate.

Nine states set that standard at the SSI federal benefit rate, a monthly
dollar amount for an individual or a couple, not a share of the poverty
guideline. They are flagged in the parameter
`gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.limit.uses_ssi_federal_benefit_rate`.
Eight of them have not elected the poverty-level group of 42 U.S.C. 1396a(m)
(Montana's state plan marks the group of 42 CFR 435.210 instead); Louisiana
has elected that group and pegs its level to the same rate. North Dakota, a
section 209(b) state, sets the level for its categorically needy aged,
blind, or disabled recipients at "that which establishes supplemental
security income eligibility" (N.D.A.C. 75-02-02.1-40(1)(a)(2)), and the
model's 209(b) SSI-recipient income test reads the same limit. Montana's manual
(ABD 008) is the model case: its standards "are the benefit amounts paid by
the Social Security Administration to Supplemental Security Income (SSI)
cash recipients", applicants "with monthly countable income equal to or
less than these income standards are categorically needy Medicaid
eligible", and applicants "in excess of these income standards are not
categorically needy eligible".

The states' rules differ on income exactly at the standard. Oregon's
excludes it: an individual "must have adjusted income (see OAR
461-001-0000) below the standard in this section" (OAR 461-155-0250(3)).
The other eight include it. Oregon is flagged in
`gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.limit.requires_income_below_limit`.

The state sets and comparisons below are written from those rules, not
read from the parameters, so the first three tests check the parameters
against them. Each later test evaluates a grid of households in one
vectorized simulation and checks, for every one of the nine states and
every year from 2018 to 2026:

- the limit equals twelve times the rate SSA published for that year, for an
  individual and for a couple (a differential check against SSA's table);
- income eligibility is true exactly when countable income meets the
  state's own comparison with that amount (at or below it, or below it in
  Oregon), so it never rises with income;
- for an aged person with no resources and only Social Security income, the
  pathway never covers anyone whose countable income is over the SSI rate,
  or at it in Oregon, and everyone under the rate receives SSI, so no band
  of income gets Medicaid without SSI at or above the rate.

A last test checks that states which are not flagged keep the share of the
poverty guideline that their parameter gives, with the monthly amount put in
whole dollars the way each state's rule or published standard does (rounded
down, up or to the nearest dollar; `ROUNDING_METHODS` below). States with a
dollar standard of their own (`uses_state_standard`) are tested in
medicaid_optional_senior_or_disabled_income_limit.yaml.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.variables.household.demographic.geographic.state_code import (
    StateCode,
)

# SSA, "SSI Federal Payment Amounts" (https://www.ssa.gov/oact/cola/SSIamts.html):
# monthly maximum for an eligible individual and an eligible couple.
SSA_MONTHLY_RATES = {
    2018: (750, 1_125),
    2019: (771, 1_157),
    2020: (783, 1_175),
    2021: (794, 1_191),
    2022: (841, 1_261),
    2023: (914, 1_371),
    2024: (943, 1_415),
    2025: (967, 1_450),
    2026: (994, 1_491),
}
YEARS = sorted(SSA_MONTHLY_RATES)
# The 50 states and the District of Columbia.
STATES = [
    state.name
    for state in StateCode
    if state.name not in ("AA", "AE", "AP", "GU", "MP", "PR", "PW", "VI")
]
# States whose own rules set the standard at the SSI rate (cited in
# uses_ssi_federal_benefit_rate.yaml).
SSI_RATE_STATES = sorted(["CO", "IA", "LA", "MT", "ND", "OH", "OR", "WA", "WV"])
# States whose rules require income below the standard rather than at or
# below it. Oregon: "must have adjusted income (see OAR 461-001-0000) below
# the standard in this section" (OAR 461-155-0250(3); every version since
# 1-01-14 says "below", in section (4) until April 2017). The other eight
# include the standard: Montana "equal to or less than these income
# standards" (ABD 008); Louisiana "income equal to or less than the federal
# benefit rate (FBR)" (LAC 50:III.2305(B)); Ohio "countable income ... which
# does not exceed the income standard" (OAC 5160:1-3-02.4(B)(3));
# Washington "at or below the SSI-related WAH CN medical monthly standard"
# (WAC 182-512-0100(2)(a)); Colorado and Iowa cover people who meet SSI's
# income requirements (10 CCR 2505-10 § 8.100.3.F.1.d; 441 IAC 75.1(17)),
# and SSI covers income "at a rate of not more than" the benefit rate (42
# U.S.C. 1382(a)(1)(A) and (2)(A)): "If the CI is equal to or less than the
# FBR ... the individual, based on income, is eligible" (POMS SI
# 02005.001.C.3); West Virginia's group (IMM § 23.11.4, "under" the SSI
# Maximum Payment level) applies the § 4.14 method, whose Step 5 reads "If
# the net countable monthly income is equal to or less than the appropriate
# SSI Maximum Payment Level, the assistance group (AG) is eligible" (IMM
# § 4.14.3); North Dakota uses the level "which establishes supplemental
# security income eligibility" and counts as recipient liability only net
# income "remaining after" that level (N.D.A.C. 75-02-02.1-40(1)(a)(2),
# 75-02-02.1-41.1).
BELOW_ONLY_STATES = ["OR"]
# Annual dollars around the standard: far below, one month's dollar below,
# exactly at, one dollar above, and well above.
OFFSETS = [-6_000, -12, -1, 0, 1, 12, 42, 600, 6_000]
# States with a dollar standard of their own (uses_state_standard.yaml) in
# every year. Before August 2020 Wisconsin's standard was a base amount plus
# shelter costs up to a cap; the model uses the base plus the cap, the SSI
# rate plus the state supplement (DHS Operations Memo 20-13). Of these, Idaho
# also requires income below the standard: a person has financial need if
# "their allowances ... are more than their income" (IDAPA 16.03.05.500).
STATE_STANDARD_STATES = ["AK", "ID", "NH", "VT", "WI"]
STATE_STANDARD_BELOW_ONLY_STATES = ["ID"]
# How each state puts its share of the monthly poverty guideline in whole
# dollars, keyed by the first year of each method (sources cited in
# rounds_monthly_limit_down.yaml, rounds_monthly_limit_up.yaml and
# rounds_monthly_limit_to_nearest.yaml). New Jersey rounds down (N.J.A.C.
# 10:72-4.1(a)) and Massachusetts up (130 CMR 520.009(B)); the other entries
# follow the monthly dollars each state publishes. States not listed keep the
# cents.
ROUNDING_METHODS = {
    "AZ": {2018: "up"},
    "CA": {2018: "up"},
    "DC": {2018: "cents", 2022: "down", 2023: "nearest", 2025: "up"},
    "FL": {2018: "up", 2023: "nearest", 2024: "up"},
    "HI": {2018: "nearest", 2025: "up"},
    "IL": {2018: "nearest", 2025: "down"},
    "IN": {2018: "up"},
    "MA": {2018: "up"},
    "ME": {2018: "up"},
    "MO": {2018: "up"},
    "NC": {2018: "up"},
    "NE": {2018: "up"},
    "NJ": {2018: "down"},
    "OK": {2018: "up", 2021: "nearest", 2024: "up"},
    "PA": {2018: "up"},
    "SC": {2018: "up"},
    "UT": {2018: "up"},
    "VA": {2018: "up"},
}
# States that round the monthly guideline up before applying their share, by
# first year (rounds_monthly_guideline_up.yaml).
ROUNDS_GUIDELINE_UP_FROM = {"CA": 2022, "FL": 2025}

SYSTEM = CountryTaxBenefitSystem()


def limit_parameters(year):
    return SYSTEM.parameters(
        f"{year}-01-01"
    ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.limit


def states_where(flags):
    return sorted(state for state in STATES if flags[state])


def rounding_method(state, year):
    methods = ROUNDING_METHODS.get(state, {})
    starts = [start for start in methods if start <= year]
    return methods[max(starts)] if starts else "cents"


def rounds_guideline_up(state, year):
    return ROUNDS_GUIDELINE_UP_FROM.get(state, year + 1) <= year


def unit_simulation(year, states, couple, per_person_inputs=None, reform=None):
    """One marital unit per entry of `states`; two spouses when `couple`."""
    per_person_inputs = per_person_inputs or {}
    situation = {
        "people": {},
        "tax_units": {},
        "marital_units": {},
        "spm_units": {},
        "families": {},
        "households": {},
    }
    for i, state in enumerate(states):
        members = [f"p{i}_1"] + ([f"p{i}_2"] if couple else [])
        for member in members:
            situation["people"][member] = {"age": {year: 70}}
        for name, values in per_person_inputs.items():
            situation["people"][members[0]][name] = {year: float(values[i])}
        for entity in ("tax_units", "marital_units", "spm_units", "families"):
            situation[entity][f"{entity}_{i}"] = {"members": members}
        situation["households"][f"household_{i}"] = {
            "members": members,
            "state_code": {year: state},
        }
    return Simulation(situation=situation, reform=reform)


@pytest.mark.parametrize("year", YEARS)
def test_ssi_rate_states_match_their_rules(year):
    flags = limit_parameters(year).uses_ssi_federal_benefit_rate
    assert states_where(flags) == SSI_RATE_STATES


@pytest.mark.parametrize("year", YEARS)
def test_below_only_states_match_their_rules(year):
    flags = limit_parameters(year).requires_income_below_limit
    assert states_where(flags) == sorted(
        BELOW_ONLY_STATES + STATE_STANDARD_BELOW_ONLY_STATES
    )


@pytest.mark.parametrize("year", YEARS)
def test_state_standard_states_match_their_rules(year):
    flags = limit_parameters(year).uses_state_standard
    assert states_where(flags) == STATE_STANDARD_STATES
    # The rounding lists used by the poverty-guideline test below.
    p = limit_parameters(year)
    for method, flags in (
        ("down", p.rounds_monthly_limit_down),
        ("up", p.rounds_monthly_limit_up),
        ("nearest", p.rounds_monthly_limit_to_nearest),
    ):
        assert states_where(flags) == sorted(
            state for state in STATES if rounding_method(state, year) == method
        )
    assert states_where(p.rounds_monthly_guideline_up) == sorted(
        state for state in STATES if rounds_guideline_up(state, year)
    )


@pytest.mark.parametrize("couple", [False, True])
@pytest.mark.parametrize("year", YEARS)
def test_limit_is_twelve_times_the_published_ssi_rate(year, couple):
    simulation = unit_simulation(year, SSI_RATE_STATES, couple)
    limit = simulation.calculate(
        "medicaid_optional_senior_or_disabled_income_limit", year
    )
    individual, couple_rate = SSA_MONTHLY_RATES[year]
    expected = 12 * (couple_rate if couple else individual)
    np.testing.assert_array_equal(limit, expected)


@pytest.mark.parametrize("couple", [False, True])
@pytest.mark.parametrize("year", YEARS)
def test_income_eligible_exactly_when_the_state_comparison_holds(year, couple):
    individual, couple_rate = SSA_MONTHLY_RATES[year]
    standard = 12 * (couple_rate if couple else individual)
    states = [state for state in SSI_RATE_STATES for _ in OFFSETS]
    incomes = np.array(
        [standard + offset for _ in SSI_RATE_STATES for offset in OFFSETS]
    )
    below_only = np.isin(states, BELOW_ONLY_STATES)
    simulation = unit_simulation(
        year,
        states,
        couple,
        {"medicaid_optional_senior_or_disabled_countable_income": incomes},
    )
    eligible = simulation.calculate(
        "is_optional_senior_or_disabled_income_eligible", year
    )
    # Each unit's first member carries the unit's whole countable income.
    first_member = eligible[:: 2 if couple else 1]
    expected = np.where(below_only, incomes < standard, incomes <= standard)
    np.testing.assert_array_equal(first_member, expected)
    # Never rises with income: within a state, incomes ascend with OFFSETS.
    by_state = first_member.reshape(len(SSI_RATE_STATES), len(OFFSETS)).astype(int)
    assert (np.diff(by_state, axis=1) <= 0).all()


@pytest.mark.parametrize("year", YEARS)
def test_no_medicaid_without_ssi_above_the_ssi_rate(year):
    individual, _ = SSA_MONTHLY_RATES[year]
    standard = 12 * individual
    # Section 209(b) states test SSI recipients against their own criteria,
    # so the SSI-receipt half of this property is stated for the others.
    categories = SYSTEM.parameters(
        f"{year}-01-01"
    ).gov.hhs.medicaid.eligibility.categories
    classification = categories.ssi_recipient.classification
    states = [state for state in SSI_RATE_STATES for _ in OFFSETS]
    # States without a group for people who do not receive SSI give the
    # pathway to nobody in this citizen grid. All seven states here have the
    # group; the mask matters once North Dakota joins the grid (#10373).
    covers = np.array(
        [
            bool(categories.senior_or_disabled.covers_non_ssi_recipients[state])
            for state in states
        ]
    )
    countable = np.array(
        [standard + offset for _ in SSI_RATE_STATES for offset in OFFSETS]
    )
    below_only = np.isin(states, BELOW_ONLY_STATES)
    # SSI excludes the first $20 a month of unearned income.
    social_security = countable + 240
    simulation = unit_simulation(
        year,
        states,
        False,
        {"social_security_retirement": social_security},
    )
    ssi = simulation.calculate("ssi", year)
    optional = simulation.calculate("is_optional_senior_or_disabled_for_medicaid", year)
    category = simulation.calculate("medicaid_category", year).decode_to_str()
    over = countable > standard
    at_rate = countable == standard
    # Nobody over the SSI rate gets SSI or the pathway.
    assert not optional[over].any()
    np.testing.assert_array_equal(ssi[over], 0)
    # Everyone under the rate gets SSI; at the rate SSI is zero.
    assert (ssi[countable < standard] > 0).all()
    np.testing.assert_array_equal(ssi[at_rate], 0)
    # Under the rate the pathway's own tests pass, and at it they pass
    # except where the state requires income below the standard.
    covered = (countable < standard) | (at_rate & ~below_only)
    assert optional[covered & covers].all()
    assert not optional[~covered | ~covers].any()
    not_209b = np.array([not classification.section_209b[state] for state in states])
    receives = (countable < standard) & not_209b
    assert (category[receives] == "SSI_RECIPIENT").all()
    assert (
        category[at_rate & ~below_only & not_209b & covers] == "SENIOR_OR_DISABLED"
    ).all()
    # In Oregon a person exactly at the rate gets neither SSI nor the pathway.
    assert not (category[at_rate & below_only] == "SENIOR_OR_DISABLED").any()


@pytest.mark.parametrize("couple", [False, True])
@pytest.mark.parametrize("year", YEARS)
def test_unflagged_states_keep_their_share_of_the_poverty_guideline(year, couple):
    p = limit_parameters(year)
    # Missouri's higher share for blind people is tested in
    # medicaid_optional_senior_or_disabled_income_limit.yaml; nobody here is blind.
    states = [
        state
        for state in STATES
        if state not in SSI_RATE_STATES + STATE_STANDARD_STATES
    ]
    # States without a group for people who do not receive SSI use the SSI
    # rate for the noncitizens their pathway still reaches.
    covers = SYSTEM.parameters(
        f"{year}-01-01"
    ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.covers_non_ssi_recipients
    states = [state for state in states if covers[state]]
    simulation = unit_simulation(year, states, couple)
    limit = simulation.calculate(
        "medicaid_optional_senior_or_disabled_income_limit", year
    )[:: 2 if couple else 1]
    fpg = SYSTEM.parameters(f"{year}-01-01").gov.hhs.fpg
    group = {"AK": "AK", "HI": "HI"}
    share = np.array(
        [(p.couple if couple else p.individual)[state] for state in states]
    )
    guideline = np.array(
        [
            fpg.first_person[group.get(state, "CONTIGUOUS_US")]
            + couple * fpg.additional_person[group.get(state, "CONTIGUOUS_US")]
            for state in states
        ]
    )
    # Each monthly amount is taken to the cent before it is put in whole
    # dollars, so an exact dollar or half dollar is not moved by float noise.
    monthly_guideline = guideline / 12
    guideline_first = np.array([rounds_guideline_up(state, year) for state in states])
    monthly_guideline = np.where(
        guideline_first, np.ceil(np.round(monthly_guideline, 2)), monthly_guideline
    )
    monthly = np.round(share * monthly_guideline, 2)
    method = np.array([rounding_method(state, year) for state in states])
    expected = np.select(
        [method == "down", method == "up", method == "nearest"],
        [
            np.floor(monthly) * 12,
            np.ceil(monthly) * 12,
            # Half a dollar rounds up.
            np.floor(monthly + 0.5) * 12,
        ],
        # A state that rounds only the guideline keeps the cents of its share
        # of the rounded monthly guideline.
        default=np.where(
            guideline_first, share * monthly_guideline * 12, share * guideline
        ),
    )
    np.testing.assert_allclose(limit, expected, rtol=1e-6)


@pytest.mark.parametrize("couple", [False, True])
def test_guideline_rounding_applies_without_limit_rounding(couple):
    # No state does this today: California and Florida also round the limit
    # up. With Florida's limit rounding switched off for 2025, its 88% applies
    # to the monthly guideline rounded up (15,650 / 12 = 1,304.17 to 1,305;
    # 21,150 / 12 = 1,762.50 to 1,763) and the limit keeps its cents.
    limit_rounding_off = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.limit"
            ".rounds_monthly_limit_up.FL": {"2025-01-01.2025-12-31": False}
        },
        country_id="us",
    )
    simulation = unit_simulation(2025, ["FL"], couple, reform=limit_rounding_off)
    limit = simulation.calculate(
        "medicaid_optional_senior_or_disabled_income_limit", 2025
    )
    expected = 0.88 * (1_763 if couple else 1_305) * 12
    np.testing.assert_allclose(limit, expected, rtol=1e-6)


# States whose rules cover aged, blind, or disabled people as categorically
# needy only if they receive SSI (cited in covers_non_ssi_recipients.yaml).
SSI_ONLY_STATES = sorted(
    ["AL", "DE", "GA", "KS", "KY", "MD", "MS", "ND", "NM", "NV", "SD", "TN", "TX", "WY"]
)


@pytest.mark.parametrize("year", YEARS)
def test_ssi_only_states_match_their_rules(year):
    flags = SYSTEM.parameters(
        f"{year}-01-01"
    ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.covers_non_ssi_recipients
    assert sorted(state for state in STATES if not flags[state]) == SSI_ONLY_STATES


@pytest.mark.parametrize("couple", [False, True])
@pytest.mark.parametrize("year", YEARS)
def test_ssi_only_states_use_the_ssi_rate(year, couple):
    simulation = unit_simulation(year, SSI_ONLY_STATES, couple)
    limit = simulation.calculate(
        "medicaid_optional_senior_or_disabled_income_limit", year
    )
    individual, couple_rate = SSA_MONTHLY_RATES[year]
    np.testing.assert_array_equal(limit, 12 * (couple_rate if couple else individual))
