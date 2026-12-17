"""Compare Form 8962 lines 2a, 2b and 3 with ACA and Medicaid household income.

Each random tax unit has a second copy without the dependents' Social Security
or exempt interest. Both copies run in the same batch, including returns where
a claimable filer prevents the dependents from joining the ACA tax family.
"""

import numpy as np
import pytest

from policyengine_us import Simulation

# Single dependents under 65 who are not blind. Each row gives the regular
# standard deduction, dependent minimum and addition to earned income.
# Pub. 501, Table 2, and Rev. Proc. 2025-32, section 4.14.
# https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=4
# https://www.irs.gov/pub/irs-drop/rp-25-32.pdf#page=18
FILING_THRESHOLDS = {
    2025: (15_750, 1_350, 450),
    2026: (16_100, 1_350, 450),
}


def _population(year):
    rng = np.random.default_rng(20261011)
    people = {}
    groups = {
        "tax_units": {},
        "marital_units": {},
        "households": {},
        "families": {},
        "spm_units": {},
    }

    def amount(limit):
        return int(rng.integers(1, limit + 1)) if rng.random() < 0.5 else 0

    for i in range(200):
        filers = int(rng.integers(1, 3))
        dependents = int(rng.integers(0, 3))
        rows = []
        for j in range(filers + dependents):
            dependent = j >= filers
            age = int(rng.integers(1, 41)) if dependent else 45
            claimable = not dependent and rng.random() < 0.25
            rows.append(
                {
                    "age": age,
                    "is_disabled": dependent and age >= 19,
                    "is_tax_unit_head": j == 0,
                    "is_tax_unit_spouse": j == 1 and not dependent,
                    "is_tax_unit_dependent": dependent,
                    "claimable_as_dependent_on_another_return": claimable,
                    "dependent_claimant_filing_exception": claimable
                    and rng.random() < 0.5,
                    "employment_income": amount(30_000),
                    "taxable_interest_income": amount(4_000),
                    "tax_exempt_interest_income": amount(4_000),
                    "social_security_survivors": amount(60_000) if dependent else 0,
                    "social_security_retirement": 0 if dependent else amount(60_000),
                }
            )

        for zeroed in (False, True):
            unit = f"unit_{i}_{zeroed}"
            members = []
            for j, row in enumerate(rows):
                name = f"{unit}_{j}"
                members.append(name)
                if zeroed and row["is_tax_unit_dependent"]:
                    row = dict(
                        row, tax_exempt_interest_income=0, social_security_survivors=0
                    )
                people[name] = {key: {year: value} for key, value in row.items()}
            groups["marital_units"][unit] = {"members": members[:filers]}
            for name in members[filers:]:
                groups["marital_units"][name] = {"members": [name]}
            groups["tax_units"][unit] = {
                "members": members,
                "tax_unit_is_filer": {year: True},
            }
            groups["households"][unit] = {
                "members": members,
                "state_code": {year: "TX"},
            }
            for group in ("families", "spm_units"):
                groups[group][unit] = {"members": members}
    return {"people": people, **groups}


def _taxable_benefits(other_income, benefits):
    # IRC 86 on a single dependent's own return. The first $9,000 of
    # provisional income above $25,000 falls in the 50% bracket.
    combined = other_income + benefits / 2
    first = np.minimum(benefits, np.clip(combined - 25_000, 0, 9_000)) / 2
    second = 0.85 * np.maximum(combined - 34_000, 0)
    return np.minimum(first + second, 0.85 * benefits)


