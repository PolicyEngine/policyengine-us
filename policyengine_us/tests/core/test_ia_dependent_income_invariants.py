"""Invariants for a tax unit dependent's income on the Iowa return, 2021-2022.

Before 2023 Iowa built its own net income (IA 1040 line 26) from each
person's income, in a column for the taxpayer (A) and one for the spouse (B).
A dependent with income files their own return (Iowa Code 422.13(1)(a)), so
no column holds a dependent's income, as federal AGI leaves it out too.

Hypothesis draws batches of Iowa tax units (single, head of household with
dependents, joint with and without dependents) whose dependents have wages,
self-employment income, interest, dividends, capital gains, pensions and
unemployment compensation. A seeded population adds breadth. Each batch runs
as one vectorized simulation, twice: once with the dependents' income set to
zero, and once with it as drawn. The second run takes the first run's federal
income tax, Additional Medicare Tax and nonrefundable child tax credit as
inputs, so it tests Iowa's own lines whatever federal lines still count a
dependent's income (PRs #9855, #9866 and #9883; the federal Additional
Medicare Tax adds every member's wages). Dependents' business income is not
qualified business income for the same reason. For every tax unit:

1. A dependent's income never changes the filers' Iowa net income, taxable
   income in either column, proration fractions, federal tax deduction,
   modified income, low-income exemption, regular, alternate or minimum tax,
   or child care credit, and so not their Iowa tax before refundable credits.
2. Accounting identities: each dependent's Iowa net income is zero, the
   proration fractions of a tax unit sum to one, and only the head has
   joint-column taxable income.
3. Differential: each filer's Iowa net income is their own gross income less
   their own adjustments, computed here from the two person-level amounts.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

TOLERANCE = 0.01  # dollars

DEPENDENT_INCOME = [
    "employment_income",
    "self_employment_income",
    "taxable_interest_income",
    "qualified_dividend_income",
    "non_qualified_dividend_income",
    "long_term_capital_gains",
    "short_term_capital_gains",
    "taxable_pension_income",
    "unemployment_compensation",
]
# Federal tax-unit amounts the Iowa federal tax deduction reads, pinned in the
# second run to their values without the dependents' income.
FEDERAL_PINS = [
    "income_tax_before_refundable_credits",
    "additional_medicare_tax",
    "non_refundable_ctc",
]
TAX_UNIT_OUTPUTS = [
    "ia_modified_income",
    "ia_is_tax_exempt",
    "ia_reduced_tax",
    "ia_alternate_tax_unit",
    "ia_income_tax_indiv",
    "ia_income_tax_joint",
    "ia_income_tax_before_credits",
    "ia_cdcc",
    "ia_income_tax_before_refundable_credits",
]
FILER_PERSON_OUTPUTS = [
    "ia_net_income",
    "ia_prorate_fraction",
    "ia_fedtax_deduction",
    "ia_taxable_income_indiv",
    "ia_taxable_income_joint",
    "ia_base_tax_indiv",
    "ia_amt_indiv",
]
PERSON_OUTPUTS = [
    *FILER_PERSON_OUTPUTS,
    "ia_gross_income",
    "ia_income_adjustments",
]

amount = st.one_of(st.just(0.0), st.integers(1, 80_000).map(float))


@st.composite
def dependent_income(draw):
    return {name: draw(amount) for name in DEPENDENT_INCOME}


@st.composite
def filer_income(draw):
    return {
        "employment_income": draw(st.integers(0, 150_000).map(float)),
        "taxable_interest_income": draw(st.integers(0, 5_000).map(float)),
        "qualified_dividend_income": draw(st.integers(0, 5_000).map(float)),
        "taxable_pension_income": draw(st.one_of(st.just(0.0), amount)),
    }


@st.composite
def tax_units(draw):
    kind = draw(st.sampled_from(["single", "hoh", "joint", "joint_dependents"]))
    n_dependents = draw(st.integers(1, 2)) if kind in ("hoh", "joint_dependents") else 0
    return {
        "head": {"age": draw(st.integers(25, 75)), **draw(filer_income())},
        "spouse": (
            {"age": draw(st.integers(25, 75)), **draw(filer_income())}
            if kind.startswith("joint")
            else None
        ),
        "dependents": [
            {"age": draw(st.integers(1, 23)), **draw(dependent_income())}
            for _ in range(n_dependents)
        ],
        "cdcc_potential": draw(st.sampled_from([0.0, 600.0, 2_100.0])),
    }


SEED = 20261006


def _seeded_units(n=60):
    rng = np.random.default_rng(SEED)

    def some(high, p=0.5):
        return float(round(rng.uniform(1, high))) if rng.random() < p else 0.0

    def filer():
        return {
            "age": int(rng.integers(25, 76)),
            "employment_income": some(150_000, 0.8),
            "taxable_interest_income": some(5_000),
            "qualified_dividend_income": some(5_000),
            "taxable_pension_income": some(40_000, 0.2),
        }

    units = []
    for _ in range(n):
        kind = rng.choice(["single", "hoh", "joint", "joint_dependents"])
        n_dependents = (
            int(rng.integers(1, 3)) if kind in ("hoh", "joint_dependents") else 0
        )
        units.append(
            {
                "head": filer(),
                "spouse": filer() if kind.startswith("joint") else None,
                "dependents": [
                    {
                        "age": int(rng.integers(1, 24)),
                        **{name: some(80_000, 0.4) for name in DEPENDENT_INCOME},
                    }
                    for _ in range(n_dependents)
                ],
                "cdcc_potential": float(rng.choice([0.0, 600.0, 2_100.0])),
            }
        )
    return units


def _situation(units, year, *, zero_dependents, pins=None):
    people, groups = {}, {"tax_units": {}, "households": {}, "marital_units": {}}
    for i, u in enumerate(units):
        head = f"head_{i}"
        people[head] = {
            "is_tax_unit_head": True,
            "is_tax_unit_spouse": False,
            "is_tax_unit_dependent": False,
            **u["head"],
        }
        members, couple = [head], [head]
        if u["spouse"] is not None:
            spouse = f"spouse_{i}"
            people[spouse] = {
                "is_tax_unit_head": False,
                "is_tax_unit_spouse": True,
                "is_tax_unit_dependent": False,
                **u["spouse"],
            }
            members.append(spouse)
            couple.append(spouse)
        groups["marital_units"][f"couple_{i}"] = {"members": couple}
        for j, d in enumerate(u["dependents"]):
            child = f"dependent_{i}_{j}"
            amounts = {k: v for k, v in d.items() if k != "age"}
            if zero_dependents:
                amounts = {name: 0.0 for name in amounts}
            people[child] = {
                "age": d["age"],
                "is_full_time_student": d["age"] >= 19,
                "is_tax_unit_head": False,
                "is_tax_unit_spouse": False,
                "is_tax_unit_dependent": True,
                "self_employment_income_would_be_qualified": False,
                **amounts,
            }
            members.append(child)
            groups["marital_units"][f"single_{i}_{j}"] = {"members": [child]}
        inputs = {"cdcc_potential": u["cdcc_potential"]}
        if pins is not None:
            inputs.update({name: float(pins[name][i]) for name in FEDERAL_PINS})
        groups["tax_units"][f"tax_unit_{i}"] = {
            "members": members,
            **{k: {year: v} for k, v in inputs.items()},
        }
        groups["households"][f"household_{i}"] = {
            "members": members,
            "state_code": {year: "IA"},
        }
    people = {
        name: {k: {year: v} for k, v in values.items()}
        for name, values in people.items()
    }
    return {"people": people, **groups}


def _run(units, year, *, zero_dependents, pins=None):
    sim = Simulation(
        situation=_situation(units, year, zero_dependents=zero_dependents, pins=pins)
    )
    out = {
        name: np.asarray(sim.calculate(name, year), dtype=float)
        for name in TAX_UNIT_OUTPUTS + PERSON_OUTPUTS + FEDERAL_PINS
    }
    out["is_dependent"] = np.asarray(
        sim.calculate("is_tax_unit_dependent", year), dtype=bool
    )
    out["is_head"] = np.asarray(sim.calculate("is_tax_unit_head", year), dtype=bool)
    out["unit"] = sim.populations["tax_unit"].members_entity_id
    return out


def _unit_sum(run, values):
    return np.bincount(
        run["unit"], weights=values, minlength=len(run["ia_modified_income"])
    )


def _check(units, year):
    zeroed = _run(units, year, zero_dependents=True)
    run = _run(units, year, zero_dependents=False, pins=zeroed)
    filer = ~run["is_dependent"]
    dependent = run["is_dependent"]

    # 1. Dependents' income never reaches the filers' Iowa return.
    for name in FEDERAL_PINS:
        np.testing.assert_allclose(run[name], zeroed[name], atol=TOLERANCE)
    for name in TAX_UNIT_OUTPUTS:
        np.testing.assert_allclose(
            run[name], zeroed[name], atol=TOLERANCE, err_msg=name
        )
    for name in FILER_PERSON_OUTPUTS:
        np.testing.assert_allclose(
            run[name][filer], zeroed[name][filer], atol=TOLERANCE, err_msg=name
        )

    # 2. Accounting identities.
    for name in FILER_PERSON_OUTPUTS:
        assert (np.abs(run[name][dependent]) <= TOLERANCE).all(), name
    np.testing.assert_allclose(_unit_sum(run, run["ia_prorate_fraction"]), 1, atol=1e-6)
    assert (run["ia_taxable_income_joint"][~run["is_head"]] == 0).all()

    # 3. Differential: each filer's own gross income less own adjustments.
    reference = filer * (run["ia_gross_income"] - run["ia_income_adjustments"])
    np.testing.assert_allclose(run["ia_net_income"], reference, atol=TOLERANCE)
    np.testing.assert_allclose(
        _unit_sum(run, run["ia_net_income"]),
        _unit_sum(run, reference),
        atol=TOLERANCE,
    )


SETTINGS = dict(
    max_examples=3,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


@settings(**SETTINGS)
@given(st.lists(tax_units(), min_size=10, max_size=25))
def test_dependent_income_stays_off_the_iowa_return_2021(units):
    _check(units, 2021)


@settings(**SETTINGS)
@given(st.lists(tax_units(), min_size=10, max_size=25))
def test_dependent_income_stays_off_the_iowa_return_2022(units):
    _check(units, 2022)


@pytest.mark.parametrize("year", [2021, 2022])
def test_seeded_population(year):
    _check(_seeded_units(), year)
