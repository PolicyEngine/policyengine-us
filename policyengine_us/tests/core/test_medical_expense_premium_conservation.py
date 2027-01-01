"""Premium conservation between Schedule A and the section 162(l) deduction.

IRC 162(l)(3) excludes premiums deducted under section 162(l) from medical
expenses under section 213. Hypothesis varies earnings caps, covered premium
subsets, direct/decomposed premium inputs, spouses, dependents and separate
tax units.
Premium inputs use payer attribution: a person's inputs include all premiums
that person paid, including family coverage regardless of who is covered.
The conservation properties track filer-paid medical premiums and eligible
long-term care premiums, which are recorded on the insured person. The
self-employed exclusion is bounded to the corresponding pool. Every member's
nonpremium expenses remain in the subtotal.

Examples use small vectorized simulations and a shared read-only reference
system. Supplied and computed subtotal scenarios use separate simulations to
preserve their input provenance. YAML covers the individual policy examples;
these properties check conservation across generated combinations and
filing-unit boundaries.
"""

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation
from policyengine_us.system import system

PERIOD = "2025"


@pytest.fixture(scope="module")
def reference_system():
    # "Main" below is a handwritten paid-cost oracle, not a second model.
    return system


@st.composite
def person_expenses(draw):
    premiums = draw(st.integers(0, 500_000)) / 100
    direct = draw(st.booleans())
    self_employed = draw(st.booleans())
    covered = draw(st.integers(0, round(premiums * 100))) / 100 if self_employed else 0
    # A direct premium can also exercise the default derivation of the SE
    # premium input. Decomposed premiums need the covered subset explicitly.
    if direct and draw(st.booleans()):
        covered = None
    return {
        "premiums": premiums,
        "long_term_care": draw(st.integers(0, 800_000)) / 100,
        "age": draw(st.sampled_from([17, 40, 41, 50, 51, 60, 61, 70, 71])),
        "other": draw(st.integers(0, 200_000)) / 100,
        "earnings": draw(st.integers(-25_000, 50_000)) if self_employed else 0,
        "self_employed": self_employed,
        "direct": direct,
        "covered": covered,
    }


units = st.lists(
    st.lists(person_expenses(), min_size=1, max_size=5),
    min_size=2,
    max_size=4,
)


def _eligible_long_term_care(person):
    limit = system.parameters(
        f"{PERIOD}-01-01"
    ).gov.irs.deductions.itemized.medical.long_term_care_premium_limit
    age_limit = limit.calc(np.array([person.get("age", 40)]), right=True)[0]
    return min(person.get("long_term_care", 0), age_limit)


@st.composite
def units_with_deduction(draw):
    members = draw(units)
    deductions = [
        # Payer attribution puts parent-paid family premiums on that parent.
        # The head's and spouse's deduction covers their paid premium pool. A
        # dependent's own SE deduction belongs on their separate return.
        draw(
            st.integers(
                0,
                round(
                    sum(
                        person["premiums"] + _eligible_long_term_care(person)
                        for person in unit[:2]
                    )
                    * 100
                ),
            )
        )
        / 100
        for unit in members
    ]
    return members, deductions


def _simulation(members, reference_system, deductions=None):
    people, tax_units, households, marital_units = {}, {}, {}, {}
    for unit_index, unit in enumerate(members):
        names = []
        for person_index, person in enumerate(unit):
            name = f"person_{unit_index}_{person_index}"
            names.append(name)
            premium_variable = (
                "health_insurance_premiums"
                if person["direct"]
                else "health_insurance_premiums_without_medicare_part_b"
            )
            values = {
                "age": person.get("age", 12 if person_index >= 2 else 40),
                "is_tax_unit_head": person_index == 0,
                "is_tax_unit_spouse": person_index == 1,
                "is_tax_unit_dependent": person_index >= 2,
                "is_self_employed": person["self_employed"],
                "self_employment_income": person["earnings"],
                "medicare_enrolled": False,
                premium_variable: person["premiums"],
                "long_term_health_insurance_premiums": person.get("long_term_care", 0),
                "other_medical_expenses": person["other"],
            }
            if person["covered"] is not None:
                values["self_employed_health_insurance_premiums"] = person["covered"]
            people[name] = {
                variable: {PERIOD: value} for variable, value in values.items()
            }
        tax_unit = {"members": names}
        if deductions is not None:
            tax_unit["self_employed_health_insurance_ald"] = {
                PERIOD: deductions[unit_index]
            }
        tax_units[f"tax_unit_{unit_index}"] = tax_unit
        households[f"household_{unit_index}"] = {
            "members": names,
            "state_code": {PERIOD: "TX"},
        }
        marital_units[f"marital_unit_{unit_index}"] = {"members": names[:2]}
        for person_index, name in enumerate(names[2:], start=2):
            marital_units[f"dependent_marital_unit_{unit_index}_{person_index}"] = {
                "members": [name]
            }
    return Simulation(
        tax_benefit_system=reference_system,
        situation={
            "people": people,
            "tax_units": tax_units,
            "households": households,
            "marital_units": marital_units,
        },
    )


