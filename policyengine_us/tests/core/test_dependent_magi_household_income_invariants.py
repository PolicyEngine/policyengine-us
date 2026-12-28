"""Exercise MAGI compatibility across mixed, vectorized populations."""

from itertools import product

import numpy as np
import pytest

from policyengine_us import Simulation


YEAR = 2025


def _simulate(units, *, couples=False):
    situation = {
        name: {}
        for name in (
            "people",
            "marital_units",
            "tax_units",
            "families",
            "spm_units",
            "households",
        )
    }
    for i, (people, fields) in enumerate(units):
        unit = f"unit_{i}"
        members = []
        for j, values in enumerate(people):
            name = f"{unit}_{j}"
            members.append(name)
            situation["people"][name] = {
                key: {YEAR: value} for key, value in values.items()
            }
        if couples:
            situation["marital_units"][unit] = {"members": members}
        else:
            for name in members:
                situation["marital_units"][name] = {"members": [name]}
        for group in ("tax_units", "families", "spm_units", "households"):
            situation[group][unit] = {"members": members}
        situation["tax_units"][unit].update(
            {key: {YEAR: value} for key, value in fields.items()}
        )
        situation["households"][unit]["state_code"] = {YEAR: "NV"}
    return Simulation(situation=situation)


@pytest.mark.parametrize("supplied", [False, True])
def test_no_dependents_keep_return_magi(supplied):
    # Direct inputs apply to a whole array, so use a separate batch for
    # computed returns. Include a negative AGI and a joint return in each.
    units = []
    for joint, wages, benefits, interest in product(
        (False, True), (0, 10_000, 48_000), (0, 12_000, 40_000), (0, 1_200)
    ):
        people = [
            dict(
                age=67,
                employment_income=wages,
                social_security=benefits,
                tax_exempt_interest_income=interest,
            )
        ]
        if joint:
            people.append(
                dict(age=65, employment_income=8_000, tax_exempt_interest_income=500)
            )
        fields = {"section_911_excluded_income": 800}
        if supplied:
            fields.update(
                adjusted_gross_income=wages - 5_000,
                tax_exempt_social_security=benefits + 1_000,
            )
        units.append((people, fields))
    sim = _simulate(units, couples=True)
    assert not sim.calculate("is_tax_unit_dependent", YEAR).any()
    assert sim.calculate("is_tax_unit_spouse", YEAR).any()
    tax_unit = sim.populations["tax_unit"]
    additions = (
        sim.calculate("section_911_excluded_income", YEAR)
        + tax_unit.sum(sim.calculate("tax_exempt_interest_income", YEAR))
        + sim.calculate("tax_exempt_social_security", YEAR)
    )
    expected = np.maximum(0, sim.calculate("adjusted_gross_income", YEAR) + additions)
    for name in ("medicaid_magi", "aca_magi"):
        np.testing.assert_array_equal(sim.calculate(name, YEAR), expected)


def test_disagreeing_roles_keep_previous_formulas_in_a_mixed_batch():
    # No adult head in these returns. ACA selects the oldest minor, but
    # both people are tax dependents and get no share of return additions.
    # The last unit has an adult head, so a batch-wide fallback would fail.
    units = []
    for claimable, wages, benefits, exempt in product(
        (False, True), (0, 16_000), (0, 36_000), (0, 2_000)
    ):
        older = dict(
            age=17,
            employment_income=20_000,
            claimable_as_dependent_on_another_return=claimable,
            social_security=6_000,
            tax_exempt_interest_income=500,
        )
        younger = dict(
            age=15,
            employment_income=wages,
            social_security=benefits,
            tax_exempt_interest_income=exempt,
            short_term_capital_gains=3_000,
            long_term_capital_gains=-2_000,
        )
        units.append(([older, younger], {"filing_status": "SINGLE"}))
    units.append(
        (
            [
                dict(age=40, employment_income=40_000),
                dict(age=15, employment_income=16_000),
            ],
            {"filing_status": "SINGLE"},
        )
    )
    sim = _simulate(units)

    def values(name):
        return np.asarray(sim.calculate(name, YEAR))[:-1]

    def members(name):
        return np.asarray(sim.calculate(name, YEAR)).reshape(-1, 2)[:-1]

    assert members("is_tax_unit_dependent").all()
    assert not members("is_tax_unit_head_or_spouse").any()
    np.testing.assert_array_equal(
        members("is_aca_filer"), [[True, False]] * (len(units) - 1)
    )
    interest = members("tax_exempt_interest_income")
    benefits = members("social_security")
    total = values("adjusted_gross_income") + (
        values("section_911_excluded_income")
        + interest.sum(axis=1)
        + values("tax_exempt_social_security")
    )
    outside = ~members("is_aca_filer") & ~members("is_aca_tax_family_member")
    excluded = (outside * (interest + benefits)).sum(axis=1)
    np.testing.assert_array_equal(values("medicaid_magi"), np.maximum(0, total))
    np.testing.assert_array_equal(values("aca_magi"), np.maximum(0, total - excluded))

    # The original gross income counts net gains and no taxable benefits
    # allocated to dependents. There are no deductions. For both child-age
    # members the household includes just the amounts required to be filed.
    gross = members("employment_income") + np.maximum(0, members("capital_gains"))
    required = gross > 15_750  # Net gains alone are below $1,350.
    person_magi = gross + interest
    np.testing.assert_array_equal(members("medicaid_irs_gross_income"), gross)
    np.testing.assert_array_equal(
        members("medicaid_person_is_required_to_file"), required
    )
    np.testing.assert_array_equal(
        members("medicaid_adjusted_gross_income_person"), gross
    )
    np.testing.assert_array_equal(members("medicaid_magi_person"), person_magi)
    household = np.maximum(0, (person_magi * required).sum(axis=1))
    np.testing.assert_array_equal(
        members("medicaid_household_income"), np.repeat(household[:, None], 2, axis=1)
    )
    assert sim.calculate("medicaid_magi", YEAR)[-1] == 56_000
