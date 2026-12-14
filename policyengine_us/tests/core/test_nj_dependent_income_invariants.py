"""Invariants for a tax unit dependent's income on the filers' New Jersey return.

New Jersey taxes the New Jersey gross income of every individual
(N.J.S. 54A:2-1). A joint return covers husband and wife only (54A:8-3.1(c)),
and a minor's own return is filed for the minor (54A:8-3.1(f)). The ANCHOR
benefit uses line 29 of the filer's own NJ-1040, and the Property Tax Relief
application (PAS-1) starts from the applicant's and spouse's own NJ-1040. So
a dependent's income, which `irs_gross_income` already leaves off the federal
return, must never change the filers' New Jersey amounts.

A seeded random population of New Jersey tax units (single, head of household
with dependent children, joint with and without dependent children) runs as
one vectorized simulation per year, twice: with the dependents' income as
drawn and with it set to zero. Dependents are children under 19, whose status
as qualifying children does not depend on their income. For every tax unit:

1. The dependents' income never changes New Jersey AGI, taxable income, tax
   before refundable credits, the CTC, CDCC and property tax credit, the
   medical expense deduction, the retirement exclusions and their fraction,
   ANCHOR, Property Tax Relief income and Stay NJ (2026), or the income tax
   net of the New Jersey EITC. (The NJ EITC follows the federal investment
   income test, which this change does not touch.)
2. 0 <= nj_agi <= the head's and spouse's own nj_total_income.
3. Each person's nj_total_income is still their own amount, so a dependent
   with wages keeps a positive nj_total_income for their own return.
"""

import numpy as np
import pytest

from policyengine_us import Simulation

YEARS = [2025, 2026]
N_RANDOM = 150
SEED = 20261006
TOLERANCE = 0.01  # dollars

FILER_INPUTS = {
    "employment_income": 150_000,
    "self_employment_income": 40_000,
    "taxable_interest_income": 20_000,
    "qualified_dividend_income": 20_000,
    "long_term_capital_gains": 60_000,
    "taxable_pension_income": 60_000,
    "tax_exempt_interest_income": 5_000,
}
DEPENDENT_INPUTS = {
    "employment_income": 60_000,
    "self_employment_income": 20_000,
    "self_employed_health_insurance_premiums": 2_000,
    "taxable_interest_income": 50_000,
    "qualified_dividend_income": 50_000,
    "long_term_capital_gains": 300_000,
    "short_term_capital_gains": 30_000,
    "rental_income": 20_000,
    "tax_exempt_interest_income": 10_000,
    "social_security_survivors": 15_000,
    "total_disability_payments": 5_000,
}
UNCHANGED = [
    "nj_agi",
    "nj_taxable_income",
    "nj_income_tax_before_refundable_credits",
    "nj_ctc",
    "nj_cdcc",
    "nj_property_tax_credit",
    "nj_medical_expense_deduction",
    "nj_pension_retirement_exclusion",
    "nj_other_retirement_income_exclusion",
    "nj_retirement_exclusion_fraction",
    "nj_anchor",
    "nj_anchor_eligible",
]
UNCHANGED_FROM_2026 = ["nj_property_tax_relief_income", "nj_staynj"]


def _draw(rng, ranges):
    """Whole-dollar amounts, about half of them zero."""
    return {
        name: float(round(rng.uniform(0, top))) if rng.random() < 0.5 else 0.0
        for name, top in ranges.items()
    }


def _draw_units():
    rng = np.random.default_rng(SEED)
    units = []
    for _ in range(N_RANDOM):
        kind = str(rng.choice(["single", "hoh", "joint", "joint_dependents"]))
        n_dependents = (
            int(rng.integers(1, 3)) if kind in ("hoh", "joint_dependents") else 0
        )
        units.append(
            {
                "kind": kind,
                "head_age": int(rng.choice([35, 63, 70])),
                "head": _draw(rng, FILER_INPUTS),
                "spouse": (
                    _draw(rng, FILER_INPUTS) if kind.startswith("joint") else None
                ),
                "tenure": str(rng.choice(["owner", "renter", "neither"])),
                "dependents": [
                    _draw(rng, DEPENDENT_INPUTS) for _ in range(n_dependents)
                ],
            }
        )
    return units