def _assert_conservation(members, simulation):
    eligible_paid = np.array(
        [
            sum(person["premiums"] for person in unit[:2])
            + sum(_eligible_long_term_care(person) for person in unit)
            for unit in members
        ]
    )
    other = np.array([sum(person["other"] for person in unit) for unit in members])
    medical_base = simulation.calculate("itemized_medical_expenses", PERIOD)
    se_deduction = simulation.calculate("self_employed_health_insurance_ald", PERIOD)
    dependent_deductions = simulation.calculate(
        "dependents_self_employed_health_insurance_ald", PERIOD
    )
    flat_people = [person for unit in members for person in unit]
    medical_premiums = np.array([person["premiums"] for person in flat_people])
    eligible_care = np.array(
        [_eligible_long_term_care(person) for person in flat_people]
    )
    medical_exclusion_bound = simulation.calculate(
        "self_employed_health_insurance_ald_excluded_premiums", PERIOD
    ).astype(np.float64)
    care_excluded = simulation.calculate(
        "self_employed_health_insurance_ald_long_term_care_part", PERIOD
    ).astype(np.float64)
    person_deductions = simulation.calculate(
        "self_employed_health_insurance_ald_person", PERIOD
    ).astype(np.float64)
    medical_excluded = np.minimum(
        medical_exclusion_bound, np.maximum(0, person_deductions) - care_excluded
    )
    unit_ends = np.cumsum([len(unit) for unit in members])
    unit_starts = np.concatenate(([0], unit_ends[:-1]))
    expected_dependent_deductions = np.array(
        [
            person_deductions[start + 2 : end].sum()
            for start, end in zip(unit_starts, unit_ends)
        ]
    )
    np.testing.assert_allclose(
        dependent_deductions, expected_dependent_deductions, rtol=0, atol=0.01
    )

    # Each person can consume only their own premiums, across medical and
    # long-term care coverage. A dependent cannot consume a sibling's costs.
    assert (medical_excluded >= 0).all()
    assert (medical_excluded <= medical_premiums + 0.01).all()
    assert (care_excluded >= 0).all()
    assert (care_excluded <= eligible_care + 0.01).all()
    np.testing.assert_allclose(
        medical_excluded + care_excluded, person_deductions, rtol=0, atol=0.01
    )
    dependent_care_excluded = np.array(
        [
            care_excluded[start + 2 : end].sum()
            for start, end in zip(unit_starts, unit_ends)
        ]
    )
    assert (medical_base >= other - 0.01).all()
    np.testing.assert_allclose(
        medical_base - other + se_deduction + dependent_care_excluded,
        eligible_paid,
        rtol=0,
        atol=0.01,
    )


EXAMPLE_UNITS = [
    [
        dict(
            premiums=6_000,
            long_term_care=600,
            age=40,
            other=500,
            earnings=1_000,
            self_employed=True,
            direct=True,
            covered=None,
        ),
        dict(
            premiums=2_000,
            long_term_care=1_500,
            age=51,
            other=300,
            earnings=5_000,
            self_employed=True,
            direct=False,
            covered=1_000,
        ),
        dict(
            premiums=12_000,
            long_term_care=700,
            age=17,
            other=200,
            earnings=15_000,
            self_employed=True,
            direct=True,
            covered=None,
        ),
        dict(
            premiums=3_000.01,
            long_term_care=480,
            age=40,
            other=200.01,
            earnings=1_000,
            self_employed=True,
            direct=False,
            covered=2_000,
        ),
        dict(
            premiums=0,
            long_term_care=600,
            age=71,
            other=100,
            earnings=0,
            self_employed=False,
            direct=True,
            covered=0,
        ),
    ],
    [
        dict(
            premiums=5_000,
            other=700,
            earnings=-2_000,
            self_employed=True,
            direct=True,
            covered=None,
        )
    ],
]


