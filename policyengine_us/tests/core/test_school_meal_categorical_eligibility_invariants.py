"""Check categorical eligibility across generated sibling configurations.

Each draw runs independent SPM units together, reusing one read-only system.
We vary siblings, income tiers, enrollment, K-12 attendance and receipt months.
The paired units hold their poverty ratios and poverty guidelines fixed
when a child joins them. An explicit example covers every state and DC.
With computed common tiers, household categories give every child free meals,
from the month of SNAP through December when SNAP comes in one month.
The last test reads each child's own category from a six-person
Microsimulation, which the YAML runner cannot build.
"""

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset

YEAR = 2025
MONTHS = tuple(f"{YEAR}-{month:02d}" for month in range(1, 13))
CHILD_CATEGORIES = (
    "is_enrolled_in_head_start",
    "is_in_foster_care",
    "is_homeless_child",
    "is_runaway_child",
    "is_migratory_child",
)
SPM_UNIT_CATEGORIES = ("snap", "receives_snap", "tanf", "receives_tanf", "fdpir")
# Each child in a household without a fixed nighttime residence counts as a
# homeless child (42 USC 11434a(2)(A)), so the household qualifies them all.
HOUSEHOLD_CATEGORIES = (*SPM_UNIT_CATEGORIES, "is_homeless")
POVERTY_RATIOS = (1.0, 1.5, 3.0)
STATES = (
    "AL",
    "AK",
    "AZ",
    "AR",
    "CA",
    "CO",
    "CT",
    "DE",
    "FL",
    "GA",
    "HI",
    "ID",
    "IL",
    "IN",
    "IA",
    "KS",
    "KY",
    "LA",
    "ME",
    "MD",
    "MA",
    "MI",
    "MN",
    "MS",
    "MO",
    "MT",
    "NE",
    "NV",
    "NH",
    "NJ",
    "NM",
    "NY",
    "NC",
    "ND",
    "OH",
    "OK",
    "OR",
    "PA",
    "RI",
    "SC",
    "SD",
    "TN",
    "TX",
    "UT",
    "VT",
    "VA",
    "WA",
    "WV",
    "WI",
    "WY",
    "DC",
)
# USDA's SY 2024-25 rates apply on January 1, 2025. Lunch uses the
# under-60-percent rate; breakfast uses the non-severe-need rate.
# https://www.govinfo.gov/content/pkg/FR-2024-07-10/pdf/2024-15175.pdf#page=4
RATES = {
    "CONTIGUOUS_US": {
        "breakfast": {"FREE": 2.37, "REDUCED": 2.07, "PAID": 0.39},
        "lunch": {"FREE": 4.43, "REDUCED": 4.03, "PAID": 0.42},
    },
    "AK": {
        "breakfast": {"FREE": 3.80, "REDUCED": 3.50, "PAID": 0.60},
        "lunch": {"FREE": 7.18, "REDUCED": 6.78, "PAID": 0.69},
    },
    "HI": {
        "breakfast": {"FREE": 3.06, "REDUCED": 2.76, "PAID": 0.49},
        "lunch": {"FREE": 5.76, "REDUCED": 5.36, "PAID": 0.55},
    },
}
SCHOOL_DAYS = 180
ALL_STATES_EXAMPLE = [
    {
        "state": state,
        "ages": [8, 15],
        "ratio": 1.5,
        "month": f"{YEAR}-07",
        "amount": 100,
        "added_in_k12": True,
    }
    for state in STATES
]


@pytest.fixture(scope="module")
def school_meal_system():
    return Simulation.default_tax_benefit_system_instance


@st.composite
def units(draw):
    return {
        "state": draw(st.sampled_from(STATES)),
        "ages": draw(st.lists(st.integers(6, 17), min_size=1, max_size=3)),
        "ratio": draw(st.sampled_from(POVERTY_RATIOS)),
        "month": draw(st.sampled_from(MONTHS)),
        "amount": draw(st.integers(1, 5_000)),
        "added_in_k12": draw(st.booleans()),
    }


def _person(age, in_k12):
    return {
        "age": {YEAR: age},
        "is_in_k12_school": {YEAR: in_k12},
        "is_head_start_eligible": {YEAR: False},
        "was_in_foster_care": {YEAR: False},
        **{
            name: {YEAR: False}
            for name in CHILD_CATEGORIES
            if name != "is_in_foster_care"
        },
        "is_in_foster_care": dict.fromkeys(MONTHS, False),
    }