def _situation(units, year, *, zero_dependents=False):
    people, tax_units, households = {}, {}, {}
    for i, u in enumerate(units):
        head = f"head_{i}"
        members = [head]
        housing = {
            "owner": {"real_estate_taxes": {year: 8_000.0}},
            "renter": {"rent": {year: 18_000.0}},
            "neither": {},
        }[u["tenure"]]
        people[head] = {
            "age": {year: u["head_age"]},
            "is_tax_unit_head": {year: True},
            **housing,
            **{name: {year: value} for name, value in u["head"].items()},
        }
        if u["spouse"] is not None:
            spouse = f"spouse_{i}"
            members.append(spouse)
            people[spouse] = {
                "age": {year: u["head_age"] - 2},
                "is_tax_unit_spouse": {year: True},
                **{name: {year: value} for name, value in u["spouse"].items()},
            }
        factor = 0.0 if zero_dependents else 1.0
        for j, amounts in enumerate(u["dependents"]):
            child = f"child_{i}_{j}"
            members.append(child)
            people[child] = {
                "age": {year: 10 + 5 * j},
                "is_tax_unit_dependent": {year: True},
                **{name: {year: factor * value} for name, value in amounts.items()},
            }
        tax_units[f"tu_{i}"] = {"members": members}
        households[f"hh_{i}"] = {"members": members, "state_code": {year: "NJ"}}
    return {"people": people, "tax_units": tax_units, "households": households}


@pytest.fixture(scope="module")
def units():
    return _draw_units()


@pytest.fixture(scope="module", params=YEARS)
def runs(request, units):
    year = request.param
    variables = UNCHANGED + (UNCHANGED_FROM_2026 if year >= 2026 else [])
    out = {"year": year, "variables": variables}
    for name, kwargs in {"with": {}, "no_dependent": {"zero_dependents": True}}.items():
        sim = Simulation(situation=_situation(units, year, **kwargs))
        out[name] = {
            v: np.asarray(sim.calculate(v, year), dtype=float)
            for v in variables + ["nj_income_tax", "nj_eitc"]
        }
        out[name]["nj_total_income"] = np.asarray(
            sim.calculate("nj_total_income", year), dtype=float
        )
        out[name]["is_tax_unit_dependent"] = np.asarray(
            sim.calculate("is_tax_unit_dependent", year)
        )
        out[name]["person_tax_unit"] = sim.populations["tax_unit"].members_entity_id
    return out


def _has_dependent_income(units):
    return np.array([any(sum(d.values()) > 0 for d in u["dependents"]) for u in units])


def test_dependents_income_leaves_filers_new_jersey_return_unchanged(runs, units):
    assert _has_dependent_income(units).sum() > 50
    for variable in runs["variables"]:
        np.testing.assert_allclose(
            runs["with"][variable],
            runs["no_dependent"][variable],
            atol=TOLERANCE,
            err_msg=f"{variable} in {runs['year']}",
        )
    np.testing.assert_allclose(
        runs["with"]["nj_income_tax"] + runs["with"]["nj_eitc"],
        runs["no_dependent"]["nj_income_tax"] + runs["no_dependent"]["nj_eitc"],
        atol=TOLERANCE,
    )


def test_nj_agi_within_filers_own_total_income(runs):
    with_ = runs["with"]
    filer = ~with_["is_tax_unit_dependent"]
    filer_total_income = np.bincount(
        with_["person_tax_unit"],
        weights=filer * with_["nj_total_income"],
        minlength=len(with_["nj_agi"]),
    )
    assert np.all(with_["nj_agi"] >= -TOLERANCE)
    assert np.all(with_["nj_agi"] <= filer_total_income + TOLERANCE)


def test_dependents_keep_their_own_total_income(runs, units):
    dependent = runs["with"]["is_tax_unit_dependent"]
    wages = np.array(
        [
            amounts["employment_income"]
            for u in units
            for amounts in (
                [u["head"]] + ([u["spouse"]] if u["spouse"] else []) + u["dependents"]
            )
        ]
    )
    with_wages = dependent & (wages > 0)
    assert with_wages.sum() > 20
    assert np.all(runs["with"]["nj_total_income"][with_wages] >= wages[with_wages])
    assert np.all(runs["no_dependent"]["nj_total_income"][dependent] == 0)
