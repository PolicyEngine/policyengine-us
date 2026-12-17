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


@pytest.mark.parametrize("year", FILING_THRESHOLDS)
def test_dependent_mixed_income_filing_boundary(year):
    # Only the gross income test can require filing here. Equality at
    # 4,000 + 450 leaves the child out. One more dollar brings in all 4,451.
    people, units, households = {}, {}, {}
    for interest in (450, 451):
        parent, child = f"parent_{interest}", f"child_{interest}"
        people[parent] = {"age": {year: 40}, "employment_income": {year: 40_000}}
        people[child] = {
            "age": {year: 17},
            "employment_income": {year: 4_000},
            "taxable_interest_income": {year: interest},
        }
        units[parent] = {"members": [parent, child]}
        households[parent] = {"members": [parent, child], "state_code": {year: "TX"}}
    sim = Simulation(
        situation={"people": people, "tax_units": units, "households": households}
    )
    np.testing.assert_array_equal(
        sim.calculate("medicaid_person_is_required_to_file", year),
        [True, False, True, True],
    )
    for name in ("medicaid_magi", "aca_magi"):
        np.testing.assert_array_equal(sim.calculate(name, year), [40_000, 44_451])