def _situation(drawn_units):
    people = {}
    groups = {"spm_units": {}, "tax_units": {}, "families": {}, "households": {}}
    records = []
    for unit_number, unit in enumerate(drawn_units):
        variants = (
            "base",
            "added",
            *CHILD_CATEGORIES,
            *HOUSEHOLD_CATEGORIES,
            "is_head_start_eligible",
            "was_in_foster_care",
        )
        for variant in variants:
            prefix = f"unit_{unit_number}_{variant}"
            parent = f"{prefix}_parent"
            people[parent] = _person(35, False)
            members = [parent]
            siblings = []
            for index, age in enumerate(unit["ages"]):
                child = f"{prefix}_sibling_{index}"
                people[child] = _person(age, True)
                members.append(child)
                siblings.append(child)
            added = None
            if variant != "base":
                added = f"{prefix}_added"
                people[added] = _person(5, unit["added_in_k12"])
                members.append(added)
                if variant in CHILD_CATEGORIES or variant in (
                    "is_head_start_eligible",
                    "was_in_foster_care",
                ):
                    period = unit["month"] if variant == "is_in_foster_care" else YEAR
                    people[added][variant][period] = True
            spm_unit = {
                "members": members,
                "school_meal_fpg_ratio": {YEAR: unit["ratio"]},
                "spm_unit_fpg": {YEAR: 10_000},
                "snap": dict.fromkeys(MONTHS, 0),
                "tanf": {YEAR: 0},
                "fdpir": {YEAR: 0},
                "receives_snap": dict.fromkeys(MONTHS, False),
                "receives_tanf": dict.fromkeys(MONTHS, False),
            }
            if variant in SPM_UNIT_CATEGORIES:
                if variant.startswith("receives_"):
                    # Core reads December for monthly stock inputs in annual
                    # calculations. Report receipt throughout the year.
                    spm_unit[variant] = dict.fromkeys(MONTHS, True)
                else:
                    period = YEAR if variant in ("tanf", "fdpir") else unit["month"]
                    spm_unit[variant][period] = unit["amount"]
            groups["spm_units"][prefix] = spm_unit
            groups["tax_units"][prefix] = {"members": members}
            groups["families"][prefix] = {"members": members}
            groups["households"][prefix] = {
                "members": members,
                "state_code": {YEAR: unit["state"]},
                "is_homeless": {YEAR: variant == "is_homeless"},
            }
            records.append(
                {
                    "unit": unit,
                    "number": unit_number,
                    "variant": variant,
                    "members": members,
                    "siblings": siblings,
                    "added": added,
                }
            )
    return {"people": people, **groups}, records