@settings(max_examples=12, deadline=None, derandomize=True)
@example(members=EXAMPLE_UNITS)
@given(members=units)
def test_premiums_are_not_duplicated_with_derived_se_deduction(
    reference_system, members
):
    _assert_conservation(members, _simulation(members, reference_system))


@settings(max_examples=12, deadline=None, derandomize=True)
@example(case=(EXAMPLE_UNITS, [8_000, 0]))
@example(case=(EXAMPLE_UNITS, [9_500, 0]))
@given(case=units_with_deduction())
def test_premiums_are_not_duplicated_with_tax_unit_se_deduction(reference_system, case):
    members, deductions = case
    _assert_conservation(
        members, _simulation(members, reference_system, deductions=deductions)
    )


@st.composite
def nj_dependent_expenses(draw):
    return {
        "premiums": draw(st.integers(0, 25_000)),
        "other": draw(st.integers(0, 10_000)),
        # Independent person ALDs deliberately include amounts above the
        # person's paid medical premiums, as supported by separate SE inputs.
        "deduction": draw(st.integers(0, 50_000)),
    }


nj_units = st.lists(
    st.tuples(
        # The parent's own premiums, then the dependents.
        st.integers(0, 25_000),
        st.lists(nj_dependent_expenses(), min_size=2, max_size=4),
    ),
    min_size=2,
    max_size=4,
)


def _nj_simulation(members, reference_system):
    people, tax_units, households, marital_units = {}, {}, {}, {}
    for unit_index, (parent_premiums, unit) in enumerate(members):
        parent = f"parent_{unit_index}"
        names = [parent]
        people[parent] = {
            "age": {PERIOD: 40},
            "medicare_enrolled": {PERIOD: False},
            "health_insurance_premiums": {PERIOD: parent_premiums},
        }
        marital_units[f"parent_marital_unit_{unit_index}"] = {"members": [parent]}
        for person_index, person in enumerate(unit):
            name = f"dependent_{unit_index}_{person_index}"
            names.append(name)
            people[name] = {
                variable: {PERIOD: value}
                for variable, value in {
                    "age": 17,
                    "is_tax_unit_dependent": True,
                    "medicare_enrolled": False,
                    "health_insurance_premiums": person["premiums"],
                    "other_medical_expenses": person["other"],
                    "self_employed_health_insurance_ald_person": person["deduction"],
                }.items()
            }
            marital_units[f"dependent_marital_unit_{unit_index}_{person_index}"] = {
                "members": [name]
            }
        tax_units[f"tax_unit_{unit_index}"] = {
            "members": names,
            "self_employed_health_insurance_ald": {PERIOD: 0},
            "nj_agi": {PERIOD: 0},
        }
        households[f"household_{unit_index}"] = {
            "members": names,
            "state_code": {PERIOD: "NJ"},
        }
    return Simulation(
        tax_benefit_system=reference_system,
        situation={
            "people": people,
            "tax_units": tax_units,
            "households": households,
            "marital_units": marital_units,
        },
    )


@settings(max_examples=12, deadline=None, derandomize=True)
@example(
    members=[
        (
            0,
            [
                dict(premiums=0, other=0, deduction=1_000),
                dict(premiums=1_000, other=0, deduction=0),
            ],
        ),
        (
            300,
            [
                dict(premiums=300, other=200, deduction=800),
                dict(premiums=500, other=100, deduction=0),
            ],
        ),
    ]
)
@given(members=nj_units)
def test_nj_excludes_dependents_own_premiums_and_deductions(reference_system, members):
    simulation = _nj_simulation(members, reference_system)
    parent_paid = np.array([parent_premiums for parent_premiums, _ in members])
    other = np.array([sum(person["other"] for person in unit) for _, unit in members])
    nj_deduction = simulation.calculate("nj_medical_expense_deduction", PERIOD)

    # Worksheet F lines 1 and 5 exclude the dependents' own premiums and
    # their separate deductions.
    # https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=25
    np.testing.assert_array_equal(nj_deduction, parent_paid + other)


