"""Sampled property tests for Arizona property tax credit household income.

ARS 43-1072(H)(6) defines income for the credit, and A.A.C. R15-2C-502 and the
Form 140PTC instructions (2021-2025, page 4) apply it line by line: line D is
each member's gains and losses from the sale or exchange of property, combined,
with a net loss limited to $1,500 for each member. Federal AGI already holds
those gains, so az_property_tax_credit_income must count each dollar of gain
once. It used to add capital_gains_excluded_from_taxable_income as well, which
is the part of federal taxable income taxed at the capital gains rates (at zero
taxable income, the adjusted net capital gain), so gains and qualified dividends
counted twice. Federal AGI leaves out dependents' income, which Arizona counts
for every household member whether or not a dependent. Federal AGI also limits
a net capital loss to $3,000 per return rather than $1,500 per member, so line D
replaces its capital gains and losses. Household income (line J) can be
negative; the 2023-2025 instructions (page 5) then consider it zero for the
Schedule 1 and 2 amounts.

Invariants, checked on a seeded sample of Arizona tax units (some with a child
dependent who has income) whose members' net capital gains run from well below
-$1,500 to large gains, including units whose line J is negative:

1. Differential: the model equals an independent line A + B + D + E + F sum
   over every member from Form 140PTC Part 1, with Social Security excluded,
   rental losses netted (A.A.C. R15-2C-502(C)(2)) and each member's line D,
   capital gain distributions included and any prior-year carryover left out
   (ITR 12-1 item (7)), floored at -$1,500.
2. Counted once: adding d to a member's long-term gains changes household
   income by exactly the change in that member's line D, which is d when the
   member's net gain stays at or above -$1,500. The credit never rises.
3. Loss limit: lowering a member's gains changes household income by the
   change in that member's line D, which is 0 once the member's net gain is at
   or below -$1,500.
4. Schedule floor: the credit depends on line J only through max(line J, 0),
   so a negative line J gets the zero-income schedule amount.
5. The income does not depend on capital_gains_excluded_from_taxable_income.
6. Carryover leaves: moving part of a member's short-term result into the
   short-term carryover memo, which short_term_capital_gains then nets as
   Schedule D line 7 does, leaves line J unchanged (ITR 12-1 item (7)).
   Entering each carryover memo as its leaves, split at random between the
   member's own carryover and one from a terminated estate or trust (Schedule
   K-1 (Form 1041), box 11, codes C and D), gives the same Arizona and federal
   results as entering the sum.
"""

import numpy as np

from policyengine_us import Simulation
from policyengine_us.system import system

YEAR = 2025
N = 80
SEED = 43_1072
# A.A.C. R15-2C-502(C)(3): net capital losses are limited to $1,500 for each
# household member.
MEMBER_LOSS_LIMIT = 1_500
# Form 140PTC line 13 for renters: rent times the property tax factor,
# modeled as gov.states.az.tax.income.credits.property_tax.rent_property_tax_rate.
RENT_PROPERTY_TAX_RATE = 0.15


def test_line_d_references_include_the_ruling_and_claim_instructions():
    variable = system.get_variable("az_property_tax_credit_capital_gains")
    assert {
        "https://azdor.gov/sites/default/files/2023-03/RULINGS_INDV_2012_itr12-1.pdf#page=2",
        "https://azdor.gov/sites/default/files/document/FORMS_INDIVIDUAL_2025_140PTCi.pdf#page=4",
    }.issubset(variable.reference)


def _capital_gains(rng: np.random.Generator, can_be_large: bool) -> tuple:
    """Long- and short-term gains for one member."""
    draw = rng.random()
    if draw < 0.3:
        return 0.0, 0.0
    if draw < 0.55:
        # A net loss beyond the $1,500 member limit, some beyond federal AGI's
        # $3,000 per-return limit too.
        return (
            round(rng.uniform(-9_000, -1_600), 2),
            round(rng.uniform(-1_000, 500), 2),
        )
    # Some large gains, so federal taxable income is positive.
    large_gain = (
        round(rng.uniform(20_000, 80_000), 2)
        if can_be_large and rng.random() < 0.15
        else 0
    )
    return (
        round(rng.uniform(-1_000, 6_000), 2) + large_gain,
        round(rng.uniform(-500, 2_000), 2),
    )