def _check(drawn_units, system):
    situation, records = _situation(drawn_units)
    simulation = Simulation(situation=situation, tax_benefit_system=system)
    person_index = {name: index for index, name in enumerate(situation["people"])}
    categorical = np.asarray(
        simulation.calculate("is_school_meal_categorically_eligible", YEAR),
        dtype=bool,
    )
    household_categorical = np.asarray(
        simulation.calculate("meets_school_meal_categorical_eligibility", YEAR),
        dtype=bool,
    )
    tiers = {
        meal: simulation.calculate(
            f"school_meal_child_{meal}_tier", YEAR
        ).decode_to_str()
        for meal in ("breakfast", "lunch")
    }
    # These common SPM-unit tiers retain main's formulas for each state's
    # income limits, universal meals and coverage of either meal's copay.
    common_tiers = {
        meal: simulation.calculate(f"school_meal_{meal}_tier", YEAR).decode_to_str()
        for meal in ("breakfast", "lunch")
    }
    values = {
        name: np.asarray(simulation.calculate(name, YEAR), dtype=float)
        for name in (
            "school_meal_daily_subsidy",
            "school_meal_net_subsidy",
            "free_school_meals",
            "reduced_price_school_meals",
        )
    }
    np.testing.assert_allclose(
        values["free_school_meals"] + values["reduced_price_school_meals"],
        values["school_meal_net_subsidy"],
        atol=0.01,
        rtol=0,
    )
    sibling_results = {}
    base_index = {
        record["number"]: index
        for index, record in enumerate(records)
        if record["variant"] == "base"
    }
    for index, record in enumerate(records):
        unit = record["unit"]
        variant = record["variant"]
        context = (
            f"{unit['state']} unit={record['number']} variant={variant} "
            f"month={unit['month']} ratio={unit['ratio']}"
        )
        household = variant in HOUSEHOLD_CATEGORIES
        assert household_categorical[index] == household, (
            f"{context}: household eligibility={household_categorical[index]}, "
            f"expected={household}"
        )
        # SNAP in one month gives household categorical eligibility from
        # that month through December. The other categories cover the year.
        covered = (12 - MONTHS.index(unit["month"])) / 12 if variant == "snap" else 1
        # The base variant has the unit's common tiers without a category.
        base_common_tiers = {
            meal: common_tiers[meal][base_index[record["number"]]] for meal in tiers
        }
        region = unit["state"] if unit["state"] in ("AK", "HI") else "CONTIGUOUS_US"
        rates = RATES[region]
        daily_total = 0
        net = free = reduced = 0
        school_children = 0
        for name in record["members"]:
            person = person_index[name]
            own_category = name == record["added"] and variant in CHILD_CATEGORIES
            assert categorical[person] == (household or own_category), (
                f"{context} person={name}: eligibility={categorical[person]}, "
                f"expected={household or own_category}"
            )
            expected_tiers = {
                meal: "FREE" if household or own_category else common_tiers[meal][index]
                for meal in tiers
            }
            for meal in tiers:
                assert tiers[meal][person] == expected_tiers[meal], (
                    f"{context} person={name} meal={meal}: "
                    f"tier={tiers[meal][person]}, expected={expected_tiers[meal]}"
                )
            if not situation["people"][name]["is_in_k12_school"][YEAR]:
                continue
            school_children += 1
            # Before household eligibility starts, the child has the unit's
            # tiers without it, or free meals through the child's own category.
            tiers_before = {
                meal: "FREE" if own_category else base_common_tiers[meal]
                for meal in tiers
            }
            for share, meal_tiers in (
                (covered, expected_tiers),
                (1 - covered, tiers_before),
            ):
                for meal, tier in meal_tiers.items():
                    daily = rates[meal][tier]
                    daily_total += share * daily
                    # Subtract the paid reimbursement once per child per meal.
                    annual = share * (daily - rates[meal]["PAID"]) * SCHOOL_DAYS
                    net += annual
                    free += annual if tier == "FREE" else 0
                    reduced += annual if tier == "REDUCED" else 0
        expected = {
            "school_meal_daily_subsidy": daily_total / school_children,
            "school_meal_net_subsidy": net,
            "free_school_meals": free,
            "reduced_price_school_meals": reduced,
        }
        for name, amount in expected.items():
            np.testing.assert_allclose(
                values[name][index],
                amount,
                atol=0.01,
                rtol=0,
                err_msg=context,
            )
        siblings = [person_index[name] for name in record["siblings"]]
        sibling_results[record["number"], variant] = (
            categorical[siblings],
            tiers["breakfast"][siblings],
            tiers["lunch"][siblings],
        )
    for unit_number in range(len(drawn_units)):
        base = sibling_results[unit_number, "base"]
        for variant in (
            "added",
            *CHILD_CATEGORIES,
            "is_head_start_eligible",
            "was_in_foster_care",
        ):
            for before, after in zip(base, sibling_results[unit_number, variant]):
                np.testing.assert_array_equal(
                    before,
                    after,
                    err_msg=f"unit={unit_number} variant={variant} sibling invariance",
                )


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(drawn_units=st.lists(units(), min_size=1, max_size=3))
@example(drawn_units=ALL_STATES_EXAMPLE)
def test_school_meal_categorical_eligibility_invariants(
    school_meal_system, drawn_units
):
    _check(drawn_units, school_meal_system)