# Flat strategies keep generation small while varying independent caller
# subtotals, component inputs, filing units and the senior-benefit gates.
state_expenses = st.fixed_dictionaries(
    {
        "premiums": st.tuples(*(st.integers(0, 25_000) for _ in range(3))),
        "other": st.tuples(*(st.integers(0, 30_000) for _ in range(3))),
        "direct": st.tuples(*(st.booleans() for _ in range(3))),
        "income": st.integers(0, 100_000),
        "age": st.sampled_from([64, 65, 80]),
        "filing_status": st.sampled_from(["SINGLE", "JOINT", "SEPARATE"]),
        "dependent_elsewhere": st.booleans(),
        "subtotal_mode": st.sampled_from(
            ["derived", "supplied", "subtotal_only", "schedule_a"]
        ),
        "subtotal": st.one_of(
            st.integers(0, 100_000), st.sampled_from([27_999, 28_000, 28_001])
        ),
        "deduction": st.integers(-10_000, 75_000),
    }
)
state_units = st.lists(state_expenses, min_size=2, max_size=3)


def _state_case(**values):
    return {
        "premiums": (0, 0, 0),
        "other": (0, 0, 0),
        "direct": (True, True, True),
        "income": 30_000,
        "age": 65,
        "filing_status": "SINGLE",
        "dependent_elsewhere": False,
        "subtotal_mode": "derived",
        "subtotal": 0,
        "deduction": 1_000,
        **values,
    }


DEPENDENT_ELSEWHERE_STATE_CASES = [
    _state_case(age=64, income=0, deduction=0, direct=(False, False, False)),
    _state_case(
        age=65,
        income=0,
        deduction=0,
        direct=(False, False, False),
        dependent_elsewhere=True,
        other=(0, 0, 28_000),
    ),
]