@pytest.mark.parametrize("year", FILING_THRESHOLDS)
def test_dependent_magi_counts_only_when_required_to_file(year):
    situation = _population(year)

    def inputs(name):
        return np.array([row[name][year] for row in situation["people"].values()])

    dependent = inputs("is_tax_unit_dependent")
    filer = ~dependent
    claimable = inputs("claimable_as_dependent_on_another_return")
    exception = inputs("dependent_claimant_filing_exception")
    wages = inputs("employment_income")
    interest = inputs("taxable_interest_income")
    exempt = inputs("tax_exempt_interest_income")
    benefits = inputs("social_security_survivors") + inputs(
        "social_security_retirement"
    )
    sim = Simulation(situation=situation)
    unit = sim.populations["tax_unit"].members_entity_id

    def total(values):
        return np.bincount(unit, weights=values)

    def calculate(name):
        return np.asarray(sim.calculate(name, year))

    standard, minimum, addition = FILING_THRESHOLDS[year]
    taxable = _taxable_benefits(wages + interest + exempt, benefits)
    unearned = interest + taxable
    limit = np.clip(wages + addition, minimum, standard)
    required = (unearned > minimum) | (wages > standard) | (wages + unearned > limit)

    # These returns have no deductions or foreign income. Adding back the
    # untaxed portion of benefits puts the entire benefit in modified AGI.
    magi = wages + interest + exempt + benefits
    line_2a = total(filer * magi)
    line_2b = total((dependent & required) * magi)
    claims_dependents = (total(filer & ~claimable) > 0) & (
        total(filer & claimable & ~exception) == 0
    )
    expected = np.maximum(0, line_2a + line_2b)
    aca = np.maximum(0, line_2a + np.where(claims_dependents, line_2b, 0))
    medicaid = calculate("medicaid_magi")
    np.testing.assert_allclose(medicaid, expected, atol=0.01)
    np.testing.assert_allclose(calculate("aca_magi"), aca, atol=0.01)
    np.testing.assert_array_equal(
        calculate("medicaid_person_is_required_to_file")[dependent],
        required[dependent],
    )
    np.testing.assert_allclose(
        calculate("dependent_taxable_social_security"), dependent * taxable, atol=0.01
    )
    np.testing.assert_allclose(
        calculate("dependent_tax_exempt_social_security"),
        dependent * (benefits - taxable),
        atol=0.01,
    )
    np.testing.assert_allclose(
        calculate("filer_tax_exempt_social_security")
        + calculate("tax_unit_taxable_social_security"),
        total(filer * benefits),
        atol=0.01,
    )

    # Removing dependents' benefits and exempt interest never changes
    # filers' own MAGI. If no dependent must file, the total also stays put.
    person = calculate("medicaid_magi_person")
    np.testing.assert_allclose(person[dependent], magi[dependent], atol=0.01)
    np.testing.assert_allclose(total(filer * person), line_2a, atol=0.01)
    original = unit % 2 == 0
    np.testing.assert_allclose(
        person[filer & original], person[filer & ~original], atol=0.01
    )
    has_dependent = total(dependent) > 0
    no_required = has_dependent[::2] & (total(dependent & required)[::2] == 0)
    np.testing.assert_allclose(
        medicaid[::2][no_required], medicaid[1::2][no_required], atol=0.01
    )

    # Without dependents the original tax-unit formula still applies.
    previous = np.maximum(
        0,
        calculate("adjusted_gross_income")
        + total(exempt)
        + calculate("tax_exempt_social_security"),
    )
    np.testing.assert_allclose(
        medicaid[~has_dependent], previous[~has_dependent], atol=0.01
    )

    # A household following the Medicaid tax-filer rules counts the same
    # dependents as the tax unit, including those outside the ACA family.
    tax_route = total(calculate("medicaid_uses_non_filer_rules")) == 0
    mask = tax_route[unit]
    np.testing.assert_allclose(
        calculate("medicaid_household_income")[mask], expected[unit][mask], atol=0.01
    )
    assert (tax_route & has_dependent).any() and no_required.any()
    assert (~has_dependent).any() and (aca < expected).any()
    assert ((line_2b > 0) & claims_dependents).any()