@settings(max_examples=6, deadline=None, derandomize=True)
@given(
    breakfast=st.sampled_from(("FREE", "REDUCED", "PAID")),
    lunch=st.sampled_from(("FREE", "REDUCED", "PAID")),
)
@example(breakfast="PAID", lunch="REDUCED")
def test_explicit_common_meal_tier_inputs_preserve_individual_overrides(
    school_meal_system, breakfast, lunch
):
    # Explicit common tier inputs override the household calculation.
    # Individual categories still override those inputs for that child.
    situation, records = _situation(
        [
            {
                "state": "AL",
                "ages": [8, 15],
                "ratio": 3.0,
                "month": f"{YEAR}-07",
                "amount": 100,
                "added_in_k12": True,
            }
        ]
    )
    common_tiers = {"breakfast": breakfast, "lunch": lunch}
    for spm_unit in situation["spm_units"].values():
        spm_unit["meets_school_meal_categorical_eligibility"] = {YEAR: True}
        for meal, tier in common_tiers.items():
            spm_unit[f"school_meal_{meal}_tier"] = {YEAR: tier}
    simulation = Simulation(situation=situation, tax_benefit_system=school_meal_system)
    categorical = np.asarray(
        simulation.calculate("is_school_meal_categorically_eligible", YEAR),
        dtype=bool,
    )
    assert categorical.all()
    person_index = {name: index for index, name in enumerate(situation["people"])}
    for meal, common_tier in common_tiers.items():
        child_tiers = simulation.calculate(
            f"school_meal_child_{meal}_tier", YEAR
        ).decode_to_str()
        for record in records:
            for name in record["members"]:
                own_category = (
                    name == record["added"] and record["variant"] in CHILD_CATEGORIES
                )
                expected = "FREE" if own_category else common_tier
                assert child_tiers[person_index[name]] == expected, (
                    f"meal={meal} common_tier={common_tier} "
                    f"variant={record['variant']} person={name}: "
                    f"tier={child_tiers[person_index[name]]}, expected={expected}"
                )


def _three_family_dataset():
    """Three Alabama families, each with one parent and one ten-year-old.

    Head Start enrolls the second family's child for the year. No family
    receives SNAP, TANF or FDPIR, and each has income at 300% of the poverty
    guideline, so a child without a category pays for meals.
    """
    family_ids = np.arange(1, 4)
    person_ids = np.arange(1, 7)
    family_of = np.repeat(family_ids, 2)
    person = pd.DataFrame(
        {
            "person_id": person_ids,
            "person_household_id": family_of,
            "person_tax_unit_id": family_of,
            "person_spm_unit_id": family_of,
            "person_family_id": family_of,
            "person_marital_unit_id": person_ids,
            "age": np.tile([35.0, 10.0], 3),
            "is_enrolled_in_head_start": [False, False, False, True, False, False],
        }
    )
    spm_unit = pd.DataFrame(
        {
            "spm_unit_id": family_ids,
            "snap": np.zeros(3),
            "tanf": np.zeros(3),
            "fdpir": np.zeros(3),
            "school_meal_fpg_ratio": np.full(3, 3.0),
        }
    )
    household = pd.DataFrame(
        {
            "household_id": family_ids,
            "state_fips": np.full(3, 1),
            "household_weight": np.ones(3),
        }
    )
    return USSingleYearDataset(
        person=person,
        household=household,
        tax_unit=pd.DataFrame({"tax_unit_id": family_ids}),
        spm_unit=spm_unit,
        family=pd.DataFrame({"family_id": family_ids}),
        marital_unit=pd.DataFrame({"marital_unit_id": person_ids}),
        time_period=YEAR,
    )


def test_child_categories_qualify_each_child_in_a_microsimulation():
    """A Microsimulation gives each child the result a household simulation gives.

    Core routes a formula's variable calls through Microsimulation's own
    methods, and the cases above build household simulations. A foster
    placement covers July and no other month for the third family's child,
    and an annual read of the monthly input returns December's value.
    """
    simulation = Microsimulation(dataset=_three_family_dataset(), dataset_end_year=YEAR)
    simulation.set_input(
        "is_in_foster_care",
        f"{YEAR}-07",
        np.array([False, False, False, False, False, True]),
    )
    # Core carries the latest earlier monthly input forward, so the test sets
    # August to false.
    simulation.set_input("is_in_foster_care", f"{YEAR}-08", np.zeros(6, dtype=bool))
    eligible = simulation.calculate("is_school_meal_categorically_eligible", YEAR)
    assert np.asarray(eligible).tolist() == [False, False, False, True, False, True]
    for meal in ("breakfast", "lunch"):
        tiers = simulation.calculate(f"school_meal_child_{meal}_tier", YEAR)
        assert np.asarray(tiers).tolist() == [
            "PAID",
            "PAID",
            "PAID",
            "FREE",
            "PAID",
            "FREE",
        ], meal