def _state_simulation(cases, reference_system, with_se_deduction):
    people, tax_units, spm_units, households, marital_units = {}, {}, {}, {}, {}
    expectations = {
        "nd_renters_refund_income": [],
        "nm_medical_expense_credit": [],
        "nm_medical_expense_exemption": [],
    }
    accounting = {
        "filer_base": [],
        "filer_gross": [],
        "other": [],
        "filer_premiums": [],
        "excluded": [],
        "applied_exclusion": [],
    }
    for case_index, case in enumerate(cases):
        joint = case["filing_status"] == "JOINT"
        person_indices = [0, 1, 2] if joint else [0, 2]
        subtotal_mode = case["subtotal_mode"]
        subtotal_only = subtotal_mode == "subtotal_only"
        premiums = [0 if subtotal_only else case["premiums"][i] for i in person_indices]
        other = [0 if subtotal_only else case["other"][i] for i in person_indices]
        deduction = case["deduction"] if with_se_deduction else 0
        filer_premiums = premiums[0] + (premiums[1] if joint else 0)
        # Person 2, always present, is the dependent.
        dependent_premiums = premiums[-1]
        excluded = min(filer_premiums, max(0, deduction))
        # What the filers paid: their premiums and every member's other costs.
        filer_gross = filer_premiums + sum(other)
        supplied = subtotal_mode != "derived"
        nd_schedule_a = subtotal_mode == "schedule_a"
        # A supplied legacy paid subtotal includes dependent premiums. Only
        # derived and marked Schedule A totals need those premiums restored.
        filer_base = case["subtotal"] if supplied else filer_gross
        nd_base = filer_base
        if not supplied or nd_schedule_a:
            nd_base += dependent_premiums
        senior_eligible = case["age"] >= 65 and filer_base >= 28_000
        # NMSA 7-2-5.9(A) counts the senior's own payments: the head's premiums
        # and care, and an equal share of the dependent's care on a joint
        # return. The spouse is 40. A supplied subtotal above what the filers'
        # inputs explain leaves a balance that nobody can attribute, which
        # counts for the head. Under 7-2-5.9(A), the spouse's premiums
        # leave only the balance of a lower total for the head.
        senior_paid = premiums[0] + other[0] + other[-1] / (2 if joint else 1)
        senior_paid += max(0, filer_base - filer_gross)
        if joint:
            # Paid from community funds, the care counts half for the head (IRS
            # Publication 555, PDF page 7).
            care = max(0, filer_base - filer_premiums)
            senior_paid = max(senior_paid, premiums[0] + care / 2)
            senior_paid = min(senior_paid, filer_base - premiums[1])
        senior_exemption_eligible = (
            case["age"] >= 65 and senior_paid > 28_000 and filer_base > 28_000
        )
        denominator = 2 if case["filing_status"] == "SEPARATE" else 1

        for state in ("ND", "NM"):
            unit_name = f"{state}_{case_index}"
            names = []
            for position, person_index in enumerate(person_indices):
                name = f"{unit_name}_person_{person_index}"
                names.append(name)
                premium_variable = (
                    "health_insurance_premiums"
                    if case["direct"][person_index]
                    else "health_insurance_premiums_without_medicare_part_b"
                )
                values = {
                    "age": case["age"]
                    if person_index == 0
                    else 40
                    if person_index == 1
                    else 17,
                    "is_tax_unit_head": person_index == 0,
                    "is_tax_unit_spouse": person_index == 1,
                    "is_tax_unit_dependent": person_index == 2,
                    # Person facts let both the legacy head helper and #10024's
                    # spouse-independent claimability helpers derive consistently.
                    "claimed_as_dependent_on_another_return": (
                        case["dependent_elsewhere"] if person_index == 0 else False
                    ),
                    "employment_income": case["income"] if person_index == 0 else 0,
                    "medicare_enrolled": False,
                    # NDCC 57-02-08.1(5)(c) also counts public assistance. These
                    # households receive none, so the ND expectation tests the
                    # medical base alone.
                    "ssi": 0,
                    premium_variable: premiums[position],
                    "other_medical_expenses": other[position],
                }
                people[name] = {
                    variable: {PERIOD: value} for variable, value in values.items()
                }
                if person_index == 2:
                    marital_units[f"{unit_name}_dependent_marital_unit"] = {
                        "members": [name]
                    }
            marital_units[f"{unit_name}_marital_unit"] = {"members": names[:-1]}
            tax_unit = {
                "members": names,
                "self_employed_health_insurance_ald": {PERIOD: deduction},
                "filing_status": {PERIOD: case["filing_status"]},
            }
            if supplied:
                tax_unit["itemized_medical_expenses"] = {PERIOD: case["subtotal"]}
                if state == "ND" and nd_schedule_a:
                    tax_unit["itemized_medical_expenses_is_schedule_a"] = {PERIOD: True}
            tax_units[unit_name] = tax_unit
            spm_units[unit_name] = {"members": names, "tanf": {PERIOD: 0}}
            households[unit_name] = {"members": names, "state_code": {PERIOD: state}}
            accounting["filer_base"].append(filer_base)
            accounting["filer_gross"].append(filer_gross)
            accounting["other"].append(sum(other))
            accounting["filer_premiums"].append(filer_premiums)
            accounting["excluded"].append(excluded)
            accounting["applied_exclusion"].append(0 if supplied else excluded)
            # This independent accounting oracle derives the state outputs
            # from the paid-cost bases rather than reading the model's
            # medical subtotal or excluded-premium calculations.
            expectations["nd_renters_refund_income"].append(
                max(0, case["income"] - nd_base) if state == "ND" else 0
            )
            expectations["nm_medical_expense_credit"].append(
                2_800 / denominator
                if state == "NM" and senior_eligible and not case["dependent_elsewhere"]
                else 0
            )
            # NMSA 7-2-5.9 and PIT-ADJ line 18 allow the full exemption on a
            # separate return.
            expectations["nm_medical_expense_exemption"].append(
                3_000 if state == "NM" and senior_exemption_eligible else 0
            )
    simulation = Simulation(
        tax_benefit_system=reference_system,
        situation={
            "people": people,
            "tax_units": tax_units,
            "spm_units": spm_units,
            "households": households,
            "marital_units": marital_units,
        },
    )
    return simulation, expectations, accounting