# Tax units of minors have no adult to infer as the head, so is_aca_filer
# picks the filers. Each case gives their income, their return's AGI, each
# member's share of it, and household MAGI.
MINOR_FILERS = {
    # Provisional income of 10,000 + 12,000 / 2 leaves all benefits untaxed.
    "single, untaxed benefits": (
        [{"employment_income": 10_000, "social_security_survivors": 12_000}],
        [10_000],
        22_000,
    ),
    "joint, untaxed benefits": (
        [
            {"employment_income": 10_000, "social_security_survivors": 12_000},
            {"employment_income": 3_000},
        ],
        [10_000, 3_000],
        25_000,
    ),
    # Provisional income of 15,000 + 30,000 / 2 exceeds 25,000 by 5,000.
    "single, taxable benefits": (
        [{"tax_exempt_interest_income": 15_000, "social_security_survivors": 30_000}],
        [2_500],
        45_000,
    ),
    # Provisional income of 20,000 + 40,000 / 2 exceeds 32,000 by 8,000.
    "joint, taxable benefits": (
        [
            {"tax_exempt_interest_income": 20_000, "social_security_survivors": 40_000},
            {},
        ],
        [4_000, 0],
        60_000,
    ),
    "single, business loss": (
        [{"employment_income": 10_000, "self_employment_income": -4_000}],
        [6_000],
        6_000,
    ),
    "joint, business loss": (
        [
            {"employment_income": 10_000, "self_employment_income": -5_000},
            {"employment_income": 10_000},
        ],
        [5_000, 10_000],
        15_000,
    ),
}


def _minor_filers(rows, tax_unit, year=2025):
    members = [f"minor_{i}" for i in range(len(rows))]
    people = {
        name: {"age": {year: 17 - i}, **{key: {year: v} for key, v in row.items()}}
        for i, (name, row) in enumerate(zip(members, rows))
    }
    status = "JOINT" if len(rows) == 2 else "SINGLE"
    return Simulation(
        situation={
            "people": people,
            "marital_units": {"couple": {"members": members}},
            "tax_units": {
                "unit": {
                    "members": members,
                    "filing_status": {year: status},
                    **{key: {year: value} for key, value in tax_unit.items()},
                }
            },
            "households": {"home": {"members": members, "state_code": {year: "TX"}}},
        }
    )


def _check_minor_filers(rows, tax_unit, expected):
    sim = _minor_filers(rows, tax_unit)
    assert sim.calculate("is_aca_filer", 2025).all()
    np.testing.assert_allclose(sim.calculate("medicaid_magi", 2025), expected)
    np.testing.assert_allclose(sim.calculate("aca_magi", 2025), expected)
    person = np.asarray(sim.calculate("medicaid_magi_person", 2025))
    np.testing.assert_allclose(person.sum(), expected)


@pytest.mark.parametrize("give_person_agi", [False, True])
@pytest.mark.parametrize("give_return_agi", [False, True])
@pytest.mark.parametrize("case", MINOR_FILERS)
def test_supplying_agi_does_not_change_inferred_filers_magi(
    case, give_return_agi, give_person_agi
):
    rows, agi, expected = MINOR_FILERS[case]
    if give_person_agi:
        rows = [
            {**row, "medicaid_adjusted_gross_income_person": share}
            for row, share in zip(rows, agi)
        ]
    tax_unit = {"adjusted_gross_income": sum(agi)} if give_return_agi else {}
    _check_minor_filers(rows, tax_unit, expected)


@pytest.mark.parametrize("give_person_agi", [False, True])
@pytest.mark.parametrize("give_return_agi", [False, True])
@pytest.mark.parametrize("give", ["return addition", "personal addition", "both"])
@pytest.mark.parametrize("filers", [1, 2])
def test_inferred_filers_supplied_untaxed_benefits_count_once(
    filers, give, give_return_agi, give_person_agi
):
    # The household reports untaxed benefits without the benefits themselves.
    rows = [{"employment_income": 10_000}, {"employment_income": 3_000}][:filers]
    agi = [10_000, 3_000][:filers]
    if give_person_agi:
        rows = [
            {**row, "medicaid_adjusted_gross_income_person": share}
            for row, share in zip(rows, agi)
        ]
    if give != "return addition":
        rows[0] = {**rows[0], "dependent_tax_exempt_social_security": 12_000}
    tax_unit = {"adjusted_gross_income": sum(agi)} if give_return_agi else {}
    if give != "personal addition":
        tax_unit["filer_tax_exempt_social_security"] = 12_000
    _check_minor_filers(rows, tax_unit, sum(agi) + 12_000)