def _carryover(rng: np.random.Generator) -> float:
    """A prior-year long-term capital loss carryover, for some members."""
    return round(rng.uniform(0, 4_000), 2) if rng.random() < 0.15 else 0.0


def _distributions(rng: np.random.Generator) -> float:
    """Capital gain distributions reported without Schedule D, for some members."""
    return round(rng.uniform(0, 800), 2) if rng.random() < 0.25 else 0.0


def _rental_income(rng: np.random.Generator) -> float:
    """Net rent and royalty income or loss (Form 140PTC line F), for some members."""
    return round(rng.uniform(-3_000, 3_000), 2) if rng.random() < 0.2 else 0.0


def _sample_units(rng: np.random.Generator) -> list:
    units = []
    for _ in range(N):
        married = rng.random() < 0.4
        members = []
        for role in ["head", "spouse"] if married else ["head"]:
            long_term, short_term = _capital_gains(rng, can_be_large=True)
            carryover = _carryover(rng)
            members.append(
                {
                    "role": role,
                    "age": int(rng.integers(65, 86)),
                    "employment_income": float(
                        rng.choice([0, round(rng.uniform(0, 6_000), 2)])
                    ),
                    "taxable_interest_income": round(rng.uniform(0, 800), 2),
                    "tax_exempt_interest_income": round(rng.uniform(0, 500), 2),
                    "qualified_dividend_income": round(rng.uniform(0, 1_500), 2),
                    # long_term_capital_gains is net of the carryover, as
                    # Schedule D line 15 is.
                    "long_term_capital_gains": round(long_term - carryover, 2),
                    "long_term_capital_loss_carryover": carryover,
                    "short_term_capital_gains": short_term,
                    "non_sch_d_capital_gains": _distributions(rng),
                    "rental_income": _rental_income(rng),
                    "taxable_private_pension_income": float(
                        rng.choice([0, round(rng.uniform(0, 3_000), 2)])
                    ),
                    "tax_exempt_public_pension_income": float(
                        rng.choice([0, round(rng.uniform(0, 3_000), 2)])
                    ),
                    "social_security_retirement": float(
                        rng.choice([0, round(rng.uniform(0, 30_000), 2)])
                    ),
                }
            )
        if rng.random() < 0.35:
            # A child dependent with income of their own, including net
            # capital losses, which count up to the dependent's own limit.
            long_term, short_term = _capital_gains(rng, can_be_large=False)
            carryover = _carryover(rng)
            members.append(
                {
                    "role": "dependent",
                    "age": int(rng.integers(5, 18)),
                    "is_tax_unit_dependent": True,
                    "employment_income": float(
                        rng.choice([0, round(rng.uniform(0, 4_000), 2)])
                    ),
                    "taxable_interest_income": round(rng.uniform(0, 300), 2),
                    "tax_exempt_interest_income": round(rng.uniform(0, 200), 2),
                    "qualified_dividend_income": round(rng.uniform(0, 1_500), 2),
                    # long_term_capital_gains is net of the carryover, as
                    # Schedule D line 15 is.
                    "long_term_capital_gains": round(long_term - carryover, 2),
                    "long_term_capital_loss_carryover": carryover,
                    "short_term_capital_gains": short_term,
                    "non_sch_d_capital_gains": _distributions(rng),
                    "rental_income": _rental_income(rng),
                    "taxable_private_pension_income": 0.0,
                    "tax_exempt_public_pension_income": 0.0,
                    "social_security_survivors": float(
                        rng.choice([0, round(rng.uniform(0, 8_000), 2)])
                    ),
                }
            )
        if rng.random() < 0.15:
            # Little income besides a capital loss and a small tax-exempt
            # pension, so line J can be negative (2023-2025 instructions,
            # page 5, line J note).
            for member in members:
                for key in [
                    "employment_income",
                    "taxable_interest_income",
                    "qualified_dividend_income",
                    "non_sch_d_capital_gains",
                    "rental_income",
                    "taxable_private_pension_income",
                ]:
                    member[key] = 0.0
                member["tax_exempt_interest_income"] = round(rng.uniform(0, 200), 2)
            members[0]["long_term_capital_gains"] = round(
                rng.uniform(-6_000, -1_000), 2
            )
            members[0]["tax_exempt_public_pension_income"] = round(
                rng.uniform(0, 1_500), 2
            )
        units.append(
            {
                "members": members,
                "rent": round(rng.uniform(1_000, 12_000), 2),
                "gain_change": round(rng.uniform(1, 5_000), 2),
            }
        )
    return units