def _assert_state_outputs(cases, reference_system, with_se_deduction):
    # Core records input provenance for an entire tax-unit vector. Keep supplied
    # and computed cases in separate simulations so computed rows are never
    # turned into supplied inputs by filling an otherwise partial input vector.
    for supplied in (False, True):
        same_provenance = [
            case for case in cases if (case["subtotal_mode"] != "derived") == supplied
        ]
        if not same_provenance:
            continue
        simulation, expectations, accounting = _state_simulation(
            same_provenance, reference_system, with_se_deduction
        )
        medical_base = simulation.calculate("itemized_medical_expenses", PERIOD)
        applied_exclusion = simulation.calculate(
            "itemized_medical_expenses_applied_exclusion", PERIOD
        )
        np.testing.assert_array_equal(
            applied_exclusion, accounting["applied_exclusion"]
        )
        np.testing.assert_array_equal(
            medical_base + applied_exclusion, accounting["filer_base"]
        )
        if not supplied:
            excluded = simulation.calculate(
                "itemized_medical_expenses_excluded_premiums", PERIOD
            )
            # Computed Schedule A costs conserve the full paid amount when the
            # capped premium exclusion is restored. These bounds deliberately
            # do not constrain an independent caller-supplied subtotal.
            np.testing.assert_array_equal(excluded, accounting["excluded"])
            np.testing.assert_array_equal(
                medical_base + excluded, accounting["filer_gross"]
            )
            assert (excluded >= 0).all()
            assert (excluded <= np.array(accounting["filer_premiums"])).all()
            assert (medical_base >= np.array(accounting["other"])).all()
        for variable, expected in expectations.items():
            np.testing.assert_array_equal(
                simulation.calculate(variable, PERIOD), expected
            )


@settings(max_examples=12, deadline=None, derandomize=True)
@example(cases=DEPENDENT_ELSEWHERE_STATE_CASES)
@example(
    cases=[
        _state_case(subtotal_mode="subtotal_only", subtotal=6_500),
        _state_case(subtotal_mode="subtotal_only", subtotal=28_000),
        _state_case(
            premiums=(6_000, 0, 0),
            other=(22_000, 0, 0),
            subtotal_mode="supplied",
            subtotal=27_999,
        ),
        _state_case(premiums=(6_000, 0, 0), other=(21_999, 0, 0)),
        _state_case(premiums=(6_000, 0, 0), other=(22_001, 0, 0)),
        # The supplied subtotal is the sum of what each spouse paid.
        _state_case(
            premiums=(15_000, 15_000, 0),
            filing_status="JOINT",
            subtotal_mode="supplied",
            subtotal=30_000,
        ),
    ]
)
@given(cases=state_units)
def test_state_paid_cost_bases_without_se_deduction(reference_system, cases):
    _assert_state_outputs(cases, reference_system, with_se_deduction=False)


@settings(max_examples=12, deadline=None, derandomize=True)
@example(cases=DEPENDENT_ELSEWHERE_STATE_CASES)
@example(
    cases=[
        _state_case(premiums=(6_000, 0, 0), other=(500, 0, 0)),
        _state_case(
            premiums=(6_000, 0, 0),
            other=(500, 0, 0),
            subtotal_mode="supplied",
            subtotal=6_500,
        ),
        _state_case(
            premiums=(6_000, 0, 0),
            other=(22_000, 0, 0),
            subtotal_mode="supplied",
            subtotal=27_999,
        ),
        _state_case(premiums=(1_000, 0, 0), subtotal_mode="supplied", subtotal=500),
        _state_case(premiums=(1_000, 0, 0), subtotal_mode="supplied", subtotal=0),
        _state_case(premiums=(6_000, 0, 0), other=(21_999, 0, 0), deduction=75_000),
        _state_case(subtotal_mode="subtotal_only", subtotal=28_000, deduction=75_000),
        _state_case(premiums=(0, 0, 28_000), deduction=75_000),
    ]
)
@given(cases=state_units)
def test_state_paid_cost_bases_with_se_deduction(reference_system, cases):
    _assert_state_outputs(cases, reference_system, with_se_deduction=True)