def _member(unit: dict, role: str = "head") -> dict:
    return next(member for member in unit["members"] if member["role"] == role)


def _with_gains_changed(units: list, sign: int, role: str = "head") -> list:
    changed = []
    for unit in units:
        members = [dict(m) for m in unit["members"]]
        changed_unit = {**unit, "members": members}
        member = _member(changed_unit, role)
        member["long_term_capital_gains"] = round(
            member["long_term_capital_gains"] + sign * unit["gain_change"], 2
        )
        changed.append(changed_unit)
    return changed


def _situation(units: list) -> dict:
    people, tax_units, households = {}, {}, {}
    year = str(YEAR)
    for i, unit in enumerate(units):
        names = []
        for member in unit["members"]:
            name = f"{member['role']}_{i}"
            names.append(name)
            person = {
                key: {year: value} for key, value in member.items() if key != "role"
            }
            if member["role"] == "head":
                person["rent"] = {year: unit["rent"]}
            people[name] = person
        tax_units[f"tax_unit_{i}"] = {"members": names}
        households[f"household_{i}"] = {
            "members": names,
            "state_code": {year: "AZ"},
        }
    return {"people": people, "tax_units": tax_units, "households": households}


def _net_gain(member: dict) -> float:
    """The member's own net gain or loss for the year (Form 140PTC line D).

    Capital gain distributions are long-term capital gains (26 U.S.C.
    852(b)(3)(B)), combined with the member's other gains and losses. A
    prior-year carryover cannot reduce them (ITR 12-1 item (7)), and the
    long_term_capital_gains input is net of it, so it is added back.
    """
    return (
        member["long_term_capital_gains"]
        + member["long_term_capital_loss_carryover"]
        + member["short_term_capital_gains"]
        + member["non_sch_d_capital_gains"]
    )


def _line_d(member: dict) -> float:
    """Form 140PTC line D for one member: a net loss is limited to (1,500)."""
    return max(_net_gain(member), -MEMBER_LOSS_LIMIT)


def _form_140ptc_line_j(units: list) -> np.ndarray:
    """Form 140PTC Part 1 line J from the line A to I instructions."""
    totals = []
    for unit in units:
        total = 0.0
        for m in unit["members"]:
            line_a = m["employment_income"]
            line_b = (
                m["taxable_interest_income"]
                + m["tax_exempt_interest_income"]
                + m["qualified_dividend_income"]
            )
            line_e = (
                m["taxable_private_pension_income"]
                + m["tax_exempt_public_pension_income"]
            )
            # A rental loss counts in full (A.A.C. R15-2C-502(C)(2)).
            line_f = m["rental_income"]
            # Social Security benefits are not income for the credit. Every
            # member counts, dependent or not (A.A.C. R15-2C-502(A)(2), (B)).
            total += line_a + line_b + _line_d(m) + line_e + line_f
        totals.append(total)
    return np.array(totals)


UNITS = _sample_units(np.random.default_rng(SEED))
LINE_J = _form_140ptc_line_j(UNITS)
# Keep every original head case, then repeat households with dependents to
# change the dependent's gains in the same vectorized simulations.
DEPENDENT_UNITS = [
    unit for unit in UNITS if any(m["role"] == "dependent" for m in unit["members"])
]
GAIN_CHANGE_UNITS = UNITS + DEPENDENT_UNITS
GAIN_CHANGE_ROLES = ["head"] * len(UNITS) + ["dependent"] * len(DEPENDENT_UNITS)
RAISED = _with_gains_changed(UNITS, sign=1) + _with_gains_changed(
    DEPENDENT_UNITS, sign=1, role="dependent"
)
LOWERED = _with_gains_changed(UNITS, sign=-1) + _with_gains_changed(
    DEPENDENT_UNITS, sign=-1, role="dependent"
)


def test_sample_covers_the_loss_limit_and_negative_line_j():
    members = [m for unit in UNITS for m in unit["members"]]
    beyond_limit = [m for m in members if _net_gain(m) < -MEMBER_LOSS_LIMIT]
    assert len(beyond_limit) >= 20
    assert any(m["role"] == "dependent" for m in beyond_limit)

    # Units where federal AGI's capital gains and losses differ from every
    # member's line D. Federal AGI adds non-dependents' positive gains and
    # distributions, then deducts their losses up to those gains plus a net
    # loss of up to $3,000 per return.
    def federal_capital(unit: dict) -> float:
        filers = [m for m in unit["members"] if m["role"] != "dependent"]
        gains = sum(
            max(0, m["long_term_capital_gains"] + m["short_term_capital_gains"])
            + m["non_sch_d_capital_gains"]
            for m in filers
        )
        losses = sum(
            max(0, -(m["long_term_capital_gains"] + m["short_term_capital_gains"]))
            for m in filers
        )
        allowed_against_gains = min(losses, gains)
        return (
            gains - allowed_against_gains - min(3_000, losses - allowed_against_gains)
        )

    federal = np.array([federal_capital(unit) for unit in UNITS])
    line_d = np.array([sum(_line_d(m) for m in unit["members"]) for unit in UNITS])
    assert (np.abs(federal - line_d) > 0.01).sum() >= 20
    assert (LINE_J < 0).sum() >= 3
    # Distributions alongside a net capital loss, and rental losses, including
    # dependents'.
    assert any(
        m["non_sch_d_capital_gains"] > 0
        and m["long_term_capital_gains"] + m["short_term_capital_gains"] < 0
        for m in members
    )
    assert any(m["rental_income"] < 0 for m in members if m["role"] == "dependent")
    # Carryovers, including some that make the input a loss beyond the limit
    # while the year's own net gain is not.
    assert sum(m["long_term_capital_loss_carryover"] > 0 for m in members) >= 10
    assert any(
        m["long_term_capital_gains"] + m["short_term_capital_gains"]
        < -MEMBER_LOSS_LIMIT
        <= _net_gain(m)
        for m in members
    )


def test_household_income_matches_form_140ptc_lines():
    sim = Simulation(situation=_situation(UNITS))
    income = sim.calculate("az_property_tax_credit_income", YEAR)
    np.testing.assert_allclose(income, LINE_J, atol=0.01)


def test_gains_count_once_up_to_the_loss_limit():
    base = Simulation(situation=_situation(GAIN_CHANGE_UNITS))
    raised = Simulation(situation=_situation(RAISED))
    expected = np.array(
        [
            _line_d(_member(r, role)) - _line_d(_member(u, role))
            for u, r, role in zip(GAIN_CHANGE_UNITS, RAISED, GAIN_CHANGE_ROLES)
        ]
    )
    income_change = raised.calculate(
        "az_property_tax_credit_income", YEAR
    ) - base.calculate("az_property_tax_credit_income", YEAR)
    np.testing.assert_allclose(income_change, expected, atol=0.01)
    # Where the changed member's net gain stays at or above the limit,
    # the change is d, for heads and dependents alike.
    stays_above = np.array(
        [
            _net_gain(_member(unit, role)) >= -MEMBER_LOSS_LIMIT
            for unit, role in zip(GAIN_CHANGE_UNITS, GAIN_CHANGE_ROLES)
        ]
    )
    increase = np.array([unit["gain_change"] for unit in GAIN_CHANGE_UNITS])
    assert stays_above[:N].sum() >= 20
    assert stays_above[N:].any()
    np.testing.assert_allclose(
        income_change[stays_above], increase[stays_above], atol=0.01
    )
    credit_change = raised.calculate("az_property_tax_credit", YEAR) - base.calculate(
        "az_property_tax_credit", YEAR
    )
    assert (credit_change <= 0.01).all()


def test_member_loss_limit():
    base = Simulation(situation=_situation(GAIN_CHANGE_UNITS))
    lowered = Simulation(situation=_situation(LOWERED))
    income_change = lowered.calculate(
        "az_property_tax_credit_income", YEAR
    ) - base.calculate("az_property_tax_credit_income", YEAR)
    expected = np.array(
        [
            _line_d(_member(w, role)) - _line_d(_member(u, role))
            for u, w, role in zip(GAIN_CHANGE_UNITS, LOWERED, GAIN_CHANGE_ROLES)
        ]
    )
    np.testing.assert_allclose(income_change, expected, atol=0.01)
    # Once a member's net gain is at or below the limit, more loss is ignored.
    at_limit = np.array(
        [
            _net_gain(_member(unit, role)) <= -MEMBER_LOSS_LIMIT
            for unit, role in zip(GAIN_CHANGE_UNITS, GAIN_CHANGE_ROLES)
        ]
    )
    assert at_limit[:N].sum() >= 10
    assert at_limit[N:].any()
    np.testing.assert_allclose(income_change[at_limit], 0, atol=0.01)
    # Each member's line D is bounded below by the limit.
    line_d = base.calculate("az_property_tax_credit_capital_gains", YEAR)
    assert (line_d >= -MEMBER_LOSS_LIMIT - 0.01).all()


def test_credit_uses_zero_for_negative_household_income():
    sim = Simulation(situation=_situation(UNITS))
    credit = sim.calculate("az_property_tax_credit", YEAR)
    floored = Simulation(situation=_situation(UNITS))
    floored.set_input("az_property_tax_credit_income", YEAR, np.maximum(LINE_J, 0))
    np.testing.assert_allclose(
        credit, floored.calculate("az_property_tax_credit", YEAR), atol=0.01
    )
    # A negative line J gets the zero-income schedule amount ($502 on both
    # schedules), limited by the renter's property taxes.
    negative = LINE_J < 0
    rent = np.array([unit["rent"] for unit in UNITS])
    np.testing.assert_allclose(
        credit[negative],
        np.minimum(502, RENT_PROPERTY_TAX_RATE * rent[negative]),
        atol=0.01,
    )


def test_income_does_not_read_preferential_rate_amount():
    base = Simulation(situation=_situation(UNITS))
    sim = Simulation(situation=_situation(UNITS))
    rng = np.random.default_rng(SEED + 1)
    sim.set_input(
        "capital_gains_excluded_from_taxable_income",
        YEAR,
        rng.uniform(0, 50_000, len(UNITS)),
    )
    np.testing.assert_allclose(
        sim.calculate("az_property_tax_credit_income", YEAR),
        base.calculate("az_property_tax_credit_income", YEAR),
        atol=0.01,
    )


def test_line_d_survives_a_loss_deduction_without_capital_losses():
    """A reform that drops the federal capital loss deduction leaves line J whole.

    az_property_tax_credit_agi adds back only the capital part of loss_ald
    (loss_ald less limited_business_loss), so a federal loss deduction with no
    capital loss in it is not reversed as one. The reform is applied to an
    existing simulation, which replaces the variable without rebuilding the
    country model.
    """
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import YEAR as ANNUAL
    from policyengine_us.model_api import TaxUnit, USD, Variable

    class business_losses_only(Reform):
        def apply(self):
            class loss_ald(Variable):
                value_type = float
                entity = TaxUnit
                label = "Business losses only"
                unit = USD
                definition_period = ANNUAL

                def formula(tax_unit, period, parameters):
                    return tax_unit("limited_business_loss", period)

            self.update_variable(loss_ald)

    year = str(YEAR)
    situation = {
        "people": {
            "head": {
                "age": {year: 70},
                "employment_income": {year: 4_000},
                "long_term_capital_gains": {year: -5_000},
                "rental_income": {year: -1_000},
                "rent": {year: 5_000},
            }
        },
        "tax_units": {"tax_unit": {"members": ["head"]}},
        "households": {"household": {"members": ["head"], "state_code": {year: "AZ"}}},
    }
    sim = Simulation(situation=situation)
    sim.apply_reform(business_losses_only)
    # Federal AGI takes the rental loss only: 4,000 - 1,000.
    assert sim.calculate("adjusted_gross_income", YEAR)[0] == 3_000
    # Form 140PTC: line A 4,000 + line D (1,500) + line F (1,000) = 1,500.
    np.testing.assert_allclose(
        sim.calculate("az_property_tax_credit_income", YEAR), [1_500], atol=0.01
    )
    # Schedule 1, 0 - 1,750 -> 502; property taxes 0.15 x 5,000 = 750.
    np.testing.assert_allclose(
        sim.calculate("az_property_tax_credit", YEAR), [502], atol=0.01
    )


def _with_short_term_carryovers(units: list, rng: np.random.Generator) -> list:
    """The units with part of some members' short-term result entered as a
    short-term capital loss carryover, which short_term_capital_gains nets, as
    Schedule D line 7 does. Each member's year's own net gain is unchanged."""
    changed = []
    for unit in units:
        members = []
        for member in unit["members"]:
            member = dict(member)
            carryover = round(rng.uniform(0, 4_000), 2) if rng.random() < 0.3 else 0.0
            member["short_term_capital_gains"] = round(
                member["short_term_capital_gains"] - carryover, 2
            )
            member["short_term_capital_loss_carryover"] = carryover
            members.append(member)
        changed.append({**unit, "members": members})
    return changed


def _as_leaves(units: list, rng: np.random.Generator) -> list:
    """The units with each carryover memo entered as its leaves: part the
    member's own carryover, the rest from a terminated estate or trust."""
    changed = []
    for unit in units:
        members = []
        for member in unit["members"]:
            member = dict(member)
            for term in ["long", "short"]:
                total = member.pop(f"{term}_term_capital_loss_carryover")
                own = round(total * rng.random(), 2)
                member[f"own_{term}_term_capital_loss_carryover"] = own
                member[f"estate_or_trust_{term}_term_capital_loss_carryover"] = round(
                    total - own, 2
                )
            members.append(member)
        changed.append({**unit, "members": members})
    return changed


def test_carryover_leaves_match_their_sums():
    rng = np.random.default_rng(SEED + 2)
    summed_units = _with_short_term_carryovers(UNITS, rng)
    leaf_units = _as_leaves(summed_units, rng)
    members = [m for unit in summed_units for m in unit["members"]]
    assert sum(m["short_term_capital_loss_carryover"] > 0 for m in members) >= 20
    assert any(
        m["short_term_capital_loss_carryover"] > 0 and m["role"] == "dependent"
        for m in members
    )
    # The two cohorts run in separate simulations: a sum entered for anyone in
    # a simulation is an input for everyone in it.
    summed = Simulation(situation=_situation(summed_units))
    leaves = Simulation(situation=_situation(leaf_units))
    # The short-term memo is added back, so line J is the year's own result.
    np.testing.assert_allclose(
        summed.calculate("az_property_tax_credit_income", YEAR), LINE_J, atol=0.01
    )
    for name in [
        "long_term_capital_loss_carryover",
        "short_term_capital_loss_carryover",
        "az_property_tax_credit_capital_gains",
        "az_property_tax_credit_income",
        "az_property_tax_credit",
        "adjusted_gross_income",
        "capital_gains_28_percent_rate_gain",
        "income_tax",
    ]:
        np.testing.assert_allclose(
            leaves.calculate(name, YEAR),
            summed.calculate(name, YEAR),
            atol=0.01,
            err_msg=name,
        )
