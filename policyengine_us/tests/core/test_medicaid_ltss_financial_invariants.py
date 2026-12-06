"""Property checks for the opt-in Medicaid LTSS financial-threshold screen.

The screen's YAML tests pin boundaries for hand-built households. These tests
check properties that must hold for every input, over a seeded random
population evaluated in one vectorized simulation, and check that the derived
limits agree with the parameters they are derived from.
"""

import gc

import numpy as np
import pytest

from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import system


_RELEASE_MEM_COUNTER = 0


@pytest.fixture(autouse=True)
def _release_simulation_memory():
    global _RELEASE_MEM_COUNTER
    yield
    _RELEASE_MEM_COUNTER += 1
    if _RELEASE_MEM_COUNTER % 16 == 0:
        gc.collect()
    else:
        gc.collect(1)


PERIOD = "2026-07"
YEAR = "2026"
STATES = ["TX", "DE", "WA", "NJ", "FL", "CO", "OH", "OR", "AL", "GA", "IN", "ID", "CA"]
PEOPLE_PER_STATE = 120
SEED = 9184

FINANCIAL = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.financial
HOME_EQUITY = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity
SSI = system.parameters.gov.ssa.ssi

OUTPUTS = [
    "medicaid_ltss_financial_pathway",
    "medicaid_ltss_special_income_limit",
    "medicaid_ltss_assistance_unit_size",
    "medicaid_ltss_individual_countable_income",
    "medicaid_ltss_countable_income",
    "medicaid_ltss_countable_resources",
    "medicaid_ltss_csra",
    "is_medicaid_ltss_income_eligible",
    "medicaid_ltss_csra_resource_eligible",
    "medicaid_ltss_home_equity_eligible",
    "medicaid_ltss_mmmna",
    "is_medicaid_ltss_financial_threshold_eligible",
]


def _random_people(rng):
    people = []
    for state in STATES:
        for _ in range(PEOPLE_PER_STATE):
            setting = rng.choice(
                ["INSTITUTIONAL", "HCBS", "UNKNOWN"], p=[0.6, 0.3, 0.1]
            )
            waiver = rng.choice(
                ["NONE", "WA_COPES", "WA_NEW_FREEDOM", "WA_RSW", "UNKNOWN"],
                p=[0.5, 0.15, 0.1, 0.1, 0.15],
            )
            market_value = float(rng.choice([0, rng.uniform(0, 2_500_000)]))
            people.append(
                dict(
                    state=state,
                    setting=str(setting),
                    waiver=str(waiver),
                    aged_blind_disabled=bool(rng.random() < 0.9),
                    unit_size=int(rng.choice([0, 1, 1, 1, 2, 3])),
                    earned_income=float(rng.uniform(0, 8_000)),
                    unearned_income=float(rng.uniform(0, 8_000)),
                    earned_qit=float(rng.choice([0, rng.uniform(0, 2_000)])),
                    unearned_qit=float(rng.choice([0, rng.uniform(0, 2_000)])),
                    needs_based_qit=float(rng.choice([0, rng.uniform(0, 100)])),
                    needs_based_income=float(rng.choice([0, rng.uniform(0, 500)])),
                    medically_needy_expenses=float(rng.uniform(0, 2_000)),
                    cost_of_care=float(rng.uniform(0, 12_000)),
                    resources=float(rng.uniform(0, 6_000)),
                    has_community_spouse=bool(rng.random() < 0.4),
                    snapshot=float(rng.uniform(0, 500_000)),
                    spouse_resources=float(rng.uniform(0, 250_000)),
                    initial_determination=bool(rng.random() < 0.5),
                    wa_start_year=int(rng.choice([1989, 1995, 2003, 2026, 0, 2027])),
                    wa_start_month=int(rng.choice([0, 1, 7, 8, 9, 10, 13])),
                    wa_sole_resources=float(rng.uniform(0, 6_000)),
                    wa_joint_resources=float(rng.uniform(0, 6_000)),
                    shelter=float(rng.uniform(0, 5_000)),
                    market_value=market_value,
                    encumbrances=float(rng.uniform(0, 1.2) * market_value),
                    ownership_share=float(
                        rng.choice([0, 0.5, 1, rng.uniform(-0.5, 1.5)])
                    ),
                    spouse_in_home=bool(rng.random() < 0.1),
                    child_under_21=bool(rng.random() < 0.05),
                    disabled_child=bool(rng.random() < 0.05),
                    hardship=bool(rng.random() < 0.05),
                )
            )
    # Ensure the ownership property covers both determination phases rather
    # than allowing chance to omit one phase in the small legacy cohort.
    legacy = [
        person
        for person in people
        if person["state"] == "WA"
        and person["has_community_spouse"]
        and 1 <= person["wa_start_month"] <= 12
        and 1 <= person["wa_start_year"]
        and person["wa_start_year"] * 100 + person["wa_start_month"] < 198910
    ]
    for index, person in enumerate(legacy):
        person["initial_determination"] = bool(index % 2)
    return people


def month(value):
    return {PERIOD: value}


def _situation(people, **overrides):
    situation = {"people": {}, "households": {}, "marital_units": {}}
    community_spouses = []
    for state in STATES:
        situation["households"][state] = {
            "members": [],
            "state_code": {YEAR: state},
        }
    for index, person in enumerate(people):
        person = {**person, **{k: v[index] for k, v in overrides.items()}}
        name = f"person_{index}"
        # Independent applicants have no couple-service facts. Delaware's
        # actual community spouses carry their own resource inventories.
        situation["marital_units"][name] = {"members": [name]}
        situation["households"][person["state"]]["members"].append(name)
        snapshot_variable = (
            "wa_medicaid_ltss_couple_countable_resources_at_most_recent_institutionalization"
            if person["state"] == "WA"
            else "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
        )
        values = {
            "is_ssi_aged_blind_disabled": {YEAR: person["aged_blind_disabled"]},
            "medicaid_ltss_setting": month(person["setting"]),
            "medicaid_ltss_waiver": month(person["waiver"]),
            "medicaid_ltss_reported_gross_earned_income": month(
                person["earned_income"]
            ),
            "medicaid_ltss_reported_gross_unearned_income": month(
                person["unearned_income"]
            ),
            "medicaid_ltss_earned_income_deposited_to_qit": month(person["earned_qit"]),
            "medicaid_ltss_unearned_income_deposited_to_qit": month(
                person["unearned_qit"]
            ),
            "medicaid_ltss_needs_based_income": month(person["needs_based_income"]),
            "medicaid_ltss_needs_based_income_deposited_to_qit": month(
                person["needs_based_qit"]
            ),
            "medicaid_ltss_medically_needy_expenses": month(
                person["medically_needy_expenses"]
            ),
            "medicaid_ltss_cost_of_care": month(person["cost_of_care"]),
            "medicaid_ltss_has_community_spouse": month(person["has_community_spouse"]),
            "medicaid_ltss_is_initial_eligibility_determination": month(
                person["initial_determination"]
            ),
            snapshot_variable: month(person["snapshot"]),
            "medicaid_ltss_community_spouse_shelter_expenses": month(person["shelter"]),
            "medicaid_ltss_home_market_value": month(person["market_value"]),
            "medicaid_ltss_home_encumbrances": month(person["encumbrances"]),
            "medicaid_ltss_home_ownership_share": month(person["ownership_share"]),
            "medicaid_ltss_home_occupied_by_spouse": month(person["spouse_in_home"]),
            "medicaid_ltss_home_occupied_by_child_under_21": month(
                person["child_under_21"]
            ),
            "medicaid_ltss_home_occupied_by_blind_or_disabled_child": month(
                person["disabled_child"]
            ),
            "medicaid_ltss_home_equity_hardship_waiver": month(person["hardship"]),
        }
        if person["state"] == "DE":
            values["medicaid_ltss_individual_countable_resources"] = month(
                person["resources"]
            )
            if person["has_community_spouse"]:
                spouse = f"community_spouse_{index}"
                situation["marital_units"][name]["members"].append(spouse)
                situation["households"]["DE"]["members"].append(spouse)
                community_spouses.append((spouse, person["spouse_resources"]))
        else:
            # Existing non-Delaware explicit unit guards are still exercised.
            values["medicaid_ltss_non_delaware_assistance_unit_size"] = month(
                person["unit_size"]
            )
            values["medicaid_ltss_individual_countable_resources"] = month(
                person["resources"]
            )
            values[
                "medicaid_ltss_non_delaware_community_spouse_countable_resources"
            ] = month(person["spouse_resources"])
        if person["state"] == "WA":
            values.update(
                {
                    "wa_medicaid_ltss_most_recent_institutionalization_start_year": month(
                        person["wa_start_year"]
                    ),
                    "wa_medicaid_ltss_most_recent_institutionalization_start_month": month(
                        person["wa_start_month"]
                    ),
                    "wa_medicaid_ltss_solely_owned_countable_resources": month(
                        person["wa_sole_resources"]
                    ),
                    "wa_medicaid_ltss_jointly_owned_countable_resources": month(
                        person["wa_joint_resources"]
                    ),
                }
            )
        situation["people"][name] = values
    # Append spouses after all original records so output slices retain the
    # original state/person order regardless of marital-unit membership.
    for name, resources in community_spouses:
        situation["people"][name] = {
            "medicaid_ltss_individual_countable_resources": month(resources),
        }
    return situation


def _calculate(people, **overrides):
    simulation = Simulation(situation=_situation(people, **overrides))
    results = {}
    for variable in OUTPUTS:
        values = simulation.calculate(variable, PERIOD)
        if variable == "medicaid_ltss_financial_pathway":
            values = np.asarray(values.decode_to_str())
        results[variable] = np.asarray(values)[: len(people)]
    return results


@pytest.fixture(scope="module")
def population():
    rng = np.random.default_rng(SEED)
    people = _random_people(rng)

    def column(key):
        return np.array([person[key] for person in people])

    base = _calculate(people)
    deltas = rng.uniform(0.01, 3_000, len(people))
    shifted = {
        "earned_income": _calculate(
            people, earned_income=column("earned_income") + deltas
        ),
        "unearned_income": _calculate(
            people, unearned_income=column("unearned_income") + deltas
        ),
        "resources": _calculate(people, resources=column("resources") + deltas),
        "spouse_resources": _calculate(
            people, spouse_resources=column("spouse_resources") + deltas
        ),
        "market_value": _calculate(
            people, market_value=column("market_value") + 100 * deltas
        ),
        "shelter": _calculate(people, shelter=column("shelter") + deltas),
    }
    return people, column, base, shifted


def test_population_exercises_every_branch(population):
    _, column, base, _ = population
    pathway = base["medicaid_ltss_financial_pathway"]
    assert {"SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY", "UNMODELED"} <= set(
        pathway
    )
    composite = base["is_medicaid_ltss_financial_threshold_eligible"]
    assert composite.any() and not composite.all()
    assert (column("has_community_spouse") & (pathway != "UNMODELED")).any()


def test_composite_is_the_conjunction_of_the_screens(population):
    _, _, base, _ = population
    expected = (
        (base["medicaid_ltss_financial_pathway"] != "UNMODELED")
        & base["is_medicaid_ltss_income_eligible"]
        & base["medicaid_ltss_csra_resource_eligible"]
        & base["medicaid_ltss_home_equity_eligible"]
    )
    np.testing.assert_array_equal(
        base["is_medicaid_ltss_financial_threshold_eligible"], expected
    )


def test_unmodeled_pathway_fails_closed(population):
    _, column, base, _ = population
    unmodeled = base["medicaid_ltss_financial_pathway"] == "UNMODELED"
    assert unmodeled.any()
    for variable in [
        "is_medicaid_ltss_income_eligible",
        "medicaid_ltss_csra_resource_eligible",
        "is_medicaid_ltss_financial_threshold_eligible",
    ]:
        assert not base[variable][unmodeled].any(), variable
    assert (base["medicaid_ltss_mmmna"][unmodeled] == 0).all()
    assert (
        base["medicaid_ltss_financial_pathway"][column("state") == "CA"] == "UNMODELED"
    ).all()


def test_mmmna_stays_within_federal_bounds(population):
    _, column, base, _ = population
    mmmna = base["medicaid_ltss_mmmna"]
    minimum = FINANCIAL.federal.mmmna.minimum(f"{PERIOD}-01")
    maximum = FINANCIAL.federal.mmmna.maximum(f"{PERIOD}-01")
    receives = (base["medicaid_ltss_financial_pathway"] != "UNMODELED") & column(
        "has_community_spouse"
    )
    assert ((mmmna == 0) == ~receives).all()
    assert (mmmna[receives] >= minimum - 1e-9).all()
    assert (mmmna[receives] <= maximum + 1e-9).all()
    assert (
        mmmna[receives & ((column("state") == "TX") | (column("state") == "GA"))]
        == maximum
    ).all()


def test_home_equity_floor_and_exceptions_always_pass(population):
    _, column, base, _ = population
    eligible = base["medicaid_ltss_home_equity_eligible"]
    exception = (
        column("spouse_in_home")
        | column("child_under_21")
        | column("disabled_child")
        | column("hardship")
    )
    assert eligible[exception].all()
    share = column("ownership_share")
    equity = np.maximum(column("market_value") - column("encumbrances"), 0) * share
    floor = HOME_EQUITY.minimum_limit(f"{YEAR}-01-01")
    valid = (share >= 0) & (share <= 1)
    assert eligible[valid & (equity <= floor)].all()
    assert not eligible[~valid & ~exception].any()


@pytest.mark.parametrize(
    "shift, variable",
    [
        ("earned_income", "is_medicaid_ltss_income_eligible"),
        ("unearned_income", "is_medicaid_ltss_income_eligible"),
        ("resources", "medicaid_ltss_csra_resource_eligible"),
        ("spouse_resources", "medicaid_ltss_csra_resource_eligible"),
        ("market_value", "medicaid_ltss_home_equity_eligible"),
        ("earned_income", "is_medicaid_ltss_financial_threshold_eligible"),
        ("unearned_income", "is_medicaid_ltss_financial_threshold_eligible"),
        ("resources", "is_medicaid_ltss_financial_threshold_eligible"),
    ],
)
def test_screens_never_start_passing_when_a_countable_amount_rises(
    population, shift, variable
):
    _, _, base, shifted = population
    newly_passing = shifted[shift][variable] & ~base[variable]
    assert not newly_passing.any(), np.flatnonzero(newly_passing)[:5]


def _individual_countable_income(earned, unearned, needs, community_spouse):
    # Independent statutory sequence: spend the $20 general exclusion on
    # eligible unearned income first, then earnings; next $65, then half.
    general_from_unearned = min(max(unearned - needs, 0), 20)
    if community_spouse:
        return earned + unearned - min(max(earned + unearned - needs, 0), 20)
    remaining_general = 20 - general_from_unearned
    return (
        unearned - general_from_unearned + max(earned - remaining_general - 65, 0) / 2
    )


def test_raw_components_determine_income_in_the_statutory_order(population):
    people, _, base, shifted = population
    # Without an explicit county, Colorado resolves conservatively to the
    # lowest regional nursing-facility ceiling (Region III).
    co_lowest_ceiling = FINANCIAL.co.income_trust.regional_limit.region_3(
        f"{PERIOD}-01"
    )
    expected = []
    for person in people:
        # Washington has no qualified income trust exception. Colorado
        # restricts QIT funding to unearned income and invalidates the entire
        # trust if any earned income is deposited or pre-trust gross income
        # reaches the regional nursing-facility ceiling.
        has_qit_exception = person["state"] != "WA"
        co_invalid_qit = person["state"] == "CO" and (
            round(float(person["earned_income"]) + float(person["unearned_income"]), 2)
            >= round(float(co_lowest_ceiling), 2)
            or person["earned_qit"] > 0
        )
        or_deposited_any = person["earned_qit"] > 0 or person["unearned_qit"] > 0
        or_invalid_qit = (
            person["state"] == "OR"
            and or_deposited_any
            and round(
                min(float(person["earned_qit"]), float(person["earned_income"]))
                + min(float(person["unearned_qit"]), float(person["unearned_income"])),
                2,
            )
            < round(
                float(person["earned_income"]) + float(person["unearned_income"]), 2
            )
        )
        earned_qit = (
            person["earned_qit"]
            if (has_qit_exception and person["state"] != "CO" and not or_invalid_qit)
            else 0
        )
        unearned_qit = (
            person["unearned_qit"]
            if (has_qit_exception and not co_invalid_qit and not or_invalid_qit)
            else 0
        )
        earned = max(person["earned_income"] - earned_qit, 0)
        unearned = max(person["unearned_income"] - unearned_qit, 0)
        needs = min(person["needs_based_income"], person["unearned_income"])
        deposited_needs = min(
            person["needs_based_qit"],
            needs,
            person["unearned_qit"],
            person["unearned_income"],
        )
        needs = min(max(needs - deposited_needs, 0), unearned)
        gross_budget = earned + unearned
        expected.append(
            _individual_countable_income(
                earned,
                unearned,
                needs,
                person["has_community_spouse"] if person["state"] == "DE" else False,
            )
            if person["state"] == "DE"
            else gross_budget
        )
    np.testing.assert_allclose(
        base["medicaid_ltss_individual_countable_income"],
        expected,
        rtol=1e-6,
        atol=0.001,
    )
    np.testing.assert_array_equal(
        base["medicaid_ltss_countable_income"],
        base["medicaid_ltss_individual_countable_income"],
    )
    for shift in ["earned_income", "unearned_income"]:
        assert (
            shifted[shift]["medicaid_ltss_countable_income"]
            >= base["medicaid_ltss_countable_income"] - 0.001
        ).all()


def test_delaware_independent_applicants_derive_individual_units(population):
    _, column, base, shifted = population
    delaware = column("state") == "DE"
    assert (base["medicaid_ltss_assistance_unit_size"][delaware] == 1).all()
    # Texas can switch its candidate unit after a couple budget fails;
    # every other independent-applicant unit remains unchanged.
    unchanged = column("state") != "TX"
    for results in shifted.values():
        np.testing.assert_array_equal(
            results["medicaid_ltss_assistance_unit_size"][unchanged],
            base["medicaid_ltss_assistance_unit_size"][unchanged],
        )
    np.testing.assert_allclose(
        base["medicaid_ltss_countable_resources"][delaware],
        column("resources")[delaware],
    )


def test_texas_independent_candidate_units_follow_the_failed_couple_budget(population):
    _, column, base, shifted = population
    texas = column("state") == "TX"
    candidate = column("unit_size")
    inconsistent_spouse = column("has_community_spouse")
    for results in [base, *shifted.values()]:
        # G-6120 uses individual budgets once the candidate couple exceeds
        # either published 2026 limit, $5,964 income or $3,000 resources.
        # These singleton candidate rows retain the existing caller contract;
        # the paired-spouse property below covers actual combined budgets.
        couple_passes = (
            results["medicaid_ltss_individual_countable_income"] <= 5_964
        ) & (results["medicaid_ltss_countable_resources"] <= 3_000)
        expected = np.where(
            (candidate == 2) & ~inconsistent_spouse & ~couple_passes, 1, candidate
        )
        np.testing.assert_array_equal(
            results["medicaid_ltss_assistance_unit_size"][texas], expected[texas]
        )


def test_texas_actual_couple_fallback_uses_both_financial_limits(election_couples):
    people, base, elected, _ = election_couples
    texas = np.repeat([couple["state"] == "TX" for couple in people], 2)
    expected_units = []
    expected_eligible = []
    for couple in people:
        incomes = couple["earned"] + couple["unearned"]
        resources = couple["resources"]
        # G-6120: inclusive coupled standards, then each individual's budget.
        coupled = sum(incomes) <= 5_964 and sum(resources) <= 3_000
        expected_units.extend([2 if coupled else 1] * 2)
        expected_eligible.extend(
            [True, True] if coupled else (incomes <= 2_982) & (resources <= 2_000)
        )
    assert texas.any()
    assert (np.array(expected_units)[texas] == 1).any()
    for results in [base, *elected.values()]:
        np.testing.assert_array_equal(
            results["medicaid_ltss_assistance_unit_size"][texas],
            np.array(expected_units)[texas],
        )
        np.testing.assert_array_equal(
            results["is_medicaid_ltss_financial_threshold_eligible"][texas],
            np.array(expected_eligible)[texas],
        )


def test_washington_dated_allocation_and_ownership_rules(population):
    _, column, base, _ = population
    washington = column("state") == "WA"
    has_spouse = column("has_community_spouse")
    onset = column("wa_start_year") * 100 + column("wa_start_month")
    valid = (
        (column("wa_start_year") >= 1)
        & (column("wa_start_month") >= 1)
        & (column("wa_start_month") <= 12)
        & (onset <= 202607)
    )
    pre_1989 = washington & (onset < 198910)
    legacy = washington & (onset >= 198910) & (onset < 200308)
    modern = washington & (onset >= 200308)
    maximum = FINANCIAL.federal.csra.maximum(f"{PERIOD}-01")
    floor = FINANCIAL.wa.csra.state_minimum(f"{PERIOD}-01")
    allowance = np.zeros(len(washington))
    allowance[legacy] = maximum
    allowance[modern] = np.minimum(
        np.maximum(column("snapshot")[modern] / 2, floor), maximum
    )
    mask = washington & has_spouse
    allowance[~valid | ~has_spouse] = 0
    np.testing.assert_allclose(
        base["medicaid_ltss_csra"][mask], allowance[mask], rtol=1e-6, atol=0.01
    )
    assert (pre_1989 & mask & valid & column("initial_determination")).any()
    assert (pre_1989 & mask & valid & ~column("initial_determination")).any()
    own_half = (column("wa_sole_resources") + column("wa_joint_resources")) / 2
    expected = (
        (base["medicaid_ltss_financial_pathway"] != "UNMODELED")
        & (base["medicaid_ltss_assistance_unit_size"] == 1)
        & valid
        & (own_half <= FINANCIAL.wa.resources.individual(f"{PERIOD}-01"))
    )
    mask = pre_1989 & has_spouse
    np.testing.assert_array_equal(
        base["medicaid_ltss_csra_resource_eligible"][mask], expected[mask]
    )
    assert not base["medicaid_ltss_csra_resource_eligible"][
        washington & has_spouse & ~valid
    ].any()


COUPLE_OUTPUTS = [
    "medicaid_ltss_individual_countable_income",
    "medicaid_ltss_couple_countable_income",
    "medicaid_ltss_assistance_unit_size",
    "medicaid_ltss_countable_income",
    "medicaid_ltss_countable_resources",
    "is_medicaid_ltss_income_eligible",
    "is_medicaid_ltss_financial_threshold_eligible",
]


def _random_couples():
    rng = np.random.default_rng(SEED + 1)
    couples = []
    for index in range(24):
        regime = index % 6
        couples.append(
            {
                "same_facility": regime < 4,
                "months": [0, 5, 6, 12, 0, 12][regime],
                "same_address_hcbs": regime == 4,
                "setting": "HCBS" if regime == 4 else "INSTITUTIONAL",
                "earned": rng.uniform(0, 6_000, 2),
                "unearned": rng.uniform(0, 1_500, 2),
                "resources": rng.uniform(0, 3_000, 2),
                "delta": float(rng.uniform(0.01, 3_000)),
            }
        )
        if regime == 2:
            # Random complementary inventories exercise favorable couple
            # elections exactly at six completed months, not just ties.
            couples[-1].update(
                {
                    "earned": np.array(
                        [rng.uniform(3_000, 4_000), rng.uniform(0, 500)]
                    ),
                    "unearned": rng.uniform(0, 200, 2),
                    "resources": np.array(
                        [rng.uniform(2_001, 2_900), rng.uniform(0, 100)]
                    ),
                }
            )
    return couples


def _couple_results(couples, raised_spouse=None, reverse=False, election=None):
    situation = {"people": {}, "households": {}, "marital_units": {}}
    for index, couple in enumerate(couples):
        names = [f"couple_{index}_a", f"couple_{index}_b"]
        situation["households"][f"couple_{index}"] = {
            "members": names,
            "state_code": {YEAR: couple.get("state", "DE")},
        }
        situation["marital_units"][f"couple_{index}"] = {
            "members": list(reversed(names)) if reverse else names,
            "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": month(
                couple["same_facility"]
            ),
            "medicaid_ltss_spouses_months_in_same_institutional_facility": month(
                couple["months"]
            ),
            "medicaid_ltss_spouses_requesting_or_receiving_hcbs_at_same_address": month(
                couple["same_address_hcbs"]
            ),
        }
        if election is not None:
            situation["marital_units"][f"couple_{index}"][
                "de_medicaid_ltss_post_six_month_budget_election"
            ] = month(election)
        for spouse, name in enumerate(names):
            situation["people"][name] = {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": month(couple["setting"]),
                "medicaid_ltss_reported_gross_earned_income": month(
                    float(couple["earned"][spouse])
                    + (couple["delta"] if spouse == raised_spouse else 0)
                ),
                "medicaid_ltss_reported_gross_unearned_income": month(
                    float(couple["unearned"][spouse])
                ),
                "medicaid_ltss_individual_countable_resources": month(
                    float(couple["resources"][spouse])
                ),
            }
            if couple.get("state", "DE") != "DE":
                situation["people"][name][
                    "medicaid_ltss_non_delaware_assistance_unit_size"
                ] = month(couple["non_delaware_unit"])
    if reverse:
        for entity in ["people", "households", "marital_units"]:
            situation[entity] = dict(reversed(list(situation[entity].items())))
    simulation = Simulation(situation=situation)
    results = {}
    for variable in reversed(COUPLE_OUTPUTS) if reverse else COUPLE_OUTPUTS:
        values = np.asarray(simulation.calculate(variable, PERIOD))
        # Compare by person identity after changing record and spouse order.
        results[variable] = values[::-1] if reverse else values
    return results


@pytest.fixture(scope="module")
def couples():
    people = _random_couples()
    return (
        people,
        _couple_results(people),
        [_couple_results(people, raised_spouse=spouse) for spouse in [0, 1]],
        _couple_results(people, reverse=True),
    )


def test_couple_budget_is_deterministic_under_role_and_calculation_order(couples):
    _, base, _, reversed_results = couples
    for variable in COUPLE_OUTPUTS:
        np.testing.assert_array_equal(
            base[variable], reversed_results[variable], err_msg=variable
        )
    units = base["medicaid_ltss_assistance_unit_size"].reshape(-1, 2)
    np.testing.assert_array_equal(units[:, 0], units[:, 1])


def test_derived_couple_budget_maximizes_the_number_of_eligible_spouses(couples):
    people, base, _, _ = couples
    instant = f"{PERIOD}-01"
    rate = FINANCIAL.de.special_income_limit.rate(instant)
    individual_limit = rate * SSI.amount.individual(instant)
    couple_limit = rate * SSI.amount.couple(instant)
    expected = []
    elected = []
    individual_incomes = []
    couple_incomes = []
    for couple in people:
        individual = [
            _individual_countable_income(earned, unearned, 0, False)
            for earned, unearned in zip(couple["earned"], couple["unearned"])
        ]
        combined = _individual_countable_income(
            sum(couple["earned"]), sum(couple["unearned"]), 0, False
        )
        individual_count = sum(
            income <= individual_limit and resources <= 2_000
            for income, resources in zip(individual, couple["resources"])
        )
        couple_count = 2 * (
            combined <= couple_limit and sum(couple["resources"]) <= 3_000
        )
        unit = 1
        if couple["same_address_hcbs"] or (
            couple["same_facility"] and couple["months"] < 6
        ):
            unit = 2
        elif couple["same_facility"]:
            unit = 2 if couple_count > individual_count else 1
            elected.append(unit)
        expected.extend([unit, unit])
        individual_incomes.extend(individual)
        couple_incomes.extend([combined, combined])
    # Both choices occur after month six, including ties favoring individuals.
    assert set(elected) == {1, 2}
    np.testing.assert_array_equal(base["medicaid_ltss_assistance_unit_size"], expected)
    np.testing.assert_allclose(
        base["medicaid_ltss_individual_countable_income"],
        individual_incomes,
        rtol=1e-6,
        atol=0.001,
    )
    np.testing.assert_allclose(
        base["medicaid_ltss_couple_countable_income"],
        couple_incomes,
        rtol=1e-6,
        atol=0.001,
    )
    expected_income = np.where(
        np.asarray(expected) == 2, couple_incomes, individual_incomes
    )
    np.testing.assert_allclose(
        base["medicaid_ltss_countable_income"], expected_income, rtol=1e-6, atol=0.001
    )


@pytest.fixture(scope="module")
def election_couples():
    rng = np.random.default_rng(SEED + 8)
    people = []
    for index in range(72):
        regime = index % 9
        state = ["DE"] * 6 + ["TX", "WA", "CA"]
        couple = {
            "state": state[regime],
            "same_facility": regime not in [4, 5],
            "months": [6, 12, 0, 5, 12, 12, 12, 12, 12][regime],
            "same_address_hcbs": regime == 5,
            "setting": "HCBS" if regime == 5 else "INSTITUTIONAL",
            "earned": rng.uniform(0, 6_000, 2),
            "unearned": rng.uniform(0, 1_500, 2),
            "resources": rng.uniform(0, 3_000, 2),
            "non_delaware_unit": 2 if state[regime] == "TX" else 1,
        }
        if regime == 0:
            # The couple budget admits both; individual budgets admit only
            # the spouse whose resource inventory is below $2,000.
            couple.update(
                earned=rng.uniform(0, 3_000, 2),
                unearned=rng.uniform(0, 200, 2),
                resources=np.array([rng.uniform(2_001, 2_900), rng.uniform(0, 100)]),
            )
        elif regime == 1:
            # Both individual budgets pass, but their combined inventory
            # exceeds the couple resource limit.
            couple.update(
                earned=rng.uniform(0, 5_000, 2),
                unearned=rng.uniform(0, 200, 2),
                resources=rng.uniform(1_501, 2_000, 2),
            )
        people.append(couple)
    elections = ["INDIVIDUAL", "COUPLE", "NOT_SUPPLIED"]
    return (
        people,
        _couple_results(people),
        {
            election: _couple_results(people, election=election)
            for election in elections
        },
        {
            election: _couple_results(people, election=election, reverse=True)
            for election in elections
        },
    )


@pytest.mark.parametrize("election", ["INDIVIDUAL", "COUPLE", "NOT_SUPPLIED"])
def test_actual_election_is_deterministic_under_spouse_record_and_calculation_order(
    election_couples, election
):
    _, _, elected, reversed_results = election_couples
    for variable in COUPLE_OUTPUTS:
        np.testing.assert_array_equal(
            elected[election][variable],
            reversed_results[election][variable],
            err_msg=variable,
        )
    units = elected[election]["medicaid_ltss_assistance_unit_size"].reshape(-1, 2)
    np.testing.assert_array_equal(units[:, 0], units[:, 1])


def test_not_supplied_election_reproduces_the_favorable_budget(election_couples):
    _, base, elected, _ = election_couples
    for variable in COUPLE_OUTPUTS:
        np.testing.assert_array_equal(
            base[variable], elected["NOT_SUPPLIED"][variable], err_msg=variable
        )


@pytest.mark.parametrize("election, unit_size", [("INDIVIDUAL", 1), ("COUPLE", 2)])
def test_actual_election_changes_outputs_only_in_the_allowed_window(
    election_couples, election, unit_size
):
    people, base, elected, _ = election_couples
    allowed = np.repeat(
        [
            couple["state"] == "DE"
            and couple["same_facility"]
            and couple["months"] >= 6
            for couple in people
        ],
        2,
    )
    assert allowed.any() and (~allowed).any()
    np.testing.assert_array_equal(
        elected[election]["medicaid_ltss_assistance_unit_size"],
        np.where(allowed, unit_size, base["medicaid_ltss_assistance_unit_size"]),
    )
    for variable in COUPLE_OUTPUTS:
        np.testing.assert_array_equal(
            elected[election][variable][~allowed],
            base[variable][~allowed],
            err_msg=variable,
        )
    # An implementation that ignores every actual election cannot satisfy
    # this property: each choice overrides a favorable budget in this cohort.
    changed = (
        elected[election]["is_medicaid_ltss_financial_threshold_eligible"]
        != base["is_medicaid_ltss_financial_threshold_eligible"]
    )
    assert changed[allowed].any()
    assert not changed[~allowed].any()


@pytest.mark.parametrize("raised_spouse", [0, 1])
@pytest.mark.parametrize(
    "variable",
    [
        "is_medicaid_ltss_income_eligible",
        "is_medicaid_ltss_financial_threshold_eligible",
    ],
)
def test_couple_screens_are_monotonic_in_either_spouses_raw_earnings(
    couples, raised_spouse, variable
):
    _, base, shifted, _ = couples
    newly_passing = shifted[raised_spouse][variable] & ~base[variable]
    assert not newly_passing.any(), np.flatnonzero(newly_passing)


def test_mmmna_is_non_decreasing_in_shelter_expenses(population):
    _, _, base, shifted = population
    assert (
        shifted["shelter"]["medicaid_ltss_mmmna"] >= base["medicaid_ltss_mmmna"] - 1e-9
    ).all()


def test_special_income_limit_matches_rate_times_ssi_federal_benefit_rate(
    population,
):
    _, column, base, _ = population
    individual = SSI.amount.individual(f"{PERIOD}-01")
    couple = SSI.amount.couple(f"{PERIOD}-01")
    instant = f"{PERIOD}-01"
    texas = FINANCIAL.tx.special_income_limit.rate(instant) * individual
    expected = {
        ("TX", 1): texas,
        ("TX", 2): texas * FINANCIAL.tx.special_income_limit.couple_multiplier(instant),
        ("DE", 1): FINANCIAL.de.special_income_limit.rate(instant) * individual,
        ("DE", 2): FINANCIAL.de.special_income_limit.rate(instant) * couple,
        ("WA", 1): FINANCIAL.wa.special_income_limit.rate(instant) * individual,
        ("NJ", 1): FINANCIAL.nj.special_income_limit.rate(instant) * individual,
        ("FL", 1): FINANCIAL.fl.special_income_limit.rate(instant) * individual,
        ("CO", 1): FINANCIAL.co.special_income_limit.rate(instant) * individual,
        ("OH", 1): FINANCIAL.oh.special_income_limit.rate(instant) * individual,
        ("OR", 1): getattr(FINANCIAL, "or").special_income_limit.rate(instant)
        * individual,
        ("AL", 1): FINANCIAL.al.special_income_limit.rate(instant) * individual,
        ("GA", 1): FINANCIAL.ga.special_income_limit.rate(instant) * individual,
        ("IN", 1): getattr(FINANCIAL, "in").special_income_limit.rate(instant)
        * individual,
        ("ID", 1): FINANCIAL.id.special_income_limit.rate(instant) * individual,
    }
    actual = base["medicaid_ltss_special_income_limit"]
    for index, (state, size) in enumerate(
        zip(column("state"), base["medicaid_ltss_assistance_unit_size"])
    ):
        assert actual[index] == pytest.approx(expected.get((state, size), 0))
    # The published 2026 figures (TX Appendix XXXI, DE A-14-2025, WA HCA).
    assert texas == 2_982
    assert expected[("DE", 2)] == 3_727.5


@pytest.mark.parametrize("year", [2027, 2030])
def test_special_income_limit_follows_the_uprated_federal_benefit_rate(year):
    period = f"{year}-01"
    simulation = Simulation(
        situation={
            "people": {
                "texas": {
                    "medicaid_ltss_non_delaware_assistance_unit_size": {period: 1}
                },
                "delaware": {"medicaid_ltss_setting": {period: "HCBS"}},
                "delaware_spouse": {"medicaid_ltss_setting": {period: "HCBS"}},
            },
            "households": {
                "texas_household": {
                    "members": ["texas"],
                    "state_code": {str(year): "TX"},
                },
                "delaware_household": {
                    "members": ["delaware", "delaware_spouse"],
                    "state_code": {str(year): "DE"},
                },
            },
            "marital_units": {
                "texas": {"members": ["texas"]},
                "delaware": {
                    "members": ["delaware", "delaware_spouse"],
                    "medicaid_ltss_spouses_requesting_or_receiving_hcbs_at_same_address": {
                        period: True
                    },
                },
            },
        }
    )
    instant = f"{period}-01"
    limits = simulation.calculate("medicaid_ltss_special_income_limit", period)
    assert limits[0] == pytest.approx(
        FINANCIAL.tx.special_income_limit.rate(instant) * SSI.amount.individual(instant)
    )
    assert limits[1] == pytest.approx(
        FINANCIAL.de.special_income_limit.rate(instant) * SSI.amount.couple(instant)
    )
    assert SSI.amount.individual(instant) > SSI.amount.individual("2026-01-01")


def test_minimum_home_equity_limit_matches_published_cms_figures():
    # Chart page 2 of CMS's 2020, 2021, 2022, 2025 and 2026 bulletins.
    published = {
        2020: 595_000,
        2021: 603_000,
        2022: 636_000,
        2025: 730_000,
        2026: 752_000,
    }
    for year, minimum in published.items():
        assert HOME_EQUITY.minimum_limit(f"{year}-01-01") == minimum


def test_indexed_minimum_home_equity_limit_is_capped_after_2028():
    years = [
        year
        for year in range(2028, 2100)
        if HOME_EQUITY.minimum_limit(f"{year}-01-01")
        > HOME_EQUITY.limit(f"{year}-01-01")
    ]
    assert years, "the indexed minimum never passes the $1,000,000 cap"
    year = years[0]
    cap = HOME_EQUITY.limit(f"{year}-01-01")
    assert cap == 1_000_000
    period = f"{year}-01"
    simulation = Simulation(
        situation={
            "people": {
                "at_cap": {
                    "medicaid_ltss_home_market_value": {period: cap},
                    "medicaid_ltss_home_ownership_share": {period: 1},
                },
                "above_cap": {
                    "medicaid_ltss_home_market_value": {period: cap + 1},
                    "medicaid_ltss_home_ownership_share": {period: 1},
                },
            },
            "households": {
                "household": {
                    "members": ["at_cap", "above_cap"],
                    "state_code": {str(year): "TX"},
                }
            },
        }
    )
    eligible = simulation.calculate("medicaid_ltss_home_equity_eligible", period)
    assert eligible.tolist() == [True, False]


def _income_exclusion_situation(state, values):
    """Independent applicants with actual monthly gross and source facts."""
    people = {}
    households = {}
    marital_units = {}
    for index, gross in enumerate(values):
        name = f"applicant_{index}"
        people[name] = {
            "age": {YEAR: 60},
            "meets_ssi_disability_criteria": {YEAR: True},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": month("INSTITUTIONAL"),
            "medicaid_ltss_non_delaware_assistance_unit_size": month(1),
            "medicaid_ltss_reported_gross_earned_income": month(float(gross[0])),
            "medicaid_ltss_reported_gross_unearned_income": month(float(gross[1])),
            "medicaid_ltss_irwe_monthly_payments": month(400),
            "medicaid_ltss_irwe_working_when_paid": month(True),
            "medicaid_ltss_reported_interest_income": month(100),
            "medicaid_ltss_reported_dividend_income": month(100),
            "medicaid_ltss_ssi_income": month(100),
            "medicaid_ltss_state_needs_based_public_assistance_income": month(100),
            "medicaid_ltss_qit_opening_year": month(2026),
            "medicaid_ltss_qit_opening_month": month(7),
            "medicaid_ltss_qit_subsequent_full_deposits_verified": month(True),
            "medicaid_ltss_qit_covered_earned_income": month(float(gross[0] / 2)),
            "medicaid_ltss_qit_covered_unearned_income": month(float(gross[1] / 2)),
            "medicaid_ltss_earned_income_deposited_to_qit": month(float(gross[0] / 8)),
            "medicaid_ltss_unearned_income_deposited_to_qit": month(
                float(gross[1] / 8)
            ),
            "medicaid_ltss_qit_covered_earned_income_deposited": month(
                float(gross[0] / 8)
            ),
            "medicaid_ltss_qit_covered_unearned_income_deposited": month(
                float(gross[1] / 8)
            ),
        }
        households[name] = {"members": [name], "state_code": {YEAR: state}}
        marital_units[name] = {"members": [name]}
    return {
        "people": people,
        "households": households,
        "marital_units": marital_units,
    }


@pytest.mark.parametrize("state", ["DE", "WA", "TX"])
def test_new_exclusions_keep_countable_income_between_zero_and_gross(state):
    rng = np.random.default_rng(SEED + 2)
    # Include zero and small incomes to exercise exclusion and deposit caps.
    gross = np.vstack(([0, 0], [1, 1], rng.uniform(0, 8_000, (96, 2))))
    simulation = Simulation(situation=_income_exclusion_situation(state, gross))
    income = simulation.calculate("medicaid_ltss_countable_income", PERIOD)
    assert (income >= 0).all()
    assert (income <= gross.sum(axis=1) + 0.001).all()
    for component, limit in [("earned", gross[:, 0]), ("unearned", gross[:, 1])]:
        remaining = simulation.calculate(
            f"medicaid_ltss_qit_adjusted_{component}_income", PERIOD
        )
        assert (remaining >= 0).all()
        assert (remaining <= limit + 0.001).all()


@pytest.mark.parametrize(
    "state, exclusion",
    [
        ("DE", "medicaid_ltss_irwe_monthly_payments"),
        ("WA", "medicaid_ltss_reported_interest_income"),
        ("WA", "medicaid_ltss_reported_dividend_income"),
        ("WA", "medicaid_ltss_ssi_income"),
        ("WA", "medicaid_ltss_state_needs_based_public_assistance_income"),
        ("TX", "medicaid_ltss_qit_covered_earned_income"),
        ("TX", "medicaid_ltss_qit_covered_unearned_income"),
    ],
)
def test_each_new_exclusion_is_monotone(state, exclusion):
    rng = np.random.default_rng(SEED + 3)
    gross = rng.uniform(1, 8_000, (96, 2))
    situation = _income_exclusion_situation(state, gross)
    base = Simulation(situation=situation).calculate(
        "medicaid_ltss_countable_income", PERIOD
    )
    for person in situation["people"].values():
        person[exclusion][PERIOD] += 500
    changed = Simulation(situation=situation).calculate(
        "medicaid_ltss_countable_income", PERIOD
    )
    assert (changed <= base + 0.001).all()
    # Ensure the property covers effective deductions, not just a zero branch.
    assert (changed < base - 0.001).any()


@pytest.mark.parametrize("spouse", [0, 1])
def test_delaware_couple_work_expenses_share_exclusions_and_are_monotone(spouse):
    rng = np.random.default_rng(SEED + 4)
    gross = np.column_stack((rng.uniform(1_000, 6_000, 96), np.zeros(96)))
    situation = _income_exclusion_situation("DE", gross)
    # Isolate the work-expense ordering from trust deductions.
    for person in situation["people"].values():
        person["medicaid_ltss_earned_income_deposited_to_qit"] = month(0)
    situation["marital_units"] = {}
    for index in range(48):
        names = [f"applicant_{2 * index}", f"applicant_{2 * index + 1}"]
        situation["marital_units"][f"couple_{index}"] = {
            "members": names,
            "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": month(
                True
            ),
            "medicaid_ltss_spouses_months_in_same_institutional_facility": month(5),
        }
    base = Simulation(situation=situation).calculate(
        "medicaid_ltss_countable_income", PERIOD
    )
    combined_gross = gross[:, 0].reshape(-1, 2).sum(axis=1)
    expected = np.repeat((combined_gross - 20 - 65 - 800) / 2, 2)
    np.testing.assert_allclose(base, expected, rtol=1e-6, atol=0.001)
    assert (base <= np.repeat(combined_gross, 2) + 0.001).all()
    for index in range(48):
        situation["people"][f"applicant_{2 * index + spouse}"][
            "medicaid_ltss_irwe_monthly_payments"
        ][PERIOD] += 500
    changed = Simulation(situation=situation).calculate(
        "medicaid_ltss_countable_income", PERIOD
    )
    assert (changed <= base + 0.001).all()
    np.testing.assert_allclose(changed, base - 250, rtol=1e-6, atol=0.001)


@pytest.mark.parametrize("source", ["earned", "unearned"])
def test_texas_whole_source_exclusion_applies_only_in_the_opening_month(source):
    people = {}
    observations = [(2026, month_number) for month_number in range(1, 13)]
    observations += [(2025, 7), (2027, 7)]
    for year, month_number in observations:
        period = f"{year}-{month_number:02}"
        people[f"month_{year}_{month_number}"] = {
            f"medicaid_ltss_reported_gross_{source}_income": {period: 4_000},
            f"medicaid_ltss_{source}_income_deposited_to_qit": {period: 500},
            "medicaid_ltss_qit_opening_year": {period: 2026},
            "medicaid_ltss_qit_opening_month": {period: 7},
            f"medicaid_ltss_qit_covered_{source}_income": {period: 4_000},
            f"medicaid_ltss_qit_covered_{source}_income_deposited": {period: 500},
            "medicaid_ltss_qit_subsequent_full_deposits_verified": {period: True},
        }
    names = list(people)
    simulation = Simulation(
        situation={
            "people": people,
            "households": {
                "household": {
                    "members": names,
                    "state_code": {str(year): "TX" for year in [2025, 2026, 2027]},
                }
            },
            "marital_units": {name: {"members": [name]} for name in names},
        }
    )
    for index, (year, month_number) in enumerate(observations):
        period = f"{year}-{month_number:02}"
        income = simulation.calculate(
            f"medicaid_ltss_qit_adjusted_{source}_income", period
        )[index]
        assert income == (0 if (year, month_number) == (2026, 7) else 3_500)


@pytest.mark.parametrize("source", ["ordinary", "legacy", "conflicting"])
def test_dividend_exclusion_never_exceeds_dividends_counted_in_gross(source):
    rng = np.random.default_rng(SEED + 5)
    annual_dividends = rng.uniform(0, 12_000, 96)
    situation = _income_exclusion_situation("WA", np.zeros((96, 2)))
    for index, person in enumerate(situation["people"].values()):
        # Keep only annual pension/dividend sources and no other exclusions.
        person.pop("medicaid_ltss_reported_gross_unearned_income")
        person.pop("medicaid_ltss_reported_dividend_income")
        person["medicaid_ltss_reported_interest_income"] = month(0)
        person["medicaid_ltss_ssi_income"] = month(0)
        person["medicaid_ltss_state_needs_based_public_assistance_income"] = month(0)
        person["medicaid_ltss_unearned_income_deposited_to_qit"] = month(0)
        person["pension_income"] = {YEAR: 34_800}
        variable = (
            "ordinary_dividend_income" if source == "ordinary" else "dividend_income"
        )
        person[variable] = {YEAR: float(annual_dividends[index])}
        if source == "conflicting":
            person["ordinary_dividend_income"] = {
                YEAR: float(annual_dividends[index] + 1_200)
            }
    simulation = Simulation(situation=situation)
    counted_dividends = simulation.calculate("dividend_income", YEAR) / 12
    gross = simulation.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    excluded = simulation.calculate("wa_medicaid_ltss_excluded_income", PERIOD)
    np.testing.assert_allclose(gross, 2_900 + counted_dividends, atol=0.001)
    assert (excluded <= counted_dividends + 0.001).all()
    np.testing.assert_allclose(excluded, counted_dividends, atol=0.001)


@pytest.mark.parametrize("reimbursement_share", [0, 0.25, 1, 1.25])
def test_irwe_twelve_month_allocation_conserves_net_purchase_cost(reimbursement_share):
    # Conserve the allocated cost before claimant and earnings-budget caps;
    # a month without earnings need not realize the full scheduled deduction.
    rng = np.random.default_rng(SEED + 6)
    costs = rng.uniform(1, 12_000, 96)
    # June through the following May exercises both endpoints and year rollover.
    months = [f"2026-{number:02}" for number in range(6, 13)]
    months += [f"2027-{number:02}" for number in range(1, 6)]
    situation = _income_exclusion_situation("DE", np.zeros((96, 2)))
    for index, person in enumerate(situation["people"].values()):
        person["medicaid_ltss_irwe_monthly_payments"] = month(0)
        person["medicaid_ltss_reported_gross_earned_income"] = {
            period: 20_000 for period in months
        }
        person["medicaid_ltss_irwe_working_when_paid"] = {months[0]: True}
        person["medicaid_ltss_irwe_nonrecurring_payment"] = {
            months[0]: float(costs[index])
        }
        person["medicaid_ltss_irwe_nonrecurring_reimbursement"] = {
            months[0]: float(costs[index] * reimbursement_share)
        }
        person["medicaid_ltss_irwe_allocate_over_12_months"] = {months[0]: True}
    simulation = Simulation(situation=situation)
    deductions = np.array(
        [
            simulation.calculate(
                "medicaid_ltss_impairment_related_work_expenses", period
            )
            for period in months
        ]
    )
    net_costs = np.maximum(costs * (1 - reimbursement_share), 0)
    np.testing.assert_allclose(deductions.sum(axis=0), net_costs, rtol=1e-6, atol=0.01)
    np.testing.assert_allclose(
        deductions,
        np.broadcast_to(net_costs / 12, deductions.shape),
        rtol=1e-6,
        atol=0.001,
    )
    for outside in ["2026-05", "2027-06"]:
        assert (
            simulation.calculate(
                "medicaid_ltss_impairment_related_work_expenses", outside
            )
            == 0
        ).all()


@pytest.mark.parametrize("allocate", [False, True])
def test_more_nonrecurring_expense_never_raises_countable_income(allocate):
    rng = np.random.default_rng(SEED + 7)
    gross = np.column_stack((rng.uniform(3_000, 8_000, 96), np.zeros(96)))
    situation = _income_exclusion_situation("DE", gross)
    costs = rng.uniform(100, 1_000, 96)
    for index, person in enumerate(situation["people"].values()):
        person["medicaid_ltss_irwe_nonrecurring_payment"] = month(float(costs[index]))
        person["medicaid_ltss_irwe_allocate_over_12_months"] = month(allocate)
    base = Simulation(situation=situation).calculate(
        "medicaid_ltss_countable_income", PERIOD
    )
    for person in situation["people"].values():
        person["medicaid_ltss_irwe_nonrecurring_payment"][PERIOD] += 500
    changed = Simulation(situation=situation).calculate(
        "medicaid_ltss_countable_income", PERIOD
    )
    assert (changed <= base + 0.001).all()
    assert (changed < base - 0.001).any()


def test_irwe_allocation_preserves_the_payment_month_rule_after_a_duration_reduction():
    # YAML inline parameter overrides apply a scalar across all test years.
    # A dated reform distinguishes each purchase's allocation rule. Clone
    # loaded policy for this isolated reform, with no dataset or baseline branch.
    path = (
        "gov.hhs.medicaid.eligibility.long_term_care.financial."
        "federal.irwe.allocation_months"
    )
    reform = Reform.from_dict({path: {"2026-07-01": 6}})
    reformed_system = system.clone()
    reform.apply(reformed_system)
    assessment = "2026-09"
    simulation = Simulation(
        tax_benefit_system=reformed_system,
        situation={
            "people": {
                "older_purchase": {
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-02": 10_000,
                        assessment: 10_000,
                    },
                    "medicaid_ltss_irwe_nonrecurring_payment": {"2026-02": 4_800},
                    "medicaid_ltss_irwe_allocate_over_12_months": {"2026-02": True},
                    "medicaid_ltss_irwe_working_when_paid": {"2026-02": True},
                },
                "newer_purchase": {
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-07": 10_000,
                        assessment: 10_000,
                    },
                    "medicaid_ltss_irwe_nonrecurring_payment": {"2026-07": 4_800},
                    "medicaid_ltss_irwe_allocate_over_12_months": {"2026-07": True},
                    "medicaid_ltss_irwe_working_when_paid": {"2026-07": True},
                },
            },
            "marital_units": {
                "older": {"members": ["older_purchase"]},
                "newer": {"members": ["newer_purchase"]},
            },
            "households": {
                "household": {
                    "members": ["older_purchase", "newer_purchase"],
                    "state_code": {"2026": "DE"},
                },
            },
        },
    )
    # February's purchase remains allocated through its eighth month at
    # $4,800 / 12 = $400. July's purchase uses the new $4,800 / 6 = $800.
    np.testing.assert_allclose(
        simulation.calculate(
            "medicaid_ltss_impairment_related_work_expenses", assessment
        ),
        [400, 800],
    )
    assert system.parameters.get_child(path)(f"{assessment}-01") == 12


def test_nj_fl_co_csra_sil_and_home_equity_invariants(population):
    _, column, base, _ = population
    state = column("state")
    has_spouse = column("has_community_spouse")
    fbr = SSI.amount.individual(f"{PERIOD}-01")
    csra_min = FINANCIAL.federal.csra.minimum(f"{PERIOD}-01")
    csra_max = FINANCIAL.federal.csra.maximum(f"{PERIOD}-01")
    home_min = HOME_EQUITY.minimum_limit(f"{YEAR}-01-01")
    home_max = HOME_EQUITY.limit(f"{YEAR}-01-01")

    for st in ("NJ", "FL", "CO", "OH", "OR", "AL", "GA", "IN", "ID"):
        mask = state == st
        assert (base["medicaid_ltss_financial_pathway"][mask] == "SPECIAL_INCOME").any()
        assert (base["medicaid_ltss_financial_pathway"][mask] == "UNMODELED").any()
        unit_one = mask & (base["medicaid_ltss_assistance_unit_size"] == 1)
        np.testing.assert_allclose(
            base["medicaid_ltss_special_income_limit"][unit_one],
            3 * fbr,
            rtol=1e-6,
            atol=0.01,
        )
        assert (base["medicaid_ltss_special_income_limit"][mask & ~unit_one] == 0).all()

    for st in ("NJ", "OH", "OR", "AL", "IN", "ID"):
        st_spouse = (state == st) & has_spouse
        expected_st_csra = np.minimum(
            np.maximum(column("snapshot")[st_spouse] / 2, csra_min), csra_max
        )
        np.testing.assert_allclose(
            base["medicaid_ltss_csra"][st_spouse],
            expected_st_csra,
            rtol=1e-6,
            atol=0.01,
        )

    flat_max_spouse = ((state == "FL") | (state == "GA")) & has_spouse
    np.testing.assert_allclose(
        base["medicaid_ltss_csra"][flat_max_spouse], csra_max, rtol=1e-6, atol=0.01
    )

    co_spouse = (state == "CO") & has_spouse
    co_initial = column("initial_determination")[co_spouse]
    co_couple_resources = np.maximum(
        base["medicaid_ltss_countable_resources"][co_spouse]
        + column("spouse_resources")[co_spouse],
        0,
    )
    expected_co_csra = np.where(
        co_initial, np.minimum(co_couple_resources, csra_max), 0
    )
    np.testing.assert_allclose(
        base["medicaid_ltss_csra"][co_spouse], expected_co_csra, rtol=1e-6, atol=0.01
    )

    share = column("ownership_share")
    valid_share = (share >= 0) & (share <= 1)
    equity = np.maximum(column("market_value") - column("encumbrances"), 0) * share
    exception = (
        column("spouse_in_home")
        | column("child_under_21")
        | column("disabled_child")
        | column("hardship")
    )
    for st, limit in (
        ("NJ", home_max),
        ("CO", home_max),
        ("FL", home_min),
        ("OH", home_min),
        ("OR", home_min),
        ("AL", home_min),
        ("GA", home_min),
        ("IN", home_min),
        ("ID", home_min),
    ):
        mask = state == st
        expected_home = exception[mask] | (valid_share[mask] & (equity[mask] <= limit))
        np.testing.assert_array_equal(
            base["medicaid_ltss_home_equity_eligible"][mask], expected_home
        )


def test_named_branch_explicit_ssi_and_id_aabd_overrides_invalidate_cache():
    """Explicit ssi_earned_income, ssi_unearned_income, and id_aabd overrides
    set on a named branch (including after parent calculation) must take effect
    and invalidate cached downstream LTSS results."""
    ga_earned_sim = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 36_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "GA"}}},
        }
    )
    assert not bool(
        ga_earned_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    br_earned = ga_earned_sim.get_branch("ga_earned_override")
    del ga_earned_sim
    gc.collect()
    br_earned.set_input("ssi_earned_income", YEAR, [0.0])
    assert bool(br_earned.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del br_earned
    gc.collect()

    ga_unearned_sim = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "GA"}}},
        }
    )
    assert not bool(
        ga_unearned_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    br_unearned = ga_unearned_sim.get_branch("ga_unearned_override")
    del ga_unearned_sim
    gc.collect()
    br_unearned.set_input("ssi_unearned_income", YEAR, [0.0])
    assert bool(br_unearned.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del br_unearned
    gc.collect()

    id_sim = Simulation(
        situation={
            "people": {
                "p1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
                },
                "p2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                },
            },
            "marital_units": {"m": {"members": ["p1", "p2"]}},
            "households": {"h": {"members": ["p1", "p2"], "state_code": {YEAR: "ID"}}},
        }
    )
    # Without id_aabd, CP split halves $5,000 -> $2,500 <= $2,982 (eligible).
    assert bool(id_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    br_id = id_sim.get_branch("id_aabd_override")
    del id_sim
    gc.collect()
    br_id.set_input("id_aabd", PERIOD, [30.0, 0.0])
    assert not bool(br_id.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch3_round17_regressions():
    """Verify all 7 Batch 3 Round-17 P2 fixes: DE mixed-format 4166667/10000000 +
    0.5833333; reformed float64 & inf home-equity limits; ID FSI vs CP election
    and reformed SIL fallback; ID exact-cap annual fallback; ID AABD flag
    non-carryover; Core SSI formula reforms; and AL exact-limit initial CSRA."""
    from policyengine_us.model_api import Variable

    # 1. DE mixed-format 4166667/10000000 + 0.5833333 == 1 passes.
    de_sim = Simulation(
        situation={
            "people": {
                "p1": {
                    "medicaid_ltss_home_market_value": {PERIOD: 500_000},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 4_166_667},
                    "medicaid_ltss_home_ownership_share_denominator": {
                        PERIOD: 10_000_000
                    },
                },
                "p2": {
                    "medicaid_ltss_home_market_value": {PERIOD: 500_000},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 0.5833333},
                },
            },
            "marital_units": {"m": {"members": ["p1", "p2"]}},
            "households": {"h": {"members": ["p1", "p2"], "state_code": {YEAR: "DE"}}},
        }
    )
    assert list(de_sim.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        True,
    ]
    del de_sim
    gc.collect()

    # 2. Reformed float64 $752,000.01 TX limit & inf WA limit with 1/1 rational share.
    tx_ref = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.home_equity.minimum_limit": {
                f"{YEAR}-01-01": 752_000.01
            }
        },
        country_id="us",
    )
    tbs_tx = system.clone()
    tx_ref.apply(tbs_tx)
    sim_tx = Simulation(
        tax_benefit_system=tbs_tx,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {PERIOD: 753_000},
                    "medicaid_ltss_home_encumbrances": {PERIOD: 999.99},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        },
    )
    assert bool(sim_tx.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    del sim_tx
    gc.collect()

    wa_inf = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.home_equity.limit": {
                f"{YEAR}-01-01": float("inf")
            }
        },
        country_id="us",
    )
    tbs_wa = system.clone()
    wa_inf.apply(tbs_wa)
    sim_wa = Simulation(
        tax_benefit_system=tbs_wa,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {PERIOD: 900_000},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WA"}}},
        },
    )
    assert bool(sim_wa.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    del sim_wa
    gc.collect()

    # 3. ID FSI passing budget ($2,900) not overridden by non-FSI election;
    #    reformed $2,500 SIL triggers CP fallback ($2,700 -> $1,350 -> True).
    id_fsi = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_900},
                    "medicaid_ltss_applicant_separate_income": {PERIOD: 2_900},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 1_000},
                }
            },
            "marital_units": {
                "m": {
                    "members": ["p"],
                    "id_medicaid_ltss_elects_community_property_method": {PERIOD: True},
                }
            },
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert float(
        id_fsi.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(2_900.0, abs=0.01)
    assert bool(id_fsi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del id_fsi
    gc.collect()

    id_ref_sil = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_special_income_limit": {PERIOD: 2_500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert float(
        id_ref_sil.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(1_350.0, abs=0.01)
    assert bool(id_ref_sil.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del id_ref_sil
    gc.collect()

    # 4. ID exact-cap annual fallback ($1,202 wages + $52,582 pension - $1,500 QIT = $2,982).
    id_exact = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 1_202},
                    "taxable_pension_income": {YEAR: 52_582},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 1_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert bool(id_exact.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del id_exact
    gc.collect()

    # 5. ID AABD receipt/approval flag in June does not carry into July.
    id_carry = Simulation(
        situation={
            "people": {
                "p1": {
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "id_medicaid_ltss_applying_in_separation_month": {
                        "2026-06": False,
                        "2026-07": False,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 5_000,
                        "2026-07": 5_000,
                    },
                    "medicaid_ltss_community_spouse_countable_income": {
                        "2026-06": 0,
                        "2026-07": 0,
                    },
                },
                "p2": {
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "id_medicaid_ltss_applying_in_separation_month": {
                        "2026-06": False,
                        "2026-07": False,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 0,
                        "2026-07": 0,
                    },
                    "id_medicaid_ltss_receives_aabd_cash_or_approved_ssi_aabd": {
                        "2026-06": True
                    },
                },
            },
            "marital_units": {"m": {"members": ["p1", "p2"]}},
            "households": {"h": {"members": ["p1", "p2"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert not bool(
        id_carry.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0]
    )
    assert bool(id_carry.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del id_carry
    gc.collect()

    # 6. Core SSI formula reform ($48,000 ssi_unearned_income) respected in shared fallback.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Reformed SSI unearned"

        def formula(person, period, parameters):
            return 48_000.0

    class HighSsiReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    sim_ssi = Simulation(
        reform=HighSsiReform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        },
    )
    assert float(
        sim_ssi.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0, abs=0.01)
    assert not bool(sim_ssi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_ssi
    gc.collect()

    # 7. AL initial CSRA exact limit ($2,000.99 + $162,659.01 = $164,660 -> True).
    al_sim = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 400_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.99},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 162_659.01
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AL"}}},
        }
    )
    assert bool(al_sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])


def test_batch3_round18_regressions():
    """Guard all 9 Batch 3 Round-18 P2 boundary, reform, cache, and carryover regressions."""
    from policyengine_core.reforms import Reform

    # 1. AL and TX exact-cap annual wages + pension - QIT ($2,982 -> True).
    for st in ("AL", "TX"):
        sim_cap = Simulation(
            situation={
                "people": {
                    "p": {
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "employment_income": {YEAR: 1_202},
                        "taxable_private_pension_income": {YEAR: 35_783.56},
                        "medicaid_ltss_unearned_income_deposited_to_qit": {
                            PERIOD: 100.13
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            }
        )
        assert float(
            sim_cap.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(2_982.0, abs=1e-4)
        assert bool(sim_cap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2. ID exact-cap CP budget with annual wages + pension - QIT ($2,982 -> True).
    id_cp_cap = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
                    "employment_income": {YEAR: 1_202},
                    "taxable_private_pension_income": {YEAR: 118_846},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_020},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert float(
        id_cp_cap.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(id_cp_cap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del id_cp_cap
    gc.collect()

    # 3. gov.abolitions.ssi_earned_income and ssi_unearned_income respected in GA, IN, ID.
    abolish_earned = Reform.from_dict(
        {"gov.abolitions.ssi_earned_income": {"2026-01-01.2100-12-31": True}},
        country_id="us",
    )
    abolish_unearned = Reform.from_dict(
        {"gov.abolitions.ssi_unearned_income": {"2026-01-01.2100-12-31": True}},
        country_id="us",
    )
    for st in ("GA", "IN", "ID"):
        sim_ae = _batch4_sim(
            reform=abolish_earned,
            situation={
                "people": {
                    "p": {
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "employment_income": {YEAR: 48_000},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            },
        )
        assert float(
            sim_ae.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(0.0, abs=1e-4)
        assert bool(sim_ae.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

        sim_au = _batch4_sim(
            reform=abolish_unearned,
            situation={
                "people": {
                    "p": {
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: 48_000},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            },
        )
        assert float(
            sim_au.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(0.0, abs=1e-4)
        assert bool(sim_au.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4. Parameter-path SSI source-list reform does not raise VariableNotFoundError.
    param_source_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["gov.ssa.ssi.amount.individual"]
            }
        },
        country_id="us",
    )
    sim_ps = _batch4_sim(
        reform=param_source_reform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        },
    )
    assert float(
        sim_ps.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(994.0 / 12.0, abs=0.05)
    assert float(
        sim_ps.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(994.0 / 12.0, abs=0.05)
    del sim_ps
    gc.collect()

    # 5a. ID named-branch SIL override invalidates cache and triggers CP ($1,350 -> True).
    id_branch = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert float(
        id_branch.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_700.0, abs=0.01)
    b = id_branch.get_branch("lower_sil")
    del id_branch
    gc.collect()
    b.set_input("medicaid_ltss_special_income_limit", PERIOD, [2_500.0])
    assert float(
        b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(1_350.0, abs=0.01)
    assert bool(b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del b
    gc.collect()

    # 5b. ID fresh $0 SIL override triggers CP ($2,000 gross, $1,200 QIT -> $0 -> True).
    id_zero_sil = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 1_200},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
                    "medicaid_ltss_special_income_limit": {PERIOD: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert float(
        id_zero_sil.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert bool(id_zero_sil.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del id_zero_sil
    gc.collect()

    # 6. ID June-only receives_ssi and medicaid_ltss_ssi_income do not carry into July.
    for extra_june in (
        {"receives_ssi": {"2026-06": True}},
        {"medicaid_ltss_ssi_income": {"2026-06": 30}},
    ):
        s2 = {
            "medicaid_ltss_setting": {
                "2026-06": "INSTITUTIONAL",
                PERIOD: "INSTITUTIONAL",
            },
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-06": 1,
                PERIOD: 1,
            },
            "id_medicaid_ltss_applying_in_separation_month": {
                "2026-06": False,
                PERIOD: False,
            },
            "medicaid_ltss_reported_gross_unearned_income": {
                "2026-06": 30,
                PERIOD: 0,
            },
            **extra_june,
        }
        id_ssi_nc = Simulation(
            situation={
                "people": {
                    "s1": {
                        "medicaid_ltss_setting": {
                            "2026-06": "INSTITUTIONAL",
                            PERIOD: "INSTITUTIONAL",
                        },
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-06": 1,
                            PERIOD: 1,
                        },
                        "id_medicaid_ltss_applying_in_separation_month": {
                            "2026-06": False,
                            PERIOD: False,
                        },
                        "medicaid_ltss_reported_gross_unearned_income": {
                            "2026-06": 5_000,
                            PERIOD: 5_000,
                        },
                        "medicaid_ltss_community_spouse_countable_income": {
                            "2026-06": 30,
                            PERIOD: 0,
                        },
                    },
                    "s2": s2,
                },
                "marital_units": {"m": {"members": ["s1", "s2"]}},
                "households": {
                    "h": {"members": ["s1", "s2"], "state_code": {YEAR: "ID"}}
                },
            }
        )
        assert not bool(
            id_ssi_nc.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0]
        )
        assert float(
            id_ssi_nc.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(2_500.0, abs=0.01)
        assert bool(id_ssi_nc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 7. DE 9-decimal mixed ownership (987654321/1000000000 + 0.012345679 = 1 -> True).
    de_9dec = Simulation(
        situation={
            "people": {
                "s1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_market_value": {PERIOD: 500_000},
                    "medicaid_ltss_home_ownership_share_numerator": {
                        PERIOD: 987_654_321
                    },
                    "medicaid_ltss_home_ownership_share_denominator": {
                        PERIOD: 1_000_000_000
                    },
                },
                "s2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_market_value": {PERIOD: 500_000},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 0.012345679},
                },
            },
            "marital_units": {"m": {"members": ["s1", "s2"]}},
            "households": {"h": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}}},
        }
    )
    assert all(
        bool(v) for v in de_9dec.calculate("medicaid_ltss_home_equity_eligible", PERIOD)
    )
    del de_9dec
    gc.collect()

    # 8. NaN home_equity.limit fails closed on rational 1/1 path (matches legacy 1.0).
    nan_limit_reform = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.home_equity.limit": {
                "2026-01-01.2100-12-31": float("nan")
            }
        },
        country_id="us",
    )
    tx_nan = Simulation(
        reform=nan_limit_reform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_market_value": {PERIOD: 500_000},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        },
    )
    assert not bool(tx_nan.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    del tx_nan
    gc.collect()

    # 9. Infinite home market value with hardship waiver passes on rational 1/1 path.
    tx_inf = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_market_value": {PERIOD: float("inf")},
                    "medicaid_ltss_home_equity_hardship_waiver": {PERIOD: True},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert bool(tx_inf.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])


def test_batch3_round19_regressions():
    """Guard all 9 Batch 3 Round-19 findings (1 P1 + 8 P2)."""
    from policyengine_core.reforms import Reform

    # 1 (P1). Post-separation ID couple ($1,000 + $7,000, no CP election) stays FSI -> pass/fail.
    id_couple = Simulation(
        situation={
            "people": {
                "s1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "id_medicaid_ltss_applying_in_separation_month": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 7_000},
                },
                "s2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "id_medicaid_ltss_applying_in_separation_month": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 7_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 1_000},
                },
            },
            "marital_units": {"m": {"members": ["s1", "s2"]}},
            "households": {"h": {"members": ["s1", "s2"], "state_code": {YEAR: "ID"}}},
        }
    )
    np.testing.assert_allclose(
        id_couple.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [1_000.0, 7_000.0],
        atol=0.01,
    )
    assert list(id_couple.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        False,
    ]
    del id_couple
    gc.collect()

    # 2 (P2). ID named-branch SIL override works in mixed-state simulation with TX and DE.
    mixed_id = Simulation(
        situation={
            "people": {
                "p_id": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
                },
                "p_tx": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
                },
                "p_de": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_id"]},
                "m2": {"members": ["p_tx"]},
                "m3": {"members": ["p_de"]},
            },
            "households": {
                "h1": {"members": ["p_id"], "state_code": {YEAR: "ID"}},
                "h2": {"members": ["p_tx"], "state_code": {YEAR: "TX"}},
                "h3": {"members": ["p_de"], "state_code": {YEAR: "DE"}},
            },
        }
    )
    assert float(
        mixed_id.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_700.0, abs=0.01)
    mb = mixed_id.get_branch("lower_id_sil")
    del mixed_id
    gc.collect()
    mb.set_input(
        "medicaid_ltss_special_income_limit", PERIOD, [2_500.0, 2_982.0, 2_485.0]
    )
    assert float(
        mb.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(1_350.0, abs=0.01)
    assert bool(mb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del mb
    gc.collect()

    # 3 (P2). TX couple exact $5,964 cap with annual wages, pensions, and alimony QIT.
    tx_couple = Simulation(
        situation={
            "people": {
                "s1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "employment_income": {YEAR: 1_202},
                    "taxable_private_pension_income": {YEAR: 34_582.02},
                    "alimony_income": {YEAR: 1_201.56},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 100.13},
                },
                "s2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "employment_income": {YEAR: 1_202},
                    "taxable_private_pension_income": {YEAR: 34_581.98},
                    "alimony_income": {YEAR: 1_201.56},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 100.13},
                },
            },
            "marital_units": {"m": {"members": ["s1", "s2"]}},
            "households": {"h": {"members": ["s1", "s2"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert list(tx_couple.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
        2,
        2,
    ]
    assert list(tx_couple.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    del tx_couple
    gc.collect()

    # 4 (P2). WA explicit medicaid_ltss_assistance_unit_size=1 gets $2,982 limit without TX.
    wa_au = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WA"}}},
        }
    )
    assert float(
        wa_au.calculate("medicaid_ltss_special_income_limit", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=0.01)
    assert bool(wa_au.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del wa_au
    gc.collect()

    # 5 (P2). Parameter path in gov.ssa.ssi.income.sources.earned does not crash.
    earned_param_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.earned": {
                "2026-01-01.2100-12-31": [
                    "employment_income",
                    "self_employment_income",
                    "gov.ssa.ssi.amount.individual",
                ]
            }
        },
        country_id="us",
    )
    sim_ep = Simulation(
        reform=earned_param_reform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        },
    )
    assert float(
        sim_ep.calculate("medicaid_ltss_gross_earned_income", PERIOD)[0]
    ) == pytest.approx(994.0 / 12.0, abs=0.05)


def test_batch3_round20_regressions():
    """Guard non-YAML Batch 3 Round-20 reform and named-branch findings."""
    from policyengine_core.reforms import Reform

    # 2 (P2 #1). Delaware assistance_unit_size respects named-branch overrides and abolition of individual_countable_income.
    de_base = Simulation(
        situation={
            "people": {
                "s1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
                "s2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["s1", "s2"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 6
                    },
                }
            },
            "households": {"h": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}}},
        }
    )
    assert list(de_base.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
        2,
        2,
    ]
    de_b = de_base.get_branch("indiv_override")
    del de_base
    gc.collect()
    de_b.set_input("medicaid_ltss_individual_countable_income", PERIOD, [2_485.0, 0.0])
    assert list(de_b.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [1, 1]
    del de_b
    gc.collect()

    abol_ref = Reform.from_dict(
        {
            "gov.abolitions.medicaid_ltss_individual_countable_income": {
                f"{YEAR}-01-01": True
            }
        },
        country_id="us",
    )
    de_abol = Simulation(
        reform=abol_ref,
        situation={
            "people": {
                "s1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
                "s2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["s1", "s2"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 6
                    },
                }
            },
            "households": {"h": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}}},
        },
    )
    assert list(de_abol.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
        1,
        1,
    ]
    del de_abol
    gc.collect()

    # 4 (P2 #2 & #3). Parameter-path earned source works in Idaho AND invalidates TX named-branch ssi_earned_income.
    earned_sources = list(
        system.parameters.gov.ssa.ssi.income.sources.earned(f"{YEAR}-01-01")
    )
    earned_param_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.earned": {
                f"{YEAR}-01-01": earned_sources + ["gov.ssa.ssi.amount.individual"]
            }
        },
        country_id="us",
    )
    sim_id_ep = Simulation(
        reform=earned_param_reform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        },
    )
    assert bool(sim_id_ep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_id_ep
    gc.collect()

    sim_tx_ep = Simulation(
        reform=earned_param_reform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        },
    )
    assert bool(sim_tx_ep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    tx_b = sim_tx_ep.get_branch("override_ssi_earned")
    del sim_tx_ep
    gc.collect()
    tx_b.set_input("ssi_earned_income", YEAR, [36_000.0])
    assert float(
        tx_b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(tx_b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch3_round21_regressions():
    """Guard Batch 3 Round-21 mixed-state precision & reform findings (P2 #2–4)."""
    from policyengine_core.reforms import Reform

    # 1 (P2 #2). Adding an unrelated ID person must NOT shift DE inline budget at $2,485 limit.
    de_only = Simulation(
        situation={
            "people": {
                "a": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 5_034.99},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 20.01},
                    "medicaid_ltss_excluded_impairment_related_work_expenses": {
                        PERIOD: 0.01
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
                "b": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
            },
            "marital_units": {
                "m_de": {
                    "members": ["a", "b"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 6
                    },
                }
            },
            "households": {"h_de": {"members": ["a", "b"], "state_code": {YEAR: "DE"}}},
        }
    )
    de_plus_id = Simulation(
        situation={
            "people": {
                "a": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 5_034.99},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 20.01},
                    "medicaid_ltss_excluded_impairment_related_work_expenses": {
                        PERIOD: 0.01
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
                "b": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
                "id_p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m_de": {
                    "members": ["a", "b"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 6
                    },
                },
                "m_id": {"members": ["id_p"]},
            },
            "households": {
                "h_de": {"members": ["a", "b"], "state_code": {YEAR: "DE"}},
                "h_id": {"members": ["id_p"], "state_code": {YEAR: "ID"}},
            },
        }
    )
    assert list(de_only.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
        1,
        1,
    ]
    assert list(
        de_plus_id.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    ) == [1, 1]

    # 2 (P2 #3). Mixed ID+DE detects defined_for reform on individual_countable_income.
    from policyengine_us.model_api import MONTH, Person, Variable

    class DefinedForIndivReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                defined_for = "medicaid_ltss_has_community_spouse"

            self.update_variable(medicaid_ltss_individual_countable_income)

    de_def_id = Simulation(
        reform=DefinedForIndivReform,
        situation={
            "people": {
                "s1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
                "s2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000},
                },
                "id_p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m_de": {
                    "members": ["s1", "s2"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 6
                    },
                },
                "m_id": {"members": ["id_p"]},
            },
            "households": {
                "h_de": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}},
                "h_id": {"members": ["id_p"], "state_code": {YEAR: "ID"}},
            },
        },
    )
    assert list(
        de_def_id.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    ) == [1, 1]

    # 3 (P2 #4). Mixed ID+DE honors assistance_unit_size formula reform for Idaho shared CP.
    class ForceUnitOneReform(Reform):
        def apply(self):
            class medicaid_ltss_assistance_unit_size(Variable):
                value_type = int
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return 1

            self.update_variable(medicaid_ltss_assistance_unit_size)

    id_ref_mixed = Simulation(
        reform=ForceUnitOneReform,
        situation={
            "people": {
                "a": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 0},
                    "id_medicaid_ltss_applying_in_separation_month": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 5_000},
                },
                "b": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 0},
                    "id_medicaid_ltss_applying_in_separation_month": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
                },
                "de_p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                },
            },
            "marital_units": {
                "m_id": {"members": ["a", "b"]},
                "m_de": {"members": ["de_p"]},
            },
            "households": {
                "h_id": {"members": ["a", "b"], "state_code": {YEAR: "ID"}},
                "h_de": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            },
        },
    )
    np.testing.assert_allclose(
        id_ref_mixed.calculate("medicaid_ltss_individual_countable_income", PERIOD)[:2],
        [2_500.0, 2_500.0],
        atol=0.01,
    )
    assert list(
        id_ref_mixed.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]
    ) == [True, True]


def test_batch3_round22_regressions():
    """Guard non-YAML Round-22 findings (metadata-only reforms and mixed ID+DE parity)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_individual_countable_income import (
        medicaid_ltss_individual_countable_income as BaseIndivIncome,
    )
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_special_income_limit import (
        medicaid_ltss_special_income_limit as BaseSil,
    )

    # 1 (P2 #4 / R24 P2 #1). Metadata-only reforms (default_value / defined_for with matching ID person,
    # including 2-variable composition across individual_countable_income and special_income_limit)
    # must not CycleError in mixed ID+DE.
    class DefaultValueOnlyReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(BaseIndivIncome):
                default_value = 1.0

            self.update_variable(medicaid_ltss_individual_countable_income)

    class DefaultValueBothReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(BaseIndivIncome):
                default_value = 1.0

            class medicaid_ltss_special_income_limit(BaseSil):
                default_value = 1.0

            self.update_variable(medicaid_ltss_individual_countable_income)
            self.update_variable(medicaid_ltss_special_income_limit)

    class DefinedForMatchingIDReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(BaseIndivIncome):
                defined_for = "is_ssi_aged_blind_disabled"

            self.update_variable(medicaid_ltss_individual_countable_income)

    class DefinedForGroupSilReform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(BaseSil):
                defined_for = "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility"

            self.update_variable(medicaid_ltss_special_income_limit)

    mixed_meta_sit = {
        "people": {
            "de1": {
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
            },
            "de2": {
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
            },
            "id_p": {
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
            },
        },
        "marital_units": {
            "m_de": {
                "members": ["de1", "de2"],
                "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                    PERIOD: True
                },
                "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                    PERIOD: 6
                },
            },
            "m_id": {"members": ["id_p"]},
        },
        "households": {
            "h_de": {"members": ["de1", "de2"], "state_code": {YEAR: "DE"}},
            "h_id": {"members": ["id_p"], "state_code": {YEAR: "ID"}},
        },
    }
    for ref_cls in (
        DefaultValueOnlyReform,
        DefaultValueBothReform,
        DefinedForMatchingIDReform,
        DefinedForGroupSilReform,
    ):
        sim = Simulation(reform=ref_cls, situation=mixed_meta_sit)
        assert list(sim.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
            1,
            1,
            1,
        ]
        if ref_cls is DefinedForGroupSilReform:
            # ID person is not in a same-facility marital unit, so SIL evaluates to default 0.0 -> $2,500 fails.
            assert not bool(
                sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[2]
            )
        else:
            assert bool(sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[2])

    # 2 (P2 #5). Delaware inline cent recovery matches medicaid_ltss_individual_countable_income
    # above $131,072 ($140,000.03125 earned, $20.01 unearned, $134,965.046875 IRWE) solo vs mixed ID+DE.
    de_couple = {
        "s1": {
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_reported_gross_earned_income": {PERIOD: 140_000.03125},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 20.01},
            "medicaid_ltss_excluded_impairment_related_work_expenses": {
                PERIOD: 134_965.046875
            },
            "medicaid_ltss_individual_countable_resources": {PERIOD: 500},
        },
        "s2": {
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
            "medicaid_ltss_individual_countable_resources": {PERIOD: 500},
        },
    }
    de_solo = Simulation(
        situation={
            "people": de_couple,
            "marital_units": {
                "m_de": {
                    "members": ["s1", "s2"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 6
                    },
                }
            },
            "households": {
                "h_de": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}}
            },
        }
    )
    de_mixed = Simulation(
        situation={
            "people": {
                **de_couple,
                "id_p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m_de": {
                    "members": ["s1", "s2"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 6
                    },
                },
                "m_id": {"members": ["id_p"]},
            },
            "households": {
                "h_de": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}},
                "h_id": {"members": ["id_p"], "state_code": {YEAR: "ID"}},
            },
        }
    )
    solo_au = list(de_solo.calculate("medicaid_ltss_assistance_unit_size", PERIOD))
    mixed_au = list(
        de_mixed.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    )
    assert solo_au == [2, 2]
    assert mixed_au == solo_au


def test_batch3_round25_reform_and_branch_regressions():
    """Guard non-YAML Round-25 reform and named-branch findings (P2 #1, #2, #3, #5)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH as PE_MONTH
    from policyengine_us.model_api import Person, Variable

    # 1 (P2 #1). IN LTCI current-month reform formula is preserved ($3,150 - $200 = $2,950 passes).
    class InLtciFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH

                def formula(person, period, parameters):
                    return 200.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    in_ltci_sim = _batch4_sim(
        reform=InLtciFormulaReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_150},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IN"}}},
        },
    )
    assert float(
        in_ltci_sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_950.0, abs=0.01)
    assert bool(in_ltci_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del in_ltci_sim
    gc.collect()

    # 2 (P2 #3). IN needs-based QIT current-month reform formula is preserved ($0 remaining outside trust).
    class InNeedsBasedQitReform(Reform):
        def apply(self):
            class medicaid_ltss_needs_based_income_deposited_to_qit(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH

                def formula(person, period, parameters):
                    return 500.0

            self.update_variable(medicaid_ltss_needs_based_income_deposited_to_qit)

    in_nb_sim = _batch4_sim(
        reform=InNeedsBasedQitReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
                    "medicaid_ltss_needs_based_income": {PERIOD: 500},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IN"}}},
        },
    )
    assert float(
        in_nb_sim.calculate("medicaid_ltss_qit_adjusted_needs_based_income", PERIOD)[0]
    ) == pytest.approx(0.0, abs=0.01)
    del in_nb_sim
    gc.collect()

    # 3 (P2 #2). DefinedForGroupSilReform produces identical ID result with or without unrelated DE household.
    class DefinedForGroupSilParityReform(Reform):
        def apply(self):
            from policyengine_us.entities import Household

            class sil_enabled_group(Variable):
                value_type = bool
                entity = Household
                definition_period = PE_MONTH
                label = "SIL enabled group"
                default_value = False

            class medicaid_ltss_special_income_limit(Variable):
                defined_for = "sil_enabled_group"

            if self.get_variable("sil_enabled_group") is None:
                self.add_variable(sil_enabled_group)
            else:
                self.update_variable(sil_enabled_group)
            self.update_variable(medicaid_ltss_special_income_limit)

    id_person = {
        "is_ssi_aged_blind_disabled": {YEAR: True},
        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
        "medicaid_ltss_waiver": {PERIOD: "NONE"},
        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
        "medicaid_ltss_has_community_spouse": {PERIOD: True},
        "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_800},
        "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
        "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_100},
    }
    id_only = _batch4_sim(
        reform=DefinedForGroupSilParityReform,
        situation={
            "people": {"id_p": id_person},
            "marital_units": {"m_id": {"members": ["id_p"]}},
            "households": {"h_id": {"members": ["id_p"], "state_code": {YEAR: "ID"}}},
        },
    )
    id_plus_de = _batch4_sim(
        reform=DefinedForGroupSilParityReform,
        situation={
            "people": {
                "id_p": id_person,
                "de_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                },
            },
            "marital_units": {
                "m_id": {"members": ["id_p"]},
                "m_de": {"members": ["de_p"]},
            },
            "households": {
                "h_id": {"members": ["id_p"], "state_code": {YEAR: "ID"}},
                "h_de": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            },
        },
    )
    assert float(
        id_only.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(
        float(
            id_plus_de.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ),
        abs=0.01,
    )
    assert bool(
        id_only.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    ) == bool(id_plus_de.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del id_only, id_plus_de
    gc.collect()

    # 4 (P2 #5). Exact rational home ownership share per-person and named-branch precedence across all 4 Case 23 July variants.
    def _base_case23():
        return {
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_home_market_value": {"2026-06": 900_000},
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 1},
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 1},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_home_market_value": {"2026-06": 900_000},
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 1},
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 2},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "TX"}}},
        }

    # Variant 1: ordinary shares explicitly set to [0, 1] in July -> [True, False].
    sit1 = _base_case23()
    sit1["people"]["a"]["medicaid_ltss_home_ownership_share"] = {"2026-07": 0}
    sit1["people"]["b"]["medicaid_ltss_home_ownership_share"] = {"2026-07": 1}
    assert list(
        Simulation(situation=sit1).calculate(
            "medicaid_ltss_home_equity_eligible", "2026-07"
        )
    ) == [True, False]

    # Variant 2: ordinary zero supplied only for second person in July -> [False, True].
    sit2 = _base_case23()
    sit2["people"]["b"]["medicaid_ltss_home_ownership_share"] = {"2026-07": 0}
    assert list(
        Simulation(situation=sit2).calculate(
            "medicaid_ltss_home_equity_eligible", "2026-07"
        )
    ) == [False, True]

    # Variant 3: rational 1/1 supplied only for second person in July -> [False, False].
    sit3 = _base_case23()
    sit3["people"]["b"]["medicaid_ltss_home_ownership_share_numerator"]["2026-07"] = 1
    sit3["people"]["b"]["medicaid_ltss_home_ownership_share_denominator"]["2026-07"] = 1
    assert list(
        Simulation(situation=sit3).calculate(
            "medicaid_ltss_home_equity_eligible", "2026-07"
        )
    ) == [False, False]

    # Variant 4: ordinary [0.5, 1] supplied on a named branch -> [True, False].
    sim4 = Simulation(situation=_base_case23())
    branch4 = sim4.get_branch("july_ordinary_override")
    del sim4
    gc.collect()
    branch4.set_input("medicaid_ltss_home_ownership_share", "2026-07", [0.5, 1.0])
    assert list(branch4.calculate("medicaid_ltss_home_equity_eligible", "2026-07")) == [
        True,
        False,
    ]
    del branch4
    gc.collect()

    # 5 (Round-26 P2 #3). SimulationBuilder sparse July zero + default-branch set_input overwrite.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    sb_sim = SimulationBuilder().build_from_entities(system, sit2)
    assert list(sb_sim.calculate("medicaid_ltss_home_equity_eligible", "2026-07")) == [
        False,
        True,
    ]
    # Round-27 P2 #2: rewriting an unrelated June home market value must not
    # trigger the July ownership overwrite path.
    sim_unrelated = Simulation(situation=sit2)
    sim_unrelated.set_input(
        "medicaid_ltss_home_market_value", "2026-06", [900_000, 900_000]
    )
    assert list(
        sim_unrelated.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [False, True]
    del sim_unrelated
    gc.collect()
    # Round-27 P2 #2: scalar sparse zero with default_period="2026-07" via SimulationBuilder.
    sit2_scalar = {
        "people": {
            "a": {
                **sit2["people"]["a"],
            },
            "b": {
                **{
                    k: v
                    for k, v in sit2["people"]["b"].items()
                    if k != "medicaid_ltss_home_ownership_share"
                },
                "medicaid_ltss_home_ownership_share": 0,
            },
        },
        "marital_units": sit2["marital_units"],
        "households": sit2["households"],
    }
    sb_scalar = SimulationBuilder()
    sb_scalar.set_default_period("2026-07")
    sb_scalar_sim = sb_scalar.build_from_entities(system, sit2_scalar)
    assert list(
        sb_scalar_sim.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [False, True]
    # Round-27 P2 #3: numeric string numerator "1" must not raise TypeError in preprocess_situation.
    sit2_str = {
        "people": {
            "a": sit2["people"]["a"],
            "b": {
                **sit2["people"]["b"],
                "medicaid_ltss_home_ownership_share_numerator": {"2026-06": "1"},
            },
        },
        "marital_units": sit2["marital_units"],
        "households": sit2["households"],
    }
    sim_str = Simulation(situation=sit2_str)
    assert list(sim_str.calculate("medicaid_ltss_home_equity_eligible", "2026-07")) == [
        False,
        True,
    ]
    del sim_str
    gc.collect()
    sim_overwrite = Simulation(situation=sit2)
    sim_overwrite.set_input("medicaid_ltss_home_ownership_share", "2026-07", [0.0, 0.0])
    assert list(
        sim_overwrite.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    del sim_overwrite
    gc.collect()

    # 6 (Round-26 P2 #4 + Round-27 P2 #4). Explicit Idaho SIL with defined_for
    # pointing at individual income avoids CycleError without mutating shared baseline.
    class CycleSafeSilReform(Reform):
        def apply(self):
            sil_var = self.get_variable("medicaid_ltss_special_income_limit")
            if sil_var is not None:
                cloned = sil_var.clone()
                cloned.defined_for = "medicaid_ltss_individual_countable_income"
                self.variables["medicaid_ltss_special_income_limit"] = cloned

    id_cycle_sit = {
        "people": {
            "id_p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_special_income_limit": {PERIOD: 2_982},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_000},
            },
        },
        "marital_units": {"m_id": {"members": ["id_p"]}},
        "households": {"h_id": {"members": ["id_p"], "state_code": {YEAR: "ID"}}},
    }
    sim_id_sil_cycle = Simulation(reform=CycleSafeSilReform, situation=id_cycle_sit)
    assert float(
        sim_id_sil_cycle.calculate("medicaid_ltss_individual_countable_income", PERIOD)[
            0
        ]
    ) == pytest.approx(2_750.0, abs=0.01)
    assert bool(
        sim_id_sil_cycle.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_id_sil_cycle
    gc.collect()
    # Fresh baseline Idaho simulation in the same process must stay unmutated.
    assert system.variables["medicaid_ltss_special_income_limit"].defined_for is None
    sim_id_baseline_after = Simulation(
        situation={
            "people": {
                "id_p": {
                    k: v
                    for k, v in id_cycle_sit["people"]["id_p"].items()
                    if k != "medicaid_ltss_special_income_limit"
                }
            },
            "marital_units": id_cycle_sit["marital_units"],
            "households": id_cycle_sit["households"],
        }
    )
    assert float(
        sim_id_baseline_after.calculate(
            "medicaid_ltss_individual_countable_income", PERIOD
        )[0]
    ) == pytest.approx(2_750.0, abs=0.01)
    del sim_id_baseline_after
    gc.collect()

    # 7 (Round-26 P2 #5). Indiana home equity honors reform-produced hospital status.
    class InReformHospitalStatus(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Reform hospital inpatient status"

                def formula(person, period, parameters):
                    return person("age", period) >= 0

            self.update_variable(medicaid_ltss_is_hospital_inpatient)

    sim_in_hosp = Simulation(
        reform=InReformHospitalStatus,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 500},
                    "medicaid_ltss_home_market_value": {PERIOD: 900_000},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IN"}}},
        },
    )
    assert bool(sim_in_hosp.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    assert bool(
        sim_in_hosp.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
            0
        ]
    )


def test_batch3_round28_regressions():
    """Guard all Round-28 P1/P2 findings (ownership history, drop_computed_arrays, child branches, preprocess spellings, SE rate reform, sparse SSI override)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    # 1 (Round-28 P2 #1). Ordinary ownership history in SimulationBuilder:
    # June [1, 1] -> July [0, 0.5] on two $900k TX homes -> [True, True].
    sit_ord_hist = {
        "people": {
            "a": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                "medicaid_ltss_home_market_value": {"2026-06": 900_000},
                "medicaid_ltss_home_ownership_share": {"2026-06": 1, "2026-07": 0},
            },
            "b": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                "medicaid_ltss_home_market_value": {"2026-06": 900_000},
                "medicaid_ltss_home_ownership_share": {"2026-06": 1, "2026-07": 0.5},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "TX"}}},
    }
    sb_ord = SimulationBuilder().build_from_entities(system, sit_ord_hist)
    assert list(sb_ord.calculate("medicaid_ltss_home_equity_eligible", "2026-07")) == [
        True,
        True,
    ]

    # 2 (Round-28 P2 #2). Direct Simulation sparse scalar with default_input_period="2026-07"
    # and July None (null) must preserve A's June rational 1/1 -> [False, True].
    sit_scalar_direct = {
        "people": {
            "a": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                "medicaid_ltss_home_market_value": {"2026-06": 900_000},
                "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 1},
                "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 1},
            },
            "b": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                "medicaid_ltss_home_market_value": {"2026-06": 900_000},
                "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 1},
                "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 2},
                "medicaid_ltss_home_ownership_share": 0,
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "TX"}}},
    }
    sim_scalar_direct = Simulation(
        situation=sit_scalar_direct, default_input_period="2026-07"
    )
    assert list(
        sim_scalar_direct.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [False, True]
    del sim_scalar_direct
    gc.collect()

    sit_null_july = {
        "people": {
            "a": {
                **sit_scalar_direct["people"]["a"],
                "medicaid_ltss_home_ownership_share": {"2026-07": None},
            },
            "b": {
                **{
                    k: v
                    for k, v in sit_scalar_direct["people"]["b"].items()
                    if k != "medicaid_ltss_home_ownership_share"
                },
                "medicaid_ltss_home_ownership_share": {"2026-07": 0},
            },
        },
        "marital_units": sit_scalar_direct["marital_units"],
        "households": sit_scalar_direct["households"],
    }
    assert list(
        Simulation(situation=sit_null_july).calculate(
            "medicaid_ltss_home_equity_eligible", "2026-07"
        )
    ) == [False, True]

    # 3 (Round-28 P2 #3). Overwrite survives drop_computed_arrays(), propagates to
    # nested child branches, and honors default-valued rational reset (num=-1).
    sit_over = {
        "people": {
            "a": sit_scalar_direct["people"]["a"],
            "b": {
                **{
                    k: v
                    for k, v in sit_scalar_direct["people"]["b"].items()
                    if k != "medicaid_ltss_home_ownership_share"
                },
                "medicaid_ltss_home_ownership_share": {"2026-07": 0},
            },
        },
        "marital_units": sit_scalar_direct["marital_units"],
        "households": sit_scalar_direct["households"],
    }
    sim_drop = Simulation(situation=sit_over)
    sim_drop.set_input("medicaid_ltss_home_ownership_share", "2026-07", [0.0, 0.0])
    assert list(
        sim_drop.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    sim_drop.drop_computed_arrays()
    assert list(
        sim_drop.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    del sim_drop
    gc.collect()

    sim_nested = Simulation(situation=sit_over)
    b_parent = sim_nested.get_branch("parent_over")
    del sim_nested
    gc.collect()
    b_parent.set_input("medicaid_ltss_home_ownership_share", "2026-07", [0.0, 0.0])
    b_child = b_parent.get_branch("child_over")
    del b_parent
    gc.collect()
    assert list(b_child.calculate("medicaid_ltss_home_equity_eligible", "2026-07")) == [
        True,
        True,
    ]
    del b_child
    gc.collect()

    sim_rat_reset = Simulation(situation=sit_over)
    sim_rat_reset.set_input(
        "medicaid_ltss_home_ownership_share_numerator", "2026-07", [-1, -1]
    )
    sim_rat_reset.set_input(
        "medicaid_ltss_home_ownership_share_denominator", "2026-07", [0, 0]
    )
    assert list(
        sim_rat_reset.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    del sim_rat_reset
    gc.collect()

    # 4 (Round-28 P2 #4). preprocess_situation handles "2026-6" and "1 + 0" in SimulationBuilder.
    sit_spellings = {
        "people": {
            "a": {
                **{
                    k: v
                    for k, v in sit_over["people"]["a"].items()
                    if k
                    not in (
                        "medicaid_ltss_home_ownership_share_numerator",
                        "medicaid_ltss_home_ownership_share_denominator",
                    )
                },
                "medicaid_ltss_home_ownership_share_numerator": {"2026-6": 1},
                "medicaid_ltss_home_ownership_share_denominator": {"2026-6": 1},
            },
            "b": {
                **{
                    k: v
                    for k, v in sit_over["people"]["b"].items()
                    if k
                    not in (
                        "medicaid_ltss_home_ownership_share_numerator",
                        "medicaid_ltss_home_ownership_share_denominator",
                    )
                },
                "medicaid_ltss_home_ownership_share_numerator": {"2026-6": "1 + 0"},
                "medicaid_ltss_home_ownership_share_denominator": {"2026-6": 2},
            },
        },
        "marital_units": sit_over["marital_units"],
        "households": sit_over["households"],
    }
    sb_spell = SimulationBuilder().build_from_entities(system, sit_spellings)
    assert list(
        sb_spell.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [False, True]

    # 5 (Round-28 P2 #5). Employer-only OASDI payroll reform must NOT alter NESE factor
    # under 42 USC 411(a)(11) (IN $38,000 SE stays $2,924.42 -> True).
    emp_zero_reform = Reform.from_dict(
        {
            "gov.irs.payroll.social_security.rate.employer": {
                "2026-01-01.2100-12-31": 0.0
            }
        },
        country_id="us",
    )
    sim_emp_zero = Simulation(
        reform=emp_zero_reform,
        situation={
            "people": {
                "in_se": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "self_employment_income": {YEAR: 38_000},
                }
            },
            "marital_units": {"m": {"members": ["in_se"]}},
            "households": {"h": {"members": ["in_se"], "state_code": {YEAR: "IN"}}},
        },
    )
    assert float(
        sim_emp_zero.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_924.42, abs=0.01)
    assert bool(sim_emp_zero.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_emp_zero
    gc.collect()

    # 6 (Round-28 P1 #5). Sparse ssi_earned_income override in an unrelated household
    # must NOT erase a GA applicant's $36,000 annual wages ($3,000 -> False).
    sim_sparse_ssi = Simulation(
        situation={
            "people": {
                "ga_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 36_000},
                },
                "other_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_earned_income": {YEAR: 12},
                },
            },
            "marital_units": {
                "m1": {"members": ["ga_p"]},
                "m2": {"members": ["other_p"]},
            },
            "households": {
                "h1": {"members": ["ga_p"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["other_p"], "state_code": {YEAR: "IN"}},
            },
        }
    )
    assert float(
        sim_sparse_ssi.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        sim_sparse_ssi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_batch3_round29_regressions():
    """Guard all Batch 3 Round-29 findings: sparse SSI overrides under axes &
    standalone SimulationBuilder full [0, 12] override; sparse Builder ownership
    zero preserving another person's June 1/1; branch isolation of parent
    set_input overwrite records after drop_computed_arrays(); and later-month
    numerator-only reset num=-1 restoring carried ordinary share."""
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    # 1a. Sparse earned & unearned SSI overrides under axes preserve GA's income.
    for var_in, ssi_var, amt, exp_mo in [
        ("employment_income", "ssi_earned_income", 36_000, 3_000.0),
        ("taxable_private_pension_income", "ssi_unearned_income", 37_200, 3_100.0),
    ]:
        sim_ax = Simulation(
            situation={
                "people": {
                    "ga": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        var_in: {YEAR: amt},
                    },
                    "other": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        ssi_var: {YEAR: 12},
                    },
                },
                "marital_units": {
                    "m1": {"members": ["ga"]},
                    "m2": {"members": ["other"]},
                },
                "households": {
                    "h1": {"members": ["ga"], "state_code": {YEAR: "GA"}},
                    "h2": {"members": ["other"], "state_code": {YEAR: "GA"}},
                },
                "axes": [
                    [
                        {
                            "name": var_in,
                            "min": amt,
                            "max": amt + 1_200,
                            "count": 2,
                            "period": YEAR,
                        }
                    ]
                ],
            }
        )
        inc = sim_ax.calculate("medicaid_ltss_individual_countable_income", PERIOD)
        elig = sim_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)
        assert float(inc[0]) == pytest.approx(exp_mo, abs=0.01)
        assert float(inc[2]) == pytest.approx(exp_mo + 100.0, abs=0.01)
        assert not bool(elig[0])
        assert not bool(elig[2])

    # 1b. Standalone SimulationBuilder full [0, 12] override preserves explicit 0.
    sb = SimulationBuilder()
    sim_sb = sb.build_from_dict(
        system,
        {
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 36_000},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 36_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "GA"}},
            },
        },
    )
    sim_sb.set_input("ssi_earned_income", YEAR, [0.0, 12.0])
    np.testing.assert_allclose(
        sim_sb.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [0.0, 1.0],
        atol=0.01,
    )
    assert list(sim_sb.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]

    # 2. Sparse Builder July ordinary share=0 on B preserves A's June 1/1.
    sb_own = SimulationBuilder()
    sim_own = sb_own.build_from_dict(
        system,
        {
            "people": {
                "a": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 900_000,
                        PERIOD: 900_000,
                    },
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 1},
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 1},
                },
                "b": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 900_000,
                        PERIOD: 900_000,
                    },
                    "medicaid_ltss_home_ownership_share": {PERIOD: 0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "GA"}},
            },
        },
    )
    assert list(sim_own.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        False,
        True,
    ]

    # 3. Parent post-fork set_input overwrite must not leak into existing child branch.
    sim_parent = Simulation(
        situation={
            "people": {
                "a": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 900_000,
                        PERIOD: 900_000,
                    },
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 1},
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 1},
                },
                "b": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 900_000,
                        PERIOD: 900_000,
                    },
                    "medicaid_ltss_home_ownership_share": {PERIOD: 0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "GA"}},
            },
        }
    )
    # Seed _ltss_set_inputs on parent before forking child.
    sim_parent.set_input("medicaid_ltss_home_ownership_share", "2026-05", [0.0, 0.0])
    child = sim_parent.get_branch("child_isolated")
    assert list(child.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        False,
        True,
    ]
    sim_parent.set_input("medicaid_ltss_home_ownership_share", PERIOD, [0.0, 0.0])
    assert list(sim_parent.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        True,
    ]
    child.drop_computed_arrays()
    assert list(child.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        False,
        True,
    ]

    # 4. Numerator-only July reset num=-1 restores carried June ordinary 0.5 share,
    # while same-period malformed num=-1, den=2 still fails closed.
    sim_num_reset = Simulation(
        situation={
            "people": {
                "reset_ok": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        PERIOD: 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 0.5},
                    "medicaid_ltss_home_ownership_share_numerator": {
                        "2026-06": 2,
                        PERIOD: -1,
                    },
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 3},
                },
                "malformed_same_period": {
                    "medicaid_ltss_home_market_value": {PERIOD: 1_200_000},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 0.5},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: -1},
                    "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 2},
                },
            },
            "marital_units": {
                "m1": {"members": ["reset_ok"]},
                "m2": {"members": ["malformed_same_period"]},
            },
            "households": {
                "h1": {"members": ["reset_ok"], "state_code": {YEAR: "GA"}},
                "h2": {
                    "members": ["malformed_same_period"],
                    "state_code": {YEAR: "GA"},
                },
            },
        }
    )
    assert list(
        sim_num_reset.calculate("medicaid_ltss_home_equity_eligible", PERIOD)
    ) == [
        True,
        False,
    ]


def test_batch3_round30_regressions():
    """Guard all 7 Batch 3 Round-30 code findings: 1-point axes; standalone
    Builder post-build LTSS setting & SSI-only axes; home-ownership axes;
    Texas couple isolation from sparse SSI override; standalone Builder July
    num=-1/den=0 resets with non-default peer; same-month num=1, den=0 fail
    closed; and sub-cent float64 income-cap boundaries in GA & IN."""
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    # 1. One-point axes (count=1) preserve GA's earned & unearned income.
    for var_in, ssi_var, amt, exp_mo in [
        ("employment_income", "ssi_earned_income", 36_000, 3_000.0),
        ("taxable_private_pension_income", "ssi_unearned_income", 37_200, 3_100.0),
    ]:
        sim_1pt = Simulation(
            situation={
                "people": {
                    "ga": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        var_in: {YEAR: amt},
                    },
                    "other": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        ssi_var: {YEAR: 12},
                    },
                },
                "marital_units": {
                    "m1": {"members": ["ga"]},
                    "m2": {"members": ["other"]},
                },
                "households": {
                    "h1": {"members": ["ga"], "state_code": {YEAR: "GA"}},
                    "h2": {"members": ["other"], "state_code": {YEAR: "GA"}},
                },
                "axes": [
                    [
                        {
                            "name": var_in,
                            "min": amt,
                            "max": amt,
                            "count": 1,
                            "period": YEAR,
                        }
                    ]
                ],
            }
        )
        assert float(
            sim_1pt.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(exp_mo, abs=0.01)
        assert not bool(
            sim_1pt.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )

    # 2a. Standalone Builder with medicaid_ltss_setting added post-build.
    sb_post = SimulationBuilder()
    sim_post = sb_post.build_from_dict(
        system,
        {
            "people": {
                "ga": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 36_000},
                },
                "other": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_earned_income": {YEAR: 12},
                },
            },
            "marital_units": {"m1": {"members": ["ga"]}, "m2": {"members": ["other"]}},
            "households": {
                "h1": {"members": ["ga"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["other"], "state_code": {YEAR: "GA"}},
            },
        },
    )
    sim_post.set_input(
        "medicaid_ltss_setting", PERIOD, ["INSTITUTIONAL", "INSTITUTIONAL"]
    )
    assert float(
        sim_post.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_post.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2b. Standalone Builder with SSI-only axis (axis period absent from people).
    sb_ax = SimulationBuilder()
    sim_ssi_ax = sb_ax.build_from_dict(
        system,
        {
            "people": {
                "ga": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 36_000},
                },
                "other": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["ga"]}, "m2": {"members": ["other"]}},
            "households": {
                "h1": {"members": ["ga"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["other"], "state_code": {YEAR: "GA"}},
            },
            "axes": [
                [
                    {
                        "name": "ssi_earned_income",
                        "min": 12,
                        "max": 24,
                        "count": 2,
                        "period": YEAR,
                        "index": 1,
                    }
                ]
            ],
        },
    )
    assert float(
        sim_ssi_ax.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_ssi_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 3. Home-ownership axes (ordinary share & numerator) do not raise NameError.
    for ax_name, lo, hi in [
        ("medicaid_ltss_home_ownership_share", 0.0, 1.0),
        ("medicaid_ltss_home_ownership_share_numerator", 0, 1),
    ]:
        extra = (
            {"medicaid_ltss_home_ownership_share_denominator": {PERIOD: 1}}
            if ax_name.endswith("numerator")
            else {}
        )
        sim_ho_ax = Simulation(
            situation={
                "people": {
                    "p": {
                        "medicaid_ltss_home_market_value": {PERIOD: 900_000},
                        **extra,
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "GA"}}},
                "axes": [
                    [
                        {
                            "name": ax_name,
                            "min": lo,
                            "max": hi,
                            "count": 2,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        assert list(
            sim_ho_ax.calculate("medicaid_ltss_home_equity_eligible", PERIOD)
        ) == [
            True,
            False,
        ]

    # 4. Sparse GA ssi_earned_income override does not affect unrelated TX couple.
    sim_tx = Simulation(
        situation={
            "people": {
                "tx_a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                    "employment_income": {YEAR: 72_000},
                },
                "tx_b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                    "employment_income": {YEAR: 0},
                },
                "ga_override": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_earned_income": {YEAR: 12},
                },
            },
            "marital_units": {
                "m_tx": {"members": ["tx_a", "tx_b"]},
                "m_ga": {"members": ["ga_override"]},
            },
            "households": {
                "h_tx": {"members": ["tx_a", "tx_b"], "state_code": {YEAR: "TX"}},
                "h_ga": {"members": ["ga_override"], "state_code": {YEAR: "GA"}},
            },
        }
    )
    assert float(
        sim_tx.calculate("medicaid_ltss_couple_countable_income", PERIOD)[0]
    ) == pytest.approx(6_000.0, abs=0.01)
    assert not bool(sim_tx.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 5. Standalone Builder explicit July num=-1 and den=0 resets with non-default peer.
    for reset_field, reset_val, peer_val in [
        ("medicaid_ltss_home_ownership_share_numerator", -1, 1),
        ("medicaid_ltss_home_ownership_share_denominator", 0, 1),
    ]:
        sb_rst = SimulationBuilder()
        sim_rst = sb_rst.build_from_dict(
            system,
            {
                "people": {
                    "resetter": {
                        "medicaid_ltss_home_market_value": {
                            "2026-06": 1_200_000,
                            PERIOD: 1_200_000,
                        },
                        "medicaid_ltss_home_ownership_share": {"2026-06": 0.5},
                        "medicaid_ltss_home_ownership_share_numerator": {
                            "2026-06": 2,
                            **(
                                {PERIOD: reset_val}
                                if reset_field.endswith("numerator")
                                else {}
                            ),
                        },
                        "medicaid_ltss_home_ownership_share_denominator": {
                            "2026-06": 3,
                            **(
                                {PERIOD: reset_val}
                                if reset_field.endswith("denominator")
                                else {}
                            ),
                        },
                    },
                    "peer": {
                        "medicaid_ltss_home_market_value": {PERIOD: 900_000},
                        "medicaid_ltss_home_ownership_share_numerator": {
                            PERIOD: peer_val
                        },
                        "medicaid_ltss_home_ownership_share_denominator": {
                            PERIOD: peer_val
                        },
                    },
                },
                "marital_units": {
                    "m1": {"members": ["resetter"]},
                    "m2": {"members": ["peer"]},
                },
                "households": {
                    "h1": {"members": ["resetter"], "state_code": {YEAR: "GA"}},
                    "h2": {"members": ["peer"], "state_code": {YEAR: "GA"}},
                },
            },
        )
        assert list(
            sim_rst.calculate("medicaid_ltss_home_equity_eligible", PERIOD)
        ) == [
            True,
            False,
        ]

    # 6. Same-month malformed num=1, den=0 with ordinary share 0.5 fails closed.
    sim_mal = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {PERIOD: 1_200_000},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 0.5},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "GA"}}},
        }
    )
    assert not bool(sim_mal.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # 7. Sub-cent float64 income-cap boundaries in GA ($2,981.999936 < $2,982 -> True)
    # and IN ($2,982.000090 > $2,982 -> False).
    sim_subcent = Simulation(
        situation={
            "people": {
                "ga_just_below": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 35_783},
                    "self_employment_income": {YEAR: 1.082},
                },
                "in_just_above": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 35_783},
                    "self_employment_income": {YEAR: 1.084},
                },
            },
            "marital_units": {
                "m1": {"members": ["ga_just_below"]},
                "m2": {"members": ["in_just_above"]},
            },
            "households": {
                "h1": {"members": ["ga_just_below"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["in_just_above"], "state_code": {YEAR: "IN"}},
            },
        }
    )
    assert list(sim_subcent.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        False,
    ]


def test_batch3_round31_regressions():
    """Guard Round-31 P1/P2 findings: default-period None axes, exact float64 pathway routing, defined_for metadata reform guard, cleared-fraction half-pair fail-closed, and clean public rational defaults."""
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH as PE_MONTH, Variable

    # 1 (P1): Multidimensional axis with period=None falls back to default_period without erasing unrelated GA income or mutating unrelated home equity.
    sit_null_ssi = {
        "people": {
            "swept_peer": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
            },
            "ga_applicant": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "employment_income": {YEAR: 36_000},
            },
        },
        "marital_units": {
            "m1": {"members": ["swept_peer"]},
            "m2": {"members": ["ga_applicant"]},
        },
        "households": {
            "h1": {"members": ["swept_peer"], "state_code": {YEAR: "GA"}},
            "h2": {"members": ["ga_applicant"], "state_code": {YEAR: "GA"}},
        },
        "axes": [
            [
                {
                    "name": "ssi_earned_income",
                    "period": None,
                    "index": 0,
                    "min": 0,
                    "max": 120,
                    "count": 2,
                }
            ],
            [
                {
                    "name": "age",
                    "period": YEAR,
                    "index": 0,
                    "min": 70,
                    "max": 70,
                    "count": 1,
                }
            ],
        ],
    }
    sb_null = SimulationBuilder()
    sb_null.set_default_period(YEAR)
    for sim_null in (
        Simulation(situation=sit_null_ssi, default_input_period=YEAR),
        sb_null.build_from_entities(system, sit_null_ssi),
    ):
        inc = sim_null.calculate("medicaid_ltss_individual_countable_income", PERIOD)
        elig = sim_null.calculate("is_medicaid_ltss_income_eligible", PERIOD)
        assert float(inc[1]) == pytest.approx(3_000.0, abs=0.01)
        assert float(inc[3]) == pytest.approx(3_000.0, abs=0.01)
        assert not bool(elig[1])
        assert not bool(elig[3])

    sit_null_home = {
        "people": {
            "swept_peer": {
                "medicaid_ltss_home_market_value": {PERIOD: 1_000_000},
            },
            "tx_applicant": {
                "medicaid_ltss_home_market_value": {
                    "2026-06": 1_000_000,
                    PERIOD: 1_000_000,
                },
                "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 1},
                "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 2},
            },
        },
        "marital_units": {
            "m1": {"members": ["swept_peer"]},
            "m2": {"members": ["tx_applicant"]},
        },
        "households": {
            "h1": {"members": ["swept_peer"], "state_code": {YEAR: "TX"}},
            "h2": {"members": ["tx_applicant"], "state_code": {YEAR: "TX"}},
        },
        "axes": [
            [
                {
                    "name": "medicaid_ltss_home_ownership_share",
                    "period": None,
                    "index": 0,
                    "min": 0.0,
                    "max": 1.0,
                    "count": 2,
                }
            ],
            [
                {
                    "name": "age",
                    "period": YEAR,
                    "index": 0,
                    "min": 70,
                    "max": 70,
                    "count": 1,
                }
            ],
        ],
    }
    sim_nh = Simulation(situation=sit_null_home, default_input_period=PERIOD)
    nh_elig = sim_nh.calculate("medicaid_ltss_home_equity_eligible", PERIOD)
    assert bool(nh_elig[1]) and bool(nh_elig[3])

    # 2 (P2 #2): Exact float64 pathway routing at $2,982 boundary for GA same-facility couple & WA medically needy.
    sim_path = Simulation(
        situation={
            "people": {
                "ga_sp1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 35_783},
                    "self_employment_income": {YEAR: 1.082},
                },
                "ga_sp2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 35_783},
                    "self_employment_income": {YEAR: 1.082},
                },
                "wa_just_over": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 35_783},
                    "self_employment_income": {YEAR: 1.084},
                    "medicaid_ltss_cost_of_care": {PERIOD: 4_000},
                },
            },
            "marital_units": {
                "m_ga": {
                    "members": ["ga_sp1", "ga_sp2"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                },
                "m_wa": {"members": ["wa_just_over"]},
            },
            "households": {
                "h_ga": {"members": ["ga_sp1", "ga_sp2"], "state_code": {YEAR: "GA"}},
                "h_wa": {"members": ["wa_just_over"], "state_code": {YEAR: "WA"}},
            },
        }
    )
    paths = (
        sim_path.calculate("medicaid_ltss_financial_pathway", PERIOD)
        .decode_to_str()
        .tolist()
    )
    assert paths == [
        "SPECIAL_INCOME",
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]
    assert list(
        sim_path.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [True, True, True]

    # 3 (P2 #3): Metadata-only defined_for reform on medicaid_ltss_countable_income is respected.
    class CountableDefinedForReform(Reform):
        def apply(self):
            class ltss_never_defined(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "LTSS never defined test flag"
                default_value = False

            class medicaid_ltss_countable_income(Variable):
                defined_for = "ltss_never_defined"

            if self.get_variable("ltss_never_defined") is None:
                self.add_variable(ltss_never_defined)
            else:
                self.update_variable(ltss_never_defined)
            self.update_variable(medicaid_ltss_countable_income)

    sim_df = Simulation(
        reform=CountableDefinedForReform,
        situation={
            "people": {
                "ga_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["ga_p"]}},
            "households": {"h": {"members": ["ga_p"], "state_code": {YEAR: "GA"}}},
        },
    )
    assert float(sim_df.calculate("medicaid_ltss_countable_income", PERIOD)[0]) == 0.0
    assert bool(sim_df.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4 (P2 #4 & #5): Cleared fraction cannot reuse stale companion in August, and omitted peer retains public defaults (-1, 0).
    for reset_field, reset_val, aug_field, aug_val in (
        (
            "medicaid_ltss_home_ownership_share_numerator",
            -1,
            "medicaid_ltss_home_ownership_share_numerator",
            1,
        ),
        (
            "medicaid_ltss_home_ownership_share_denominator",
            0,
            "medicaid_ltss_home_ownership_share_denominator",
            3,
        ),
    ):
        sit_half = {
            "people": {
                "resetter": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                        "2026-08": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 0.5},
                    "medicaid_ltss_home_ownership_share_numerator": {
                        "2026-06": 2,
                        **(
                            {"2026-07": reset_val}
                            if reset_field.endswith("numerator")
                            else {}
                        ),
                        **(
                            {"2026-08": aug_val}
                            if aug_field.endswith("numerator")
                            else {}
                        ),
                    },
                    "medicaid_ltss_home_ownership_share_denominator": {
                        "2026-06": 3,
                        **(
                            {"2026-07": reset_val}
                            if reset_field.endswith("denominator")
                            else {}
                        ),
                        **(
                            {"2026-08": aug_val}
                            if aug_field.endswith("denominator")
                            else {}
                        ),
                    },
                },
                "omitted_peer": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                        "2026-08": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 0.5},
                },
            },
            "marital_units": {
                "m1": {"members": ["resetter"]},
                "m2": {"members": ["omitted_peer"]},
            },
            "households": {
                "h": {
                    "members": ["resetter", "omitted_peer"],
                    "state_code": {YEAR: "TX"},
                }
            },
        }
        sim_h = Simulation(situation=sit_half)
        assert [
            bool(sim_h.calculate("medicaid_ltss_home_equity_eligible", p)[0])
            for p in ("2026-06", "2026-07", "2026-08")
        ] == [False, True, False]
        # Public defaults for omitted_peer must remain -1 and 0 (never internal sentinel).
        assert (
            int(
                sim_h.calculate(
                    "medicaid_ltss_home_ownership_share_numerator", "2026-07"
                )[1]
            )
            == -1
        )
        assert (
            int(
                sim_h.calculate(
                    "medicaid_ltss_home_ownership_share_denominator", "2026-07"
                )[1]
            )
            == 0
        )


def test_batch3_round32_regressions():
    """Guard Round-32/33 non-YAML invariants: default-period 'year:2026' alias on null-period axes & unswept scalars, reformed-denominator reset & invalid -2 fail-closed, standalone SimulationBuilder post-build inputs across drop_computed_arrays, and ordinary 0.0 consistency."""
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH as PE_MONTH, Variable

    # 1 (R32 P2 #3 & R33 P2 #3): Default-period alias "year:2026" preserves multidimensional period:None sweep AND unswept scalar inputs for multiple peers.
    sim_alias = Simulation(
        default_input_period="year:2026",
        situation={
            "people": {
                "swept": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "peer": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 36_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["swept"]},
                "m2": {"members": ["peer"]},
            },
            "households": {
                "h1": {"members": ["swept"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["peer"], "state_code": {YEAR: "GA"}},
            },
            "axes": [
                [
                    {
                        "name": "ssi_earned_income",
                        "period": None,
                        "index": 0,
                        "min": 0,
                        "max": 120,
                        "count": 2,
                    }
                ],
                [
                    {
                        "name": "age",
                        "period": YEAR,
                        "index": 0,
                        "min": 70,
                        "max": 70,
                        "count": 1,
                    }
                ],
            ],
        },
    )
    alias_inc = sim_alias.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    del sim_alias
    gc.collect()
    assert float(alias_inc[0]) == pytest.approx(0.0, abs=0.01)
    assert float(alias_inc[2]) == pytest.approx(10.0, abs=0.01)
    assert float(alias_inc[1]) == pytest.approx(3_000.0, abs=0.01)

    # 4 (P2 #4): Reformed denominator formula=2 survives July num=-1 reset into Aug num=1; out-of-range num=-2 fails closed.
    class DenTwoReform(Reform):
        def apply(self):
            class medicaid_ltss_home_ownership_share_denominator(Variable):
                def formula(person, period, parameters):
                    return 2

            self.update_variable(medicaid_ltss_home_ownership_share_denominator)

    sim_ref_den = Simulation(
        reform=DenTwoReform,
        situation={
            "people": {
                "ga_ref": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                        "2026-08": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share_numerator": {
                        "2026-06": 1,
                        "2026-07": -1,
                        "2026-08": 1,
                    },
                }
            },
            "marital_units": {"m": {"members": ["ga_ref"]}},
            "households": {"h": {"members": ["ga_ref"], "state_code": {YEAR: "GA"}}},
        },
    )
    assert bool(
        sim_ref_den.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0]
    )
    del sim_ref_den
    gc.collect()

    sim_neg2 = Simulation(
        situation={
            "people": {
                "ga_bad": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 0.5},
                    "medicaid_ltss_home_ownership_share_numerator": {
                        "2026-06": 1,
                        "2026-07": -2,
                    },
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 2},
                }
            },
            "marital_units": {"m": {"members": ["ga_bad"]}},
            "households": {"h": {"members": ["ga_bad"], "state_code": {YEAR: "GA"}}},
        }
    )
    assert not bool(
        sim_neg2.calculate("medicaid_ltss_home_equity_eligible", "2026-07")[0]
    )
    del sim_neg2
    gc.collect()

    # 5 (P2 #5): Standalone SimulationBuilder preserves post-build [-1, 1] numerator reset & explicit -0.0 ordinary share.
    sb = SimulationBuilder()
    sb.set_default_period("2026-06")
    sb_sim = sb.build_from_entities(
        system,
        {
            "people": {
                "p1": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 0.5},
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 2},
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 3},
                },
                "p2": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 1.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "households": {
                "h": {"members": ["p1", "p2"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sb_sim.set_input("medicaid_ltss_home_ownership_share_numerator", "2026-07", [-1, 1])
    assert list(sb_sim.calculate("medicaid_ltss_home_equity_eligible", "2026-07")) == [
        True,
        False,
    ]
    sb_sim.set_input(
        "medicaid_ltss_home_ownership_share",
        "2026-07",
        [np.float32(-0.0), np.float32(-0.0)],
    )
    assert bool(sb_sim.calculate("medicaid_ltss_home_equity_eligible", "2026-07")[0])

    # 6 (P2 #6): June 1/3 + July ordinary 0.0 + Aug num=1 gives identical result via situation vs post-build set_input without inventing public 0/1.
    sit_ord0 = {
        "people": {
            "p": {
                "medicaid_ltss_home_market_value": {
                    "2026-06": 1_200_000,
                    "2026-07": 1_200_000,
                    "2026-08": 1_200_000,
                },
                "medicaid_ltss_home_ownership_share_numerator": {
                    "2026-06": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 3},
                "medicaid_ltss_home_ownership_share": {"2026-07": 0.0},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "GA"}}},
    }
    sim_ord_sit = Simulation(situation=sit_ord0)
    sit_ord0_post = {
        "people": {
            "p": {
                k: v
                for k, v in sit_ord0["people"]["p"].items()
                if k != "medicaid_ltss_home_ownership_share"
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "GA"}}},
    }
    sim_ord_post = Simulation(situation=sit_ord0_post)
    sim_ord_post.set_input("medicaid_ltss_home_ownership_share", "2026-07", [0.0])
    assert bool(
        sim_ord_sit.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0]
    ) == bool(
        sim_ord_post.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0]
    )
    del sim_ord_post
    gc.collect()
    assert bool(
        sim_ord_sit.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0]
    )
    del sim_ord_sit
    gc.collect()

    # 7 (R33 P2 #3): default_input_period="year:2026" with null-period multidimensional axes preserves both unswept peers' scalar earnings ($12,000 and $24,000).
    sim_alias_peers = Simulation(
        default_input_period="year:2026",
        situation={
            "people": {
                "swept": {"age": 70},
                "p1": {"age": 70, "employment_income": 12_000},
                "p2": {"age": 70, "employment_income": 24_000},
            },
            "households": {"h": {"members": ["swept", "p1", "p2"], "state_code": "GA"}},
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "index": 0,
                        "period": None,
                        "min": 0,
                        "max": 1_000,
                        "count": 2,
                    }
                ],
                [
                    {
                        "name": "interest_income",
                        "index": 0,
                        "period": None,
                        "min": 0,
                        "max": 100,
                        "count": 2,
                    }
                ],
            ],
        },
    )
    emp_vals = sim_alias_peers.calculate("employment_income", 2026).tolist()
    del sim_alias_peers
    gc.collect()
    assert emp_vals[1::3] == [12_000.0] * 4
    assert emp_vals[2::3] == [24_000.0] * 4

    # 8 (R33 P2 #4): Invalid num=-2 without denominator fails closed (does not revive older ordinary 0.5), and prior den=0 reset never erases newer invalid num=-2.
    sim_inv_r33 = Simulation(
        situation={
            "people": {
                "no_den": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 0.5},
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-07": -2},
                },
                "after_reset": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                        "2026-08": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 0.5},
                    "medicaid_ltss_home_ownership_share_numerator": {
                        "2026-06": 1,
                        "2026-08": -2,
                    },
                    "medicaid_ltss_home_ownership_share_denominator": {
                        "2026-06": 3,
                        "2026-07": 0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["no_den"]},
                "m2": {"members": ["after_reset"]},
            },
            "households": {
                "h1": {"members": ["no_den"], "state_code": {YEAR: "GA"}},
                "h2": {"members": ["after_reset"], "state_code": {YEAR: "GA"}},
            },
        }
    )
    assert not bool(
        sim_inv_r33.calculate("medicaid_ltss_home_equity_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_inv_r33.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[1]
    )
    del sim_inv_r33
    gc.collect()

    # 9 (R33 P2 #5 & R34 P2 #2): Standalone SimulationBuilder same-period dense overwrite [-0.0, 0.0] + immediate drop_computed_arrays() preserves both sparse marker override and same-period precedence over July 1/1 rational shares.
    sb_same = SimulationBuilder().build_from_entities(
        system,
        {
            "people": {
                "p1": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-06": 1.0},
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-07": 1},
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-07": 1},
                },
                "p2": {
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 1_200_000,
                        "2026-07": 1_200_000,
                    },
                    "medicaid_ltss_home_ownership_share": {"2026-07": 0.0},
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-07": 1},
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-07": 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "households": {
                "h": {"members": ["p1", "p2"], "state_code": {YEAR: "GA"}},
            },
        },
    )
    sb_same.set_input(
        "medicaid_ltss_home_ownership_share",
        "2026-07",
        [np.float32(-0.0), np.float32(0.0)],
    )
    sb_same.drop_computed_arrays()
    assert list(sb_same.calculate("medicaid_ltss_home_equity_eligible", "2026-07")) == [
        True,
        True,
    ]

    # 10 (R35 P2 #2): Situation-backed Simulation same-period dense overwrite [-0.0, 0.0] over July 1/1 rational shares survives drop_computed_arrays() in BOTH calculation orders (immediate drop before calculate, and calculate -> drop -> calculate).
    sit_same_r35 = {
        "people": {
            "p1": {
                "medicaid_ltss_home_market_value": {
                    "2026-06": 1_200_000,
                    "2026-07": 1_200_000,
                },
                "medicaid_ltss_home_ownership_share": {"2026-06": 1.0},
                "medicaid_ltss_home_ownership_share_numerator": {"2026-07": 1},
                "medicaid_ltss_home_ownership_share_denominator": {"2026-07": 1},
            },
            "p2": {
                "medicaid_ltss_home_market_value": {
                    "2026-06": 1_200_000,
                    "2026-07": 1_200_000,
                },
                "medicaid_ltss_home_ownership_share": {"2026-07": 0.0},
                "medicaid_ltss_home_ownership_share_numerator": {"2026-07": 1},
                "medicaid_ltss_home_ownership_share_denominator": {"2026-07": 1},
            },
        },
        "marital_units": {
            "m1": {"members": ["p1"]},
            "m2": {"members": ["p2"]},
        },
        "households": {
            "h": {"members": ["p1", "p2"], "state_code": {YEAR: "GA"}},
        },
    }
    sim_drop_first = Simulation(situation=sit_same_r35)
    sim_drop_first.set_input(
        "medicaid_ltss_home_ownership_share",
        "2026-07",
        [np.float32(-0.0), np.float32(0.0)],
    )
    sim_drop_first.drop_computed_arrays()
    assert list(
        sim_drop_first.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    del sim_drop_first
    gc.collect()

    sim_calc_first = Simulation(situation=sit_same_r35)
    sim_calc_first.set_input(
        "medicaid_ltss_home_ownership_share",
        "2026-07",
        [np.float32(-0.0), np.float32(0.0)],
    )
    assert list(
        sim_calc_first.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    sim_calc_first.drop_computed_arrays()
    assert list(
        sim_calc_first.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    del sim_calc_first
    gc.collect()

    # Direct Holder.set_input (bypassing Simulation.set_input) + immediate drop_computed_arrays()
    # exercises the persisted marker-value-2 check ahead of the original situation_input mask.
    sim_holder_drop_first = Simulation(situation=sit_same_r35)
    sim_holder_drop_first.get_holder("medicaid_ltss_home_ownership_share").set_input(
        "2026-07", [np.float32(-0.0), np.float32(0.0)]
    )
    sim_holder_drop_first.drop_computed_arrays()
    assert list(
        sim_holder_drop_first.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    del sim_holder_drop_first
    gc.collect()

    sim_holder_calc_first = Simulation(situation=sit_same_r35)
    sim_holder_calc_first.get_holder("medicaid_ltss_home_ownership_share").set_input(
        "2026-07", [np.float32(-0.0), np.float32(0.0)]
    )
    assert list(
        sim_holder_calc_first.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]
    sim_holder_calc_first.drop_computed_arrays()
    assert list(
        sim_holder_calc_first.calculate("medicaid_ltss_home_equity_eligible", "2026-07")
    ) == [True, True]


def _batch4_sim(situation=None, reform=None, **kwargs):
    """Build a Simulation for Batch 4 tests using a shallow variable dict +
    copy-on-write ParameterNode proxy during reform application so neither
    variable-only nor parameter reforms repeat full 8,000-node parameter-tree
    deep-cloning (cutting ~3.0s/reform to ~6ms with 100% isolation of global
    `system`)."""
    if reform is None or "tax_benefit_system" in kwargs or "dataset" in kwargs:
        return Simulation(situation=situation, reform=reform, **kwargs)
    import copy
    from collections.abc import MutableMapping
    from policyengine_core.parameters import ParameterNode
    from policyengine_core.reforms import Reform as _CoreReform

    reforms = reform if isinstance(reform, (tuple, list)) else (reform,)
    if not all(isinstance(r, type) and issubclass(r, _CoreReform) for r in reforms):
        return Simulation(situation=situation, reform=reform, **kwargs)

    def _invalidate_cow_caches(node):
        seen = set()
        cur = node
        while cur is not None and id(cur) not in seen:
            seen.add(id(cur))
            if hasattr(cur, "_at_instant_cache"):
                cur._at_instant_cache = {}
            if hasattr(cur, "_change_count"):
                cur._change_count = getattr(cur, "_change_count", 0) + 1
            if hasattr(cur, "set_modified"):
                cur.set_modified()
            cur = getattr(cur, "parent", None)

    class _CowChildrenDict(MutableMapping):
        __slots__ = ("_owner",)

        def __init__(self, owner):
            object.__setattr__(self, "_owner", owner)

        def _cur_map(self):
            owner = object.__getattribute__(self, "_owner")
            cur = object.__getattribute__(owner, "_cloned") or object.__getattribute__(
                owner, "_orig"
            )
            return cur.children

        def __getitem__(self, key):
            if key not in self._cur_map():
                raise KeyError(key)
            return object.__getattribute__(self, "_owner")._child(key)

        def __iter__(self):
            return iter(self._cur_map())

        def __len__(self):
            return len(self._cur_map())

        def __contains__(self, key):
            return key in self._cur_map()

        def copy(self):
            return {k: self[k] for k in self}

        def __repr__(self):
            return repr(dict(self.items()))

        def __setitem__(self, key, value):
            owner = object.__getattribute__(self, "_owner")
            owner._install_child(key, value, "setitem")

        def __delitem__(self, key):
            if key not in self._cur_map():
                raise KeyError(key)
            owner = object.__getattribute__(self, "_owner")
            c = owner._materialize()
            c.children.pop(key, None)
            removed = object.__getattribute__(owner, "_child_proxies").pop(key, None)
            if isinstance(removed, _CowParamProxy):
                object.__setattr__(removed, "_parent", None)
                object.__setattr__(removed, "_key", None)
                _cl_rm = object.__getattribute__(removed, "_cloned")
                if (
                    _cl_rm is not None
                    and hasattr(_cl_rm, "parent")
                    and not any(_v is _cl_rm for _v in c.children.values())
                ):
                    _cl_rm.parent = None
            if hasattr(c, "__dict__") and key in c.__dict__:
                delattr(c, key)
            _invalidate_cow_caches(c)

        def pop(self, key, *args):
            if len(args) > 1:
                raise TypeError(
                    f"pop expected at most 2 arguments, got {1 + len(args)}"
                )
            if key not in self:
                if args:
                    return args[0]
                raise KeyError(key)
            res = self[key]
            del self[key]
            return res

        def popitem(self):
            cur_m = self._cur_map()
            if not cur_m:
                raise KeyError("popitem(): dictionary is empty")
            last_k = next(reversed(cur_m))
            return last_k, self.pop(last_k)

        def clear(self):
            for k in list(self):
                del self[k]

    def _cow_clone_detached(orig):
        if isinstance(orig, ParameterNode):
            c = copy.copy(orig)
            c.children = dict(orig.children)
            if hasattr(orig, "metadata"):
                c.metadata = copy.deepcopy(orig.metadata)
            if hasattr(c, "_at_instant_cache"):
                c._at_instant_cache = {}
            if hasattr(c, "_change_count"):
                c._change_count = getattr(orig, "_change_count", 0) + 1
        elif hasattr(orig, "clone"):
            c = orig.clone()
            if hasattr(orig, "metadata"):
                c.metadata = copy.deepcopy(orig.metadata)
            if hasattr(c, "values_list"):
                c.values_list = copy.deepcopy(c.values_list)
            if hasattr(c, "brackets"):
                for _br_c in c.brackets:
                    if hasattr(_br_c, "metadata"):
                        _br_c.metadata = copy.deepcopy(_br_c.metadata)
                    _seen_sub = set()
                    for _sub_k in (
                        "amount",
                        "threshold",
                        "rate",
                        "base",
                        "average_rate",
                    ):
                        _sub_p = getattr(_br_c, _sub_k, None)
                        if _sub_p is not None and id(_sub_p) not in _seen_sub:
                            _seen_sub.add(id(_sub_p))
                            if hasattr(_sub_p, "values_list"):
                                _sub_p.values_list = copy.deepcopy(_sub_p.values_list)
                            if hasattr(_sub_p, "metadata"):
                                _sub_p.metadata = copy.deepcopy(_sub_p.metadata)
                    for _sub_k, _sub_p in getattr(_br_c, "__dict__", {}).items():
                        if (
                            _sub_k == "parent"
                            or _sub_p is None
                            or id(_sub_p) in _seen_sub
                        ):
                            continue
                        if hasattr(_sub_p, "values_list") or hasattr(
                            _sub_p, "metadata"
                        ):
                            _seen_sub.add(id(_sub_p))
                            if hasattr(_sub_p, "values_list"):
                                _sub_p.values_list = copy.deepcopy(_sub_p.values_list)
                            if hasattr(_sub_p, "metadata"):
                                _sub_p.metadata = copy.deepcopy(_sub_p.metadata)
            if hasattr(c, "_at_instant_cache"):
                c._at_instant_cache = {}
        else:
            c = copy.deepcopy(orig)
            if hasattr(c, "_at_instant_cache"):
                c._at_instant_cache = {}
        if hasattr(c, "parent"):
            c.parent = None
        return c

    class _CowParamProxy(ParameterNode):
        __slots__ = ("_orig", "_parent", "_key", "_cloned")

        def __init__(self, orig, parent=None, key=None):
            object.__setattr__(self, "_orig", orig)
            object.__setattr__(self, "_parent", parent)
            object.__setattr__(self, "_key", key)
            object.__setattr__(self, "_cloned", None)
            object.__setattr__(self, "_child_proxies", {})

        def __getattribute__(self, name):
            if name in (
                "_orig",
                "_parent",
                "_key",
                "_cloned",
                "_child_proxies",
                "_materialize",
                "_install_child",
                "_child",
                "_walk",
                "_replace_child",
                "_link_child",
                "add_child",
                "attach_to_parent",
                "get_child",
                "get_descendant",
                "get_descendants",
                "__class__",
                "__dict__",
            ):
                return object.__getattribute__(self, name)
            if name == "parent":
                return object.__getattribute__(self, "_parent")
            if name == "children":
                return _CowChildrenDict(self)
            ch = object.__getattribute__(self, "_child")(name)
            if ch is not None:
                return ch
            if name in (
                "update",
                "merge",
                "delete",
                "neutralize",
                "update_from_dict",
                "uprate_parameter",
                "uprate_parameters",
                "mark_as_modified",
                "clear_parent_cache",
                "propagate_units",
                "propagate_uprating",
                "metadata",
                "values",
                "brackets",
                "values_list",
            ):
                return getattr(object.__getattribute__(self, "_materialize")(), name)
            cur = object.__getattribute__(self, "_cloned") or object.__getattribute__(
                self, "_orig"
            )
            return getattr(cur, name)

        def _install_child(self, name, child, op):
            c = self._materialize()
            if isinstance(child, _CowParamProxy):
                _anc = self
                _is_anc = False
                if op == "_replace_child":
                    while _anc is not None:
                        if _anc is child:
                            _is_anc = True
                            break
                        _anc = (
                            object.__getattribute__(_anc, "_parent")
                            if isinstance(_anc, _CowParamProxy)
                            else getattr(_anc, "parent", None)
                        )
                if _is_anc:
                    raw = child._materialize()
                    reuse_proxy = False
                else:
                    _cp = object.__getattribute__(child, "_parent")
                    _ck = object.__getattribute__(child, "_key")
                    if _cp is None or (_cp is self and _ck == name):
                        raw = child._materialize()
                        reuse_proxy = True
                    elif _cp is self:
                        raw = child._materialize()
                        reuse_proxy = False
                    else:
                        raw = _cow_clone_detached(child._materialize())
                        reuse_proxy = False
            else:
                if getattr(child, "parent", None) is not None:
                    raw = _cow_clone_detached(child)
                else:
                    raw = child
                reuse_proxy = False

            if op == "setitem":
                c.children[name] = raw
                if hasattr(c, "__dict__") and name in c.__dict__:
                    c.__dict__[name] = raw
                if hasattr(raw, "parent") and getattr(raw, "parent", None) is None:
                    raw.parent = c
                res = None
            elif op == "add_child":
                res = c.add_child(name, raw)
            elif op == "_replace_child":
                res = c._replace_child(name, raw)
            elif op == "_link_child":
                res = c._link_child(name, raw)
            else:
                raise ValueError(f"Unsupported _install_child op: {op!r}")

            cps = object.__getattribute__(self, "_child_proxies")
            old_p = cps.get(name)
            keep_p = child if reuse_proxy else None
            if isinstance(old_p, _CowParamProxy) and old_p is not keep_p:
                object.__setattr__(old_p, "_parent", None)
                object.__setattr__(old_p, "_key", None)
                _cl_old = object.__getattribute__(old_p, "_cloned")
                if (
                    _cl_old is not None
                    and hasattr(_cl_old, "parent")
                    and not any(_v is _cl_old for _v in c.children.values())
                ):
                    _cl_old.parent = None
            if reuse_proxy:
                object.__setattr__(child, "_parent", self)
                object.__setattr__(child, "_key", name)
                if hasattr(raw, "parent"):
                    raw.parent = c
                cps[name] = child
            else:
                proxy = _CowParamProxy(raw, self, name)
                object.__setattr__(proxy, "_cloned", raw)
                cps[name] = proxy
            _invalidate_cow_caches(c)
            return res

        def _replace_child(self, name, new_child):
            return self._install_child(name, new_child, "_replace_child")

        def _link_child(self, name, child):
            return self._install_child(name, child, "_link_child")

        def add_child(self, name, child):
            return self._install_child(name, child, "add_child")

        def attach_to_parent(self, parent):
            c = self._materialize()
            raw_p = (
                parent._materialize() if isinstance(parent, _CowParamProxy) else parent
            )
            res = c.attach_to_parent(raw_p)
            object.__setattr__(self, "_parent", parent)
            if isinstance(parent, _CowParamProxy):
                _found_k = None
                for _k_p, _v_p in getattr(raw_p, "children", {}).items():
                    if _v_p is c:
                        _found_k = _k_p
                        break
                object.__setattr__(self, "_key", _found_k)
            else:
                object.__setattr__(self, "_key", None)
            _invalidate_cow_caches(c)
            return res

        def _materialize(self):
            c = object.__getattribute__(self, "_cloned")
            if c is not None:
                return c
            orig = object.__getattribute__(self, "_orig")
            c = _cow_clone_detached(orig)
            object.__setattr__(self, "_cloned", c)
            parent = object.__getattribute__(self, "_parent")
            key = object.__getattribute__(self, "_key")
            if isinstance(parent, _CowParamProxy):
                pc = parent._materialize()
                if key is not None:
                    pc.children[key] = c
                    if hasattr(pc, "__dict__") and key in pc.__dict__:
                        pc.__dict__[key] = c
                if hasattr(c, "parent"):
                    c.parent = pc
            elif parent is not None:
                if hasattr(c, "parent"):
                    c.parent = parent
            elif hasattr(c, "parent"):
                c.parent = None
            return c

        def _child(self, name):
            cur = object.__getattribute__(self, "_cloned") or object.__getattribute__(
                self, "_orig"
            )
            if isinstance(cur, ParameterNode) and name in cur.children:
                cps = object.__getattribute__(self, "_child_proxies")
                cp = cps.get(name)
                target = cur.children[name]
                if cp is None or (
                    object.__getattribute__(cp, "_cloned") is not target
                    and object.__getattribute__(cp, "_orig") is not target
                ):
                    cp = _CowParamProxy(target, self, name)
                    cps[name] = cp
                return cp
            return None

        def _walk(self, path):
            node = self
            for part in path.split("."):
                if "[" in part:
                    # Materialize the target scale child FIRST so delegating
                    # to Core's own ParameterNode.get_child(part) matches every
                    # Core-accepted bracket syntax (including e.g. max[3x) while
                    # guaranteeing all mutations stay isolated from globals.
                    base_k = part.split("[", 1)[0]
                    if isinstance(node, _CowParamProxy):
                        base_ch = node._child(base_k)
                        if base_ch is not None:
                            base_ch._materialize()
                        c_n = node._materialize()
                        node = (
                            c_n.get_child(part)
                            if hasattr(c_n, "get_child")
                            else getattr(c_n, part)
                        )
                    else:
                        node = (
                            node.get_child(part)
                            if hasattr(node, "get_child")
                            else getattr(node, part)
                        )
                else:
                    if isinstance(node, _CowParamProxy):
                        nxt = node._child(part)
                        if nxt is not None:
                            node = nxt
                        else:
                            c_n = node._materialize()
                            node = (
                                c_n.get_child(part)
                                if hasattr(c_n, "get_child")
                                else getattr(c_n, part)
                            )
                    else:
                        node = (
                            node.get_child(part)
                            if hasattr(node, "get_child")
                            else getattr(node, part)
                        )
            return node

        def get_child(self, name):
            return self._walk(name)

        def get_descendant(self, path):
            return self._walk(path)

        def get_descendants(self):
            cur = object.__getattribute__(self, "_cloned") or object.__getattribute__(
                self, "_orig"
            )
            if isinstance(cur, ParameterNode):
                for k, v in list(cur.children.items()):
                    cp = self._child(k)
                    yield cp
                    if isinstance(v, ParameterNode):
                        yield from cp.get_descendants()

        def __call__(self, *args, **kwargs):
            cur = object.__getattribute__(self, "_cloned") or object.__getattribute__(
                self, "_orig"
            )
            return cur(*args, **kwargs)

        def __getitem__(self, key):
            ch = self._child(key)
            if ch is not None:
                return ch
            return self._materialize()[key]

        def __contains__(self, key):
            cur = object.__getattribute__(self, "_cloned") or object.__getattribute__(
                self, "_orig"
            )
            return isinstance(cur, ParameterNode) and key in cur.children

        def __setattr__(self, name, value):
            c = self._materialize()
            raw = value._materialize() if isinstance(value, _CowParamProxy) else value
            if isinstance(c, ParameterNode) and name in c.children:
                c.children[name] = raw
            setattr(c, name, raw)
            _invalidate_cow_caches(c)

        def __delattr__(self, name):
            c = self._materialize()
            if isinstance(c, ParameterNode):
                c.children.pop(name, None)
            if hasattr(c, name):
                delattr(c, name)
            _invalidate_cow_caches(c)

    class _CowVarDict(dict):
        __slots__ = ("_cloned_keys",)

        def __init__(self, base):
            super().__init__(base)
            object.__setattr__(self, "_cloned_keys", set())

        def __getitem__(self, key):
            v = super().__getitem__(key)
            ck = object.__getattribute__(self, "_cloned_keys")
            if key not in ck and hasattr(v, "clone"):
                v = v.clone()
                super().__setitem__(key, v)
                ck.add(key)
            return v

        def get(self, key, default=None):
            if key in self:
                return self[key]
            return default

        def __setitem__(self, key, value):
            object.__getattribute__(self, "_cloned_keys").add(key)
            super().__setitem__(key, value)

        def values(self):
            return [self[k] for k in self.keys()]

        def items(self):
            return [(k, self[k]) for k in self.keys()]

    def _apply_reforms_cow(target_tbs, reform_seq):
        base_params = target_tbs.parameters
        cow_root = _CowParamProxy(base_params)
        target_tbs.parameters = cow_root
        cow_vars = _CowVarDict(target_tbs.variables)
        target_tbs.variables = cow_vars
        orig_get_var = getattr(target_tbs, "get_variable", None)
        orig_get_vars = getattr(target_tbs, "get_variables", None)

        def _cow_get_var(variable_name, check_existence=False):
            if variable_name in cow_vars:
                return cow_vars[variable_name]
            if check_existence:
                raise ValueError(f"Variable {variable_name} not found")
            return None

        target_tbs.get_variable = _cow_get_var
        if orig_get_vars is not None:

            def _cow_get_vars(entity=None):
                if not entity:
                    return cow_vars
                ek = getattr(entity, "key", entity)
                return {
                    k: cow_vars[k]
                    for k in cow_vars.keys()
                    if getattr(getattr(cow_vars[k], "entity", None), "key", None) == ek
                }

            target_tbs.get_variables = _cow_get_vars
        try:
            for r_item in reform_seq:
                target_tbs.apply_reform_set(r_item)
        finally:
            if orig_get_var is not None:
                target_tbs.get_variable = orig_get_var
            if orig_get_vars is not None:
                target_tbs.get_variables = orig_get_vars
            target_tbs.variables = dict(cow_vars)
            mutated_params = object.__getattribute__(cow_root, "_cloned")
            if mutated_params is not None and target_tbs.parameters is cow_root:
                target_tbs.parameters = mutated_params
                target_tbs._parameters_at_instant_cache = {}
            elif target_tbs.parameters is cow_root:
                target_tbs.parameters = base_params
            else:
                target_tbs._parameters_at_instant_cache = {}

    tbs = copy.copy(system)
    tbs.variables = dict(system.variables)
    tbs._parameters_at_instant_cache = dict(
        getattr(system, "_parameters_at_instant_cache", {})
    )
    _apply_reforms_cow(tbs, reforms)
    sim_out = Simulation(tax_benefit_system=tbs, situation=situation, **kwargs)
    orig_sim_apply = sim_out.apply_reform

    def _safe_sim_apply_reform(reform_arg):
        seq = reform_arg if isinstance(reform_arg, (tuple, list)) else (reform_arg,)
        if all(isinstance(r_i, type) and issubclass(r_i, _CoreReform) for r_i in seq):
            _apply_reforms_cow(sim_out.tax_benefit_system, seq)
            if hasattr(sim_out, "_bind_to_tax_benefit_system"):
                sim_out._bind_to_tax_benefit_system()
            if hasattr(sim_out, "_invalidate_all_caches"):
                sim_out._invalidate_all_caches()
            else:
                sim_out.drop_computed_arrays()
            return sim_out
        return orig_sim_apply(reform_arg)

    sim_out.apply_reform = _safe_sim_apply_reform
    return sim_out


def test_arizona_annual_fallback_respects_neutralized_and_reformed_variables():
    """Arizona's float64 annual-leaf summation must not bypass Core reforms
    that neutralize an additive composite variable or replace its formula."""
    from policyengine_us.model_api import Variable

    situation = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_pension_income": {YEAR: 36_000},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
    }

    class NeutralizePension(Reform):
        def apply(self):
            self.neutralize_variable("pension_income")

    class ZeroPensionFormula(Reform):
        def apply(self):
            class pension_income(Variable):
                def formula(person, period, parameters):
                    return 0

            self.update_variable(pension_income)

    class ZeroMonthlyQitUnearned(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                def formula(person, period, parameters):
                    return 0

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    for reform_cls in (NeutralizePension, ZeroPensionFormula, ZeroMonthlyQitUnearned):
        sim = _batch4_sim(reform=reform_cls, situation=situation)
        assert (
            float(sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
            == 0.0
        )
        assert bool(sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_arizona_respects_abolition_defined_for_and_unincluded_annual_interest():
    """Verify Round-10 Arizona reform and interest-inclusion invariants:
    1) Abolishing or restricting defined_for on monthly QIT-adjusted unearned
       income returns $0 rather than falling back to annual pension.
    2) Removing interest_income from SSI unearned sources or directly overriding
       monthly gross unearned income does not deduct unincluded annual interest.
    """
    from policyengine_us.model_api import Variable

    pension_situation = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_pension_income": {YEAR: 36_000},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
    }

    class AbolishMonthlyQitUnearned(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                end = "2025-12-31"

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    class DefinedForOnlyTN(Reform):
        def apply(self):
            class is_tn_only(Variable):
                value_type = bool
                entity = system.entities_by_singular()["person"]
                label = "Is TN only"
                definition_period = "month"

                def formula(person, period, parameters):
                    state = person.household("state_code", period)
                    return state == state.possible_values.TN

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                defined_for = "is_tn_only"

            self.add_variable(is_tn_only)
            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    for reform_cls in (AbolishMonthlyQitUnearned, DefinedForOnlyTN):
        sim = _batch4_sim(reform=reform_cls, situation=pension_situation)
        assert (
            float(sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
            == 0.0
        )
        assert bool(sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Remove interest_income from SSI unearned sources -> $36k pension + $240
    # annual interest must yield $3,000 (not $2,980) -> ineligible.
    sources = [
        s
        for s in system.parameters.gov.ssa.ssi.income.sources.unearned(f"{YEAR}-01-01")
        if s != "interest_income"
    ]
    no_int_reform = Reform.from_dict(
        {"gov.ssa.ssi.income.sources.unearned": {f"{YEAR}-01-01": sources}},
        country_id="us",
    )
    int_situation = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_pension_income": {YEAR: 36_000},
                "taxable_interest_income": {YEAR: 240},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
    }
    sim_no_int = _batch4_sim(reform=no_int_reform, situation=int_situation)
    assert float(
        sim_no_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_no_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_arizona_future_end_date_abolition_param_ssi_reform_dividends_and_rental_loss():
    """Verify Batch 4 Round-11 edge cases: future end date does not suppress AZ
    interest exclusion early; gov.abolitions parameter is respected; reformed
    ssi_unearned_income does not deduct unincluded interest; ordinary_dividend_income
    in unearned sources is excluded; and rental losses do not offset pensions."""
    from policyengine_us.model_api import Variable

    # 1. Future end date (2026-12-31) must NOT suppress AZ interest exclusion in 2026-07.
    import datetime

    class _FutureEndAzR11(Reform):
        def apply(self):
            self.get_variable(
                "medicaid_ltss_qit_adjusted_unearned_income"
            ).end = datetime.date(2026, 12, 31)

    sim_future = _batch4_sim(
        reform=_FutureEndAzR11,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_future.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_future.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2. gov.abolitions.medicaid_ltss_qit_adjusted_unearned_income = True -> $0 -> passes.
    abol_reform = Reform.from_dict(
        {
            "gov.abolitions.medicaid_ltss_qit_adjusted_unearned_income": {
                f"{YEAR}-01-01": True
            }
        },
        country_id="us",
    )
    sim_abol = _batch4_sim(
        reform=abol_reform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_abol.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert bool(sim_abol.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 3. Pension-only ssi_unearned_income reform must NOT subtract separate annual interest.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Pension only SSI unearned"

        def formula(person, period, parameters):
            return person("pension_income", period)

    class PensionOnlyReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    sim_ssi_ref = _batch4_sim(
        reform=PensionOnlyReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_ssi_ref.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        sim_ssi_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # 4. Swapping dividend_income -> ordinary_dividend_income still excludes AZ dividends.
    swapped_sources = [
        "ordinary_dividend_income" if s == "dividend_income" else s
        for s in system.parameters.gov.ssa.ssi.income.sources.unearned(f"{YEAR}-01-01")
    ]
    swap_reform = Reform.from_dict(
        {"gov.ssa.ssi.income.sources.unearned": {f"{YEAR}-01-01": swapped_sources}},
        country_id="us",
    )
    sim_swap = _batch4_sim(
        reform=swap_reform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760},
                    "qualified_dividend_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_swap.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_swap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch4_round12_regressions():
    """Guard non-YAML Batch 4 Round-12 findings (named-branch SIL invalidation and adds reform)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1. Named-branch SIL override invalidates AZ cached budget.
    az_branch_base = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_900},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    assert float(
        az_branch_base.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_100.0, abs=0.01)
    az_b = az_branch_base.get_branch("higher_sil")
    az_b.set_input("medicaid_ltss_special_income_limit", PERIOD, [3_050.0])
    assert float(
        az_b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert bool(az_b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2. AZ retains interest exclusion when ssi_unearned_income.adds explicitly includes interest_income.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Pension and interest SSI unearned"
        adds = ["pension_income", "interest_income"]

    class PensionAndInterestAddsReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    sim_adds = _batch4_sim(
        reform=PensionAndInterestAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_adds.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_adds.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch4_round13_regressions():
    """Guard non-YAML Batch 4 Round-13 findings (named-branch SIL & cross-entity adds reform)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1 (P2 #2). AZ named-branch SIL override invalidates cache even with TX and DE in same simulation.
    mixed = _batch4_sim(
        situation={
            "people": {
                "az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_900},
                },
                "tx": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "de": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                },
            },
            "marital_units": {
                "m1": {"members": ["az"]},
                "m2": {"members": ["tx"]},
                "m3": {"members": ["de"]},
            },
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
                "h3": {"members": ["de"], "state_code": {YEAR: "DE"}},
            },
        }
    )
    assert float(
        mixed.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_100.0, abs=0.01)
    mb = mixed.get_branch("az_sil_override")
    mb.set_input(
        "medicaid_ltss_special_income_limit", PERIOD, [3_050.0, 2_982.0, 2_485.0]
    )
    assert float(
        mb.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert bool(mb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P2 #3). AZ ssi_unearned_income.adds with cross-entity tax_unit_rental_income does not crash.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Cross-entity adds SSI unearned"
        adds = ["pension_income", "interest_income", "tax_unit_rental_income"]

    class CrossEntityAddsReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    sim_ce = _batch4_sim(
        reform=CrossEntityAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_ce.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_ce.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch4_round14_regressions():
    """Guard all 5 Batch 4 Round-14 P2 findings."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1 (P2). Mixed TX + AZ simulation works with parameter path in gov.ssa.ssi.income.sources.earned.
    ep_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.earned": {
                f"{YEAR}-01-01": [
                    "employment_income",
                    "self_employment_income",
                    "gov.ssa.ssi.amount.individual",
                ]
            }
        },
        country_id="us",
    )
    mixed_ep = _batch4_sim(
        reform=ep_reform,
        situation={
            "people": {
                "tx": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["tx"]}, "m2": {"members": ["az"]}},
            "households": {
                "h1": {"members": ["tx"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    np.testing.assert_allclose(
        mixed_ep.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [994.0 / 12.0, 994.0 / 12.0],
        atol=0.02,
    )

    # 2 (P2). AZ cross-entity ssi_unearned_income.adds floors rental loss at 0 and preserves exact $2,982.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Cross-entity adds SSI unearned"
        adds = ["pension_income", "interest_income", "tax_unit_rental_income"]

    class CrossEntityAddsReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    az_ce = _batch4_sim(
        reform=CrossEntityAddsReform,
        situation={
            "people": {
                "loss_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                    "rental_income": {YEAR: -1_200},
                },
                "exact_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 20_784},
                    "taxable_interest_income": {YEAR: 40_000.01},
                    "rental_income": {YEAR: 15_000},
                },
            },
            "tax_units": {
                "t_loss": {"members": ["loss_p"]},
                "t_exact": {"members": ["exact_p"]},
            },
            "marital_units": {
                "m_loss": {"members": ["loss_p"]},
                "m_exact": {"members": ["exact_p"]},
            },
            "households": {
                "h_loss": {"members": ["loss_p"], "state_code": {YEAR: "AZ"}},
                "h_exact": {"members": ["exact_p"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    np.testing.assert_allclose(
        az_ce.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [3_000.0, 2_982.0],
        atol=0.01,
    )
    assert list(az_ce.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        False,
        True,
    ]


def test_batch4_round15_regressions():
    """Guard non-YAML Batch 4 Round-15..17 reform findings."""
    from policyengine_core.errors import ParameterNotFoundError
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Person, Variable

    # 1 (P2 #1). AZ unearned adds reform with parameter path preserves per-source zero flooring.
    class AzUnearnedParamAddsReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "taxable_interest_income",
                    "tax_unit_rental_income",
                    "gov.ssa.ssi.amount.individual",
                ]

            self.update_variable(ssi_unearned_income)

    az_u_param = _batch4_sim(
        reform=AzUnearnedParamAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_006},
                    "taxable_interest_income": {YEAR: 240},
                    "rental_income": {YEAR: -1_200},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "tax_units": {"t": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_u_param.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(az_u_param.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_u_param

    # 3 (P2 #2). AZ cross-entity group sum preserves float64 cents across tax-unit members.
    class AzCrossEntityAddsReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "tax_unit_rental_income",
                ]

            self.update_variable(ssi_unearned_income)

    az_tu_cents = _batch4_sim(
        reform=AzCrossEntityAddsReform,
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 20_784},
                    "rental_income": {YEAR: 70_000.02},
                },
                "p2": {
                    "rental_income": {YEAR: -55_000.02},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "tax_units": {"t": {"members": ["p1", "p2"]}},
            "households": {"h": {"members": ["p1", "p2"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_tu_cents.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(az_tu_cents.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_tu_cents

    # 4 (Round-17 P2 #6). TX and AZ explicitly reported monthly income work when annual SSI unearned list is genuinely retired (without neutralizing ssi_unearned_income).
    class RetireSsiUnearnedReform(Reform):
        def apply(self):
            def modify_params(params):
                params.gov.ssa.ssi.income.sources.children.pop("unearned", None)
                if hasattr(params.gov.ssa.ssi.income.sources, "unearned"):
                    delattr(params.gov.ssa.ssi.income.sources, "unearned")
                return params

            self.modify_parameters(modify_params)

    tx_az_reported = _batch4_sim(
        reform=RetireSsiUnearnedReform,
        situation={
            "people": {
                "p_tx": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                },
                "p_az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                },
            },
            "marital_units": {
                "m_tx": {"members": ["p_tx"]},
                "m_az": {"members": ["p_az"]},
            },
            "households": {
                "h_tx": {"members": ["p_tx"], "state_code": {YEAR: "TX"}},
                "h_az": {"members": ["p_az"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    with pytest.raises(ParameterNotFoundError):
        _ = tx_az_reported.tax_benefit_system.parameters(
            f"{YEAR}-01-01"
        ).gov.ssa.ssi.income.sources.unearned
    np.testing.assert_allclose(
        tx_az_reported.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_000.0, 2_000.0],
        atol=0.01,
    )
    assert list(
        tx_az_reported.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ) == [
        True,
        True,
    ]
    del tx_az_reported

    # 5 (Round-16 P2 #5). Cross-entity group-to-group adds (hud_gross_rent: household -> spm_unit) uses Core's allocation.
    class HudGrossRentReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["hud_gross_rent"]

            self.update_variable(ssi_unearned_income)

    hud_sim = _batch4_sim(
        reform=HudGrossRentReform,
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "p2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "spm_units": {"s1": {"members": ["p1"]}, "s2": {"members": ["p2"]}},
            "households": {
                "h": {
                    "members": ["p1", "p2"],
                    "state_code": {YEAR: "AZ"},
                    "hud_utility_allowance": {YEAR: 48_000},
                }
            },
        },
    )
    np.testing.assert_allclose(
        hud_sim.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_000.0, 2_000.0],
        atol=0.01,
    )
    assert list(hud_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    del hud_sim

    # 6 (Round-17 P2 #5). AZ alternate parameter-backed adds list and nested additive wrapper both preserve interest exclusion.
    class ParamBackedAddsReform(Reform):
        def apply(self):
            def modify_params(params):
                alt_param = Parameter(
                    "custom_az_unearned",
                    data={
                        "values": {
                            f"{YEAR}-01-01": [
                                "taxable_private_pension_income",
                                "custom_az_investment_income",
                            ]
                        }
                    },
                )
                if (
                    "custom_az_unearned"
                    not in params.gov.ssa.ssi.income.sources.children
                ):
                    params.gov.ssa.ssi.income.sources.add_child(
                        "custom_az_unearned", alt_param
                    )
                return params

            self.modify_parameters(modify_params)

            class custom_az_investment_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "Custom AZ investment income"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = "gov.ssa.ssi.income.sources.custom_az_unearned"

            if self.get_variable("custom_az_investment_income") is None:
                self.add_variable(custom_az_investment_income)
            else:
                self.update_variable(custom_az_investment_income)
            self.update_variable(ssi_unearned_income)

    az_param_list = _batch4_sim(
        reform=ParamBackedAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_param_list.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(az_param_list.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_param_list

    # 7 (Round-18 P2 #3a). Overriding nested wrapper to 0 must not deduct unincluded interest ($36k pension -> $3,000 fails).
    az_override_wrapper = _batch4_sim(
        reform=ParamBackedAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                    "custom_az_investment_income": {YEAR: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_override_wrapper.calculate(
            "medicaid_ltss_individual_countable_income", PERIOD
        )[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        az_override_wrapper.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del az_override_wrapper

    # 8 (Round-18 P2 #3b). Shared TaxUnit wrapper projects group-summed interest onto applicant ($35,760 pension + $1,200 spouse interest -> $2,980 passes).
    from policyengine_us.entities import TaxUnit

    class TaxUnitWrapperReform(Reform):
        def apply(self):
            class custom_tu_investment_income(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "Custom tax-unit investment income"
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "custom_tu_investment_income"]

            if self.get_variable("custom_tu_investment_income") is None:
                self.add_variable(custom_tu_investment_income)
            else:
                self.update_variable(custom_tu_investment_income)
            self.update_variable(ssi_unearned_income)

    az_tu_sim = _batch4_sim(
        reform=TaxUnitWrapperReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                },
                "b": {
                    "taxable_interest_income": {YEAR: 1_200},
                },
            },
            "tax_units": {"tu": {"members": ["a", "b"]}},
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_tu_sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(az_tu_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_tu_sim

    # 9 (Round-18 P2 #4). Retiring legacy gov.ssa.ssi.income.sources.unearned with alternate custom_az_unearned works for annual income without ParameterNotFoundError.
    class RetireLegacyUnearnedParamAnnualReform(Reform):
        def apply(self):
            def modify_params(params):
                alt_param = Parameter(
                    "custom_az_unearned_only",
                    data={
                        "values": {
                            f"{YEAR}-01-01": [
                                "taxable_private_pension_income",
                                "taxable_interest_income",
                            ]
                        }
                    },
                )
                if (
                    "custom_az_unearned_only"
                    not in params.gov.ssa.ssi.income.sources.children
                ):
                    params.gov.ssa.ssi.income.sources.add_child(
                        "custom_az_unearned_only", alt_param
                    )
                params.gov.ssa.ssi.income.sources.children.pop("unearned", None)
                return params

            self.modify_parameters(modify_params)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = "gov.ssa.ssi.income.sources.custom_az_unearned_only"

            self.update_variable(ssi_unearned_income)

    az_retired_annual = _batch4_sim(
        reform=RetireLegacyUnearnedParamAnnualReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_retired_annual.calculate(
            "medicaid_ltss_individual_countable_income", PERIOD
        )[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(
        az_retired_annual.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_batch4_round19_az_reform_regressions():
    """Guard Round-19 AZ nested-adds traversal, per-person alias, and Core-matched defined_for (P2 #3, #4, #5)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.entities import TaxUnit
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Person, Variable

    # 1 (P2 #3). Two wrappers both adding interest_income with complementary defined_for masks both pass at $2,980.
    class TwoInterestWrappersReform(Reform):
        def apply(self):
            class az_wrap_flag_a(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_YEAR
                label = "AZ wrapper A flag"
                default_value = False

            class az_wrap_flag_b(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_YEAR
                label = "AZ wrapper B flag"
                default_value = False

            class az_int_wrap_a(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ interest wrapper A"
                defined_for = "az_wrap_flag_a"
                adds = ["interest_income"]

            class az_int_wrap_b(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ interest wrapper B"
                defined_for = "az_wrap_flag_b"
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "az_int_wrap_a",
                    "az_int_wrap_b",
                ]

            for cls in (az_wrap_flag_a, az_wrap_flag_b, az_int_wrap_a, az_int_wrap_b):
                if self.get_variable(cls.__name__) is None:
                    self.add_variable(cls)
                else:
                    self.update_variable(cls)
            self.update_variable(ssi_unearned_income)

    sim_two = _batch4_sim(
        reform=TwoInterestWrappersReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                    "az_wrap_flag_a": {YEAR: True},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                    "az_wrap_flag_b": {YEAR: True},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    np.testing.assert_allclose(
        sim_two.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_980.0, 2_980.0],
        atol=0.01,
    )
    assert list(sim_two.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    del sim_two

    # 2 (P2 #4). Per-person alias selection: wrapper A adds interest_income, wrapper B adds taxable_interest_income -> both $2,980 pass.
    class PerPersonAliasReform(Reform):
        def apply(self):
            class az_alias_flag_a(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_YEAR
                label = "AZ alias flag A"
                default_value = False

            class az_alias_flag_b(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_YEAR
                label = "AZ alias flag B"
                default_value = False

            class az_alias_wrap_a(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ alias wrapper A"
                defined_for = "az_alias_flag_a"
                adds = ["interest_income"]

            class az_alias_wrap_b(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ alias wrapper B"
                defined_for = "az_alias_flag_b"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "az_alias_wrap_a",
                    "az_alias_wrap_b",
                ]

            for cls in (
                az_alias_flag_a,
                az_alias_flag_b,
                az_alias_wrap_a,
                az_alias_wrap_b,
            ):
                if self.get_variable(cls.__name__) is None:
                    self.add_variable(cls)
                else:
                    self.update_variable(cls)
            self.update_variable(ssi_unearned_income)

    sim_alias = _batch4_sim(
        reform=PerPersonAliasReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                    "az_alias_flag_a": {YEAR: True},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                    "az_alias_flag_b": {YEAR: True},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    np.testing.assert_allclose(
        sim_alias.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_980.0, 2_980.0],
        atol=0.01,
    )
    assert list(sim_alias.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    del sim_alias

    # 3 (P2 #5a). Negative numeric defined_for (-$1) evaluates False per Core > 0 -> $3,000 fails.
    class NegativeDefinedForReform(Reform):
        def apply(self):
            class az_neg_df_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ negative defined_for wrapper"
                defined_for = "self_employment_income"
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_neg_df_wrap"]

            if self.get_variable("az_neg_df_wrap") is None:
                self.add_variable(az_neg_df_wrap)
            else:
                self.update_variable(az_neg_df_wrap)
            self.update_variable(ssi_unearned_income)

    sim_neg = _batch4_sim(
        reform=NegativeDefinedForReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                    "self_employment_income": {YEAR: -1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_neg.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_neg.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_neg

    # 4 (P2 #5b). TaxUnit wrapper with defined_for="is_tax_unit_head" active when other member is head -> $2,980 passes.
    class TaxUnitHeadDefinedForReform(Reform):
        def apply(self):
            class az_tu_head_wrap(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "AZ TaxUnit head wrapper"
                defined_for = "is_tax_unit_head"
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_tu_head_wrap"]

            if self.get_variable("az_tu_head_wrap") is None:
                self.add_variable(az_tu_head_wrap)
            else:
                self.update_variable(az_tu_head_wrap)
            self.update_variable(ssi_unearned_income)

    sim_tu_head = _batch4_sim(
        reform=TaxUnitHeadDefinedForReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "is_tax_unit_head": {YEAR: False},
                },
                "b": {
                    "taxable_interest_income": {YEAR: 1_200},
                    "is_tax_unit_head": {YEAR: True},
                },
            },
            "tax_units": {"tu": {"members": ["a", "b"]}},
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_tu_head.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_tu_head.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_tu_head

    # 5 (Round-20 P2 #5). Monthly reform wrapper active only in January deducts 1/12 ($20/mo), not $240/mo.
    from policyengine_us.model_api import MONTH as PE_MONTH

    class MonthlyJanInterestWrapperReform(Reform):
        def apply(self):
            class is_jan_flag(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "January active flag"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), period.start.month == 1, dtype=bool
                    )

            class az_jan_interest_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "AZ January-only interest wrapper"
                defined_for = "is_jan_flag"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_jan_interest_wrap"]

            for v in (is_jan_flag, az_jan_interest_wrap):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_jan = _batch4_sim(
        reform=MonthlyJanInterestWrapperReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 2_880},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_jan.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_jan.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_jan

    # 6 (Round-20 P1 #7). Unrelated AZ household's Feb 2027 timing flag must not overwrite NM Dec 2026 CSRA ($162,660).
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    nm_iso_sit = {
        "people": {
            "nm_p": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {
                    "2026-12": "INSTITUTIONAL",
                    "2027-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-12": 1,
                    "2027-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-12": True,
                    "2027-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-12": True,
                    "2027-03": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-12": 400_000,
                    "2027-03": 400_000,
                },
                "medicaid_ltss_individual_countable_resources": {
                    "2026-12": 2_000,
                    "2027-03": 165_000,
                },
                "medicaid_ltss_csra_resources_awaiting_transfer": {"2027-03": 165_000},
            },
            "az_other": {
                "is_ssi_aged_blind_disabled": {"2027": True},
                "medicaid_ltss_setting": {"2027-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2027-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2027-02": 1},
                "medicaid_ltss_has_community_spouse": {"2027-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2027-02": False
                },
            },
        },
        "marital_units": {
            "m_nm": {"members": ["nm_p"]},
            "m_az": {"members": ["az_other"]},
        },
        "households": {
            "h_nm": {"members": ["nm_p"], "state_code": {"2026": "NM", "2027": "NM"}},
            "h_az": {"members": ["az_other"], "state_code": {"2027": "AZ"}},
        },
    }
    for sim_nm_iso in (
        _batch4_sim(situation=nm_iso_sit),
        SimulationBuilder().build_from_entities(system, nm_iso_sit),
    ):
        assert float(
            sim_nm_iso.calculate("medicaid_ltss_csra", "2027-03")[0]
        ) == pytest.approx(162_671.12, abs=0.01)
        assert not bool(
            sim_nm_iso.calculate("medicaid_ltss_csra_resource_eligible", "2027-03")[0]
        )

    # 7 (Round-21 P2 #5). Nested January-only monthly reform wrappers intersect active months (1/12 = $20/mo, not 1/144).
    class NestedMonthlyJanInterestWrapperReform(Reform):
        def apply(self):
            class is_jan_outer(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Outer January flag"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), period.start.month == 1, dtype=bool
                    )

            class is_jan_inner(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Inner January flag"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), period.start.month == 1, dtype=bool
                    )

            class az_inner_jan_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Inner January interest wrapper"
                defined_for = "is_jan_inner"
                adds = ["taxable_interest_income"]

            class az_outer_jan_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Outer January interest wrapper"
                defined_for = "is_jan_outer"
                adds = ["az_inner_jan_wrap"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_outer_jan_wrap"]

            for v in (
                is_jan_outer,
                is_jan_inner,
                az_inner_jan_wrap,
                az_outer_jan_wrap,
            ):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_nested_jan = _batch4_sim(
        reform=NestedMonthlyJanInterestWrapperReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_784},
                    "taxable_interest_income": {YEAR: 2_880},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_nested_jan.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=0.01)
    assert bool(sim_nested_jan.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_nested_jan

    # 8 (Round-21 P1 #7). NM CSRA preservation across named branch, axes expansion,
    # and SimulationBuilder with unrelated earlier AZ timing flag.
    nm_branch_base = _batch4_sim(
        situation={
            "people": {
                "nm_p": {
                    "age": {"2026": 75, "2027": 76},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2027-03": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-03": 400_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["nm_p"]}},
            "households": {
                "h": {"members": ["nm_p"], "state_fips": {"2026": 35, "2027": 35}}
            },
        }
    )
    nm_branch = nm_branch_base.get_branch("nm_dec_init")
    del nm_branch_base
    nm_branch.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True]
    )
    assert float(
        nm_branch.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(162_671.12, abs=0.01)
    del nm_branch

    nm_axes_sit = {
        "people": {
            "nm_p": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {
                    "2026-12": "INSTITUTIONAL",
                    "2027-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-12": 1,
                    "2027-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-12": True,
                    "2027-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-12": True,
                    "2027-03": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-12": 400_000,
                    "2027-03": 400_000,
                },
            }
        },
        "marital_units": {"m": {"members": ["nm_p"]}},
        "households": {
            "h": {"members": ["nm_p"], "state_code": {"2026": "NM", "2027": "NM"}}
        },
        "axes": [[{"name": "age", "min": 70, "max": 72, "count": 3, "period": "2027"}]],
    }
    sim_axes = _batch4_sim(situation=nm_axes_sit)
    np.testing.assert_allclose(
        sim_axes.calculate("medicaid_ltss_csra", "2027-03"),
        [162_671.12, 162_671.12, 162_671.12],
        atol=0.01,
    )
    del sim_axes

    nm_sb_jan2027_sit = {
        "people": {
            "nm_p": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {
                    "2026-12": "INSTITUTIONAL",
                    "2027-01": "INSTITUTIONAL",
                    "2027-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-12": "NONE",
                    "2027-01": "NONE",
                    "2027-03": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-12": 1,
                    "2027-01": 1,
                    "2027-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-12": True,
                    "2027-01": True,
                    "2027-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2027-01": True,
                    "2027-03": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-12": 400_000,
                    "2027-01": 400_000,
                    "2027-03": 400_000,
                },
            },
            "az_other": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-12": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-12": 1},
                "medicaid_ltss_has_community_spouse": {"2026-12": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-12": False,
                },
            },
        },
        "marital_units": {
            "m_nm": {"members": ["nm_p"]},
            "m_az": {"members": ["az_other"]},
        },
        "households": {
            "h_nm": {"members": ["nm_p"], "state_code": {"2026": "NM", "2027": "NM"}},
            "h_az": {
                "members": ["az_other"],
                "state_code": {"2026": "AZ", "2027": "AZ"},
            },
        },
    }
    for sim_nm_2027 in (
        _batch4_sim(situation=nm_sb_jan2027_sit),
        SimulationBuilder().build_from_entities(system, nm_sb_jan2027_sit),
    ):
        assert float(
            sim_nm_2027.calculate("medicaid_ltss_csra", "2027-03")[0]
        ) == pytest.approx(168_751.25, abs=0.01)


def test_batch4_round22_regressions():
    """Guard all 6 Batch 4 Round-22 findings (nested branch, timing axes, cache invalidation, AZ wrappers)."""
    from policyengine_core.periods import MONTH as PE_MONTH, YEAR as PE_YEAR
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person, TaxUnit

    # 1a, 1c (Round-22 P1 #1a/#1c): Cache invalidation when adding absent Dec 2026
    # determination on a branch + nested child branch inheriting parent branch's Dec 2026 True.
    nm_base = _batch4_sim(
        situation={
            "people": {
                "nm_p": {
                    "age": {"2026": 75, "2027": 76},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2027-03": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-03": 400_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["nm_p"]}},
            "households": {
                "h": {"members": ["nm_p"], "state_fips": {"2026": 35, "2027": 35}}
            },
        }
    )
    # Warm the cache first BEFORE setting absent 2026-12 on branch.
    assert float(
        nm_base.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(168_751.25, abs=0.01)
    b_parent = nm_base.get_branch("parent_dec")
    del nm_base
    assert float(
        b_parent.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(168_751.25, abs=0.01)
    b_parent.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True]
    )
    assert float(
        b_parent.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(162_671.12, abs=0.01)
    # Nested child branch inherits parent branch's 2026-12=True determination.
    b_child = b_parent.get_branch("child_inherits_dec")
    del b_parent
    assert float(
        b_child.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(162_671.12, abs=0.01)
    del b_child

    # 1b (Round-22 P1 #1b): Axes sweeping Dec 2026 timing flag from False -> True.
    nm_timing_axes_sit = {
        "people": {
            "nm_p": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {
                    "2026-12": "INSTITUTIONAL",
                    "2027-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-12": 1,
                    "2027-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-12": True,
                    "2027-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-12": False,
                    "2027-03": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-12": 400_000,
                    "2027-03": 400_000,
                },
            }
        },
        "marital_units": {"m": {"members": ["nm_p"]}},
        "households": {
            "h": {"members": ["nm_p"], "state_code": {"2026": "NM", "2027": "NM"}}
        },
        "axes": [
            [
                {
                    "name": "medicaid_ltss_is_initial_eligibility_determination",
                    "min": 0,
                    "max": 1,
                    "count": 2,
                    "period": "2026-12",
                }
            ]
        ],
    }
    sim_timing_axes = _batch4_sim(situation=nm_timing_axes_sit)
    np.testing.assert_allclose(
        sim_timing_axes.calculate("medicaid_ltss_csra", "2027-03"),
        [168_751.25, 162_671.12],
        atol=0.01,
    )
    del sim_timing_axes

    # 2 (Round-22 P2 #2): AZ inner January wrapper set directly to 0 at 2026-01
    # must NOT subtract taxable_interest_income ($3,000 stays ineligible).
    class AzJanDirectInputReform(Reform):
        def apply(self):
            class az_inner_jan_direct(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Inner January interest wrapper"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_inner_jan_direct"]

            if self.get_variable("az_inner_jan_direct") is None:
                self.add_variable(az_inner_jan_direct)
            else:
                self.update_variable(az_inner_jan_direct)
            self.update_variable(ssi_unearned_income)

    sim_az_direct = _batch4_sim(
        reform=AzJanDirectInputReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 2_880},
                    "az_inner_jan_direct": {"2026-01": 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_direct.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        sim_az_direct.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_az_direct

    # 3 (Round-22 P2 #3): AZ January interest_income wrapper + July
    # taxable_interest_income wrapper must exclude BOTH paths ($2,982 eligible).
    class AzDualInterestPathsReform(Reform):
        def apply(self):
            class is_jan_p(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "January mask"

                def formula(person, period, parameters):
                    return np.full(person.count, period.start.month == 1, dtype=bool)

            class is_jul_p(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "July mask"

                def formula(person, period, parameters):
                    return np.full(person.count, period.start.month == 7, dtype=bool)

            class az_jan_int_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Jan interest_income wrapper"
                defined_for = "is_jan_p"
                adds = ["interest_income"]

            class az_jul_taxint_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Jul taxable_interest_income wrapper"
                defined_for = "is_jul_p"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "az_jan_int_wrap",
                    "az_jul_taxint_wrap",
                ]

            for v in (is_jan_p, is_jul_p, az_jan_int_wrap, az_jul_taxint_wrap):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_az_dual = _batch4_sim(
        reform=AzDualInterestPathsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_784},
                    "taxable_interest_income": {YEAR: 1_200},
                    "tax_exempt_interest_income": {YEAR: 1_200},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_dual.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=0.01)
    assert bool(sim_az_dual.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_dual

    # 4 (Round-22 P2 #4): AZ TaxUnit wrapper summing a head-only Person wrapper
    # must evaluate person-level defined_for BEFORE TaxUnit.sum() (non-head $2,980 passes).
    class AzTaxUnitHeadOnlyWrapReform(Reform):
        def apply(self):
            class az_head_int_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "Head-only interest wrapper"
                defined_for = "is_tax_unit_head"
                adds = ["taxable_interest_income"]

            class az_tu_int_wrap(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "TaxUnit interest wrapper"
                adds = ["az_head_int_wrap"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_tu_int_wrap"]

            for v in (az_head_int_wrap, az_tu_int_wrap):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_az_tu = _batch4_sim(
        reform=AzTaxUnitHeadOnlyWrapReform,
        situation={
            "people": {
                "head": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 0},
                    "taxable_interest_income": {YEAR: 1_200},
                },
                "spouse": {
                    "age": {YEAR: 74},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 0},
                },
            },
            "marital_units": {"m": {"members": ["head", "spouse"]}},
            "tax_units": {"tu": {"members": ["head", "spouse"]}},
            "households": {
                "h": {"members": ["head", "spouse"], "state_code": {YEAR: "AZ"}}
            },
        },
    )
    assert float(
        sim_az_tu.calculate("medicaid_ltss_individual_countable_income", PERIOD)[1]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_az_tu.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])


def test_batch4_round23_regressions():
    """Guard all 3 Batch 4 Round-23 findings (2-person Dec axis sweeps, warm-branch same-value write, AZ Household->TaxUnit wrapper non-double-count)."""
    from policyengine_core.periods import YEAR as PE_YEAR
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Household, Person, TaxUnit

    def _two_nm_people(p2_has_dec=True):
        p1 = {
            "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
            "medicaid_ltss_setting": {
                "2026-12": "INSTITUTIONAL",
                "2027-03": "INSTITUTIONAL",
            },
            "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-12": 1,
                "2027-03": 1,
            },
            "medicaid_ltss_has_community_spouse": {"2026-12": True, "2027-03": True},
            "medicaid_ltss_is_initial_eligibility_determination": {"2027-03": False},
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                "2026-12": 400_000,
                "2027-03": 400_000,
            },
        }
        p2 = {
            **p1,
            "medicaid_ltss_is_initial_eligibility_determination": (
                {"2026-12": False, "2027-03": False}
                if p2_has_dec
                else {"2027-03": False}
            ),
        }
        return {
            "people": {"p1": p1, "p2": p2},
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h": {
                    "members": ["p1", "p2"],
                    "state_code": {"2026": "NM", "2027": "NM"},
                }
            },
        }

    # 1a (Round-23 P1). Two-person Dec axis sweep where only p2 has a Dec input:
    # p1 swept [0, 1] -> [$168,780, $168,780, $162,660, $168,780].
    sit_axis_p2 = _two_nm_people(p2_has_dec=True)
    sit_axis_p2["axes"] = [
        [
            {
                "name": "medicaid_ltss_is_initial_eligibility_determination",
                "min": 0,
                "max": 1,
                "count": 2,
                "period": "2026-12",
                "index": 0,
            }
        ]
    ]
    np.testing.assert_allclose(
        _batch4_sim(situation=sit_axis_p2).calculate("medicaid_ltss_csra", "2027-03"),
        [168_751.25, 168_751.25, 162_671.12, 168_751.25],
        atol=0.01,
    )

    # 1b (Round-23 P1). Two-person Dec axis sweep where NEITHER person has a Dec input:
    # unswept p2's padded True must NOT become a 2026 determination.
    sit_axis_neither = _two_nm_people(p2_has_dec=False)
    sit_axis_neither["axes"] = sit_axis_p2["axes"]
    np.testing.assert_allclose(
        _batch4_sim(situation=sit_axis_neither).calculate(
            "medicaid_ltss_csra", "2027-03"
        ),
        [168_751.25, 168_751.25, 162_671.12, 168_751.25],
        atol=0.01,
    )

    # 1c (Round-23 P1). Warm branch writing [True, False] (same inherited values as parent)
    # must immediately invalidate cached $168,780 -> [$162,660, $168,780] and stay consistent
    # after drop_computed_arrays().
    sim_warm = _batch4_sim(situation=_two_nm_people(p2_has_dec=True))
    np.testing.assert_allclose(
        sim_warm.calculate("medicaid_ltss_csra", "2027-03"),
        [168_751.25, 168_751.25],
        atol=0.01,
    )
    b_warm = sim_warm.get_branch("explicit_same_vals")
    np.testing.assert_allclose(
        b_warm.calculate("medicaid_ltss_csra", "2027-03"),
        [168_751.25, 168_751.25],
        atol=0.01,
    )
    b_warm.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True, False]
    )
    np.testing.assert_allclose(
        b_warm.calculate("medicaid_ltss_csra", "2027-03"),
        [162_671.12, 168_751.25],
        atol=0.01,
    )
    b_warm.drop_computed_arrays()
    np.testing.assert_allclose(
        b_warm.calculate("medicaid_ltss_csra", "2027-03"),
        [162_671.12, 168_751.25],
        atol=0.01,
    )

    # 2 (Round-23 P2 #1). AZ Household wrapper over TaxUnit wrapper carrying $1,200
    # annual interest in a 2-person household must NOT double-count ($3,000 stays ineligible).
    class AzHouseholdOverTaxUnitReform(Reform):
        def apply(self):
            class az_tu_wrap_r23(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "TaxUnit interest wrapper"
                adds = ["taxable_interest_income"]

            class az_hh_wrap_r23(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "Household interest wrapper"
                adds = ["az_tu_wrap_r23"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_hh_wrap_r23"]

            for v in (az_tu_wrap_r23, az_hh_wrap_r23):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_az_hh = _batch4_sim(
        reform=AzHouseholdOverTaxUnitReform,
        situation={
            "people": {
                "head": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 0},
                    "taxable_interest_income": {YEAR: 1_200},
                },
                "spouse": {
                    "age": {YEAR: 74},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 0},
                },
            },
            "marital_units": {"m": {"members": ["head", "spouse"]}},
            "tax_units": {"tu": {"members": ["head", "spouse"]}},
            "households": {
                "h": {"members": ["head", "spouse"], "state_code": {YEAR: "AZ"}}
            },
        },
    )
    assert float(
        sim_az_hh.calculate("medicaid_ltss_individual_countable_income", PERIOD)[1]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_az_hh.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])


def test_batch4_round24_regressions():
    """Guard all 4 Batch 4 Round-24 findings:
    1. P1: parent post-fork set_input on medicaid_ltss_is_initial_eligibility_determination
       must not mutate an existing child branch's write history after drop_computed_arrays().
    2. P2 #1: NM tuple axes preserve determination markers for swept and unswept people.
    3. P2 #2: AZ TaxUnit -> Person -> Household wrapper chain resets cur_ent at Person
       so household aggregation excludes full $200/mo ($2,980 -> True).
    4. P2 #3: TN Case 44 + 1c ($132,000.02 + $2,000.02 > $134,000.03) and TN/TX
       $132,000.19 vs $132,000.18 limit both fail closed."""
    from policyengine_core.reforms import Reform
    from policyengine_us.entities import Household, Person, TaxUnit
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Variable

    # 1. Parent post-fork set_input must not leak into existing child branch.
    sim_nm = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {2026: 75, 2027: 76},
                    "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2027-01": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-01": 400_000,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-12": 2_000,
                        "2027-01": 2_000,
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2026-12": 168_751.25,
                        "2027-01": 168_751.25,
                    },
                },
                "b": {
                    "age": {2026: 75, 2027: 76},
                    "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-12": False,
                        "2027-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-01": 400_000,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-12": 2_000,
                        "2027-01": 2_000,
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2026-12": 162_671.12,
                        "2027-01": 162_671.12,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {2026: "NM", 2027: "NM"}},
                "h2": {"members": ["b"], "state_code": {2026: "NM", 2027: "NM"}},
            },
        }
    )
    sim_nm.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-03", [False, False]
    )
    child_nm = sim_nm.get_branch("child_nm_iso")
    assert float(
        child_nm.calculate("medicaid_ltss_csra", "2027-01")[0]
    ) == pytest.approx(168_751.25, abs=0.01)
    assert bool(
        child_nm.calculate("medicaid_ltss_csra_resource_eligible", "2027-01")[0]
    )
    sim_nm.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True, False]
    )
    child_nm.drop_computed_arrays()
    assert float(
        child_nm.calculate("medicaid_ltss_csra", "2027-01")[0]
    ) == pytest.approx(168_751.25, abs=0.01)
    assert bool(
        child_nm.calculate("medicaid_ltss_csra_resource_eligible", "2027-01")[0]
    )

    # 2. NM tuple axes preserve determination markers.
    for b_has_dec in (True, False):
        b_init = (
            {"2026-12": False, "2027-01": False} if b_has_dec else {"2027-01": False}
        )
        sim_tup = _batch4_sim(
            situation={
                "people": {
                    "a": {
                        "age": {2026: 75, 2027: 76},
                        "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                        "medicaid_ltss_setting": {
                            "2026-12": "INSTITUTIONAL",
                            "2027-01": "INSTITUTIONAL",
                        },
                        "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-12": 1,
                            "2027-01": 1,
                        },
                        "medicaid_ltss_has_community_spouse": {
                            "2026-12": True,
                            "2027-01": True,
                        },
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            "2027-01": False
                        },
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            "2026-12": 400_000,
                            "2027-01": 400_000,
                        },
                    },
                    "b": {
                        "age": {2026: 75, 2027: 76},
                        "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                        "medicaid_ltss_setting": {
                            "2026-12": "INSTITUTIONAL",
                            "2027-01": "INSTITUTIONAL",
                        },
                        "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-12": 1,
                            "2027-01": 1,
                        },
                        "medicaid_ltss_has_community_spouse": {
                            "2026-12": True,
                            "2027-01": True,
                        },
                        "medicaid_ltss_is_initial_eligibility_determination": b_init,
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            "2026-12": 400_000,
                            "2027-01": 400_000,
                        },
                    },
                },
                "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
                "households": {
                    "h1": {"members": ["a"], "state_code": {2026: "NM", 2027: "NM"}},
                    "h2": {"members": ["b"], "state_code": {2026: "NM", 2027: "NM"}},
                },
                "axes": (
                    (
                        {
                            "name": "medicaid_ltss_is_initial_eligibility_determination",
                            "min": 0,
                            "max": 1,
                            "count": 2,
                            "period": "2026-12",
                            "index": 0,
                        },
                    ),
                ),
            }
        )
        csra_2027 = sim_tup.calculate("medicaid_ltss_csra", "2027-01")
        # Axis point 1 has a=True in Dec 2026 -> $162,660 persists in Jan 2027;
        # b never had Dec True -> $168,780 in Jan 2027.
        assert float(csra_2027[2]) == pytest.approx(162_671.12, abs=0.01)
        assert float(csra_2027[3]) == pytest.approx(168_751.25, abs=0.01)

    # 3. AZ TaxUnit -> Person -> Household chain excludes full $200/mo -> $2,980 passes.
    class AzTuPersonHhReform(Reform):
        def apply(self):
            class az_tu_r24(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "AZ TU interest R24"
                adds = ["taxable_interest_income"]

            class az_person_r24(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ person wrapper over TU R24"
                adds = ["az_tu_r24"]

            class az_hh_r24(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "AZ HH wrapper over person R24"
                adds = ["az_person_r24"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_hh_r24"]

            for v in (az_tu_r24, az_person_r24, az_hh_r24):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_tph = _batch4_sim(
        reform=AzTuPersonHhReform,
        situation={
            "people": {
                "head": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 0},
                    "taxable_interest_income": {YEAR: 1_200},
                },
                "spouse": {
                    "age": {YEAR: 74},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 0},
                },
            },
            "marital_units": {"m": {"members": ["head", "spouse"]}},
            "tax_units": {"tu": {"members": ["head", "spouse"]}},
            "households": {
                "h": {"members": ["head", "spouse"], "state_code": {YEAR: "AZ"}}
            },
        },
    )
    assert float(
        sim_tph.calculate("medicaid_ltss_individual_countable_income", PERIOD)[1]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_tph.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # 4. Above-limit float32 boundaries fail closed in TN and TX.
    sim_res = _batch4_sim(
        situation={
            "people": {
                "tn_case44_plus_1c_fails": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 264_000.06
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 132_000.02},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 2_000.02
                    },
                },
                "tn_132000_19_fails": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 260_000.36
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 132_000.19},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                },
                "tx_132000_19_fails": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 260_000.36
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 132_000.19},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                },
            },
            "marital_units": {
                "m1": {"members": ["tn_case44_plus_1c_fails"]},
                "m2": {"members": ["tn_132000_19_fails"]},
                "m3": {"members": ["tx_132000_19_fails"]},
            },
            "households": {
                "h_tn": {
                    "members": ["tn_case44_plus_1c_fails", "tn_132000_19_fails"],
                    "state_code": {YEAR: "TN"},
                },
                "h_tx": {
                    "members": ["tx_132000_19_fails"],
                    "state_code": {YEAR: "TX"},
                },
            },
        }
    )
    assert list(sim_res.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        False,
        False,
        False,
    ]


def test_batch4_round25_regressions():
    """Guard non-YAML Batch 4 Round-25 findings: NumPy axis index, dump/restore branch determinations, AZ defined_for + TaxUnit precision, and set_input exact-cent residuals."""
    import tempfile
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )
    from policyengine_us.entities import Person, TaxUnit
    from policyengine_us.model_api import YEAR as PE_YEAR, Variable

    # 1. NumPy integer axis index (np.int64(0)) preserves NM determination markers.
    for second_has_dec in (True, False):
        p2 = {
            "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
            "medicaid_ltss_setting": {
                "2026-12": "INSTITUTIONAL",
                "2027-01": "INSTITUTIONAL",
            },
            "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-12": 1,
                "2027-01": 1,
            },
            "medicaid_ltss_has_community_spouse": {
                "2026-12": True,
                "2027-01": True,
            },
            "medicaid_ltss_is_initial_eligibility_determination": (
                {"2026-12": True, "2027-01": False}
                if second_has_dec
                else {"2027-01": False}
            ),
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                "2026-12": 400_000,
                "2027-01": 400_000,
            },
        }
        sit_np_ax = {
            "people": {
                "swept_nm": {
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-12": False,
                        "2027-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-01": 400_000,
                    },
                },
                "other_nm": p2,
            },
            "marital_units": {
                "m1": {"members": ["swept_nm"]},
                "m2": {"members": ["other_nm"]},
            },
            "households": {
                "h1": {
                    "members": ["swept_nm"],
                    "state_code": {"2026": "NM", "2027": "NM"},
                },
                "h2": {
                    "members": ["other_nm"],
                    "state_code": {"2026": "NM", "2027": "NM"},
                },
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_initial_eligibility_determination",
                        "period": "2026-12",
                        "index": np.int64(0),
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
        sb_np = SimulationBuilder().build_from_entities(system, sit_np_ax)
        csra_2027 = sb_np.calculate("medicaid_ltss_csra", "2027-01")
        # Axes expands [swept(False), other, swept(True), other] -> index 2 is swept(True) = $162,660.
        assert float(csra_2027[2]) == pytest.approx(162_671.12, abs=0.01)
        expected_other = 162_671.12 if second_has_dec else 168_751.25
        assert float(csra_2027[1]) == pytest.approx(expected_other, abs=0.01)
        assert float(csra_2027[3]) == pytest.approx(expected_other, abs=0.01)

    # 2. Core dump_simulation / restore_simulation preserves explicit branch determinations.
    base_branch_sim = _batch4_sim(
        situation={
            "people": {
                "nm_p": {
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2027-01": False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-01": 400_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["nm_p"]}},
            "households": {
                "h": {"members": ["nm_p"], "state_fips": {"2026": 35, "2027": 35}}
            },
        }
    )
    assert float(
        base_branch_sim.calculate("medicaid_ltss_csra", "2027-01")[0]
    ) == pytest.approx(168_751.25, abs=0.01)
    branch_sim = base_branch_sim.get_branch("explicit_dec")
    branch_sim.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True]
    )
    assert float(
        branch_sim.calculate("medicaid_ltss_csra", "2027-01")[0]
    ) == pytest.approx(162_671.12, abs=0.01)
    with tempfile.TemporaryDirectory() as dump_dir:
        branch_sim.drop_computed_arrays()
        dump_simulation(branch_sim, dump_dir)
        restored = restore_simulation(dump_dir, branch_sim.tax_benefit_system)
        assert float(
            restored.calculate("medicaid_ltss_csra", "2027-01")[0]
        ) == pytest.approx(162_671.12, abs=0.01)

    # 3. AZ top-level ssi_unearned_income reform with defined_for + adds still excludes interest ($2,980 passes).
    class AzDefinedForSsiReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                defined_for = "is_tax_unit_head"
                adds = ["taxable_private_pension_income", "taxable_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_az_df = _batch4_sim(
        reform=AzDefinedForSsiReform,
        situation={
            "people": {
                "head": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["head"]}},
            "tax_units": {"tu": {"members": ["head"]}},
            "households": {"h": {"members": ["head"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_df.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_az_df.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4. AZ TaxUnit wrapper over $66,000.02 + $66,000 interest uses identical float64 precision -> $2,982.00 passes.
    class AzTuPrecisionReform(Reform):
        def apply(self):
            class az_tu_int_prec(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "AZ TU interest precision"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_tu_int_prec"]

            if self.get_variable("az_tu_int_prec") is None:
                self.add_variable(az_tu_int_prec)
            else:
                self.update_variable(az_tu_int_prec)
            self.update_variable(ssi_unearned_income)

    sim_az_prec = _batch4_sim(
        reform=AzTuPrecisionReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_784},
                    "taxable_interest_income": {YEAR: 66_000.02},
                },
                "b": {
                    "age": {YEAR: 70},
                    "taxable_interest_income": {YEAR: 66_000.00},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "tax_units": {"tu": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_prec.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=0.0005)
    assert bool(sim_az_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 5. Direct set_input preserves exact-cent residuals for $752,000.01 home equity and $2,000.99 + $162,659.01.
    sim_set = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 400_000
                    },
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    sim_set.set_input("medicaid_ltss_home_market_value", PERIOD, [752_000.01])
    assert not bool(sim_set.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    sim_set.set_input(
        "medicaid_ltss_individual_countable_resources", PERIOD, [2_000.99]
    )
    sim_set.set_input(
        "medicaid_ltss_non_delaware_community_spouse_countable_resources",
        PERIOD,
        [162_659.01],
    )
    assert bool(sim_set.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])


def test_batch4_round26_regressions(tmp_path):
    """Batch 4 Round-26/27 non-YAML regressions: axis/flat/expression precision, direct Core branch dump/restore provenance, and AZ monthly reform with out-of-mask explicit override."""
    from policyengine_core.periods import MONTH as PE_MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.system import system

    # 1. Home-equity precision on AZ axis [752_000, 752_000.01], flat Core build_from_variables, and numeric string expression "752000 + 0.01" (nested and flat).
    sim_ax = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_home_market_value",
                        "min": 752_000,
                        "max": 752_000.01,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(sim_ax.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        False,
    ]
    del sim_ax

    for mv in (752_000.01, "752000 + 0.01"):
        sim_flat = SimulationBuilder().build_from_variables(
            system,
            {
                "state_code": {YEAR: "AZ"},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                "medicaid_ltss_home_market_value": {PERIOD: mv},
            },
        )
        assert not bool(
            sim_flat.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
        )

    sim_expr_nested = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                    "medicaid_ltss_home_market_value": {PERIOD: "752000 + 0.01"},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    assert not bool(
        sim_expr_nested.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )
    del sim_expr_nested

    # 2. Direct Core SimulationBuilder branch preserves determination provenance across dump + restore + cache clear.
    nm_branch_sit = {
        "people": {
            "p0": {
                "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-01": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                "medicaid_ltss_has_community_spouse": {"2026-01": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-01": False
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2025-12": 400_000
                },
            },
            "p1": {
                "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-01": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                "medicaid_ltss_has_community_spouse": {"2026-01": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2025-12": False,
                    "2026-01": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-01": 400_000
                },
            },
        },
        "marital_units": {
            "m0": {"members": ["p0"]},
            "m1": {"members": ["p1"]},
        },
        "households": {
            "h0": {"members": ["p0"], "state_code": {"2025": "NM", "2026": "NM"}},
            "h1": {"members": ["p1"], "state_code": {"2025": "NM", "2026": "NM"}},
        },
    }
    core_sim = SimulationBuilder().build_from_entities(system, nm_branch_sit)
    core_branch = core_sim.get_branch("b")
    core_branch.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2025-12", [True, False]
    )
    assert float(
        core_branch.calculate("medicaid_ltss_csra", "2026-01")[0]
    ) == pytest.approx(157_913.69, abs=0.01)
    dump_dir = tmp_path / "core_branch_dump"
    core_branch.drop_computed_arrays()
    dump_simulation(core_branch, str(dump_dir))
    del core_branch
    restored = restore_simulation(str(dump_dir), system)
    restored.delete_arrays("medicaid_ltss_csra")
    assert float(
        restored.calculate("medicaid_ltss_csra", "2026-01")[0]
    ) == pytest.approx(157_913.69, abs=0.01)

    # 3. AZ January-only monthly wrapper ($120 in Jan OR explicit $120 override directly on wrapper in Feb) + $35,760 annual pension = $2,990/mo -> False.
    class AzJanMonthlyPaymentReform(Reform):
        def apply(self):
            class is_jan_pay(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "January payment flag"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), period.start.month == 1, dtype=bool
                    )

            class az_monthly_unearned_pmt(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Monthly unearned payment"
                default_value = 0.0

            class az_jan_monthly_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "January-only monthly wrapper"
                defined_for = "is_jan_pay"
                adds = ["az_monthly_unearned_pmt"]

            class ssi_unearned_income(Variable):
                adds = ["taxable_private_pension_income", "az_jan_monthly_wrap"]

            for v_cls in (is_jan_pay, az_monthly_unearned_pmt, az_jan_monthly_wrap):
                if v_cls.__name__ in self.variables:
                    self.update_variable(v_cls)
                else:
                    self.add_variable(v_cls)
            self.update_variable(ssi_unearned_income)

    for extra_inputs in (
        {"az_monthly_unearned_pmt": {"2026-01": 120, "2026-02": 0}},
        {"az_jan_monthly_wrap": {"2026-02": 120}},
    ):
        sim_az_m = _batch4_sim(
            reform=AzJanMonthlyPaymentReform,
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 72},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: 35_760},
                        **extra_inputs,
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            },
        )
        assert float(
            sim_az_m.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(2_990.0, abs=0.01)
        assert not bool(
            sim_az_m.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )

    # 4 (R28 P2 #1): All-year-inactive defined_for wrapper still honors explicit $120 Feb override + $35,760 annual pension = $2,990/mo -> False.
    class AzInactiveMonthlyWrapperReform(Reform):
        def apply(self):
            class is_never_pay(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Always-false monthly flag"

                def formula(person, period, parameters):
                    return np.zeros(len(person("age", period)), dtype=bool)

            class az_inactive_monthly_pmt(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Inactive monthly payment"
                default_value = 0.0

            class az_inactive_monthly_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "All-year-inactive monthly wrapper"
                defined_for = "is_never_pay"
                adds = ["az_inactive_monthly_pmt"]

            class ssi_unearned_income(Variable):
                adds = ["taxable_private_pension_income", "az_inactive_monthly_wrap"]

            for v_cls in (
                is_never_pay,
                az_inactive_monthly_pmt,
                az_inactive_monthly_wrap,
            ):
                if v_cls.__name__ in self.variables:
                    self.update_variable(v_cls)
                else:
                    self.add_variable(v_cls)
            self.update_variable(ssi_unearned_income)

    sim_az_inactive = _batch4_sim(
        reform=AzInactiveMonthlyWrapperReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "az_inactive_monthly_wrap": {"2026-02": 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_inactive.calculate("medicaid_ltss_individual_countable_income", PERIOD)[
            0
        ]
    ) == pytest.approx(2_990.0, abs=0.01)
    assert not bool(
        sim_az_inactive.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_az_inactive

    # 5 (R29 P2 #1): All-year-inactive defined_for on excluded interest leaf still excludes direct $120 Feb interest override ($35,760 pension -> $2,980/mo -> True).
    class AzInactiveInterestReform(Reform):
        def apply(self):
            class is_never_int(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Always-false interest flag"

                def formula(person, period, parameters):
                    return np.zeros(len(person("age", period)), dtype=bool)

            class taxable_interest_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Monthly inactive taxable interest"
                defined_for = "is_never_int"
                default_value = 0.0

            class ssi_unearned_income(Variable):
                adds = ["taxable_private_pension_income", "taxable_interest_income"]

            if "is_never_int" in self.variables:
                self.update_variable(is_never_int)
            else:
                self.add_variable(is_never_int)
            self.update_variable(taxable_interest_income)
            self.update_variable(ssi_unearned_income)

    sim_az_int = _batch4_sim(
        reform=AzInactiveInterestReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {"2026-02": 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_az_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_int

    # 6 (R30 P2 #1): Direct monthly override on reformed monthly ssi_unearned_income ($35,760 pension + $3,100 Feb override -> $2,990/mo -> fails $2,982 cap).
    class AzMonthlySsiUnearnedReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                definition_period = PE_MONTH
                adds = ["taxable_private_pension_income"]

            self.update_variable(ssi_unearned_income)

    sim_az_mo_ov = _batch4_sim(
        reform=AzMonthlySsiUnearnedReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "ssi_unearned_income": {"2026-02": 3_100},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_mo_ov.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_990.0, abs=0.01)
    assert not bool(
        sim_az_mo_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_az_mo_ov

    # 7 (R30 P2 #2): Annual stock snapshot & declined CSRMA (2026) preserve 1-cent
    # precision without dividing residuals by 12:
    # 320_000.01 / 2 = 160_000.005; minus 150_000.01 declined = 9_999.995 cap;
    # 11_999.99 - 9_999.995 = 1_999.995 <= 2_000 (pass); 12_000.00 -> 2_000.005 (fail).
    sim_tn_ann = _batch4_sim(
        situation={
            "people": {
                "tn_pass": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        YEAR: 320_000.01
                    },
                    "tn_medicaid_ltss_declined_csrma": {YEAR: 150_000.01},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {YEAR: 15_000.00},
                    "medicaid_ltss_countable_resources": {PERIOD: 11_999.99},
                },
                "tn_fail": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        YEAR: 320_000.01
                    },
                    "tn_medicaid_ltss_declined_csrma": {YEAR: 150_000.01},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {YEAR: 15_000.00},
                    "medicaid_ltss_countable_resources": {PERIOD: 12_000.00},
                },
            },
            "marital_units": {
                "m1": {"members": ["tn_pass"]},
                "m2": {"members": ["tn_fail"]},
            },
            "households": {
                "h1": {"members": ["tn_pass"], "state_code": {YEAR: "TN"}},
                "h2": {"members": ["tn_fail"], "state_code": {YEAR: "TN"}},
            },
        }
    )
    assert list(
        sim_tn_ann.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
    ) == [
        True,
        False,
    ]
    del sim_tn_ann

    # 8 (R31 P2 #1): Monthly override on reformed monthly ssi_unearned_income only
    # suppresses AZ interest exclusion in the overridden month, keeping the 11
    # formula-derived months excluded ($110/12 -> $2,981.67 <= $2,982 -> eligible).
    class AzMonthlySsiWithInterestReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                definition_period = PE_MONTH
                adds = ["taxable_private_pension_income", "taxable_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_az_mo_int = _batch4_sim(
        reform=AzMonthlySsiWithInterestReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 120},
                    "ssi_unearned_income": {"2026-02": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_mo_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_981.67, abs=0.01)
    assert bool(sim_az_mo_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_mo_int

    # 9 (R31 P2 #2): Annual nm_medicaid_ltss_prior_csra_award is STOCK (not divided by 12).
    sim_nm_stock = _batch4_sim(
        situation={
            "people": {
                "nm_pass": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {YEAR: 150_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.02},
                }
            },
            "marital_units": {"m": {"members": ["nm_pass"]}},
            "households": {"h": {"members": ["nm_pass"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert bool(
        sim_nm_stock.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_nm_stock

    # 10 (R31 P2 #3): Direct input on home_market_value retains 1-cent precision
    # residual even when a Reform attaches a formula to home_market_value.
    class HomeValueFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_home_market_value(Variable):
                def formula(person, period, parameters):
                    return 0

            self.update_variable(medicaid_ltss_home_market_value)

    sim_hv_ref = _batch4_sim(
        reform=HomeValueFormulaReform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {PERIOD: 752_000.01},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert not bool(
        sim_hv_ref.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )
    del sim_hv_ref

    # 11 (R32 P2 #1): Monthly ssi_unearned_income with March 1 formula excludes only Jan $10 interest -> $2,998.33 -> ineligible.
    class AzMarchFormulaReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                definition_period = PE_MONTH

                def formula_2026_03_01(person, period, parameters):
                    return person("taxable_private_pension_income", period) + 20.0

            self.update_variable(ssi_unearned_income)

    sim_az_mar = _batch4_sim(
        reform=AzMarchFormulaReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 120},
                    "ssi_unearned_income": {"2026-02": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_mar.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_998.33, abs=0.02)
    assert not bool(sim_az_mar.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_mar

    # 12 (R32 P2 #2): Monthly ssi_unearned_income adds monthly parameter ($994/mo * 11) -> $3,452.83 -> ineligible.
    class AzMonthlyParamAddsReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                definition_period = PE_MONTH
                adds = [
                    "taxable_private_pension_income",
                    "taxable_interest_income",
                    "gov.ssa.ssi.amount.individual",
                ]

            self.update_variable(ssi_unearned_income)

    sim_az_par = _batch4_sim(
        reform=AzMonthlyParamAddsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 30_000},
                    "taxable_interest_income": {YEAR: 120},
                    "ssi_unearned_income": {"2026-02": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_par.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_452.83, abs=0.02)
    assert not bool(sim_az_par.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_par

    # 13 (R32 P2 #3): Direct annual NM prior CSRA award & awaiting transfer preserve 1-cent residuals under formula reforms.
    class NmAwardFormulaReform(Reform):
        def apply(self):
            class nm_medicaid_ltss_prior_csra_award(Variable):
                def formula(person, period, parameters):
                    return 0.0

            self.update_variable(nm_medicaid_ltss_prior_csra_award)

    sim_nm_ref = _batch4_sim(
        reform=NmAwardFormulaReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {YEAR: 150_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.02},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_nm_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim_nm_ref

    # 14 (R32 P2 #4): Reformed medicaid_ltss_csra returning $150,000.01 is NOT replaced by baseline $150,000.02.
    class CsraMinusCentReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 150_000.01)

            self.update_variable(medicaid_ltss_csra)

    sim_csra_ref = _batch4_sim(
        reform=CsraMinusCentReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {YEAR: 150_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.02},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_csra_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_csra_ref

    # 15 (R32 P2 #5): January home-value axis must NOT contaminate February exact $752,000 direct input.
    sim_hv_ax = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {"2026-02": 752_000},
                    "medicaid_ltss_home_ownership_share": {
                        "2026-01": 1.0,
                        "2026-02": 1.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_home_market_value",
                        "period": "2026-01",
                        "min": 752_000.01,
                        "max": 752_000.02,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_hv_ax.calculate("medicaid_ltss_home_equity_eligible", "2026-02")
    ) == [
        True,
        True,
    ]
    del sim_hv_ax

    # 16 (R32 P2 #6): Home-value `adds` reform in Feb must NOT reuse Jan's carried 1-cent residual.
    class HvAddsReform(Reform):
        def apply(self):
            class medicaid_ltss_home_market_value(Variable):
                adds = ["medicaid_ltss_home_encumbrances"]

            self.update_variable(medicaid_ltss_home_market_value)

    sim_hv_adds = _batch4_sim(
        reform=HvAddsReform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {"2026-01": 752_000.01},
                    "medicaid_ltss_home_encumbrances": {
                        "2026-01": 0,
                        "2026-02": 752_000,
                    },
                    "medicaid_ltss_home_ownership_share": {
                        "2026-01": 1.0,
                        "2026-02": 1.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert bool(
        sim_hv_adds.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0]
    )


def test_batch4_round33_regressions():
    """Verify all 9 Batch 4 Round-33 P2 fixes."""
    import numpy as np
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH, USD

    # 1 (P2 #1): AZ nested monthly variable with March 1 formula -> $2,996.67 & ineligible.
    class nested_m_march_formula(Variable):
        value_type = float
        entity = Person
        label = "Nested monthly March formula"
        unit = USD
        definition_period = MONTH
        adds = ["pension_income", "interest_income"]

    class r1(Reform):
        def apply(self):
            if "nested_m_march_formula" not in self.variables:
                self.add_variable(nested_m_march_formula)

            class nested_m_march_formula_upd(Variable):
                def formula_2026_03_01(person, period, parameters):
                    return person("pension_income", period) + 20.0

            nested_m_march_formula_upd.__name__ = "nested_m_march_formula"
            self.update_variable(nested_m_march_formula_upd)
            self.update_variable(
                type(
                    "ssi_unearned_income",
                    (Variable,),
                    {
                        "adds": ["nested_m_march_formula"],
                        "formula": None,
                    },
                )
            )

    sim1 = _batch4_sim(
        reform=r1,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "pension_income": {2026: 35_760},
                    "taxable_interest_income": {2026: 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "AZ"}}},
        },
    )
    ci1 = float(
        sim1.calculate("medicaid_ltss_individual_countable_income", "2026-07")[0]
    )
    assert abs(ci1 - 2_996.67) < 0.02, f"Expected ~2996.67, got {ci1}"
    assert not bool(sim1.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del sim1

    # 2 (P2 #2): AZ nested monthly variable summing monthly parameter -> $3,494 & ineligible.
    class nested_m_param(Variable):
        value_type = float
        entity = Person
        label = "Nested monthly param sum"
        unit = USD
        definition_period = MONTH
        adds = ["pension_income", "interest_income", "gov.ssa.ssi.amount.individual"]

    class r2(Reform):
        def apply(self):
            if "nested_m_param" not in self.variables:
                self.add_variable(nested_m_param)
            self.update_variable(
                type(
                    "ssi_unearned_income",
                    (Variable,),
                    {"adds": ["nested_m_param"], "formula": None},
                )
            )

    sim2 = _batch4_sim(
        reform=r2,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "pension_income": {2026: 30_000},
                    "taxable_interest_income": {2026: 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "AZ"}}},
        },
    )
    ci2 = float(
        sim2.calculate("medicaid_ltss_individual_countable_income", "2026-07")[0]
    )
    assert abs(ci2 - 3_494.0) < 0.05, f"Expected ~3494, got {ci2}"
    assert not bool(sim2.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del sim2

    # 3 (P2 #3): AZ monthly ssi_unearned_income.adds dated parameter changing in March -> $3,328.33 & ineligible.
    class r3(Reform):
        def apply(self):
            p_node = Parameter(
                "custom_az_adds",
                data={
                    "values": {
                        "2026-01-01": ["pension_income", "interest_income"],
                        "2026-03-01": [
                            "pension_income",
                            "gov.ssa.ssi.amount.individual",
                        ],
                    }
                },
            )
            if "custom_az_adds" not in self.parameters.gov.children:
                self.parameters.gov.add_child("custom_az_adds", p_node)
            self.update_variable(
                type(
                    "ssi_unearned_income",
                    (Variable,),
                    {
                        "definition_period": MONTH,
                        "adds": "gov.custom_az_adds",
                        "formula": None,
                    },
                )
            )

    sim3 = _batch4_sim(
        reform=r3,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "pension_income": {2026: 30_000},
                    "taxable_interest_income": {2026: 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "AZ"}}},
        },
    )
    ci3 = float(
        sim3.calculate("medicaid_ltss_individual_countable_income", "2026-07")[0]
    )
    assert abs(ci3 - 3_328.33) < 0.05, f"Expected ~3328.33, got {ci3}"
    assert not bool(sim3.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del sim3

    # 4 (P2 #4): NM reformed CSRA $150,000.02 retains exact cent precision -> True.
    class r4(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_01_01(person, period, parameters):
                    return 150_000.02

            self.update_variable(medicaid_ltss_csra)

    sim4 = _batch4_sim(
        reform=r4,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": False
                    },
                    "medicaid_ltss_countable_resources": {"2026-07": 152_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-07": 150_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "NM"}}},
        },
    )
    assert bool(sim4.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0])
    del sim4

    # 5 (P2 #5): NM exact transfer $150,000.125 preserves $152,000.13 resource residual -> $2,000.005 -> False.
    sim5 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {"2026-07": 155_000},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-07": 150_000.125
                    },
                    "medicaid_ltss_countable_resources": {"2026-07": 152_000.13},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "NM"}}},
        }
    )
    assert not bool(
        sim5.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0]
    )
    del sim5

    # 6 (P2 #6): TN adds reform on tn_medicaid_ltss_declined_csrma does not reuse January's residual.
    class r6(Reform):
        def apply(self):
            class tn_medicaid_ltss_declined_csrma(Variable):
                adds = [
                    "gov.hhs.medicaid.eligibility.long_term_care.financial.federal.csra.minimum"
                ]

            self.update_variable(tn_medicaid_ltss_declined_csrma)

    sim6 = _batch4_sim(
        reform=r6,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False,
                        "2026-02": False,
                    },
                    "tn_medicaid_ltss_declined_csrma": {"2026-01": 32_534.222},
                    "medicaid_ltss_csra": {"2026-02": 100_000},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-02": 67_468
                    },
                    "medicaid_ltss_countable_resources": {"2026-02": 69_468},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "TN"}}},
        },
    )
    assert bool(sim6.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0])
    del sim6

    # 7 (P2 #7): NM 2024 historical CSRA preserves $31,290 state minimum (8.200.510.11 NMAC).
    sim7 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {2024: 73, 2026: 75},
                    "is_ssi_aged_blind_disabled": {2024: True, 2026: True},
                    "medicaid_ltss_setting": {
                        "2024-12": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2024-12": "NONE", "2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2024-12": 1,
                        "2026-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2024-12": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2024-12": True,
                        "2026-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2024-12": 40_000,
                        "2026-01": 40_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {2024: "NM", 2026: "NM"}}
            },
        }
    )
    assert float(sim7.calculate("medicaid_ltss_csra", "2026-01")[0]) == 31_290.0
    del sim7

    # 8 (P2 #8): Empty adds=[] reform on home market value preserves January carried cent in February.
    class r8(Reform):
        def apply(self):
            class medicaid_ltss_home_market_value(Variable):
                adds = []

            self.update_variable(medicaid_ltss_home_market_value)

    sim8 = _batch4_sim(
        reform=r8,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {"2026-01": 752_000.01},
                    "medicaid_ltss_home_ownership_share": {"2026-01": 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "AZ"}}},
        },
    )
    assert not bool(sim8.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    del sim8

    # 9 (P2 #9): Changing NM initial-determination flag via set_input invalidates home-equity & composite eligibility.
    sim9 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-01": 1_000},
                    "medicaid_ltss_countable_resources": {"2026-01": 2_000},
                    "medicaid_ltss_home_market_value": {"2026-01": 800_000},
                    "medicaid_ltss_home_ownership_share": {"2026-01": 1.0},
                    "nm_medicaid_ltss_grandfathered_pre_march_2018_home_equity": {
                        "2026-01": True
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "NM"}}},
        }
    )
    assert not bool(sim9.calculate("medicaid_ltss_home_equity_eligible", "2026-01")[0])
    assert not bool(
        sim9.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-01")[0]
    )
    sim9.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        "2026-01",
        np.array([False]),
    )
    assert bool(sim9.calculate("medicaid_ltss_home_equity_eligible", "2026-01")[0])
    assert bool(
        sim9.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-01")[0]
    )


def test_batch4_round34_regressions():
    """Verify all 9 Batch 4 Round-34 P2 fixes."""
    import numpy as np
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable, Person, TaxUnit, MONTH, USD

    # 1 (P2 #1): AZ dated adds parameter null in Jan-Feb, $994 Mar-Dec -> $3,328.33 without TypeError.
    class AzDatedNullParamReform(Reform):
        def apply(self):
            root = self.parameters.gov
            if "test_b4_r34_null_param" not in root.children:
                root.add_child(
                    "test_b4_r34_null_param",
                    Parameter(
                        "gov.test_b4_r34_null_param",
                        data={
                            "values": {
                                "2026-01-01": None,
                                "2026-03-01": 994,
                            }
                        },
                    ),
                )
            if "test_b4_r34_adds_list" not in root.children:
                root.add_child(
                    "test_b4_r34_adds_list",
                    Parameter(
                        "gov.test_b4_r34_adds_list",
                        data={
                            "values": {
                                "2026-01-01": [
                                    "taxable_private_pension_income",
                                    "taxable_interest_income",
                                ],
                                "2026-03-01": [
                                    "taxable_private_pension_income",
                                    "taxable_interest_income",
                                    "gov.test_b4_r34_null_param",
                                ],
                            }
                        },
                    ),
                )

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "SSI unearned income"
                adds = "gov.test_b4_r34_adds_list"

            self.replace_variable(ssi_unearned_income)

    sim1 = _batch4_sim(
        reform=AzDatedNullParamReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 30_000},
                    "taxable_interest_income": {YEAR: 12_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        abs(
            float(
                sim1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
            )
            - 3_328.3333
        )
        < 0.02
    )
    del sim1

    # 2 (P2 #2): AZ preserves repeated entries in dated adds lists ($4,156.67).
    class AzRepeatedAddsReform(Reform):
        def apply(self):
            root = self.parameters.gov
            if "test_b4_r34_rep_param" not in root.children:
                root.add_child(
                    "test_b4_r34_rep_param",
                    Parameter(
                        "gov.test_b4_r34_rep_param",
                        data={"values": {"2026-03-01": 994}},
                    ),
                )
            if "test_b4_r34_rep_adds" not in root.children:
                root.add_child(
                    "test_b4_r34_rep_adds",
                    Parameter(
                        "gov.test_b4_r34_rep_adds",
                        data={
                            "values": {
                                "2026-01-01": ["taxable_private_pension_income"],
                                "2026-03-01": [
                                    "taxable_private_pension_income",
                                    "gov.test_b4_r34_rep_param",
                                    "gov.test_b4_r34_rep_param",
                                ],
                            }
                        },
                    ),
                )

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "SSI unearned income"
                adds = "gov.test_b4_r34_rep_adds"

            self.replace_variable(ssi_unearned_income)

    sim2 = _batch4_sim(
        reform=AzRepeatedAddsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 30_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        abs(
            float(
                sim2.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
            )
            - 4_156.6667
        )
        < 0.02
    )
    del sim2

    # 3 (P2 #3): AZ counts group-level parameter ONCE per TaxUnit (not once per member).
    class AzGroupParamReform(Reform):
        def apply(self):
            root = self.parameters.gov
            if "test_b4_r34_grp_param" not in root.children:
                root.add_child(
                    "test_b4_r34_grp_param",
                    Parameter(
                        "gov.test_b4_r34_grp_param",
                        data={"values": {"2026-01-01": 994}},
                    ),
                )
            if "test_b4_r34_tu_wrap" not in self.variables:

                class test_b4_r34_tu_wrap(Variable):
                    value_type = float
                    entity = TaxUnit
                    definition_period = MONTH
                    unit = USD
                    label = "TU monthly param wrapper"
                    adds = ["gov.test_b4_r34_grp_param"]

                self.add_variable(test_b4_r34_tu_wrap)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "SSI unearned income"
                adds = ["taxable_private_pension_income", "test_b4_r34_tu_wrap"]

            self.replace_variable(ssi_unearned_income)

    sim3 = _batch4_sim(
        reform=AzGroupParamReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 18_000},
                },
                "b": {"age": {YEAR: 72}},
            },
            "tax_units": {"tu": {"members": ["a", "b"]}},
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        abs(
            float(
                sim3.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
            )
            - 2_494.0
        )
        < 0.02
    )
    assert bool(sim3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim3

    # 4 (P2 #4): AZ monthly wrapper abolished from March onward yields $500/mo average and passes.
    class AzMarchAbolishReform(Reform):
        def apply(self):
            if "test_b4_r34_abol_wrap" not in self.variables:

                class test_b4_r34_abol_wrap(Variable):
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    unit = USD
                    label = "Monthly wrapper abolished March"
                    adds = ["taxable_private_pension_income"]

                self.add_variable(test_b4_r34_abol_wrap)
            ab = self.parameters.gov.abolitions
            if "test_b4_r34_abol_wrap" not in ab.children:
                ab.add_child(
                    "test_b4_r34_abol_wrap",
                    Parameter(
                        "gov.abolitions.test_b4_r34_abol_wrap",
                        data={"values": {"2026-01-01": False, "2026-03-01": True}},
                    ),
                )

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "SSI unearned income"
                adds = ["test_b4_r34_abol_wrap"]

            self.replace_variable(ssi_unearned_income)

    sim4 = _batch4_sim(
        reform=AzMarchAbolishReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        abs(
            float(
                sim4.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
            )
            - 500.0
        )
        < 0.02
    )
    assert bool(sim4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim4

    # 5 (P2 #5): NM exact float32 resources ($152,000.125) - $150,000.12 transfer = $2,000.005 -> FAIL.
    sim5 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 310_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.125},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.12
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert not bool(sim5.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim5

    # 6 (P2 #6): NM carried transfer residual under adds=[] ($152,000.02 - $150,000.01 = $2,000.01 -> FAIL).
    class NmEmptyAddsTransferReform(Reform):
        def apply(self):
            class medicaid_ltss_csra_resources_awaiting_transfer(Variable):
                adds = []

            self.update_variable(medicaid_ltss_csra_resources_awaiting_transfer)

    sim6 = _batch4_sim(
        reform=NmEmptyAddsTransferReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False,
                        "2026-02": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 310_000,
                        "2026-02": 310_000,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-01": 152_000.01,
                        "2026-02": 152_000.02,
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-01": 150_000.01
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim6.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )
    del sim6

    # 7 (P2 #7): NM direct CSRA override preserves exact cents ($152,000.02 - $150,000.02 = $2,000 -> PASS).
    sim7 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_csra": {PERIOD: 150_000.02},
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert bool(sim7.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim7

    # (8 NM Dec 1989 statutory $30,000 CSRA floor moved to baseline YAML Case 55.)

    # 9 (P2 #9): NM updating January initial flag invalidates warmed February carry-over too.
    sim9 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                    "medicaid_ltss_home_market_value": {
                        "2026-01": 800_000,
                        "2026-02": 800_000,
                    },
                    "medicaid_ltss_home_ownership_share": {
                        "2026-01": 1.0,
                        "2026-02": 1.0,
                    },
                    "nm_medicaid_ltss_grandfathered_pre_march_2018_home_equity": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert not bool(sim9.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    sim9.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        "2026-01",
        np.array([False]),
    )
    assert bool(sim9.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    assert bool(
        sim9.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-02")[0]
    )


def test_batch4_round35_regressions():
    """Verify all 6 Batch 4 Round-35 P2 fixes (AZ duplicate adds, repeated dated interest, Jan-null March abolition, NM exact float32 zero-residual subtraction, NM annual CSRA stock residual, and Holder.set_input cache invalidation)."""
    from policyengine_core.parameters import ParameterNode, Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable, Person, YEAR as PE_YEAR, MONTH, USD

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P2 #1): AZ literal adds list with duplicates counts each entry once per occurrence (not count^2).
    class _AzDupAddsReform(Reform):
        def apply(self):
            class az_dup_a(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "AZ duplicate adds test variable"
                default_value = 994.0

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = USD
                adds = ["taxable_private_pension_income", "az_dup_a", "az_dup_a"]

            if "az_dup_a" not in self.variables:
                self.add_variable(az_dup_a)
            self.update_variable(ssi_unearned_income)

    sim1 = _batch4_sim(
        reform=_AzDupAddsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 6_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        2_488.0,
        atol=0.01,
    )
    assert bool(sim1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim1

    # 2 (P2 #2): AZ repeated dated interest in adds is excluded for every occurrence (yields $2,500 pass).
    class _AzRepDatedInterestReform(Reform):
        def apply(self):
            p_node = Parameter(
                "gov.contrib.az_rep_int_adds",
                data={
                    "values": {
                        "2026-01-01": ["taxable_private_pension_income"],
                        "2026-03-01": [
                            "taxable_private_pension_income",
                            "taxable_interest_income",
                            "taxable_interest_income",
                        ],
                    }
                },
            )
            if "az_rep_int_adds" not in self.parameters.gov.contrib.children:
                self.parameters.gov.contrib.add_child("az_rep_int_adds", p_node)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.contrib.az_rep_int_adds"

            self.update_variable(ssi_unearned_income)

    sim2 = _batch4_sim(
        reform=_AzRepDatedInterestReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 30_000},
                    "taxable_interest_income": {YEAR: 12_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim2.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        2_500.0,
        atol=0.01,
    )
    assert bool(sim2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim2

    # 3 (P2 #3): AZ January null followed by March abolition still applies March-Dec abolition ($500 pass).
    class _AzJanNullMarchAbolReform(Reform):
        def apply(self):
            class az_m_pen(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "AZ monthly pension test variable"

                def formula(person, period, parameters):
                    return person("taxable_private_pension_income", period)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = USD
                adds = ["az_m_pen"]

            if "az_m_pen" not in self.variables:
                self.add_variable(az_m_pen)
            self.update_variable(ssi_unearned_income)
            abol_p = Parameter(
                "gov.abolitions.az_m_pen",
                data={
                    "values": {
                        "2026-01-01": None,
                        "2026-03-01": True,
                    }
                },
            )
            if "az_m_pen" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child("az_m_pen", abol_p)

    sim3 = _batch4_sim(
        reform=_AzJanNullMarchAbolReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim3.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        500.0,
        atol=0.01,
    )
    assert bool(sim3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim3

    # 4 (P2 #4): NM exact float32 zero-residual $152,000.140625 - $150,000.14 = $2,000.000625 -> FAIL.
    sim4 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.140625
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.14
                    },
                    "medicaid_ltss_csra": {PERIOD: 162_671.12},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert not bool(sim4.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim4

    # 5 (P2 #5): NM annual CSRA override $150,000.02 retains STOCK residual without /12 division -> PASS.
    sim5 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_csra": {YEAR: 150_000.02},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.02
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert bool(sim5.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim5

    # 6 (P2 #6): Direct Holder.set_input on January initial flag invalidates warmed February carry-over too.
    sim6 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                    "medicaid_ltss_home_market_value": {
                        "2026-01": 800_000,
                        "2026-02": 800_000,
                    },
                    "medicaid_ltss_home_ownership_share": {
                        "2026-01": 1.0,
                        "2026-02": 1.0,
                    },
                    "nm_medicaid_ltss_grandfathered_pre_march_2018_home_equity": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert not bool(sim6.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    sim6.get_holder("medicaid_ltss_is_initial_eligibility_determination").set_input(
        "2026-01", np.array([False])
    )
    assert bool(sim6.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])


def test_batch4_round36_regressions():
    """Guard all 7 Batch 4 Round-36 P2 fixes."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # 1 (P2 #1): AZ January abolition + March reactivation -> 10 active months = $3,333.33 -> FAIL.
    class _AzJanAbolMarchReactReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["taxable_private_pension_income"]

            self.update_variable(ssi_unearned_income)
            self.parameters.gov.abolitions.ssi_unearned_income.update(
                start="2026-01-01", value=True
            )
            self.parameters.gov.abolitions.ssi_unearned_income.update(
                start="2026-03-01", value=False
            )

    sim1 = _batch4_sim(
        reform=_AzJanAbolMarchReactReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 48_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        40_000.0 / 12.0,
        atol=0.02,
    )
    assert not bool(sim1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P2 #2): AZ period-only MONTH reform on ssi_unearned_income with dated baseline adds param -> $3,333.33 -> FAIL.
    class _AzPeriodOnlyDatedAddsReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.ssa.ssi.income.sources.unearned"

            self.update_variable(ssi_unearned_income)
            self.parameters.gov.ssa.ssi.income.sources.unearned.update(
                start="2026-01-01", value=[]
            )
            self.parameters.gov.ssa.ssi.income.sources.unearned.update(
                start="2026-03-01", value=["taxable_private_pension_income"]
            )

    sim2 = _batch4_sim(
        reform=_AzPeriodOnlyDatedAddsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 48_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim2.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        40_000.0 / 12.0,
        atol=0.02,
    )
    assert not bool(sim2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4 (P2 #4): NM continuing reformed aggregate medicaid_ltss_countable_resources=$152,000.03 - $150,000.03 = $2,000 -> PASS,
    # even when an unrelated $150,000.02 individual input is also present (Round-37 P2 #2).
    # (Policy-only R36 cases #3 and #5 moved to medicaid_ltss_csra_resource_eligible.yaml Case 53.)
    class _NmReformedAggResReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed aggregate countable resources"

                def formula(person, period, parameters):
                    return np.full(person.count, 152_000.03, dtype=np.float64)

            self.update_variable(medicaid_ltss_countable_resources)

    sim4 = _batch4_sim(
        reform=_NmReformedAggResReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 320_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 150_000.02
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.03
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim4.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # Round-37 P2 #1: Monthly SSI reactivation with formula-based monthly reform (AZ/TN/NM),
    # adds-based monthly reform (TN/NM), and period-only public gross unearned income.
    class _MonthlyFormulaReactivationReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Monthly formula SSI unearned"

                def formula(person, period, parameters):
                    return (
                        person("taxable_private_pension_income", period.this_year)
                        / 12.0
                    )

            self.replace_variable(ssi_unearned_income)
            self.parameters.gov.abolitions.ssi_unearned_income.update(
                start="2026-01-01", value=True
            )
            self.parameters.gov.abolitions.ssi_unearned_income.update(
                start="2026-03-01", value=False
            )

    for st in ("AZ", "TN", "NM"):
        sim_mf = _batch4_sim(
            reform=_MonthlyFormulaReactivationReform,
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: 48_000},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            },
        )
        assert float(
            sim_mf.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(40_000.0 / 12.0, abs=0.02)
        assert not bool(sim_mf.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    for st in ("TN", "NM"):
        sim_ma = _batch4_sim(
            reform=_AzJanAbolMarchReactReform,
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: 48_000},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            },
        )
        assert float(
            sim_ma.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(40_000.0 / 12.0, abs=0.02)
        assert not bool(sim_ma.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    assert float(
        sim2.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(40_000.0 / 12.0, abs=0.02)

    # 6 & 7 (P2 #6 & #7): Identical named-branch write preserves warmed cache & derived annual entry never deletes explicit Feb override.
    sim6 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                    "medicaid_ltss_home_equity_eligible": {"2026-02": False},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    br = sim6.get_branch("r36_ident")
    assert not bool(br.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    epoch_before = getattr(br, "_input_epoch", None)
    br.get_holder("medicaid_ltss_is_initial_eligibility_determination").set_input(
        "2026-01", np.array([True]), branch_name="r36_ident"
    )
    assert getattr(br, "_input_epoch", None) == epoch_before
    # P2 #7: derived annual cache entry does not delete explicit Feb override on real change.
    he_h = sim6.get_holder("medicaid_ltss_home_equity_eligible")
    he_h.put_in_cache(np.array([True]), "2026", derived=True)
    sim6.get_holder("medicaid_ltss_is_initial_eligibility_determination").set_input(
        "2026-01", np.array([False])
    )
    assert not bool(sim6.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])


def test_batch4_round38_regressions():
    """Verify all 3 Batch 4 Round-38 P2 fixes (reformed ext spouse, legacy dump lien, scalar identical write)."""
    from policyengine_core.periods import MONTH as PE_MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # 1 (R38 P2 #1): NM singleton with reform-derived external spouse $152,000.14 recovers exact cent ($2,000 eligible).
    class _NmExtSpouseReform(Reform):
        def apply(self):
            class medicaid_ltss_non_delaware_community_spouse_countable_resources(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                unit = USD
                label = "Reformed external spouse resources"

                def formula(person, period, parameters):
                    return np.full(person.count, 152_000.14, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_non_delaware_community_spouse_countable_resources
            )

    sim_ext = _batch4_sim(
        reform=_NmExtSpouseReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_csra": {PERIOD: 152_000.14},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_ext.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 2 (R38 P2 #2): Legacy dump without home_encumbrances_precision_residual recovers $100,000.73 -> $751,999.9977 <= $752,000 PASS.
    for st in ("AZ", "TN", "NM"):
        sim_leg = _batch4_sim(
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_home_market_value": {PERIOD: 988_728},
                        "medicaid_ltss_home_encumbrances": {PERIOD: 100_000.73},
                        "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 11},
                        "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 13},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            }
        )
        # Simulate a restored legacy dump that has no precision residual inputs at all.
        sim_leg.get_holder(
            "medicaid_ltss_home_encumbrances_precision_residual"
        ).delete_arrays()
        sim_leg.get_holder(
            "medicaid_ltss_home_market_value_precision_residual"
        ).delete_arrays()
        assert bool(sim_leg.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # 3 (R38 P2 #3): Identical SCALAR True write preserves _input_epoch & warmed cache on writable branch, and still raises on read-only.
    sim_sc = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 100_000
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    br_s = sim_sc.get_branch("r38_scalar_sim")
    assert float(br_s.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0
    )
    ep_s = getattr(br_s, "_input_epoch", None)
    br_s.set_input("medicaid_ltss_is_initial_eligibility_determination", PERIOD, True)
    assert getattr(br_s, "_input_epoch", None) == ep_s
    assert (
        br_s.get_holder("medicaid_ltss_csra").get_array(PERIOD, "r38_scalar_sim")
        is not None
    )

    br_h = sim_sc.get_branch("r38_scalar_holder")
    assert float(br_h.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0
    )
    ep_h = getattr(br_h, "_input_epoch", None)
    br_h.get_holder("medicaid_ltss_is_initial_eligibility_determination").set_input(
        PERIOD, True, branch_name="r38_scalar_holder"
    )
    assert getattr(br_h, "_input_epoch", None) == ep_h
    assert (
        br_h.get_holder("medicaid_ltss_csra").get_array(PERIOD, "r38_scalar_holder")
        is not None
    )

    br_ro = sim_sc.get_branch("r38_ro")
    if hasattr(br_ro, "make_read_only"):
        br_ro.make_read_only()
        with pytest.raises(Exception) as exc_info:
            br_ro.set_input(
                "medicaid_ltss_is_initial_eligibility_determination", PERIOD, True
            )
        assert type(exc_info.value).__name__ == "ReadOnlySimulationError"


def test_batch4_round39_regressions():
    """Verify Batch 4 Round-39 P2 fixes (prior-month spouse residual & stale nonzero lien residual)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (P2 #1): June external-spouse $152,000.10 input + July $152,000.14 reform
    # does NOT carry June's residual into July's reformed balance -> $2,000 passes!
    class _ExtSpouseJulyReform(Reform):
        def apply(self):
            class medicaid_ltss_non_delaware_community_spouse_countable_resources(
                Variable
            ):
                def formula_2026_07_01(person, period, parameters):
                    return np.full(person.count, 152_000.14, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_non_delaware_community_spouse_countable_resources
            )

    sim_sp = _batch4_sim(
        reform=_ExtSpouseJulyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.28
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 0.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-06": 152_000.10
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_sp.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 2 (P2 #2): Stale nonzero prior-month lien residual does NOT override July's
    # $100,000.73 lien -> 11/13 * ($988,728 - $100,000.73) = $751,999.997692 <= $752,000 passes!
    for st_code in ("AZ", "TN", "NM"):
        sim_lien = _batch4_sim(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_home_market_value": {PERIOD: 988_728.0},
                        "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 11},
                        "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 13},
                        "medicaid_ltss_home_encumbrances": {
                            "2026-06": 100_000.10,
                            PERIOD: 100_000.73,
                        },
                    }
                },
                "marital_units": {"m1": {"members": ["a"]}},
                "households": {"h1": {"members": ["a"], "state_code": {YEAR: st_code}}},
            }
        )
        # Simulate legacy/partial dump where only June's lien residual was recorded.
        sim_lien.get_holder(
            "medicaid_ltss_home_encumbrances_precision_residual"
        ).delete_arrays(PERIOD)
        assert bool(
            sim_lien.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
        ), f"Failed stale nonzero lien residual test for {st_code}"


def test_batch4_round40_regressions():
    """Verify Batch 4 Round-40 P2 fixes (CSRA exact period residual matching + None-reform carry-forward, transfer-window stale residual rejection, and home-equity multi-month vs single-month period matching)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (P2 #1a): Removing July source residual does NOT let June's $152,000.09 residual attach to July's $152,000.10 (applicant & external-spouse paths).
    for field_name, res_holder_name, own_v, sp_v in (
        (
            "medicaid_ltss_individual_countable_resources",
            "medicaid_ltss_individual_countable_resources_precision_residual",
            {"2026-06": 152_000.09, PERIOD: 152_000.10},
            {PERIOD: 0.0},
        ),
        (
            "medicaid_ltss_non_delaware_community_spouse_countable_resources",
            "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
            {PERIOD: 0.0},
            {"2026-06": 152_000.09, PERIOD: 152_000.10},
        ),
    ):
        sim_stale = _batch4_sim(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            PERIOD: 300_000.18
                        },
                        "medicaid_ltss_individual_countable_resources": own_v,
                        "medicaid_ltss_non_delaware_community_spouse_countable_resources": sp_v,
                    }
                },
                "marital_units": {"m1": {"members": ["a"]}},
                "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
            }
        )
        sim_stale.get_holder(res_holder_name).delete_arrays(PERIOD)
        assert not bool(
            sim_stale.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        ), f"Stale residual leaked on {field_name}"

    # 2 (P2 #1b): July reform returning None falls back to June's $152,000.10 AND preserves June's valid residual!
    class _NoneFallbackSpouseReform(Reform):
        def apply(self):
            class medicaid_ltss_non_delaware_community_spouse_countable_resources(
                Variable
            ):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_non_delaware_community_spouse_countable_resources
            )

    sim_none = _batch4_sim(
        reform=_NoneFallbackSpouseReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.20
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 0.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-06": 152_000.10
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_none.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 3 (P2 #1c): Transfer-window awaiting transfer (strictly below CSRA cap) rejects stale June residual when July residual is removed.
    sim_tw = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.40
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.095
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-06": 150_000.10,
                        PERIOD: 150_000.09,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_tw.get_holder(
        "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual"
    ).delete_arrays(PERIOD)
    assert not bool(sim_tw.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 4 (P2 #2): Home-equity matches complete Period (month:2026-07:2 != 2026-07), rejecting two-month residual when July residual is removed.
    for st_code in ("AZ", "TN", "NM"):
        sim_he = _batch4_sim(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_home_market_value": {PERIOD: 988_728.0},
                        "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 11},
                        "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 13},
                        "medicaid_ltss_home_encumbrances": {
                            "month:2026-07:2": 100_000.10,
                            PERIOD: 100_000.73,
                        },
                    }
                },
                "marital_units": {"m1": {"members": ["a"]}},
                "households": {"h1": {"members": ["a"], "state_code": {YEAR: st_code}}},
            }
        )
        sim_he.get_holder(
            "medicaid_ltss_home_encumbrances_precision_residual"
        ).delete_arrays(PERIOD)
        assert bool(
            sim_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
        ), f"Failed two-month vs one-month residual check for {st_code}"


def test_batch4_round41_regressions():
    """Verify Batch 4 Round-41 Core-integration fixes (Core-exact carry-forward period selection, formula-returned-None detection without float32 equality, and TN declined CSRMA / snapshot / NM prior-award stale residual rejection; AZ burial-interest policy cases live in baseline YAML)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 2 (P2 #2): Core selects June (starts later) over overlapping May-July span for July.
    # (2a) Home equity: $988,728 home, 11/13 share, May-July $100,000.10 lien, June $100,000.73 lien,
    # delete June's residual -> must NOT attach May-July's stale residual (stays eligible at $751,999.997692).
    sim_he_span = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_home_market_value": {PERIOD: 988_728.0},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 11},
                    "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 13},
                    "medicaid_ltss_home_encumbrances": {
                        "month:2026-05:3": 100_000.10,
                        "2026-06": 100_000.73,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        }
    )
    sim_he_span.get_holder(
        "medicaid_ltss_home_encumbrances_precision_residual"
    ).delete_arrays("2026-06")
    assert bool(sim_he_span.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    del sim_he_span

    # (2b) CSRA applicant, external-spouse, and transfer-window paths: May-July vs June.
    for res_holder_name, own_v, sp_v in (
        (
            "medicaid_ltss_individual_countable_resources_precision_residual",
            {"month:2026-05:3": 152_000.09, "2026-06": 152_000.10},
            {PERIOD: 0.0},
        ),
        (
            "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
            {PERIOD: 0.0},
            {"month:2026-05:3": 152_000.09, "2026-06": 152_000.10},
        ),
    ):
        sim_csra_span = _batch4_sim(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            PERIOD: 300_000.18
                        },
                        "medicaid_ltss_individual_countable_resources": own_v,
                        "medicaid_ltss_non_delaware_community_spouse_countable_resources": sp_v,
                    }
                },
                "marital_units": {"m1": {"members": ["a"]}},
                "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
            }
        )
        sim_csra_span.get_holder(res_holder_name).delete_arrays("2026-06")
        assert not bool(
            sim_csra_span.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )

    sim_tw_span = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.40
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.095
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "month:2026-05:3": 150_000.10,
                        "2026-06": 150_000.09,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_tw_span.get_holder(
        "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual"
    ).delete_arrays("2026-06")
    assert not bool(
        sim_tw_span.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_tw_span

    # 3 (P2 #3): Distinguish exact-float32 formula output ($152,000.09375) from None-returning reform.
    class _ExactF32FormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_resources(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return 152_000.09375

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_f32_formula = _batch4_sim(
        reform=_ExactF32FormulaReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.18
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 152_000.09
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_f32_formula.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_f32_formula

    class _NoneAggregateResourceReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_countable_resources)

    sim_agg_none = _batch4_sim(
        reform=_NoneAggregateResourceReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.18
                    },
                    "medicaid_ltss_countable_resources": {"2026-06": 152_000.09},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(
        sim_agg_none.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_agg_none

    # 4 (P2 #4): TN declined CSRMA, initial resource snapshot, and NM prior CSRA award reject stale June residuals.
    sim_tn_dec = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 320_000.0
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 11_999.88},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 10_000.0
                    },
                    "tn_medicaid_ltss_declined_csrma": {
                        "2026-06": 150_000.12,
                        PERIOD: 150_000.13,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "TN"}}},
        }
    )
    sim_tn_dec.get_holder(
        "tn_medicaid_ltss_declined_csrma_precision_residual"
    ).delete_arrays(PERIOD)
    assert not bool(
        sim_tn_dec.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_tn_dec

    sim_snap = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 300_000.20,
                        PERIOD: 300_000.18,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.10
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_snap.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual"
    ).delete_arrays(PERIOD)
    assert not bool(
        sim_snap.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_snap

    sim_nm_prior = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {
                        "2026-06": 150_000.10,
                        PERIOD: 150_000.09,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.10
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.10
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_nm_prior.get_holder(
        "nm_medicaid_ltss_prior_csra_award_precision_residual"
    ).delete_arrays(PERIOD)
    assert not bool(
        sim_nm_prior.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch4_round42_regressions():
    """Verify all 6 Batch 4 Round-42 fixes (1 P1 + 5 P2)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Established NM prior CSRA ($150,000 in Dec 2025) does NOT uprate across the calendar-year boundary.
    sim_nm_yr = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 75, YEAR: 76},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-01": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {"2025-12": 150_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-01": 155_000.0
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-01": 154_000.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "NM", YEAR: "NM"}}
            },
        }
    )
    assert np.isclose(
        float(sim_nm_yr.calculate("nm_medicaid_ltss_prior_csra_award", "2026-01")[0]),
        150_000.0,
    )
    assert not bool(
        sim_nm_yr.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")[0]
    )

    # P2 #3: Core uprating precedence picks June ($152,000.10) over July-August span ($152,000.09);
    # deleting June's residual MUST NOT pair July-August's residual with June's value!
    sim_up_prec = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 150_000.09},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 152_000.10,
                        "month:2026-07:2": 152_000.09,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_up_prec.get_holder(
        "medicaid_ltss_individual_countable_resources_precision_residual"
    ).delete_arrays("2026-06")
    assert not bool(
        sim_up_prec.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # P2 #4: Carried direct CSRA under July None-returning reform reads June's stored residual ($150,000.09),
    # so $152,000.09375 FAILS the $152,000.09 limit!
    class _CsraNoneJulyReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_csra)

    sim_csra_carry = _batch4_sim(
        reform=_CsraNoneJulyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {"2026-06": 150_000.09},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.09375
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_csra_carry.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # P2 #5: Mixed defined_for mask on July None-returning reform applies June carried residual ONLY
    # to defined_for=True person and keeps exact default_value ($152,000.09375) for masked person!
    class _ResDefinedForNoneReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "is_blind"
                default_value = 152_000.09375
                label = "Blind-only None reform"

                def formula_2026_07_01(person, period, parameters):
                    return None

            self.replace_variable(medicaid_ltss_countable_resources)

    sim_df_mix = _batch4_sim(
        reform=_ResDefinedForNoneReform,
        situation={
            "people": {
                "active_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 150_000.09},
                    "medicaid_ltss_countable_resources": {"2026-06": 152_000.09},
                },
                "masked_not_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 150_000.09},
                    "medicaid_ltss_countable_resources": {"2026-06": 152_000.09},
                },
            },
            "marital_units": {
                "m1": {"members": ["active_blind"]},
                "m2": {"members": ["masked_not_blind"]},
            },
            "households": {
                "h1": {"members": ["active_blind"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["masked_not_blind"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert list(
        sim_df_mix.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
            bool
        )
    ) == [True, False]

    # P2 #6: Active July reform returning exact float32 ($125,000.0234375) is NOT cent-rounded to $125,000.02!
    class _ExactReformOut(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return np.full(person.count, 125_000.0234375, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_resources)

    sim_exact_ref = _batch4_sim(
        reform=_ExactReformOut,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_countable_resources": {"2026-06": 125_000.02},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_exact_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch4_round43_regressions():
    """Verify all 7 Batch 4 Round-43 code fixes (NM preserved snapshot at p_in, per-applicant NM prior award, uprating precision flat & non-unit, future residual isolation, 2-person MU spouse precision mask, input-only defined_for masking, and abolished-input residual suppression)."""
    from policyengine_core import periods as pe_p
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH

    YEAR = "2026"
    PERIOD = "2026-07"

    # (P1 #1 Dec 2025 preserved NM award moved to baseline YAML Case 55.)

    # P1 #2: Second applicant's 2026-01 NM prior award does not erase Applicant A's 2025-12 exact-cent award.
    sit_nm_2p = {
        "people": {
            "a": {
                "age": {"2025": 74, "2026": 75},
                "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-01": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                "medicaid_ltss_has_community_spouse": {"2026-01": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-01": False
                },
                "nm_medicaid_ltss_prior_csra_award": {"2025-12": 147_500.09},
                "medicaid_ltss_individual_countable_resources": {"2026-01": 149_500.09},
                "medicaid_ltss_csra_resources_awaiting_transfer": {
                    "2026-01": 147_500.09
                },
            },
            "b": {
                "age": {"2025": 74, "2026": 75},
                "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-01": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                "medicaid_ltss_has_community_spouse": {"2026-01": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-01": False
                },
                "nm_medicaid_ltss_prior_csra_award": {"2026-01": 100_000.0},
                "medicaid_ltss_individual_countable_resources": {"2026-01": 102_000.0},
                "medicaid_ltss_csra_resources_awaiting_transfer": {
                    "2026-01": 100_000.0
                },
            },
        },
        "marital_units": {
            "m1": {"members": ["a"]},
            "m2": {"members": ["b"]},
        },
        "households": {
            "h1": {"members": ["a"], "state_code": {"2025": "NM", "2026": "NM"}},
            "h2": {"members": ["b"], "state_code": {"2025": "NM", "2026": "NM"}},
        },
    }
    sim_nm_2p = _batch4_sim(situation=sit_nm_2p)
    assert list(
        sim_nm_2p.calculate("medicaid_ltss_csra_resource_eligible", "2026-01").astype(
            bool
        )
    ) == [True, True]
    del sim_nm_2p
    sim_nm_2p_over = _batch4_sim(situation=sit_nm_2p)
    sim_nm_2p_over.set_input(
        "medicaid_ltss_individual_countable_resources",
        "2026-01",
        [149_500.10, 102_000.0],
    )
    assert list(
        sim_nm_2p_over.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-01"
        ).astype(bool)
    ) == [False, True]
    del sim_nm_2p_over

    # P2 #1a & #1b: Uprating precision (flat index across years keeps residual; 1.02 factor scales exact value).
    class _FlatAndGrowingUprateReform(Reform):
        def apply(self):
            self.parameters.calibration.gov.irs.soi.farm_income.update(
                start="2025-01-01", value=1.0
            )
            self.parameters.calibration.gov.irs.soi.farm_income.update(
                start="2026-07-01", value=1.02
            )

            class medicaid_ltss_individual_countable_resources(Variable):
                uprating = "calibration.gov.irs.soi.farm_income"

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_up = _batch4_sim(
        reform=_FlatAndGrowingUprateReform,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, "2026": 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-07": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True,
                        "2026-07": True,
                    },
                    "medicaid_ltss_csra": {
                        "2026-01": 148_000.09,
                        "2026-07": 151_000.09,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2025-12": 150_000.09
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "NM", "2026": "NM"}}
            },
        },
    )
    # 2026-01: flat index (1.0) across years -> $150,000.09 <= $148,000.09 + $2,000 -> PASS!
    assert bool(sim_up.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")[0])
    # 2026-07: uprated by 1.02 -> $150,000.09 * 1.02 = $153,000.0918 > $151,000.09 + $2,000 = $153,000.09 -> FAIL!
    assert not bool(
        sim_up.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0]
    )
    del sim_up

    # P2 #2: Future August residual does NOT change July's legacy exact float32 ($125,000.0234375) eligibility.
    base_p2_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_csra": {PERIOD: 123_000.02},
            }
        },
        "marital_units": {"m": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
    }
    sim_jul_only = _batch4_sim(situation=base_p2_sit)
    sim_jul_only.get_holder("medicaid_ltss_countable_resources").set_input(
        pe_p.period(PERIOD), np.array([125_000.0234375], dtype=np.float32)
    )
    # Remove July residual to simulate a true legacy restored dump lacking a July residual holder.
    sim_jul_only.get_holder(
        "medicaid_ltss_countable_resources_precision_residual"
    ).delete_arrays(pe_p.period(PERIOD))
    assert (
        pe_p.period(PERIOD)
        not in sim_jul_only.get_holder(
            "medicaid_ltss_countable_resources_precision_residual"
        ).get_input_periods()
    )
    assert not bool(
        sim_jul_only.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_jul_only
    sim_jul_aug = _batch4_sim(situation=base_p2_sit)
    sim_jul_aug.get_holder("medicaid_ltss_countable_resources").set_input(
        pe_p.period(PERIOD), np.array([125_000.0234375], dtype=np.float32)
    )
    sim_jul_aug.get_holder(
        "medicaid_ltss_countable_resources_precision_residual"
    ).delete_arrays(pe_p.period(PERIOD))
    sim_jul_aug.set_input("medicaid_ltss_countable_resources", "2026-08", [100_000.09])
    res_in_ps_aug = set(
        sim_jul_aug.get_holder(
            "medicaid_ltss_countable_resources_precision_residual"
        ).get_input_periods()
    )
    assert pe_p.period(PERIOD) not in res_in_ps_aug
    assert pe_p.period("2026-08") in res_in_ps_aug
    assert not bool(
        sim_jul_aug.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_jul_aug

    # P2 #3: Represented-spouse 2-person MU maps spouse's precision mask onto the spouse row.
    class _SpouseOnlyMaskReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_resources(Variable):
                defined_for = "is_blind"

                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_sp_mask = _batch4_sim(
        reform=_SpouseOnlyMaskReform,
        situation={
            "people": {
                "applicant": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_individual_countable_resources": {"2026-06": 0.0},
                },
                "spouse": {
                    "age": {YEAR: 73},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "UNKNOWN"},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 125_000.02
                    },
                },
            },
            "marital_units": {"m": {"members": ["applicant", "spouse"]}},
            "households": {
                "h": {"members": ["applicant", "spouse"], "state_code": {YEAR: "NM"}}
            },
        },
    )
    # Spouse has is_blind=False -> default 0 -> total $0 <= $125,000.02; now test reverse (applicant False, spouse True with exact float32 default via reform)!
    assert bool(
        sim_sp_mask.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_sp_mask

    class _SpouseDefaultFloat32Reform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_resources(Variable):
                defined_for = "is_blind"
                default_value = 125_000.0234375

                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_sp_f32 = _batch4_sim(
        reform=_SpouseDefaultFloat32Reform,
        situation={
            "people": {
                "applicant": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_individual_countable_resources": {"2026-06": 0.0},
                },
                "spouse": {
                    "age": {YEAR: 73},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "UNKNOWN"},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 125_000.02
                    },
                },
            },
            "marital_units": {"m": {"members": ["applicant", "spouse"]}},
            "households": {
                "h": {"members": ["applicant", "spouse"], "state_code": {YEAR: "NM"}}
            },
        },
    )
    # Spouse has is_blind=False -> default $125,000.0234375 (exact f32, NOT cent-rounded to .02!) > $125,000.02 -> FAIL!
    assert not bool(
        sim_sp_f32.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_sp_f32

    # P2 #4: Input-only defined_for reform (no formula!) masks residual for NM home equity.
    # Use default_value = float(np.float32(150_000.02)) == 150_000.015625 so b's raw float32 matches
    # the carried June input; only defined_for masking rejects June's +0.004375 residual so
    # $902,000.02 - $150,000.015625 = $752,000.004375 > $752,000 (FAIL).
    class _InputOnlyDefinedForReform(Reform):
        def apply(self):
            class medicaid_ltss_home_encumbrances(Variable):
                defined_for = "is_blind"
                default_value = 150_000.015625

            self.update_variable(medicaid_ltss_home_encumbrances)

    sim_he_df = _batch4_sim(
        reform=_InputOnlyDefinedForReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.02},
                    "medicaid_ltss_home_encumbrances": {"2026-06": 150_000.02},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: False},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.02},
                    "medicaid_ltss_home_encumbrances": {"2026-06": 150_000.02},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    # a (is_blind=True) carries $150,000.02 -> net $752,000.00 <= $752,000 (PASS);
    # b (is_blind=False) gets exact float32 default $150,000.015625 -> net $752,000.004375 > $752,000 (FAIL).
    assert list(
        sim_he_df.calculate("medicaid_ltss_home_equity_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_he_df

    # P2 #5: Abolished/neutralized input ignores stored residual and uses Core's exact default.
    class _AbolishEncReform(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            class medicaid_ltss_home_encumbrances(Variable):
                default_value = 150_000.0

            self.update_variable(medicaid_ltss_home_encumbrances)
            if (
                "medicaid_ltss_home_encumbrances"
                not in self.parameters.gov.abolitions.children
            ):
                ab_param = Parameter(
                    "gov.abolitions.medicaid_ltss_home_encumbrances",
                    data={"values": {"2026-01-01": True}},
                )
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_home_encumbrances", ab_param
                )
            else:
                self.parameters.gov.abolitions.medicaid_ltss_home_encumbrances.update(
                    start="2026-01-01", value=True
                )

    sim_he_ab = _batch4_sim(
        reform=_AbolishEncReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.01},
                    "medicaid_ltss_home_encumbrances": {"2026-07": 150_000.02},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.01},
                    "medicaid_ltss_home_encumbrances": {"2026-07": 150_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    # With encumbrances abolished -> exact default $150,000.00 for BOTH rows; net equity = $752,000.01 > $752,000 -> BOTH FAIL!
    assert list(
        sim_he_ab.calculate("medicaid_ltss_home_equity_eligible", PERIOD).astype(bool)
    ) == [False, False]


def test_batch4_round44_regressions():
    """Verify all 6 Batch 4 Round-44 code fixes (per-applicant historical CSRA snapshot
    presence, explicit -1 prior-award reset, same-start span vs exact-month precedence,
    exact Fraction non-unit uprating on home equity, adds/subtracts precision probe, and
    abolished spouse aggregate ignoring leaf residual)."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, Person, Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Historical CSRA snapshot selection is isolated per applicant (unrelated December
    # snapshot does not collapse applicant A's January $100,000 snapshot to padded $0 / $31,584).
    def _run_nm_snap(include_b):
        people = {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                "medicaid_ltss_setting": {
                    "2025-12": "INSTITUTIONAL",
                    "2026-01": "INSTITUTIONAL",
                    "2026-02": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2025-12": "NONE",
                    "2026-01": "NONE",
                    "2026-02": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2025-12": 1,
                    "2026-01": 1,
                    "2026-02": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2025-12": True,
                    "2026-01": True,
                    "2026-02": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2025-12": True,
                    "2026-02": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2025-12": 100_000.0
                },
            }
        }
        mus = {"m1": {"members": ["a"]}}
        hhs = {"h1": {"members": ["a"], "state_code": {"2025": "NM", YEAR: "NM"}}}
        if include_b:
            people["b"] = {
                "age": {YEAR: 74},
                "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                "medicaid_ltss_setting": {
                    "2025-12": "INSTITUTIONAL",
                    "2026-02": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2025-12": "NONE", "2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2025-12": 1,
                    "2026-02": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2025-12": True,
                    "2026-02": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2025-12": True,
                    "2026-02": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-01": 0.0
                },
            }
            mus["m2"] = {"members": ["b"]}
            hhs["h2"] = {
                "members": ["b"],
                "state_code": {"2025": "NM", YEAR: "NM"},
            }
        sim = _batch4_sim(
            situation={"people": people, "marital_units": mus, "households": hhs}
        )
        return float(sim.calculate("medicaid_ltss_csra", "2026-02")[0])

    assert _run_nm_snap(False) == pytest.approx(50_000.0)
    assert _run_nm_snap(True) == pytest.approx(50_000.0)

    # (Explicit $0 snapshot in 2025-12 moved to baseline YAML Case 55.)

    # P1 #2: Explicit -1 in February clears a December $150,000 override and selects January's automatic $100,000 award.
    sim_reset = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {
                        "2025-12": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2025-12": "NONE",
                        "2026-01": "NONE",
                        "2026-02": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2025-12": 1,
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-01": True,
                        "2026-02": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True,
                        "2026-02": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 200_000.0
                    },
                    "nm_medicaid_ltss_prior_csra_award": {
                        "2025-12": 150_000.0,
                        "2026-02": -1.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "NM", YEAR: "NM"}}
            },
        }
    )
    assert float(
        sim_reset.calculate("medicaid_ltss_csra", "2026-02")[0]
    ) == pytest.approx(100_000.0)

    # P2 #3: Exact-month award ($40,000 in 2026-01) beats same-start multi-month span ($90,000 in month:2026-01:2).
    sim_span = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-01": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {
                        "2026-01": 40_000.0,
                        "month:2026-01:2": 90_000.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert float(
        sim_span.calculate("medicaid_ltss_csra", "2026-01")[0]
    ) == pytest.approx(40_000.0)

    # P2 #4: Non-unit uprating ($900,000.50 * 1.02 - $166,000.51 = exact $752,000.00) passes NM home equity.
    class _ExactFracUpratingReform(Reform):
        def apply(self):
            if "test_ltss_he_uprate_idx" not in self.parameters.gov.children:
                idx_param = Parameter(
                    "gov.test_ltss_he_uprate_idx",
                    data={"values": {"2025-01-01": 1.0, "2026-01-01": 1.02}},
                )
                self.parameters.gov.add_child("test_ltss_he_uprate_idx", idx_param)

            class medicaid_ltss_home_market_value(Variable):
                uprating = "gov.test_ltss_he_uprate_idx"

            self.update_variable(medicaid_ltss_home_market_value)

    sim_up_he = _batch4_sim(
        reform=_ExactFracUpratingReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {"2025-07": 900_000.50},
                    "medicaid_ltss_home_encumbrances": {PERIOD: 166_000.51},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "NM", YEAR: "NM"}}
            },
        },
    )
    assert bool(sim_up_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # P2 #5: adds-only reform supplying $150,000.02 lien passes a $902,000.02 home at the $752,000 limit.
    class _AddsLienReform(Reform):
        def apply(self):
            class _test_ltss_exact_lien(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "Test exact lien"
                default_value = 0.0

                def formula(person, period, parameters):
                    return np.full(person.count, 150_000.02, dtype=np.float64)

            if "_test_ltss_exact_lien" not in self.variables:
                self.add_variable(_test_ltss_exact_lien)

            class medicaid_ltss_home_encumbrances(Variable):
                adds = ["_test_ltss_exact_lien"]

            self.update_variable(medicaid_ltss_home_encumbrances)

    sim_adds_he = _batch4_sim(
        reform=_AddsLienReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.02},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_adds_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # P2 #6: Abolished spouse aggregate returns exact $125,000.0234375 default without inheriting external leaf residual.
    class _AbolishSpouseAggReform(Reform):
        def apply(self):
            class medicaid_ltss_community_spouse_countable_resources(Variable):
                default_value = 125_000.0234375

            self.update_variable(medicaid_ltss_community_spouse_countable_resources)
            if (
                "medicaid_ltss_community_spouse_countable_resources"
                not in self.parameters.gov.abolitions.children
            ):
                ab_p = Parameter(
                    "gov.abolitions.medicaid_ltss_community_spouse_countable_resources",
                    data={"values": {"2026-01-01": True}},
                )
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_community_spouse_countable_resources", ab_p
                )
            else:
                self.parameters.gov.abolitions.medicaid_ltss_community_spouse_countable_resources.update(
                    start="2026-01-01", value=True
                )

    sim_sp_ab = _batch4_sim(
        reform=_AbolishSpouseAggReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 0.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 125_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    # Ceiling = $2,000 + $123,000.02 = $125,000.02; abolished spouse aggregate returns exact $125,000.0234375 -> FAIL!
    assert not bool(
        sim_sp_ab.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch4_round45_regressions():
    """Verify Batch 4 Round-45/46 Core/reform fixes (legacy unmarked NM prior-award padding, adds direct-input precedence, multi-term adds/subtracts cancellation ULP budget including non-CS & refusal exact recovery, defined_for aggregate & historical snapshot reform guards, and AZ nonzero reform default)."""
    from policyengine_core.periods import MONTH, YEAR as PE_YEAR
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #2 (R45): Legacy pre-marker dump (missing marker arrays) treats B's Feb padded -1 as padding, keeping A's Jan $120,000 prior award.
    sim_leg_nm = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-02": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-02": 100_000.0
                    },
                    "nm_medicaid_ltss_prior_csra_award": {"2026-01": 120_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-02": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {"2026-02": 130_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        }
    )
    sim_leg_nm.delete_arrays("nm_medicaid_ltss_prior_csra_award_explicit_marker")
    assert float(sim_leg_nm.calculate("medicaid_ltss_csra", "2026-02")[0]) == 120_000.0
    assert float(sim_leg_nm.calculate("medicaid_ltss_csra", "2026-02")[1]) == 130_000.0
    del sim_leg_nm

    # P2 #1: Direct input on nested `adds` variable ($150,000.015625) takes precedence over its $150,000.02 formula.
    class _AddsDirectLienReform(Reform):
        def apply(self):
            if "_test_ltss_exact_lien_r45" not in self.variables:

                class _test_ltss_exact_lien_r45(Variable):
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    label = "Test exact lien r45"

                    def formula(person, period, parameters):
                        return np.full(person.count, 150_000.02, dtype=np.float64)

                self.add_variable(_test_ltss_exact_lien_r45)

            class medicaid_ltss_home_encumbrances(Variable):
                adds = ["_test_ltss_exact_lien_r45"]

            self.update_variable(medicaid_ltss_home_encumbrances)

    sim_adds_dir = _batch4_sim(
        reform=_AddsDirectLienReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.02},
                    "_test_ltss_exact_lien_r45": {PERIOD: 150_000.015625},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    # $902,000.02 - $150,000.015625 = $752,000.004375 > $752,000 -> FAIL!
    assert not bool(
        sim_adds_dir.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )
    del sim_adds_dir

    # P2 #2: adds/subtracts cancellation ($150,000.02 - $148,000.01 = $2,000.01 vs f32 $2,000) preserves exact $2,000.01 -> FAIL.
    class _CancelResReform(Reform):
        def apply(self):
            if "_test_res_add_r45" not in self.variables:

                class _test_res_add_r45(Variable):
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    label = "Test res add r45"

                    def formula(person, period, parameters):
                        return np.full(person.count, 150_000.02, dtype=np.float64)

                self.add_variable(_test_res_add_r45)
            if "_test_res_sub_r45" not in self.variables:

                class _test_res_sub_r45(Variable):
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    label = "Test res sub r45"

                    def formula(person, period, parameters):
                        return np.full(person.count, 148_000.01, dtype=np.float64)

                self.add_variable(_test_res_sub_r45)

            class medicaid_ltss_individual_countable_resources(Variable):
                adds = ["_test_res_add_r45"]
                subtracts = ["_test_res_sub_r45"]

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_cancel = _batch4_sim(
        reform=_CancelResReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {PERIOD: 0.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_cancel.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_cancel

    # P2 #3: Aggregate defined_for reform (flag False -> exact default $125,000.0234375) must not inherit external leaf residual ($125,000.02).
    class _DefinedForSpouseAggReform(Reform):
        def apply(self):
            class medicaid_ltss_community_spouse_countable_resources(Variable):
                defined_for = "medicaid_ltss_home_occupied_by_spouse"
                default_value = 125_000.0234375

            self.update_variable(medicaid_ltss_community_spouse_countable_resources)

    sim_df_sp = _batch4_sim(
        reform=_DefinedForSpouseAggReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_home_occupied_by_spouse": {PERIOD: False},
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 0.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 125_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_df_sp.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_df_sp

    # R46 P2 #1: Historical snapshot resolver honors defined_for on continuing determination.
    class _SnapDefinedForReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "medicaid_ltss_home_occupied_by_spouse"
                default_value = 0.0

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_snap_df = _batch4_sim(
        reform=_SnapDefinedForReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-02": "INSTITUTIONAL",
                        "2026-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {
                        "2026-02": True,
                        "2026-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True,
                        "2026-03": False,
                    },
                    "medicaid_ltss_home_occupied_by_spouse": {
                        "2026-02": False,
                        "2026-03": True,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_snap_df.calculate("medicaid_ltss_csra", "2026-02")[0]
    ) == pytest.approx(32_534.22, abs=0.01)
    assert float(
        sim_snap_df.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(32_534.22, abs=0.01)
    del sim_snap_df

    # R46 P2 #2 & #3: Multi-term cancellation ($2,000 + $150,000 + 10*$0.0078125 - $150,000 = $2,000.078125)
    # fails for non-CS applicant AND initial spousal-refusal applicant.
    class _MultiCancelReform(Reform):
        def apply(self):
            for idx in range(10):
                t_name = f"ltss_r46_tiny_{idx}"
                if t_name not in self.variables:

                    class _Tiny(Variable):
                        label = f"R46 tiny {idx}"
                        value_type = float
                        entity = Person
                        definition_period = MONTH
                        default_value = 0.0078125

                    _Tiny.__name__ = t_name
                    self.add_variable(_Tiny)

            if "ltss_r46_base" not in self.variables:

                class ltss_r46_base(Variable):
                    label = "R46 base"
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    default_value = 2_000.0

                self.add_variable(ltss_r46_base)

            if "ltss_r46_big" not in self.variables:

                class ltss_r46_big(Variable):
                    label = "R46 big"
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    default_value = 150_000.0

                self.add_variable(ltss_r46_big)

            class medicaid_ltss_individual_countable_resources(Variable):
                adds = [
                    "ltss_r46_base",
                    "ltss_r46_big",
                    *[f"ltss_r46_tiny_{idx}" for idx in range(10)],
                ]
                subtracts = ["ltss_r46_big"]

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_mc = _batch4_sim(
        reform=_MultiCancelReform,
        situation={
            "people": {
                "single_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                },
                "refusal_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_community_spouse_refusal_exception": {PERIOD: True},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 500_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["single_a"]},
                "m2": {"members": ["refusal_a"]},
            },
            "households": {
                "h1": {"members": ["single_a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["refusal_a"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert not any(
        sim_mc.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    )
    del sim_mc

    # R46 P2 #4: AZ annual income reconstruction preserves nonzero default_value when defined_for is False.
    class _AzDefaultIncomeReform(Reform):
        def apply(self):
            if "ltss_r46_az_extra" not in self.variables:

                class ltss_r46_az_extra(Variable):
                    label = "R46 AZ extra"
                    value_type = float
                    entity = Person
                    definition_period = PE_YEAR
                    defined_for = "is_blind"
                    default_value = 120.0

                    def formula(person, period, parameters):
                        return 0.0

                self.add_variable(ltss_r46_az_extra)

            class ssi_unearned_income(Variable):
                adds = ["taxable_pension_income", "ltss_r46_az_extra"]

            self.update_variable(ssi_unearned_income)

    sim_az_def = _batch4_sim(
        reform=_AzDefaultIncomeReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: False},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    # $35,760 / 12 = $2,980 + $120 / 12 = $10 -> $2,990 > $2,982 cap -> FAIL.
    assert not bool(sim_az_def.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_def

    # R47 P1 #1: Legacy unmarked snapshot arrays preserve A's Jan $100k ($50k CSRA) alongside B's Feb $120k ($60k CSRA).
    sim_leg = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                        "2026-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-01": "NONE",
                        "2026-02": "NONE",
                        "2026-03": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                        "2026-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                        "2026-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True,
                        "2026-03": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-02": "INSTITUTIONAL",
                        "2026-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-02": 1,
                        "2026-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-02": True,
                        "2026-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True,
                        "2026-03": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-02": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        }
    )
    sim_leg.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    ).delete_arrays()
    assert list(sim_leg.calculate("medicaid_ltss_csra", "2026-02")) == pytest.approx(
        [50_000.0, 60_000.0]
    )
    assert list(sim_leg.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 60_000.0]
    )
    del sim_leg

    # R47 P2 #1a & #1b: Abolished snapshot uses reformed default_value ($120k -> $60k CSRA);
    # negative numeric defined_for (-1) excludes carried $120k snapshot ($32,532 CSRA).
    from policyengine_core.parameters import Parameter

    class _AbolSnapDefaultReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                default_value = 120_000.0

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )
            ab_name = (
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            )
            if ab_name in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.children[ab_name].update(
                    period="year:2026:1", value=True
                )
            else:
                self.parameters.gov.abolitions.add_child(
                    ab_name,
                    Parameter(
                        f"gov.abolitions.{ab_name}",
                        {"values": {"2026-01-01": True}},
                    ),
                )

    sim_ab_def = _batch4_sim(
        reform=_AbolSnapDefaultReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_ab_def.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(60_000.0)
    del sim_ab_def

    class _NegDefinedForSnapReform(Reform):
        def apply(self):
            if "ltss_r47_neg_flag" not in self.variables:

                class ltss_r47_neg_flag(Variable):
                    label = "R47 neg flag"
                    value_type = int
                    entity = Person
                    definition_period = MONTH
                    default_value = -1

                    def formula(person, period, parameters):
                        return np.full(person.count, -1, dtype=np.int32)

                self.add_variable(ltss_r47_neg_flag)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "ltss_r47_neg_flag"

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_neg_df = _batch4_sim(
        reform=_NegDefinedForSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 120_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_neg_df.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(32_534.22)
    del sim_neg_df

    # R47 P2 #2: Backdated Feb snapshot write on branch invalidates warmed Mar CSRA ($50k -> $55k).
    sim_br_snap = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.02
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        }
    )
    assert float(
        sim_br_snap.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    br_s = sim_br_snap.get_branch("b4_r47_snap")
    del sim_br_snap
    br_s.set_input(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        "2026-02",
        [110_000.0, 0.0],
    )
    assert float(br_s.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        55_000.0
    )
    del br_s

    # R47 P2 #3: Exact integer reform 2000 + 16777217 - 16777216 = 2001 fails NM $2,000 limit.
    class _IntResReform(Reform):
        def apply(self):
            for vname, val in (
                ("ltss_r47_i1", 2000),
                ("ltss_r47_i2", 16_777_217),
                ("ltss_r47_i3", 16_777_216),
            ):
                if vname not in self.variables:
                    cls = type(
                        vname,
                        (Variable,),
                        {
                            "label": vname,
                            "value_type": int,
                            "entity": Person,
                            "definition_period": MONTH,
                            "default_value": val,
                        },
                    )
                    self.add_variable(cls)

            class medicaid_ltss_individual_countable_resources(Variable):
                adds = ["ltss_r47_i1", "ltss_r47_i2"]
                subtracts = ["ltss_r47_i3"]

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_int_res = _batch4_sim(
        reform=_IntResReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_int_res.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_int_res

    # R47 P2 #4: AZ root ssi_unearned_income nonzero default_value ($35,880) when defined_for is False.
    class _AzRootDefaultReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                adds = ["taxable_pension_income"]
                defined_for = "is_blind"
                default_value = 35_880.0

            self.update_variable(ssi_unearned_income)

    sim_az_root = _batch4_sim(
        reform=_AzRootDefaultReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: False},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert not bool(
        sim_az_root.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_az_root

    # R47 P2 #7: Plain non-LTSS multidimensional axes invoke np.meshgrid only ONCE.
    mesh_calls = []
    orig_meshgrid = np.meshgrid

    def _counting_meshgrid(*args, **kwargs):
        mesh_calls.append(1)
        return orig_meshgrid(*args, **kwargs)

    np.meshgrid = _counting_meshgrid
    try:
        _batch4_sim(
            situation={
                "people": {"a": {}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "CA"}}},
                "axes": [
                    [
                        {
                            "name": "employment_income",
                            "min": 0,
                            "max": 1000,
                            "count": 5,
                            "period": YEAR,
                        }
                    ],
                    [{"name": "age", "min": 20, "max": 40, "count": 5, "period": YEAR}],
                ],
            }
        )
    finally:
        np.meshgrid = orig_meshgrid
    assert len(mesh_calls) == 1

    # R48 P2 #1: Backdated Feb snapshot write on branch invalidates warmed Mar CSRA
    # AND eligibility ($54k resources flips ineligible -> eligible) even when Mar
    # initial-determination flag is explicitly stored and another applicant supplies
    # a Mar snapshot.
    sim_br_exp = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2026-03": 52_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.02
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        }
    )
    assert float(
        sim_br_exp.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    assert not bool(
        sim_br_exp.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    br_exp = sim_br_exp.get_branch("b4_r48_exp_init")
    del sim_br_exp
    br_exp.set_input(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        "2026-02",
        [110_000.0, 0.0],
    )
    assert float(br_exp.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        55_000.0
    )
    assert bool(br_exp.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    del br_exp

    # R48 P2 #2: Reformed default_value=$70,000.01 (float32-stored as $70,000.0078125)
    # on snapshot does not replace applicant A's earlier $100,000 legacy unmarked snapshot.
    class _RefDefSnapReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                default_value = 70_000.01

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_rdef = _batch4_sim(
        reform=_RefDefSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    # Clear markers to test legacy unmarked fallback path.
    sim_rdef.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    )
    assert float(
        sim_rdef.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    del sim_rdef

    # R48 P2 #3: Negative defined_for (-1) must NOT mask an explicit same-month snapshot.
    sim_neg_same = _batch4_sim(
        reform=_NegDefinedForSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 120_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_neg_same.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(60_000.0)
    del sim_neg_same

    # R49 P2 #1: Direct child.get_holder(snapshot).set_input("2026-02", ...) invalidates
    # warmed March CSRA/eligibility on the child branch.
    sim_h_br = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 54_000.0},
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        }
    )
    br_h = sim_h_br.get_branch("child_r49")
    assert float(br_h.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        50_000.0
    )
    assert not bool(
        br_h.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    br_h.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    ).set_input("2026-02", [110_000.0, 0.0])
    assert float(br_h.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        55_000.0
    )
    assert bool(br_h.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    del br_h
    assert float(
        sim_h_br.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    del sim_h_br

    # R49 P2 #2: Reformed default $70,000.009 legacy padding compared against raw holder
    # value before precision recovery preserves A's January $100,000.02 snapshot.
    class _Def70000009Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                default_value = 70_000.009

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_pad009 = _batch4_sim(
        reform=_Def70000009Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.02
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    # Remove modern snapshot row markers to genuinely exercise legacy unmarked padding.
    sim_pad009.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    )
    assert float(
        sim_pad009.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.01, abs=0.01)
    del sim_pad009

    # R50 P2 #3: Explicit $70,000.01 input sharing float32 with reformed $70,000.009 default
    # keeps its explicit snapshot ($35,000.005 CSRA) via stored precision residual.
    sim_exp01 = _batch4_sim(
        reform=_Def70000009Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.02,
                        "2026-03": 70_000.01,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    sim_exp01.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    )
    assert float(
        sim_exp01.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(35_000.005, abs=0.01)
    del sim_exp01

    # R49 P2 #3: Snapshot reform returning None still performs per-applicant carry-forward.
    class _NoneSnapFormulaReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_none_fn = _batch4_sim(
        reform=_NoneSnapFormulaReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    assert float(
        sim_none_fn.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    del sim_none_fn

    # R50 P2 #2: Side-effecting None-returning snapshot reform formula must NOT run or overwrite
    # an explicit March $100,000 snapshot.
    class _SideEffectNoneSnapReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period):
                    person.simulation.set_input(
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                        period,
                        np.full(person.count, 110_000.0, dtype=np.float32),
                    )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_se_snap = _batch4_sim(
        reform=_SideEffectNoneSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 100_000.0
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 54_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_se_snap.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    assert not bool(
        sim_se_snap.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    del sim_se_snap

    # R50 P2 #4: Explicit $80,000.02 snapshot & initial=True on month:1989-09:5 retain exact-span
    # precedence over a negative defined_for mask -> preserved CSRA = $40,000.01 (not $30,000).
    class _NegDefinedForSnapReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _neg_snap_gate(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                default_value = -1.0
                label = "Negative gate"

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_neg_snap_gate"

            if "_neg_snap_gate" not in self.variables:
                self.add_variable(_neg_snap_gate)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_span_df = _batch4_sim(
        reform=_NegDefinedForSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"1989": "NM", YEAR: "NM"}}
            },
        },
    )
    assert float(
        sim_span_df.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.01, abs=0.01)
    del sim_span_df

    # R51 P2 #1a: Side-effecting None-returning Sept reform must NOT overwrite stored month:1989-09:5 snapshot ($40,000.01).
    class _SideEffectSeptNoneReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period):
                    if str(period) == "1989-09":
                        person.simulation.set_input(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                            period,
                            np.full(person.count, 100_000.0, dtype=np.float32),
                        )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_span_se = _batch4_sim(
        reform=_SideEffectSeptNoneReform,
        situation={
            "people": {
                "a": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"1989": "NM", YEAR: "NM"}}
            },
        },
    )
    assert float(
        sim_span_se.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.01, abs=0.01)
    del sim_span_se

    # R51 P2 #1b: adds reform + negative defined_for still honors stored month:1989-09:5 snapshot ($40,000.01).
    class _AddsNegDfSnapReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _neg_adds_gate(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                default_value = -1.0
                label = "Negative adds gate"

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_neg_adds_gate"
                adds = ["medicaid_ltss_individual_countable_resources"]

            if "_neg_adds_gate" not in self.variables:
                self.add_variable(_neg_adds_gate)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_span_adds = _batch4_sim(
        reform=_AddsNegDfSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"1989": "NM", YEAR: "NM"}}
            },
        },
    )
    assert float(
        sim_span_adds.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.01, abs=0.01)
    del sim_span_adds

    # R51 P2 #2: Manual formula probe must NOT bypass an all-negative defined_for gate.
    class _NegDfSideEffectReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _neg_probe_gate(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                default_value = -1.0
                label = "Negative probe gate"

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_neg_probe_gate"

                def formula(person, period):
                    person.simulation.set_input(
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                        period,
                        np.full(person.count, 110_000.0, dtype=np.float32),
                    )
                    return None

            if "_neg_probe_gate" not in self.variables:
                self.add_variable(_neg_probe_gate)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_probe_df = _batch4_sim(
        reform=_NegDfSideEffectReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 54_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_probe_df.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(32_534.22)
    assert not bool(
        sim_probe_df.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    del sim_probe_df

    # R51 P2 #3: Explicit $70,000.009 snapshot equal to reformed default_value=70_000.009 retains
    # nonzero residual (when legacy markers deleted) and yields $35,000.0045 CSRA -> $40,000 FAIL.
    class _Default70000009Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                default_value = 70_000.009

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_eq_def = _batch4_sim(
        reform=_Default70000009Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.02,
                        "2026-03": 70_000.009,
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 40_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    sim_eq_def.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    ).delete_arrays()
    assert float(
        sim_eq_def.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(35_000.0045, abs=0.01)
    assert not bool(
        sim_eq_def.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    del sim_eq_def

    # R52 P2 #1: Side-effecting None-returning reform storing $100,000 in Sept
    # updates an unresolved row with an Aug $80,000 input to $50,000 CSRA,
    # while still preserving an exact-span row captured before the probe.
    class _SideEffectSeptSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula_1989_09_01(person, period, parameters):
                    if str(period) == "1989-09":
                        person.simulation.set_input(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                            "1989-09",
                            np.full(person.count, 100_000.0, dtype=np.float32),
                        )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_se_refresh = _batch4_sim(
        reform=_SideEffectSeptSnapReform,
        situation={
            "people": {
                "aug_row": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {
                        "1989-09": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"1989-09": "NONE", "2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "1989-09": 1,
                        "2026-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "1989-09": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "1989-09": True,
                        "2026-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "1989-08": 80_000.0,
                    },
                },
                "span_row": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {
                        "1989-09": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"1989-09": "NONE", "2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "1989-09": 1,
                        "2026-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "1989-09": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        "2026-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["aug_row"]},
                "m2": {"members": ["span_row"]},
            },
            "households": {
                "h1": {
                    "members": ["aug_row"],
                    "state_code": {"1989": "NM", YEAR: "NM"},
                },
                "h2": {
                    "members": ["span_row"],
                    "state_code": {"1989": "NM", YEAR: "NM"},
                },
            },
        },
    )
    csra_se = sim_se_refresh.calculate("medicaid_ltss_csra", "2026-01")
    del sim_se_refresh
    assert float(csra_se[0]) == pytest.approx(50_000.0, abs=0.01)
    assert float(csra_se[1]) == pytest.approx(40_000.0, abs=0.01)

    # R52 P2 #2: Public CSRA formula and Batch 4 helper do not eagerly read
    # snapshot before the all-negative defined_for gate.
    sim_no_eager = _batch4_sim(
        reform=_NegDefinedForSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: -1.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
        trace=True,
    )
    assert float(
        sim_no_eager.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(32_534.22, abs=0.01)
    snap_trace_hits = [
        k
        for k in sim_no_eager.tracer.trees
        if "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
        in str(k)
    ]
    assert (
        sim_no_eager.get_holder(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
        ).get_array(PERIOD)
        is None
    )
    del sim_no_eager
    assert not snap_trace_hits

    # R53 P2 #1a: Post-probe None-returning reform inserting older July $100k
    # must NOT displace newer August $80k; R53 P2 #1b: overwriting August
    # itself with $100k refreshes unlocked row to $100k.
    class _InsertJulySnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    if str(period) == "2026-09":
                        person.simulation.set_input(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                            "2026-07",
                            np.full(person.count, 100_000.0, dtype=np.float32),
                        )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r53_1a = _batch4_sim(
        reform=_InsertJulySnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-09": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-09": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-08": 80_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r53_1a.calculate("medicaid_ltss_csra", "2026-09")[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    del sim_r53_1a

    class _OverwriteAugSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    if str(period) == "2026-09":
                        person.simulation.set_input(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                            "2026-08",
                            np.full(person.count, 100_000.0, dtype=np.float32),
                        )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r53_1b = _batch4_sim(
        reform=_OverwriteAugSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-09": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-09": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-08": 80_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r53_1b.calculate("medicaid_ltss_csra", "2026-09")[0]
    ) == pytest.approx(50_000.0, abs=0.01)
    del sim_r53_1b

    # R53 P2 #2: Florida-only population skips unused snapshot & Batch 4 helper.
    class _RaisingSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    raise RuntimeError("Snapshot must not be evaluated for FL-only")

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r53_fl = _batch4_sim(
        reform=_RaisingSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "FL"}}},
        },
    )
    assert float(
        sim_r53_fl.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(162_671.12, abs=0.01)
    del sim_r53_fl

    # R53 P2 #3: Stateful AZ snapshot reform evaluated once -> $80k -> $40k CSRA.
    r53_calls = {"n": 0}

    class _StatefulOnceSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r53_calls["n"] += 1
                    val = 80_000.0 if r53_calls["n"] == 1 else 100_000.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r53_once = _batch4_sim(
        reform=_StatefulOnceSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r53_once.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    del sim_r53_once
    assert r53_calls["n"] == 1

    # R54 P2 #1: Mixed AZ/TX with None-returning snapshot reform where TX's August
    # $100,000 warms Core's carry cache must NOT overwrite AZ's July $80,000 -> $40,000 CSRA.
    class _NoneSnapReformR54(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_1 = _batch4_sim(
        reform=_NoneSnapReformR54,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-08": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-08": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 80_000.0
                    },
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-08": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-08": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-08": 100_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    assert float(
        sim_r54_1.calculate("medicaid_ltss_csra", "2026-08")[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    del sim_r54_1

    # R54 P2 #2: Probe honors same-period input written by reform ($100k written,
    # $80k returned -> $50k CSRA matching direct Core).
    class _WriteSamePeriodSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    person.simulation.set_input(
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                        period,
                        np.full(person.count, 100_000.0, dtype=np.float32),
                    )
                    return np.full(person.count, 80_000.0, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_2 = _batch4_sim(
        reform=_WriteSamePeriodSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r54_2.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0, abs=0.01
    )
    del sim_r54_2

    # R54 P2 #3: Stateful reform returning None on first call and $100k thereafter
    # runs strictly ONCE and returns $32,532 floor (not $50k).
    r54_none_calls = {"n": 0}

    class _NoneFirstThen100kReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r54_none_calls["n"] += 1
                    if r54_none_calls["n"] == 1:
                        return None
                    return np.full(person.count, 100_000.0, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_3 = _batch4_sim(
        reform=_NoneFirstThen100kReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r54_3.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        32_534.22, abs=0.01
    )
    del sim_r54_3
    assert r54_none_calls["n"] == 1

    # R54 P2 #4: Exact float64 snapshot reform ($80,000.04) allows exact $42,000.02
    # initial resources in medicaid_ltss_csra_resource_eligible even after public CSRA.
    class _Exact80000_04SnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return np.full(person.count, 80_000.04, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_4 = _batch4_sim(
        reform=_Exact80000_04SnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 42_000.02},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    _ = sim_r54_4.calculate("medicaid_ltss_csra", PERIOD)
    assert bool(sim_r54_4.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim_r54_4

    # R54 P2 #5: Raising snapshot reform does NOT abort public CSRA for AZ without
    # community spouse ($0) or continuing NM with explicit $45,000 prior award.
    class _RaisingSnapReformR54(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    raise RuntimeError("snapshot should not be called")

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_5_az = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r54_5_az.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(0.0, abs=0.01)
    del sim_r54_5_az

    sim_r54_5_nm = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {PERIOD: 45_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_r54_5_nm.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(45_000.0, abs=0.01)
    del sim_r54_5_nm

    # R55 P2 #1: apply_reform invalidates the snapshot probe cache on both
    # variable replacement ($80,000.04 -> $100,000) and parameter edits.
    _snap_name_r55 = (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    )

    class _Snap80000_04ExactR55(Reform):
        def apply(self):
            def _f(person, period, parameters):
                return np.full(person.count, 80_000.04, dtype=np.float64)

            v_cls = type(
                _snap_name_r55,
                (Variable,),
                {
                    "value_type": float,
                    "entity": Person,
                    "label": "80000.04 snap R55",
                    "definition_period": MONTH,
                    "default_value": 0.0,
                    "formula": staticmethod(_f),
                },
            )
            self.update_variable(v_cls)

    class _Snap100000ExactR55(Reform):
        def apply(self):
            def _f(person, period, parameters):
                return np.full(person.count, 100_000.0, dtype=np.float64)

            v_cls = type(
                _snap_name_r55,
                (Variable,),
                {
                    "value_type": float,
                    "entity": Person,
                    "label": "100000 snap R55",
                    "definition_period": MONTH,
                    "default_value": 0.0,
                    "formula": staticmethod(_f),
                },
            )
            self.update_variable(v_cls)

    sim_r55_1 = _batch4_sim(
        reform=_Snap80000_04ExactR55,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r55_1.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        40_000.02, abs=0.01
    )
    sim_r55_1.apply_reform(_Snap100000ExactR55)
    assert float(sim_r55_1.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0, abs=0.01
    )
    del sim_r55_1

    # R55 P2 #2: Mixed AZ/TX evaluates a reformed snapshot formula strictly once
    # (both returning $80k-first/$100k-second and None-first/$100k-second).
    calls_r55_2a = [0]

    class _Stateful80Then100R55(Reform):
        def apply(self):
            def _f(person, period, parameters):
                calls_r55_2a[0] += 1
                val = 80_000.0 if calls_r55_2a[0] == 1 else 100_000.0
                return np.full(person.count, val, dtype=np.float64)

            v_cls = type(
                _snap_name_r55,
                (Variable,),
                {
                    "value_type": float,
                    "entity": Person,
                    "label": "stateful 80/100 snap R55",
                    "definition_period": MONTH,
                    "default_value": 0.0,
                    "formula": staticmethod(_f),
                },
            )
            self.update_variable(v_cls)

    sim_r55_2a = _batch4_sim(
        reform=_Stateful80Then100R55,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_2a = sim_r55_2a.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r55_2a
    assert calls_r55_2a[0] == 1
    assert float(csra_2a[0]) == pytest.approx(40_000.0, abs=0.01)
    assert float(csra_2a[1]) == pytest.approx(40_000.0, abs=0.01)

    calls_r55_2b = [0]

    class _StatefulNoneThen100R55(Reform):
        def apply(self):
            def _f(person, period, parameters):
                calls_r55_2b[0] += 1
                if calls_r55_2b[0] == 1:
                    return None
                return np.full(person.count, 100_000.0, dtype=np.float64)

            v_cls = type(
                _snap_name_r55,
                (Variable,),
                {
                    "value_type": float,
                    "entity": Person,
                    "label": "stateful None/100 snap R55",
                    "definition_period": MONTH,
                    "default_value": 0.0,
                    "formula": staticmethod(_f),
                },
            )
            self.update_variable(v_cls)

    sim_r55_2b = _batch4_sim(
        reform=_StatefulNoneThen100R55,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_2b = sim_r55_2b.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r55_2b
    assert calls_r55_2b[0] == 1
    assert float(csra_2b[0]) == pytest.approx(32_534.22, abs=0.01)
    assert float(csra_2b[1]) == pytest.approx(32_534.22, abs=0.01)

    # R55 P2 #3: Pre-MCCA NM with a community spouse and no prior award never
    # evaluates the unused snapshot (even under a raising snapshot reform).
    sim_r55_3 = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(sim_r55_3.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        0.0, abs=0.01
    )
    del sim_r55_3

    # R56 P2 #1: Parameter-only apply_reform followed by direct snapshot lookup
    # before recalculating CSRA must invalidate the probe cache and return $50,000.02.
    class _ParamSnapReformR56(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter
            from policyengine_core.variables import Variable

            def _add_p(parameters):
                if "test_r56_snap_amt" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "test_r56_snap_amt",
                        Parameter(
                            "test_r56_snap_amt",
                            {"values": {"2026-01-01": 80_000.04}},
                        ),
                    )
                return parameters

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        float(parameters(period).gov.test_r56_snap_amt),
                        dtype=np.float32,
                    )

            self.modify_parameters(_add_p)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    class _RaiseSnapParamReformR56(Reform):
        def apply(self):
            def _mod_p(parameters):
                parameters.gov.test_r56_snap_amt.update(
                    period="year:2026:1", value=100_000.04
                )
                return parameters

            self.modify_parameters(_mod_p)

    sim_r56_1 = _batch4_sim(
        reform=_ParamSnapReformR56,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r56_1.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        40_000.02, abs=0.01
    )
    sim_r56_1.apply_reform(_RaiseSnapParamReformR56)
    _ = sim_r56_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert float(sim_r56_1.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.02, abs=0.01
    )
    del sim_r56_1

    # R56 P2 #2: None-returning snapshot probe with defined_for excluding TX
    # populates TX cache with default_value ($0 -> $32,532 floor), NOT unmasked $100,000.
    class _NoneDefinedForAzReformR56(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class _only_az_r56(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Only AZ mask"

                def formula(person, period, parameters):
                    st = person.household("state_code", period)
                    return st == st.possible_values.AZ

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_only_az_r56"

                def formula(person, period, parameters):
                    return None

            if "_only_az_r56" not in self.variables:
                self.add_variable(_only_az_r56)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r56_2 = _batch4_sim(
        reform=_NoneDefinedForAzReformR56,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 80_000.0
                    },
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_r56_2 = sim_r56_2.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r56_2
    assert float(csra_r56_2[0]) == pytest.approx(40_000.0, abs=0.01)
    assert float(csra_r56_2[1]) == pytest.approx(32_534.22, abs=0.01)

    # R56 P2 #3: Continuing pre-MCCA NM with a recorded 1989-09 initial determination
    # never invokes the historical snapshot formula (even in mixed AZ/NM sim).
    sim_r56_3 = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "nm_pre": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "1989-09": True,
                        PERIOD: False,
                    },
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 1_999.0},
                }
            },
            "marital_units": {"m": {"members": ["nm_pre"]}},
            "households": {"h": {"members": ["nm_pre"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(sim_r56_3.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        0.0, abs=0.01
    )
    assert bool(sim_r56_3.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim_r56_3

    # R57 P2 #1 & #2: Tracing-enabled CSRA + resource eligibility and sparse same-month
    # TX input each invoke a stateful snapshot formula at most once so AZ at $42,000 passes.
    _r57_calls = {"n": 0}

    class _StatefulSnapOnceR57(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    _r57_calls["n"] += 1
                    val = 80_000.0 if _r57_calls["n"] == 1 else 0.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    _r57_calls["n"] = 0
    sim_r57_trace = _batch4_sim(
        trace=True,
        reform=_StatefulSnapOnceR57,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 40_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r57_trace.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    assert bool(
        sim_r57_trace.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_r57_trace
    assert _r57_calls["n"] == 1

    _r57_calls["n"] = 0
    sim_r57_sparse = _batch4_sim(
        reform=_StatefulSnapOnceR57,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 40_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    assert float(
        sim_r57_sparse.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    assert bool(
        sim_r57_sparse.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_r57_sparse
    assert _r57_calls["n"] == 1

    # R57 P2 #3: None-returning snapshot reform with older TX ($100k in May) and later
    # AZ-only ($80k in June) keeps TX CSRA at $32,532 floor regardless of call order.
    class _NoneSnapReformR57(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r57_none = _batch4_sim(
        reform=_NoneSnapReformR57,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 80_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-05": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_r57_none = sim_r57_none.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r57_none
    assert float(csra_r57_none[0]) == pytest.approx(40_000.0, abs=0.01)
    assert float(csra_r57_none[1]) == pytest.approx(32_534.22, abs=0.01)

    # R57 P2 #4 & #5: Continuing row without community spouse (1989-09), continuing NM
    # with unambiguous 1989-08 pre-MCCA history (no flag), and flagged pre-MCCA NM mixed
    # with explicit-snapshot AZ all avoid invoking a raising snapshot formula.
    sim_r57_no_raise = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "az_no_cs": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "1989-09": True,
                        PERIOD: False,
                    },
                },
                "az_with_snap": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 100_000.0
                    },
                },
                "nm_aug89": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "1989-08": True,
                        PERIOD: False,
                    },
                },
                "nm_flagged": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_no_cs"]},
                "m2": {"members": ["az_with_snap"]},
                "m3": {"members": ["nm_aug89"]},
                "m4": {"members": ["nm_flagged"]},
            },
            "households": {
                "h1": {"members": ["az_no_cs"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["az_with_snap"], "state_code": {YEAR: "AZ"}},
                "h3": {"members": ["nm_aug89"], "state_code": {YEAR: "NM"}},
                "h4": {"members": ["nm_flagged"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    csra_r57_nr = sim_r57_no_raise.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r57_no_raise
    assert list(csra_r57_nr) == pytest.approx([0.0, 50_000.0, 0.0, 0.0], abs=0.01)

    # R58 P2 #1: Direct snapshot read before CSRA (with trace=True and trace=False) reuses Core cache instead of invoking stateful snap_fn twice.
    r58_calls = []

    class _StatefulSnapR58(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r58_calls.append(str(period))
                    val = 80_000.0 if len(r58_calls) == 1 else 0.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    for tr_flag in (False, True):
        r58_calls.clear()
        sim_r58_1 = _batch4_sim(
            reform=_StatefulSnapR58,
            trace=tr_flag,
            situation={
                "people": {
                    "az": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    }
                },
                "marital_units": {"m": {"members": ["az"]}},
                "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
            },
        )
        assert float(
            sim_r58_1.calculate(
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                PERIOD,
            )[0]
        ) == pytest.approx(80_000.0, abs=0.01)
        assert float(
            sim_r58_1.calculate("medicaid_ltss_csra", PERIOD)[0]
        ) == pytest.approx(40_000.0, abs=0.01)
        assert len(r58_calls) == 1

    # R58 P2 #2: None-returning snapshot fallback honors calculate_output exclusion (no carry -> TX $32,532 floor, not $50k) and uprating.
    class _NoneWithCalcOutR58(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def calculate_output(sim, var, p):
                    return sim.calculate(var, p)

                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r58_2a = _batch4_sim(
        reform=_NoneWithCalcOutR58,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    assert list(sim_r58_2a.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_534.22, 32_534.22], abs=0.01
    )
    del sim_r58_2a

    class _NoneWithUpratingR58(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            class _SnapUpratedBase(Variable):
                uprating = "gov.test_r58_snap_double"

            _SnapUpratedBase.__name__ = (
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            )

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return None

            def _add_p(parameters):
                if "test_r58_snap_double" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "test_r58_snap_double",
                        Parameter(
                            "test_r58_snap_double",
                            {"values": {"2025-01-01": 1.0, "2026-01-01": 2.0}},
                        ),
                    )
                return parameters

            self.modify_parameters(_add_p)
            self.update_variable(_SnapUpratedBase)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r58_2b = _batch4_sim(
        reform=_NoneWithUpratingR58,
        situation={
            "people": {
                "az": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 50_000.0
                    },
                },
                "tx": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 50_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {"2025": "AZ", YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {"2025": "TX", YEAR: "TX"}},
            },
        },
    )
    assert list(sim_r58_2b.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [50_000.0, 50_000.0], abs=0.01
    )
    del sim_r58_2b

    # R58 P2 #3: Historical fallback respects active_rows (explicit AZ month:1989-09:5 + inactive pre-MCCA NM row never invokes raising Sept formula).
    class _RaiseSept89SnapR58(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    if str(period) == "1989-09":
                        raise AssertionError("raising Sept 1989 formula called")
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r58_3 = _batch4_sim(
        reform=_RaiseSept89SnapR58,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.0
                    },
                },
                "nm_pre": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["nm_pre"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["nm_pre"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert list(sim_r58_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [40_000.0, 0.0], abs=0.01
    )
    del sim_r58_3

    # R58 P2 #4: Historical scan runs newest-first so a newer June explicit snapshot ($80k -> $40k) skips a superseded raising January formula.
    class _RaiseJan26SnapR58(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    if str(period) == "2026-01":
                        raise AssertionError("superseded January formula called")
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r58_4 = _batch4_sim(
        reform=_RaiseJan26SnapR58,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True,
                        "2026-06": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 80_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r58_4.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        40_000.0, abs=0.01
    )
    del sim_r58_4

    # R59 P2 #1a & #1b: Direct prior read of snapshot must NOT (a) treat Core-carried June
    # array under a None-returning reform as a formula result (AZ keeps $100k May -> $50k CSRA),
    # nor (b) lose float64 precision on an actual $200,000.02 formula result ($102,000.01 passes).
    r59_none_calls = [0]

    class _NoneSnapR59(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r59_none_calls[0] += 1
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r59_2a = _batch4_sim(
        reform=_NoneSnapR59,
        situation={
            "people": {
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 20_000.0
                    },
                },
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-05": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["tx"]}, "m2": {"members": ["az"]}},
            "households": {
                "h1": {"members": ["tx"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    sim_r59_2a.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert float(
        sim_r59_2a.calculate("medicaid_ltss_csra", PERIOD)[1]
    ) == pytest.approx(50_000.0, abs=0.01)
    del sim_r59_2a
    assert r59_none_calls[0] == 1

    r59_f64_calls = [0]

    class _ExactF64SnapR59(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r59_f64_calls[0] += 1
                    return np.full(person.count, 200_000.02, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r59_2b = _batch4_sim(
        reform=_ExactF64SnapR59,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 102_000.01
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    sim_r59_2b.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert bool(sim_r59_2b.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim_r59_2b
    assert r59_f64_calls[0] == 1

    # R59 P2 #2: Uprating candidate (Dec $50k * 2x = $100k -> CSRA $50k) beats Jul-Aug
    # multi-month carry span ($160k -> $80k) when CSRA runs first.
    class _UprateBeatsSpanR59(Reform):
        def apply(self):
            def _add_idx(parameters):
                if "r59_snap_idx" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "r59_snap_idx",
                        Parameter(
                            "gov.r59_snap_idx",
                            data={"values": {"2025-12-01": 1.0, "2026-07-01": 2.0}},
                        ),
                    )
                return parameters

            self.modify_parameters(_add_idx)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                uprating = "gov.r59_snap_idx"

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r59_3 = _batch4_sim(
        reform=_UprateBeatsSpanR59,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 50_000.0,
                        "month:2026-07:2": 160_000.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r59_3.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0, abs=0.01
    )
    del sim_r59_3

    # R59 P2 #3: Running CSRA with a None-returning reform and no snapshot inputs leaves
    # July uncached so a later June $100,000 input makes July snapshot return $100,000.
    sim_r59_4 = _batch4_sim(
        reform=_NoneSnapR59,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    sim_r59_4.calculate("medicaid_ltss_csra", PERIOD)
    sim_r59_4.set_input(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        "2026-06",
        [100_000.0],
    )
    assert float(
        sim_r59_4.calculate(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
            PERIOD,
        )[0]
    ) == pytest.approx(100_000.0, abs=0.01)


def test_batch4_round60_regressions():
    """Verify Batch 4 Round-60 and Round-61 reform, cache, drop, and branch regressions."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # R60 P2 #1: Mixed defined_for mask on stateful snapshot reform must NOT re-evaluate after direct read.
    df_calls = [0]

    class _MixedDefinedForSnapR60(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "is_blind"
                default_value = 0.0
                label = "Stateful defined_for snap R60"

                def formula(person, period, parameters):
                    df_calls[0] += 1
                    val = 200_000.02 if df_calls[0] == 1 else 80_000.0
                    return np.full(person.count, val, dtype=np.float64)

            self.replace_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_p2_1 = _batch4_sim(
        reform=_MixedDefinedForSnapR60,
        situation={
            "people": {
                "az_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "az_other": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_blind"]},
                "m2": {"members": ["az_other"]},
            },
            "households": {
                "h1": {"members": ["az_blind"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["az_other"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    sim_p2_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    csra_df = sim_p2_1.calculate("medicaid_ltss_csra", PERIOD)
    del sim_p2_1
    assert df_calls[0] == 1
    assert float(csra_df[0]) == pytest.approx(100_000.01, abs=0.01)

    # P2 #2: drop_computed_arrays() invalidates cached None outcomes so stateful reform re-evaluates.
    drop_calls = [0]

    class _DropNoneSnapR60(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    drop_calls[0] += 1
                    if drop_calls[0] == 1:
                        return None
                    return np.full(person.count, 80_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_p2_2 = _batch4_sim(
        reform=_DropNoneSnapR60,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_p2_2.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0, abs=0.01
    )
    sim_p2_2.drop_computed_arrays()
    assert float(sim_p2_2.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        40_000.0, abs=0.01
    )
    del sim_p2_2

    # P2 #3: Mixed AZ/TX CSRA after direct uncached None read uses one consistent outcome ($32,532 for both).
    mix_calls = [0]

    class _MixNoneSnapR60(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    mix_calls[0] += 1
                    if mix_calls[0] == 1:
                        return None
                    return np.full(person.count, 200_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_p2_3 = _batch4_sim(
        reform=_MixNoneSnapR60,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_p2_3.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    csra_mix = sim_p2_3.calculate("medicaid_ltss_csra", PERIOD)
    del sim_p2_3
    assert mix_calls[0] == 1
    assert float(csra_mix[0]) == pytest.approx(32_534.22, abs=0.01)
    assert float(csra_mix[1]) == pytest.approx(32_534.22, abs=0.01)

    # P2 #4: Complete annual ssi_unearned_income override ($12,000) does NOT evaluate raising pension source.
    class _RaisingPensionR60(Reform):
        def apply(self):
            class taxable_private_pension_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "Raising pension R60"

                def formula(person, period, parameters):
                    raise RuntimeError("unused pension source should not be evaluated")

            self.replace_variable(taxable_private_pension_income)

    sim_p2_4 = _batch4_sim(
        reform=_RaisingPensionR60,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_unearned_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_p2_4.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    del sim_p2_4

    # R61 P2 #1: Dropping child branch's computed arrays preserves parent's snapshot record.
    child_calls = [0]

    class _ChildDropSnapR61(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    child_calls[0] += 1
                    if child_calls[0] == 1:
                        return None
                    return np.full(person.count, 200_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r61_1 = _batch4_sim(
        reform=_ChildDropSnapR61,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_r61_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    child_br = sim_r61_1.get_branch("child_r61")
    child_br.drop_computed_arrays()
    # R62 P2 #2: Nested child->default branch drop must NOT evict root's probe record.
    child_br.get_branch("default").drop_computed_arrays()
    del child_br
    parent_csra = sim_r61_1.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r61_1
    assert list(np.round(parent_csra, 2)) == [32_534.22, 32_534.22]

    # R61 P2 #2: Blacklisted + cache opt-out preserves carried June $100,000 snapshot for AZ & TX.
    opt_calls = [0]

    class _OptOutCarrySnapR61(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    opt_calls[0] += 1
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r61_2 = _batch4_sim(
        reform=_OptOutCarrySnapR61,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_r61_2.opt_out_cache = True
    sim_r61_2.tax_benefit_system.cache_blacklist = {
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    }
    sim_r61_2.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    csra_opt = sim_r61_2.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r61_2
    assert list(np.round(csra_opt, 2)) == [50_000.0, 50_000.0]

    # R62 P2 #1: Blacklisted on tax_benefit_system with defined_for masks out TX ($32,532)
    # and keeps AZ ($50,000), and uprating still runs when calculate_output is set.
    class _DefinedForOptOutSnapR62(Reform):
        def apply(self):
            class is_az_snap_r62(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "AZ snapshot defined_for R62"

                def formula(person, period, parameters):
                    st = person.household("state_code", period)
                    return st == st.possible_values.AZ

            if "is_az_snap_r62" not in self.variables:
                self.add_variable(is_az_snap_r62)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "is_az_snap_r62"

                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r62_df = _batch4_sim(
        reform=_DefinedForOptOutSnapR62,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_r62_df.opt_out_cache = True
    sim_r62_df.tax_benefit_system.cache_blacklist = {
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    }
    sim_r62_df.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    csra_r62_df = sim_r62_df.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r62_df
    assert list(np.round(csra_r62_df, 2)) == [50_000.0, 32_534.22]

    # R61 P2 #3: Mixed annual ssi_unearned_income override ($12,000) + monthly reported ($500)
    # must NOT evaluate raising pension reform.
    sim_r61_3 = _batch4_sim(
        reform=_RaisingPensionR60,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_unearned_income": {YEAR: 12_000.0},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    gu_r61 = sim_r61_3.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    assert list(np.round(gu_r61, 2)) == [1_000.0, 500.0]
    # R62 P2 #3: Countable income must also skip unused raising pension reform.
    ci_r62 = sim_r61_3.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    del sim_r61_3
    assert list(np.round(ci_r62, 2)) == [1_000.0, 500.0]

    # R61 P2 #4: Delegating gross earned reform still applies 0.9235 NESE factor in AZ/TN/NM.
    class _DelegateGrossEarnedR61(Reform):
        def apply(self):
            base_ge = self.variables["medicaid_ltss_gross_earned_income"]
            base_fn = base_ge.get_formula("2026-07")

            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return base_fn(person, period, parameters)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r61_4 = _batch4_sim(
        reform=_DelegateGrossEarnedR61,
        situation={
            "people": {
                k: {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "self_employment_income": {YEAR: 36_000.0},
                }
                for k in ("az", "tn", "nm")
            },
            "marital_units": {
                "m1": {"members": ["az"]},
                "m2": {"members": ["tn"]},
                "m3": {"members": ["nm"]},
            },
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tn"], "state_code": {YEAR: "TN"}},
                "h3": {"members": ["nm"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert list(
        sim_r61_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, True]
    for idx in range(3):
        assert float(
            sim_r61_4.calculate("medicaid_ltss_gross_earned_income", PERIOD)[idx]
        ) == pytest.approx(2_770.50, abs=0.02)
    del sim_r61_4

    # R63 P1 #1: Qualified dependent-care salary reduction ($1,200 inside $36,000 employment_income)
    # is excluded from FICA & SSI countable wages (42 U.S.C. § 409(a)(15), SSA POMS SI 00820.102)
    # in BOTH baseline and delegating gross-earned reform -> $2,900/mo <= $2,982 -> True.
    dep_care_sit = {
        "people": {
            k: {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "employment_income": {YEAR: 36_000.0},
                "dependent_care_employer_benefits": {YEAR: 1_200.0},
            }
            for k in ("az", "tn", "nm")
        },
        "marital_units": {
            "m1": {"members": ["az"]},
            "m2": {"members": ["tn"]},
            "m3": {"members": ["nm"]},
        },
        "households": {
            "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["tn"], "state_code": {YEAR: "TN"}},
            "h3": {"members": ["nm"], "state_code": {YEAR: "NM"}},
        },
    }
    for ref_opt in (None, _DelegateGrossEarnedR61):
        sim_r62_4 = _batch4_sim(reform=ref_opt, situation=dep_care_sit)
        assert list(
            sim_r62_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
        ) == [True, True, True]
        for idx in range(3):
            assert float(
                sim_r62_4.calculate("medicaid_ltss_gross_earned_income", PERIOD)[idx]
            ) == pytest.approx(2_900.0, abs=0.02)
            assert float(
                sim_r62_4.calculate(
                    "medicaid_ltss_individual_countable_income", PERIOD
                )[idx]
            ) == pytest.approx(2_900.0, abs=0.02)


def test_batch4_round63_regressions():
    """Verify Batch 4 Round-63 fixes (P1 #1 dependent-care exclusion, P2 #2 blacklisted finite snapshot evaluated once, P2 #3 child branch inherits root snapshot without re-running formula, P2 #4 delegating gross-earned exact float64 precision at $2,982 cap, P2 #5 NM singleton nm_medicaid_ltss_is_married community-property income)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person

    # P2 #2: Blacklisted stateful finite snapshot runs ONCE across mixed AZ/TX CSRA calculation.
    calls_bl = [0]

    class _StatefulSnapR63(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_bl[0] += 1
                    val = 200_000.0 if calls_bl[0] == 1 else 80_000.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )
            self.cache_blacklist = {
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            }

    sim_bl = _batch4_sim(
        reform=_StatefulSnapR63,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_bl = sim_bl.calculate("medicaid_ltss_csra", PERIOD)
    assert calls_bl[0] == 1
    assert float(csra_bl[0]) == pytest.approx(100_000.0, abs=0.01)
    assert float(csra_bl[1]) == pytest.approx(100_000.0, abs=0.01)
    del sim_bl

    # P2 #3: Child branch reuses root's cached snapshot without re-running stateful formula.
    calls_ch = [0]

    class _StatefulSnapChildR63(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_ch[0] += 1
                    val = 200_000.0 if calls_ch[0] == 1 else 80_000.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_root = _batch4_sim(
        reform=_StatefulSnapChildR63,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {"m1": {"members": ["az_p"]}},
            "households": {"h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_root.calculate(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
            PERIOD,
        )[0]
    ) == pytest.approx(200_000.0, abs=0.01)
    child = sim_root.get_branch("child_r63")
    assert float(
        child.calculate(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
            PERIOD,
        )[0]
    ) == pytest.approx(200_000.0, abs=0.01)
    assert float(child.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        100_000.0, abs=0.01
    )
    assert calls_ch[0] == 1
    del child, sim_root

    # P2 #4: Unchanged delegating gross-earned reform preserves exact float64 ($2,982.0000446 -> False)
    # on $35,400 wages + $415.81 Schedule C profit across AZ, TN, and NM.
    class _DelegateGrossEarnedR63(Reform):
        def apply(self):
            orig = self.variables["medicaid_ltss_gross_earned_income"].get_formula(
                PERIOD
            )

            class medicaid_ltss_gross_earned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return orig(person, period, parameters)

            self.update_variable(medicaid_ltss_gross_earned_income)

    cap_sit = {
        "people": {
            k: {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "employment_income": {YEAR: 35_400.0},
                "self_employment_income": {YEAR: 415.81},
            }
            for k in ("az", "tn", "nm")
        },
        "marital_units": {
            "m1": {"members": ["az"]},
            "m2": {"members": ["tn"]},
            "m3": {"members": ["nm"]},
        },
        "households": {
            "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["tn"], "state_code": {YEAR: "TN"}},
            "h3": {"members": ["nm"], "state_code": {YEAR: "NM"}},
        },
    }
    for ref_opt in (None, _DelegateGrossEarnedR63):
        sim_cap = _batch4_sim(reform=ref_opt, situation=cap_sit)
        assert list(
            sim_cap.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
        ) == [False, False, False]
        del sim_cap

    # R64 P2 #1: opt_out_cache=True + blacklisted snapshot executes formula once across
    # direct CSRA and resource-eligibility calculations ($200,000.006 -> [True, True]).
    calls_bl64 = [0]

    class _StatefulSnapR64OptOut(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_bl64[0] += 1
                    val = 200_000.006 if calls_bl64[0] == 1 else 199_999.994
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )
            self.cache_blacklist = {
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            }

    sim_bl64 = _batch4_sim(
        reform=_StatefulSnapR64OptOut,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 102_000.0},
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 102_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_bl64.opt_out_cache = True
    assert list(
        sim_bl64.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    ) == [True, True]
    assert calls_bl64[0] == 1
    del sim_bl64

    # R64 P2 #2: Grandchild inherits child's recomputed exact64 ($199,999.994 -> False)
    # rather than root's same-float32 $200,000.006 (-> True), and clone_system=True
    # child reuses parent's cached snapshot without re-running formula.
    calls_gc = [0]

    class _StatefulSnapGrandchildR64(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_gc[0] += 1
                    val = 200_000.006 if calls_gc[0] == 1 else 199_999.994
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_gc_root = _batch4_sim(
        reform=_StatefulSnapGrandchildR64,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 102_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["az_p"]}},
            "households": {"h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        bool(sim_gc_root.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )
    assert calls_gc[0] == 1
    ch_cloned = sim_gc_root.get_branch("ch_cloned_r64", clone_system=True)
    assert (
        bool(ch_cloned.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )
    assert calls_gc[0] == 1
    ch_recomp = sim_gc_root.get_branch("ch_recomp_r64")
    ch_recomp.drop_computed_arrays()
    assert (
        bool(ch_recomp.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is False
    )
    assert calls_gc[0] == 2
    gch = ch_recomp.get_branch("gch_r64")
    assert (
        bool(gch.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]) is False
    )
    assert calls_gc[0] == 2
    del gch, ch_recomp, ch_cloned, sim_gc_root

    # R64 P2 #3: Cached None fallback on root preserves sparse June/July snapshots on child.
    class _NoneSnapR64(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_none = _batch4_sim(
        reform=_NoneSnapR64,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 200_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 180_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    assert list(sim_none.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    ch_none = sim_none.get_branch("ch_none_r64")
    assert list(ch_none.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    del ch_none, sim_none

    # R64 P2 #4: Child branch retains root's warmed exact64 behind delegating gross-earned reform.
    sim_fork = _batch4_sim(reform=_DelegateGrossEarnedR63, situation=cap_sit)
    _ = sim_fork.calculate("medicaid_ltss_gross_earned_income", PERIOD)
    ch_fork = sim_fork.get_branch("ch_fork_r64")
    assert list(
        ch_fork.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, False]
    del ch_fork, sim_fork

    # R64 P2 #5: Unchanged delegating gross-earned reform recovers exact cents above $131,072
    # ($131,072.03 wages - $95,288.03 Schedule C loss = exactly $2,982/mo -> True).
    cap_hi_sit = {
        "people": {
            k: {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "employment_income": {YEAR: 131_072.03},
                "self_employment_income": {YEAR: -95_288.03},
            }
            for k in ("az", "tn", "nm")
        },
        "marital_units": {
            "m1": {"members": ["az"]},
            "m2": {"members": ["tn"]},
            "m3": {"members": ["nm"]},
        },
        "households": {
            "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["tn"], "state_code": {YEAR: "TN"}},
            "h3": {"members": ["nm"], "state_code": {YEAR: "NM"}},
        },
    }
    for ref_opt in (None, _DelegateGrossEarnedR63):
        sim_hi = _batch4_sim(reform=ref_opt, situation=cap_hi_sit)
        assert list(
            sim_hi.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
        ) == [True, True, True]
        del sim_hi

    # R65 P2 #1: Direct blacklisted snapshot read with opt_out_cache=True reuses exact64 (1 call, [True, True]).
    calls_r65_1 = [0]

    class _SnapFlipR65(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_r65_1[0] += 1
                    val = 200_000.006 if calls_r65_1[0] == 1 else 199_999.994
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r65_1 = _batch4_sim(
        reform=_SnapFlipR65,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000.0
                    },
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_r65_1.opt_out_cache = True
    sim_r65_1.tax_benefit_system.cache_blacklist = {
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    }
    _ = sim_r65_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert list(
        sim_r65_1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    ) == [True, True]
    assert calls_r65_1[0] == 1
    del sim_r65_1

    # R65 P2 #2: Parent drop+recompute after fork does NOT alter untouched child; direct Simulation.clone() retains exact64.
    calls_r65_2 = [0]

    class _SnapFlipR65_2(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_r65_2[0] += 1
                    val = 200_000.006 if calls_r65_2[0] == 1 else 199_999.994
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r65_2 = _batch4_sim(
        reform=_SnapFlipR65_2,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["az_p"]}},
            "households": {"h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    _ = sim_r65_2.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    ch_r65_2 = sim_r65_2.get_branch("ch_r65_2")
    cloned_r65_2 = sim_r65_2.clone(clone_tax_benefit_system=False)
    sim_r65_2.drop_computed_arrays()
    assert (
        bool(sim_r65_2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is False
    )
    assert (
        bool(ch_r65_2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )
    assert (
        bool(cloned_r65_2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )
    assert calls_r65_2[0] == 2
    del cloned_r65_2, ch_r65_2, sim_r65_2

    # R65 P2 #3: Sparse target-month input + clearing CSRA + fork retains cached None fallback without rerunning formula.
    calls_r65_3 = [0]

    class _NoneThen160kR65(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_r65_3[0] += 1
                    if calls_r65_3[0] == 1:
                        return None
                    return np.full(person.count, 160_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r65_3 = _batch4_sim(
        reform=_NoneThen160kR65,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 200_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 180_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    assert list(sim_r65_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    sim_r65_3.delete_arrays("medicaid_ltss_csra", PERIOD)
    ch_r65_3 = sim_r65_3.get_branch("ch_r65_3")
    assert list(ch_r65_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r65_3[0] == 1
    del ch_r65_3, sim_r65_3

    # R65 P2 #4: Parent wage edit after warming gross earnings and forking does NOT alter untouched child eligibility.
    sim_r65_4 = _batch4_sim(reform=_DelegateGrossEarnedR63, situation=cap_sit)
    _ = sim_r65_4.calculate("medicaid_ltss_gross_earned_income", PERIOD)
    ch_r65_4 = sim_r65_4.get_branch("ch_r65_4")
    sim_r65_4.set_input("employment_income", YEAR, [35_401.0, 35_401.0, 35_401.0])
    assert list(
        ch_r65_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, False]
    del ch_r65_4, sim_r65_4

    # R67 P2 #1: Core cache storage predicate matches holder.py (_do_not_store OR (opt_out_cache AND cache_blacklist)).
    for mode_label in ("blacklist_only", "opt_out_only", "do_not_store"):
        calls_r67_1 = [0]

        class _SnapUncachedR67(Reform):
            def apply(self):
                class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                    Variable
                ):
                    def formula(person, period, parameters):
                        calls_r67_1[0] += 1
                        if calls_r67_1[0] == 1:
                            return np.full(person.count, 200_000.006, dtype=np.float64)
                        return np.full(person.count, 199_999.994, dtype=np.float64)

                self.update_variable(
                    medicaid_ltss_couple_countable_resources_at_first_institutionalization
                )

        sim_r67_1 = _batch4_sim(
            reform=_SnapUncachedR67,
            situation={
                "people": {
                    "p1": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 100_000.003
                        },
                    },
                    "p2": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 99_999.0
                        },
                    },
                },
                "marital_units": {
                    "m1": {"members": ["p1"]},
                    "m2": {"members": ["p2"]},
                },
                "households": {
                    "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
                    "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
                },
            },
        )
        snap_nm = (
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
        )
        if mode_label == "blacklist_only":
            sim_r67_1.tax_benefit_system.cache_blacklist = [snap_nm]
            sim_r67_1.opt_out_cache = False
        elif mode_label == "opt_out_only":
            sim_r67_1.tax_benefit_system.cache_blacklist = []
            sim_r67_1.opt_out_cache = True
        else:
            sim_r67_1.get_holder(snap_nm)._do_not_store = True
        _ = sim_r67_1.calculate(snap_nm, PERIOD)
        elig_r67_1 = list(
            sim_r67_1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
                bool
            )
        )
        if mode_label == "do_not_store":
            assert elig_r67_1 == [True, True]
            assert calls_r67_1[0] == 1
        else:
            # Core stores the float32 array when only one of opt_out_cache/cache_blacklist is set -> 1 call, exact64 preserved.
            assert elig_r67_1 == [True, True]
            assert calls_r67_1[0] == 1
        del sim_r67_1

    # R67 P2 #2 & #3: Sparse None fallback invalidated on child input edit + drop_computed_arrays(),
    # AND untouched fork with finite sparse snapshot reuses bound exact64 in 1 call.
    calls_r67_2 = [0]

    class _SparseNoneDropR67(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r67_2[0] += 1
                    emp = person("employment_income", period.this_year)
                    if np.any(emp > 0):
                        return np.full(person.count, 160_000.0, dtype=np.float64)
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sparse_r67_sit = {
        "people": {
            "p1": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-06": 200_000.0
                },
            },
            "p2": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-07": 180_000.0
                },
            },
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
        },
    }
    sim_r67_2 = _batch4_sim(reform=_SparseNoneDropR67, situation=sparse_r67_sit)
    assert list(sim_r67_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    ch_r67_2 = sim_r67_2.get_branch("ch_r67_2")
    ch_r67_2.set_input("employment_income", YEAR, [100.0, 0.0])
    ch_r67_2.drop_computed_arrays()
    assert list(ch_r67_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 90_000.0], abs=0.01
    )
    assert calls_r67_2[0] == 2
    del ch_r67_2, sim_r67_2

    calls_r67_3 = [0]

    class _SparseFiniteForkR67(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r67_3[0] += 1
                    if calls_r67_3[0] == 1:
                        return np.full(person.count, 200_000.0, dtype=np.float64)
                    return np.full(person.count, 160_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r67_3 = _batch4_sim(reform=_SparseFiniteForkR67, situation=sparse_r67_sit)
    assert list(sim_r67_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    sim_r67_3.delete_arrays("medicaid_ltss_csra", PERIOD)
    ch_r67_3 = sim_r67_3.get_branch("ch_r67_3")
    assert list(ch_r67_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r67_3[0] == 1
    del ch_r67_3, sim_r67_3

    # Round-68 P2 #1: selective branch invalidation (_drop_computed(since=...))
    # must preserve _ltss_bound_exact64 for finite computed snapshots whose Core
    # array survived Core's cutoff so a $200,000.006 snapshot stays [True, True]
    # without rerunning the formula or losing sub-cent float64 precision.
    calls_r68_1 = [0]

    class _PreciseSnapSelectiveDropR68(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r68_1[0] += 1
                    if calls_r68_1[0] == 1:
                        return np.full(person.count, 200_000.006, dtype=np.float64)
                    return np.full(person.count, 160_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    r68_prec_sit = {
        "people": {
            "p1": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_countable_resources": {PERIOD: 102_000.003},
            },
            "p2": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_countable_resources": {PERIOD: 90_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
        },
    }
    sim_r68_1 = _batch4_sim(reform=_PreciseSnapSelectiveDropR68, situation=r68_prec_sit)
    sim_r68_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        PERIOD,
    )
    assert calls_r68_1[0] == 1
    # Warm an unrelated downstream variable AFTER the snapshot so Core's
    # selective _drop_computed(since=...) on the child branch retains the older
    # snapshot Core array while dropping later computed entries.
    sim_r68_1.calculate("adjusted_gross_income", YEAR)
    ch_r68_1 = sim_r68_1.get_branch("ch_r68_1")
    ch_r68_1.set_input("employment_income", YEAR, [100.0, 0.0])
    assert list(ch_r68_1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]
    assert calls_r68_1[0] == 1
    del ch_r68_1, sim_r68_1

    # Round-68 P2 #2: explicit deletion of a snapshot period must evict
    # _ltss_probe_cache (and _ltss_bound_exact64) so clearing July's snapshot
    # and derived CSRA forces the formula to rerun instead of returning stale
    # [$100,000, $32,532].
    calls_r68_2 = [0]

    class _ExplicitDeleteProbeR68(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r68_2[0] += 1
                    if calls_r68_2[0] == 1:
                        return None
                    return np.full(person.count, 160_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r68_2 = _batch4_sim(reform=_ExplicitDeleteProbeR68, situation=sparse_r67_sit)
    assert list(sim_r68_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r68_2[0] == 1
    sim_r68_2.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        PERIOD,
    )
    sim_r68_2.delete_arrays("medicaid_ltss_csra", PERIOD)
    assert list(sim_r68_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 80_000.0], abs=0.01
    )
    assert calls_r68_2[0] == 2
    del sim_r68_2

    # Round-69 P2: warming a sparse July snapshot on a child branch, editing an
    # unrelated input (adjusted_gross_income) read AFTER the probe, and clearing
    # the derived CSRA cache must preserve [$100,000, $90,000] in a single probe call.
    calls_r69 = [0]

    class _SparseChildUnrelatedEditR69(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r69[0] += 1
                    val = 200_000.0 if calls_r69[0] == 1 else 160_000.0
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r69 = _batch4_sim(reform=_SparseChildUnrelatedEditR69, situation=sparse_r67_sit)
    ch_r69 = sim_r69.get_branch("ch_r69")
    assert list(ch_r69.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r69[0] == 1
    ch_r69.calculate("adjusted_gross_income", YEAR)
    ch_r69.set_input("adjusted_gross_income", YEAR, [12_345.0])
    ch_r69.delete_arrays("medicaid_ltss_csra", PERIOD)
    assert list(ch_r69.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r69[0] == 1
    del ch_r69, sim_r69

    # Round-70 P2 #1: directly cloning a warmed child branch preserves valid July
    # sparse snapshot across an unrelated AGI edit on the clone in 1 call.
    calls_r70_1 = [0]

    class _SparseChildCloneR70(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r70_1[0] += 1
                    val = 200_000.006 if calls_r70_1[0] == 1 else 160_000.0
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    r70_clone_sit = {
        "people": {
            "p1": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    PERIOD: "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    PERIOD: 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-06": True,
                    PERIOD: True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-06": True,
                    PERIOD: True,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-06": 200_000.0
                },
                "medicaid_ltss_countable_resources": {PERIOD: 102_000.003},
            },
            "p2": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    PERIOD: 180_000.0
                },
                "medicaid_ltss_countable_resources": {PERIOD: 92_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
        },
    }
    sim_r70_1 = _batch4_sim(reform=_SparseChildCloneR70, situation=r70_clone_sit)
    ch_r70_1 = sim_r70_1.get_branch("ch_r70_1")
    assert list(ch_r70_1.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r70_1[0] == 1
    cl_r70_1 = ch_r70_1.clone(clone_tax_benefit_system=False)
    cl_r70_1.calculate("adjusted_gross_income", YEAR)
    cl_r70_1.set_input("adjusted_gross_income", YEAR, [12_345.0])
    cl_r70_1.delete_arrays("medicaid_ltss_csra", PERIOD)
    cl_r70_1.delete_arrays("medicaid_ltss_csra_resource_eligible", PERIOD)
    assert list(cl_r70_1.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert list(
        cl_r70_1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    ) == [True, True]
    assert calls_r70_1[0] == 1
    del cl_r70_1, ch_r70_1, sim_r70_1

    # Round-70 P2 #2: probe that mutates a branch input during call 1 does not
    # cache stale pre-edit result under post-edit sequence/generation.
    calls_r70_2 = [0]

    class _ProbeMutatesInputR70(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r70_2[0] += 1
                    emp = person("employment_income", period.this_year)
                    if calls_r70_2[0] == 1:
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                    return np.where(emp > 0, 160_000.0, 200_000.006)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r70_2 = _batch4_sim(reform=_ProbeMutatesInputR70, situation=r70_clone_sit)
    assert list(sim_r70_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 90_000.0], abs=0.01
    )
    assert not bool(
        sim_r70_2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    assert calls_r70_2[0] == 2
    del sim_r70_2

    # Round-72 P2 #2a: July probe that mutates employment_income and returns None
    # must retry against the edited input instead of caching June fallback ($100k).
    calls_r72_a = [0]

    class _ProbeMutatesThenNoneR72(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r72_a[0] += 1
                    emp = person("employment_income", period.this_year)
                    if calls_r72_a[0] == 1:
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                        return None
                    return np.where(emp > 0, 160_000.0, 200_000.006)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r72_a = _batch4_sim(reform=_ProbeMutatesThenNoneR72, situation=r70_clone_sit)
    assert list(sim_r72_a.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 90_000.0], abs=0.01
    )
    assert not bool(
        sim_r72_a.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    assert calls_r72_a[0] == 2
    del sim_r72_a

    # Round-72 P2 #2b: root-first calculate of mutating snapshot must not publish
    # stale pre-edit finite result into _ltss_probe_cache under post-edit seq.
    calls_r72_b = [0]

    class _RootFirstMutateR72(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r72_b[0] += 1
                    emp = person("employment_income", period.this_year)
                    if calls_r72_b[0] == 1:
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                    return np.where(emp > 0, 160_000.0, 200_000.006)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r72_b = _batch4_sim(reform=_RootFirstMutateR72, situation=r70_clone_sit)
    # R73 P2 #1a: Root-first snapshot call WITHOUT delete_arrays must NOT return stale $100,000!
    sim_r72_b.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert list(sim_r72_b.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 90_000.0], abs=0.01
    )
    assert calls_r72_b[0] == 2
    del sim_r72_b

    # R73 P2 #1b: Retry that flips a reformed defined_for mask must recompute df_mask on both root and branch.
    calls_r73_df = [0]

    class _FlipDefinedForR73(Reform):
        def apply(self):
            class r73_snap_df(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R73 dynamic defined_for"

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) == 0

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r73_snap_df"

                def formula(person, period, parameters):
                    calls_r73_df[0] += 1
                    emp = person("employment_income", period.this_year)
                    if np.all(emp == np.array([0.0, 100.0])):
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                    return np.where(emp == 0, 160_000.0, 180_000.0)

            if "r73_snap_df" not in self.variables:
                self.add_variable(r73_snap_df)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    from copy import deepcopy

    r73_df_sit = deepcopy(r70_clone_sit)
    r73_df_sit["people"]["p1"]["employment_income"] = {YEAR: 0.0}
    r73_df_sit["people"]["p2"]["employment_income"] = {YEAR: 100.0}
    r73_df_sit["people"]["p2"].pop(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", None
    )
    r73_df_sit["people"]["p1"].pop(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", None
    )
    sim_r73_df_root = _batch4_sim(reform=_FlipDefinedForR73, situation=r73_df_sit)
    assert list(
        sim_r73_df_root.calculate("medicaid_ltss_csra", PERIOD)
    ) == pytest.approx([32_534.22, 80_000.0], abs=0.01)
    sim_r73_df_br_base = _batch4_sim(reform=_FlipDefinedForR73, situation=r73_df_sit)
    br_r73_df = sim_r73_df_br_base.get_branch("r73_df")
    assert list(br_r73_df.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_534.22, 80_000.0], abs=0.01
    )
    del sim_r73_df_root, sim_r73_df_br_base, br_r73_df


def test_batch4_round74_regressions():
    """Round-74 Core mutation/cache/branch/clone & None-returning reform regressions."""
    from copy import deepcopy
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us import Simulation
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"
    base_sit = {
        "people": {
            "p1": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "employment_income": {YEAR: 0.0},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
            },
            "p2": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "employment_income": {YEAR: 100.0},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
            },
            "p3_masked": {
                "age": {YEAR: 60},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "employment_income": {YEAR: 0.0},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
            },
        },
        "marital_units": {
            "m1": {"members": ["p1"]},
            "m2": {"members": ["p2"]},
            "m3": {"members": ["p3_masked"]},
        },
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
            "h3": {"members": ["p3_masked"], "state_code": {YEAR: "AZ"}},
        },
    }

    # P2 #1: Root-first mutating snapshot (including Core defined_for masking
    # on row 2) must NOT survive fork, clone, or unrelated root input write.
    class _MutSnapR74(Reform):
        def apply(self):
            class r74_mask_gate(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R74 mask gate"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 75

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r74_mask_gate"

                def formula(person, period, parameters):
                    emp = person("employment_income", period.this_year)
                    if np.all(emp[:2] == np.array([0.0, 100.0])):
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0, 0.0]
                        )
                    return np.where(emp > 0, 160_000.0, 200_000.0)

            if "r74_mask_gate" not in self.variables:
                self.add_variable(r74_mask_gate)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_mut = _batch4_sim(reform=_MutSnapR74, situation=deepcopy(base_sit))
    sim_mut.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    # (1a) Fork immediately after mutating root snapshot -> [$80k, $100k, floor]
    ch_mut = sim_mut.get_branch("ch_mut")
    assert list(ch_mut.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 100_000.0, 32_534.22], abs=0.01
    )
    # (1b) Clone immediately after mutating root snapshot -> [$80k, $100k, floor]
    cl_mut = sim_mut.clone(clone_tax_benefit_system=False)
    assert list(cl_mut.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 100_000.0, 32_534.22], abs=0.01
    )
    # (1c) Unrelated root input write before CSRA -> [$80k, $100k, floor]
    sim_mut.set_input("adjusted_gross_income", YEAR, [1_000.0])
    assert list(sim_mut.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 100_000.0, 32_534.22], abs=0.01
    )
    del ch_mut, cl_mut, sim_mut

    # P2 #2: Snapshot retry must invalidate computed intermediate dependencies of defined_for.
    two_p_sit = {
        "people": {k: deepcopy(base_sit["people"][k]) for k in ("p1", "p2")},
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
        },
    }

    class _IntermDfMutSnapR74(Reform):
        def apply(self):
            class r74_emp_zero(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R74 computed intermediate"

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) == 0

            class r74_snap_df_interm(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R74 defined_for using computed intermediate"

                def formula(person, period, parameters):
                    return person("r74_emp_zero", period)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r74_snap_df_interm"

                def formula(person, period, parameters):
                    emp = person("employment_income", period.this_year)
                    if np.all(emp == np.array([0.0, 100.0])):
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                    return np.where(emp > 0, 160_000.0, 200_000.0)

            for v_cls in (r74_emp_zero, r74_snap_df_interm):
                if v_cls.__name__ not in self.variables:
                    self.add_variable(v_cls)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_df_root = _batch4_sim(reform=_IntermDfMutSnapR74, situation=deepcopy(two_p_sit))
    assert list(sim_df_root.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_534.22, 100_000.0], abs=0.01
    )
    sim_df_br = _batch4_sim(reform=_IntermDfMutSnapR74, situation=deepcopy(two_p_sit))
    br_df = sim_df_br.get_branch("br_df")
    assert list(br_df.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_534.22, 100_000.0], abs=0.01
    )
    del sim_df_root, br_df, sim_df_br

    # Round-75 P2 #1: Root-first mutating snapshot + intermediate defined_for mask
    # across root, fork, clone, and snapshot reading the cached intermediate itself.
    sim_df_r75_root = _batch4_sim(
        reform=_IntermDfMutSnapR74, situation=deepcopy(two_p_sit)
    )
    sim_df_r75_root.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    br_r75 = sim_df_r75_root.get_branch("br_r75")
    assert list(br_r75.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_534.22, 100_000.0], abs=0.01
    )
    cl_r75 = sim_df_r75_root.clone(clone_tax_benefit_system=False)
    assert list(cl_r75.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_534.22, 100_000.0], abs=0.01
    )
    assert list(
        sim_df_r75_root.calculate("medicaid_ltss_csra", PERIOD)
    ) == pytest.approx([32_534.22, 100_000.0], abs=0.01)
    del sim_df_r75_root, br_r75, cl_r75

    class _SnapReadsIntermR75(Reform):
        def apply(self):
            class _r75_interm_val(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R75 intermediate value"
                default_value = 0.0

                def formula(person, period, parameters):
                    return np.where(
                        person("age", period.this_year) >= 75, 160_000.0, 200_000.0
                    )

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_r75_interm_val"

                def formula(person, period, parameters):
                    val = person("_r75_interm_val", period)
                    age_arr = person("age", period.this_year)
                    if age_arr[0] == 75:
                        person.simulation.set_input("age", period.this_year, [70, 70])
                    return np.where(val >= 190_000.0, 200_000.0, 160_000.0)

            if "_r75_interm_val" not in self.variables:
                self.add_variable(_r75_interm_val)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r75_int = _batch4_sim(reform=_SnapReadsIntermR75, situation=deepcopy(two_p_sit))
    sim_r75_int.calculate("_r75_interm_val", PERIOD)
    assert list(sim_r75_int.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 100_000.0], abs=0.01
    )
    del sim_r75_int

    # Round-75 P2 #2: Evicting derived annual total must NOT delete explicit monthly inputs.
    two_p_mo_sit = deepcopy(two_p_sit)
    two_p_mo_sit["people"]["p1"]["medicaid_ltss_reported_gross_unearned_income"] = {
        f"2026-{m:02d}": 100.0 * m for m in range(1, 13)
    }
    sim_r75_keep = _batch4_sim(reform=_IntermDfMutSnapR74, situation=two_p_mo_sit)
    sim_r75_keep.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)
    sim_r75_keep.calculate("medicaid_ltss_csra", PERIOD)
    rep_h_r75 = sim_r75_keep.get_holder("medicaid_ltss_reported_gross_unearned_income")
    kept_mo = [
        p
        for p in rep_h_r75.get_input_periods(branch_name="default")
        if p.unit == "month" and p.start.year == 2026
    ]
    assert len(kept_mo) == 12
    assert float(rep_h_r75.get_array("2026-07", branch_name="default")[0]) == 700.0
    del sim_r75_keep

    # P2 #4 & Round-75 P2 #3: July reform returning None on hospital flag or QIT deposit
    # must NOT carry June inputs into July, including standalone June-only QIT array
    # execution and after in-memory derived-cache restore (cleared _ltss_formula_none_state).
    class _NoneQitHospReformR74(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                def formula(person, period, parameters):
                    return None

            class medicaid_ltss_unearned_income_deposited_to_qit(Variable):
                def formula(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_is_hospital_inpatient)
            self.update_variable(medicaid_ltss_unearned_income_deposited_to_qit)

    sim_none_qit = _batch4_sim(
        reform=_NoneQitHospReformR74,
        situation={
            "people": {
                "az_jun_qit": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                },
                "tn_jun_qit": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_needs_based_income": {PERIOD: 500.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                    "medicaid_ltss_needs_based_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                },
                "nm_jun_qit": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_jun_qit"]},
                "m2": {"members": ["tn_jun_qit"]},
                "m3": {"members": ["nm_jun_qit"]},
            },
            "households": {
                "h1": {"members": ["az_jun_qit"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tn_jun_qit"], "state_code": {YEAR: "TN"}},
                "h3": {"members": ["nm_jun_qit"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert list(
        sim_none_qit.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == pytest.approx([3_100.0, 3_100.0, 3_100.0], abs=0.01)
    assert list(
        sim_none_qit.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, False]
    # Replay derived-cache restore: wipe _ltss_formula_none_state & derived outputs while
    # keeping QIT's restored July derived array -> must STILL return [3100, 3100, 3100] / False.
    qit_h_r75 = sim_none_qit.get_holder(
        "medicaid_ltss_unearned_income_deposited_to_qit"
    )
    if hasattr(qit_h_r75, "_ltss_formula_none_state"):
        qit_h_r75._ltss_formula_none_state.clear()
    for vn_clr in (
        "medicaid_ltss_individual_countable_income",
        "is_medicaid_ltss_income_eligible",
    ):
        sim_none_qit.get_holder(vn_clr).delete_arrays(PERIOD, branch_name="default")
    sim_none_qit._fast_cache.clear()
    assert list(
        sim_none_qit.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == pytest.approx([3_100.0, 3_100.0, 3_100.0], abs=0.01)
    assert list(
        sim_none_qit.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, False]
    del sim_none_qit

    # Round-75 P2 #4: Layered reforms (adds + later formula returning None) must not carry June interest.
    class _AddsIntR75(Reform):
        def apply(self):
            class medicaid_ltss_reported_interest_income(Variable):
                adds = ["interest_income"]

            self.update_variable(medicaid_ltss_reported_interest_income)

    class _NoneIntR75(Reform):
        def apply(self):
            class medicaid_ltss_reported_interest_income(Variable):
                def formula(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_reported_interest_income)

    sim_lay_int = _batch4_sim(
        reform=(_AddsIntR75, _NoneIntR75),
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_interest_income": {"2026-06": 200.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert list(
        sim_lay_int.calculate("medicaid_ltss_interest_income", PERIOD)
    ) == pytest.approx([0.0], abs=0.01)
    del sim_lay_int

    # Round-75 P2 #5: Explicit monthly_age: 0 (omitting age -> default 40) must NOT be overwritten,
    # while sparse peer omitting monthly_age with explicit age: 75 still uses 75.
    sim_age0_r75 = _batch4_sim(
        situation={
            "people": {
                "in_infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_deemable_parent_in_admission_month": {
                        PERIOD: True
                    },
                },
                "az_infant_imd": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
                "az_elder_sparse": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["in_infant"]},
                "m2": {"members": ["az_infant_imd"]},
                "m3": {"members": ["az_elder_sparse"]},
            },
            "households": {
                "h1": {"members": ["in_infant"], "state_code": {YEAR: "IN"}},
                "h2": {
                    "members": ["az_infant_imd", "az_elder_sparse"],
                    "state_code": {YEAR: "AZ"},
                },
            },
        }
    )
    assert list(
        sim_age0_r75.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_age0_r75

    # --- Round-76 regressions (all 5 runtime P2s from R75) ---
    # P2 #1: Stale defined_for mask moving from row 0 to row 1 when only row 1
    # qualifies for CSRA must still evict derived caches across root, fork, clone.
    class _MutSnapShiftMaskR76(Reform):
        def apply(self):
            class r76_mask_var(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False
                label = "R76 shifting defined_for mask"

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) > 50_000

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r76_mask_var"

                def formula(person, period, parameters):
                    sim_m = person.simulation
                    emp = person("employment_income", period.this_year)
                    if float(emp[0]) > 50_000 and float(emp[1]) <= 50_000:
                        sim_m.set_input(
                            "employment_income",
                            period.this_year,
                            np.array([0.0, 100_000.0], dtype=np.float32),
                        )
                    return np.array([160_000.0, 200_000.0], dtype=np.float32)

            if "r76_mask_var" not in self.variables:
                self.add_variable(r76_mask_var)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r76_mask = _batch4_sim(
        reform=_MutSnapShiftMaskR76,
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 100_000.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 0.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m0": {"members": ["p0"]},
                "m1": {"members": ["p1"]},
            },
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "AZ"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    # Warm root snapshot first (leaves stale defined_for mask [True, False] cached).
    sim_r76_mask.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    cl_r76_mask = sim_r76_mask.clone(clone_tax_benefit_system=False)
    br_r76_mask = sim_r76_mask.get_branch("br_r76")
    for _s_m in (sim_r76_mask, cl_r76_mask, br_r76_mask):
        assert list(_s_m.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
            [0.0, 100_000.0], abs=0.02
        )
    del sim_r76_mask, cl_r76_mask, br_r76_mask

    # P2 #2 & #5: Forked branch with warmed annual total + mutating July CSRA
    # preserves BOTH the branch's explicit July $999 override AND explicit monthly_age: 0.
    class _MutSnapKeepAllR76(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    sim_k = person.simulation
                    if float(person("employment_income", period.this_year)[0]) == 0.0:
                        sim_k.set_input(
                            "employment_income",
                            period.this_year,
                            np.full(person.count, 10.0, dtype=np.float32),
                        )
                    return np.full(person.count, 200_000.0, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r76_br = _batch4_sim(
        reform=_MutSnapKeepAllR76,
        situation={
            "people": {
                "in_infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 700.0 for m in range(1, 13)
                    },
                    "medicaid_ltss_has_deemable_parent_in_admission_month": {
                        PERIOD: True
                    },
                },
                "az_infant_imd": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
                "az_elder": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["in_infant"]},
                "m2": {"members": ["az_infant_imd"]},
                "m3": {"members": ["az_elder"]},
            },
            "households": {
                "h1": {"members": ["in_infant"], "state_code": {YEAR: "IN"}},
                "h2": {
                    "members": ["az_infant_imd", "az_elder"],
                    "state_code": {YEAR: "AZ"},
                },
            },
        },
    )
    br_r76 = sim_r76_br.get_branch("br_ov")
    br_r76.set_input(
        "medicaid_ltss_reported_gross_unearned_income",
        PERIOD,
        np.array([999.0, -1.0, -1.0], dtype=np.float32),
    )
    # Warm annual totals on both variables before mutating July CSRA.
    br_r76.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)
    br_r76.calculate("monthly_age", YEAR)
    br_r76.calculate("medicaid_ltss_csra", PERIOD)
    assert float(
        br_r76.calculate("medicaid_ltss_reported_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(999.0, abs=0.01)
    assert list(
        br_r76.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r76_br, br_r76

    # P2 #3: None-recovery probe must honor Core's defined_for gate and NEVER
    # execute a mutating QIT formula when every row is masked out.
    class _MaskedMutQitR76(Reform):
        def apply(self):
            class r76_qit_never(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False
                label = "R76 always-false defined_for"

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            class medicaid_ltss_unearned_income_deposited_to_qit(Variable):
                defined_for = "r76_qit_never"

                def formula(person, period, parameters):
                    person.simulation.set_input(
                        "employment_income",
                        period.this_year,
                        np.full(person.count, 99_200.0, dtype=np.float32),
                    )
                    return None

            if "r76_qit_never" not in self.variables:
                self.add_variable(r76_qit_never)
            self.update_variable(medicaid_ltss_unearned_income_deposited_to_qit)

    sim_r76_df = _batch4_sim(
        reform=_MaskedMutQitR76,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}}},
        },
    )
    sim_r76_df.calculate("medicaid_ltss_unearned_income_deposited_to_qit", PERIOD)
    q_h_df = sim_r76_df.get_holder("medicaid_ltss_unearned_income_deposited_to_qit")
    if hasattr(q_h_df, "_ltss_formula_none_state"):
        q_h_df._ltss_formula_none_state.clear()
    assert float(
        sim_r76_df.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_100.0, abs=0.01)
    assert float(sim_r76_df.calculate("employment_income", YEAR)[0]) == pytest.approx(
        0.0, abs=0.01
    )
    del sim_r76_df

    # P2 #4: Layered adds + July None formula on PUBLIC medicaid_ltss_interest_income
    # must return $0 (not carry June's $200) and leave AZ countable income at $3,000.
    class _AddsPubIntR76(Reform):
        def apply(self):
            class medicaid_ltss_interest_income(Variable):
                adds = ["interest_income"]

            self.update_variable(medicaid_ltss_interest_income)

    class _NonePubIntR76(Reform):
        def apply(self):
            class medicaid_ltss_interest_income(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_interest_income)

    sim_r76_pub_int = _batch4_sim(
        reform=(_AddsPubIntR76, _NonePubIntR76),
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r76_pub_int.calculate("medicaid_ltss_interest_income", PERIOD)[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert float(
        sim_r76_pub_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[
            0
        ]
    ) == pytest.approx(3_000.0, abs=0.01)
    del sim_r76_pub_int

    # Round-77 regressions (all 6 runtime P2s from Round 76; P2 #7 is in YAML):
    # P2 #1 & #5: Layered adds under active mutating snapshot formula with
    # defined_for resolves [0, 100k] on fork/root/clone AND child CSRA NEVER
    # evicts unrelated parent June caches.
    _calls_june_r77 = {"n": 0}

    class _SnapAddsR77(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                adds = ["medicaid_ltss_individual_countable_resources"]

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    class _LayeredMutSnapR77(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH
            from policyengine_us.entities import Person

            class r77_mask_var(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R77 mask"

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) > 50_000

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r77_mask_var"

                def formula(person, period, parameters):
                    sim_k = person.simulation
                    emp = person("employment_income", period.this_year)
                    if float(emp[0]) > 50_000 and float(emp[1]) <= 50_000:
                        sim_k.set_input(
                            "employment_income",
                            period.this_year,
                            np.array([0.0, 100_000.0], dtype=np.float32),
                        )
                    return np.array([160_000.0, 200_000.0], dtype=np.float32)

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                def formula(person, period, parameters):
                    if str(period) == "2026-06":
                        _calls_june_r77["n"] += 1
                    return np.full(person.count, 123.0, dtype=np.float32)

            if "r77_mask_var" not in self.variables:
                self.add_variable(r77_mask_var)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )
            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_r77_mask = _batch4_sim(
        reform=(_SnapAddsR77, _LayeredMutSnapR77),
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 100_000.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 0.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "AZ"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    sim_r77_mask.calculate("medicaid_ltss_qit_adjusted_unearned_income", "2026-06")
    assert _calls_june_r77["n"] == 1
    sim_r77_mask.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    br_r77 = sim_r77_mask.get_branch("br_r77")
    cl_r77 = sim_r77_mask.clone(clone_tax_benefit_system=False)
    assert list(br_r77.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 100_000.0], abs=0.02
    )
    sim_r77_mask.calculate("medicaid_ltss_qit_adjusted_unearned_income", "2026-06")
    assert _calls_june_r77["n"] == 1
    assert list(sim_r77_mask.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 100_000.0], abs=0.02
    )
    assert list(cl_r77.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 100_000.0], abs=0.02
    )
    del sim_r77_mask, br_r77, cl_r77

    # P2 #2 & #3: Mixed AZ/TN/NM + CO with layered adds + July None public interest
    # returns [0, 0, 0, 200], and AZ countable income with direct July gross unearned
    # $3,000 + annual interest $2,400 is $3,000 both cold and after warming interest.
    sim_r77_mix = _batch4_sim(
        reform=(_AddsPubIntR76, _NonePubIntR76),
        situation={
            "people": {
                "az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_000.0},
                },
                "tn": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                },
                "nm": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                },
                "co": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["az"]},
                "m1": {"members": ["tn"]},
                "m2": {"members": ["nm"]},
                "m3": {"members": ["co"]},
            },
            "households": {
                "h0": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h1": {"members": ["tn"], "state_code": {YEAR: "TN"}},
                "h2": {"members": ["nm"], "state_code": {YEAR: "NM"}},
                "h3": {"members": ["co"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_r77_mix.calculate("medicaid_ltss_interest_income", PERIOD)
    ) == pytest.approx([0.0, 0.0, 0.0, 200.0], abs=0.01)
    assert float(
        sim_r77_mix.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    _sit_r77_ord = {
        "people": {
            "az": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_gross_unearned_income": {PERIOD: 3_000.0},
                "interest_income": {YEAR: 2_400.0},
            }
        },
        "marital_units": {"m0": {"members": ["az"]}},
        "households": {"h0": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
    }
    sim_r77_cold = _batch4_sim(
        reform=(_AddsPubIntR76, _NonePubIntR76), situation=_sit_r77_ord
    )
    sim_r77_warm = _batch4_sim(
        reform=(_AddsPubIntR76, _NonePubIntR76), situation=_sit_r77_ord
    )
    sim_r77_warm.calculate("medicaid_ltss_interest_income", PERIOD)
    assert float(
        sim_r77_cold.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert float(
        sim_r77_warm.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    del sim_r77_mix, sim_r77_cold, sim_r77_warm

    # P2 #4: Layered adds + July None on hospital, reported gross unearned, and
    # reported gross earned must NOT carry June inputs into July.
    class _SelAddsR77(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                adds = ["is_ssi_aged_blind_disabled"]

            class medicaid_ltss_reported_gross_unearned_income(Variable):
                adds = ["interest_income"]

            class medicaid_ltss_reported_gross_earned_income(Variable):
                adds = ["employment_income"]

            self.update_variable(medicaid_ltss_is_hospital_inpatient)
            self.update_variable(medicaid_ltss_reported_gross_unearned_income)
            self.update_variable(medicaid_ltss_reported_gross_earned_income)

    class _SelNoneR77(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            class medicaid_ltss_reported_gross_unearned_income(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            class medicaid_ltss_reported_gross_earned_income(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_is_hospital_inpatient)
            self.update_variable(medicaid_ltss_reported_gross_unearned_income)
            self.update_variable(medicaid_ltss_reported_gross_earned_income)

    sim_r77_sel = _batch4_sim(
        reform=(_SelAddsR77, _SelNoneR77),
        situation={
            "people": {
                "az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 2_000.0
                    },
                    "medicaid_ltss_reported_gross_earned_income": {"2026-06": 700.0},
                    "social_security_retirement": {YEAR: 36_000.0},
                    "employment_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m0": {"members": ["az"]}},
            "households": {"h0": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        str(
            sim_r77_sel.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
        )
        == "SPECIAL_INCOME"
    )
    assert float(
        sim_r77_sel.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert float(
        sim_r77_sel.calculate("medicaid_ltss_gross_earned_income", PERIOD)[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    del sim_r77_sel

    # P2 #6: dump_simulation + restore_simulation preserves explicit infant monthly_age: 0.
    import tempfile

    from policyengine_core.tools.simulation_dumper import (
        dump_simulation as _dump_r77,
        restore_simulation as _restore_r77,
    )

    sim_r77_dr = _batch4_sim(
        situation={
            "people": {
                "in_infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_deemable_parent_in_admission_month": {
                        PERIOD: True
                    },
                },
                "az_infant_imd": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
                "az_elder": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m0": {"members": ["in_infant"]},
                "m1": {"members": ["az_infant_imd"]},
                "m2": {"members": ["az_elder"]},
            },
            "households": {
                "h0": {"members": ["in_infant"], "state_code": {YEAR: "IN"}},
                "h1": {"members": ["az_infant_imd"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["az_elder"], "state_code": {YEAR: "AZ"}},
            },
        }
    )
    with tempfile.TemporaryDirectory() as _tmp_r77:
        _dump_r77(sim_r77_dr, _tmp_r77)
        _rest_r77 = _restore_r77(_tmp_r77, sim_r77_dr.tax_benefit_system)
        assert list(
            _rest_r77.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()
        ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r77_dr, _rest_r77

    # Round-78 regressions (P2 #1 child CSRA retry on detached clone, P2 #2 mixed-state
    # calculate_output_add + uprating, P2 #3 empty adds=[], P2 #4 unwrapped native Core
    # dump_simulation/restore_simulation without sidecar):
    from policyengine_core.model_api import calculate_output_add as _calc_out_add_r78

    class _ChildMutSnapR78(Reform):
        def apply(self):
            class _r78_src(Variable):
                value_type = float
                entity = Person
                label = "R78 source"
                definition_period = MONTH
                default_value = 0.0

            class _r78_derived(Variable):
                value_type = float
                entity = Person
                label = "R78 derived"
                definition_period = MONTH

                def formula(person, period, parameters):
                    return person("_r78_src", period)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    d = person("_r78_derived", period)
                    sim = person.simulation
                    h = sim.get_holder("_r78_src")
                    cur = h.get_array(period, branch_name=sim.branch_name)
                    if cur is None or float(cur[1]) == 0.0:
                        sim.set_input(
                            "_r78_src",
                            period,
                            np.array([0.0, 200_000.0], dtype=np.float32),
                        )
                    return d

            if "_r78_src" not in self.variables:
                self.add_variable(_r78_src)
            if "_r78_derived" not in self.variables:
                self.add_variable(_r78_derived)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    root_r78 = _batch4_sim(
        reform=_ChildMutSnapR78,
        situation={
            "people": {
                "p0": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
            },
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "AZ"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    _ = root_r78.calculate("_r78_derived", PERIOD)
    ch_r78 = root_r78.get_branch("ch_r78")
    assert list(ch_r78.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 100_000.0], abs=0.05
    )
    del root_r78, ch_r78

    class _CalcAddIntR78(Reform):
        def apply(self):
            class medicaid_ltss_interest_income(Variable):
                calculate_output = _calc_out_add_r78

                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_interest_income)

    class _UprIntR78(Reform):
        def apply(self):
            self.parameters.gov.bls.cpi.cpi_u.update(start="2026-06-01", value=100.0)
            self.parameters.gov.bls.cpi.cpi_u.update(start="2026-07-01", value=200.0)

            class medicaid_ltss_interest_income(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_interest_income)
            self.variables[
                "medicaid_ltss_interest_income"
            ]._uprating = "gov.bls.cpi.cpi_u"

    sit_r78_int = {
        "people": {
            "a": {"medicaid_ltss_interest_income": {"2026-06": 200.0}},
            "b": {"medicaid_ltss_interest_income": {"2026-06": 200.0}},
        },
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
        },
    }
    sim_r78_ca = _batch4_sim(reform=_CalcAddIntR78, situation=sit_r78_int)
    assert list(
        sim_r78_ca.calculate("medicaid_ltss_interest_income", PERIOD)
    ) == pytest.approx([0.0, 0.0])
    sim_r78_up = _batch4_sim(reform=_UprIntR78, situation=sit_r78_int)
    assert list(
        sim_r78_up.calculate("medicaid_ltss_interest_income", PERIOD)
    ) == pytest.approx([0.0, 400.0])
    del sim_r78_ca, sim_r78_up

    class _EmptyAddsR78(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                adds = []

            class medicaid_ltss_reported_gross_unearned_income(Variable):
                adds = []

            self.update_variable(medicaid_ltss_is_hospital_inpatient)
            self.update_variable(medicaid_ltss_reported_gross_unearned_income)

    sim_r78_ea = _batch4_sim(
        reform=_EmptyAddsR78,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 2_000.0
                    },
                    "social_security": {YEAR: 36_000.0},
                }
            },
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        str(
            sim_r78_ea.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
        )
        == "SPECIAL_INCOME"
    )
    assert float(
        sim_r78_ea.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.05)
    del sim_r78_ea

    sim_r78_dr = _batch4_sim(
        situation={
            "people": {
                "infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
                "adult40": {
                    "age": {YEAR: 40},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
            },
            "households": {
                "h1": {"members": ["infant"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["adult40"], "state_code": {YEAR: "AZ"}},
            },
        }
    )
    _raw_dump_r78 = getattr(_dump_r77, "__wrapped__", _dump_r77)
    _raw_restore_r78 = getattr(_restore_r77, "__wrapped__", _restore_r77)
    with tempfile.TemporaryDirectory() as _tmp_r78:
        _raw_dump_r78(sim_r78_dr, _tmp_r78)
        _rest_r78 = _raw_restore_r78(_tmp_r78, sim_r78_dr.tax_benefit_system)
        assert list(
            _rest_r78.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()
        ) == ["SPECIAL_INCOME", "UNMODELED"]
    del sim_r78_dr, _rest_r78
    gc.collect()


def test_batch4_round79_regressions():
    """Guard all Batch 4 Round-78 P2 fixes (nested ancestor branch CSRA retry,
    zero starting CPI uprating index AZ/CO fallback, warm-branch cross-period
    dependency recording on mixed-state interest/dividend fallback, sparse
    AZ pre-1989 flag isolation, and AZ pre-1989 skipping raising snapshot)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, Person, Variable

    # 1 (P2 #1). Nested ancestor branch ("mid") with derived cache in CSRA retry.
    class _MutSnapMidR79(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    sim = person.simulation
                    _ = person("medicaid_ltss_countable_resources", period)
                    if getattr(sim, "branch_name", "default") == "leaf" and not getattr(
                        sim, "_did_mut_r79", False
                    ):
                        sim._did_mut_r79 = True
                        sim.set_input(
                            "medicaid_ltss_countable_resources",
                            period,
                            np.array([200_000.0, 200_000.0], dtype=np.float32),
                        )
                    return person("medicaid_ltss_countable_resources", period)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    s1 = _batch4_sim(
        reform=_MutSnapMidR79,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 40_000},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 40_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    mid = s1.get_branch("mid")
    mid.get_holder("medicaid_ltss_countable_resources").put_in_cache(
        np.array([40_000.0, 40_000.0], dtype=np.float32),
        PERIOD,
        branch_name="mid",
        derived=True,
    )
    leaf = mid.get_branch("leaf")
    assert float(leaf.calculate("medicaid_ltss_csra", PERIOD)[1]) == pytest.approx(
        100_000.0, abs=0.5
    )

    # 2 & 3 (P2 #2 & #3). Zero starting index AZ/CO fallback + warm-branch invalidation.
    class _ZeroIdxAndWarmR79(Reform):
        def apply(self):
            class medicaid_ltss_interest_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula_2026_07(person, period, parameters):
                    return None

            class medicaid_ltss_dividend_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula_2026_07(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_interest_income)
            self.update_variable(medicaid_ltss_dividend_income)

            def _zero_cpi_jun(params):
                params.gov.bls.cpi.cpi_u.update(period="month:2026-06", value=0.0)
                return params

            self.modify_parameters(_zero_cpi_jun)

    s2 = _batch4_sim(
        reform=_ZeroIdxAndWarmR79,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_interest_income": {"2026-06": 200},
                    "medicaid_ltss_dividend_income": {"2026-06": 250},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_interest_income": {"2026-06": 200},
                    "medicaid_ltss_dividend_income": {"2026-06": 250},
                },
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    s2.tax_benefit_system.variables[
        "medicaid_ltss_interest_income"
    ]._uprating = "gov.bls.cpi.cpi_u"
    s2.tax_benefit_system.variables[
        "medicaid_ltss_dividend_income"
    ]._uprating = "gov.bls.cpi.cpi_u"
    assert s2.calculate("medicaid_ltss_interest_income", "2026-07").tolist() == [
        0.0,
        200.0,
    ]
    assert s2.calculate("medicaid_ltss_dividend_income", "2026-07").tolist() == [
        0.0,
        250.0,
    ]

    s3 = _batch4_sim(
        reform=_ZeroIdxAndWarmR79,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_interest_income": {"2026-06": 400},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_interest_income": {"2026-06": 400},
                },
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    s3.tax_benefit_system.variables[
        "medicaid_ltss_interest_income"
    ]._uprating = "gov.bls.cpi.cpi_u"
    warm = s3.get_branch("warm")
    cold = s3.get_branch("cold")
    _ = warm.calculate("medicaid_ltss_interest_income", "2026-08")
    warm.set_input(
        "medicaid_ltss_interest_income",
        "2026-07",
        np.array([1234.0, 1234.0], dtype=np.float32),
    )
    cold.set_input(
        "medicaid_ltss_interest_income",
        "2026-07",
        np.array([1234.0, 1234.0], dtype=np.float32),
    )
    np.testing.assert_allclose(
        warm.calculate("medicaid_ltss_interest_income", "2026-08"),
        cold.calculate("medicaid_ltss_interest_income", "2026-08"),
    )

    # 4 (R79 P2 #4 & R80 P2 #1). Unrelated household Feb False flag never flips
    # AZ pre-1989 applicant in Feb, in Mar (carried without new March flag), under
    # a 2-point age axis (Core tiling), or via plain SimulationBuilder.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    s4_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-02": "INSTITUTIONAL",
                    "2026-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-02": 1,
                    "2026-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-02": True,
                    "2026-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-02": False,
                    "2026-03": False,
                },
                "az_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                    "2026-01": True
                },
                "medicaid_ltss_individual_countable_resources": {
                    "2026-02": 10_000,
                    "2026-03": 10_000,
                },
                "medicaid_ltss_csra_resources_awaiting_transfer": {
                    "2026-02": 8_000,
                    "2026-03": 8_000,
                },
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-02": "INSTITUTIONAL",
                    "2026-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-02": 1,
                    "2026-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-02": True,
                    "2026-03": True,
                },
                "az_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                    "2026-02": False
                },
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
        },
    }
    s4 = Simulation(situation=s4_sit)
    for mp4 in ("2026-02", "2026-03"):
        assert float(s4.calculate("medicaid_ltss_csra", mp4)[0]) == 0.0
        assert not bool(s4.calculate("medicaid_ltss_csra_resource_eligible", mp4)[0])
    s4_ax = Simulation(
        situation=dict(
            s4_sit,
            axes=[[{"name": "age", "period": YEAR, "min": 75, "max": 76, "count": 2}]],
        )
    )
    assert list(s4_ax.calculate("medicaid_ltss_csra", "2026-02")[::2]) == [0.0, 0.0]
    assert list(
        s4_ax.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[::2]
    ) == [False, False]
    import copy as _copy_r80

    s4_sb_dict = _copy_r80.deepcopy(s4_sit)
    s4_sb = SimulationBuilder().build_from_dict(system, s4_sb_dict)
    # R81 P2 #1c: Editing caller's dict after build must not change a cold March read.
    s4_sb_dict["people"]["a"]["az_medicaid_ltss_pre_sept_30_1989_institutionalization"][
        "2026-03"
    ] = False
    assert float(s4_sb.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert not bool(
        s4_sb.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )
    assert float(s4_sb.calculate("medicaid_ltss_csra", "2026-03")[0]) == 0.0
    assert not bool(
        s4_sb.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    # R81 P2 #1a: Post-build March set_input(False) overrides carried January True -> $32,534.22 / True.
    s4_sb.set_input(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
        "2026-03",
        [False, False],
    )
    assert float(s4_sb.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        32_534.22, abs=0.01
    )
    assert bool(s4_sb.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    # R81 P2 #1b: Explicit None in February for applicant must NOT erase carried January True.
    s4_null_sit = _copy_r80.deepcopy(s4_sit)
    s4_null_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ]["2026-02"] = None
    s4_null = Simulation(situation=s4_null_sit)
    assert float(s4_null.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert not bool(
        s4_null.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )

    # 5 (P2 #5). AZ pre-1989 applicant skips unavailable reformed snapshot.
    class _BoomSnapR79(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    raise RuntimeError("snapshot unavailable")

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    s5 = _batch4_sim(
        reform=_BoomSnapR79,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "az_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(s5.calculate("medicaid_ltss_csra", PERIOD)[0]) == 0.0
    assert bool(s5.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # R82 P2 #1a & #2: equivalent month:2026-02 key keeps applicant's carried
    # Jan True ($0 / False), and delete_arrays on March override invalidates
    # cached CSRA & eligibility back to $0 / False.
    s4_mkey_sit = _copy_r80.deepcopy(s4_sit)
    s4_mkey_sit["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"month:2026-02": False}
    s4_mkey = Simulation(situation=s4_mkey_sit)
    assert float(s4_mkey.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert not bool(
        s4_mkey.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )
    s4_mkey.set_input(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
        "2026-03",
        [False, False],
    )
    assert float(s4_mkey.calculate("medicaid_ltss_csra", "2026-03")[0]) > 30_000.0
    assert bool(s4_mkey.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    s4_mkey.delete_arrays(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization", "2026-03"
    )
    assert float(s4_mkey.calculate("medicaid_ltss_csra", "2026-03")[0]) == 0.0
    assert not bool(
        s4_mkey.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )

    # R82 P2 #1b: direct flag axis on household b preserves household a's carried Jan True.
    s4_dax_sit = _copy_r80.deepcopy(s4_sit)
    s4_dax_sit["people"]["b"].pop(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization", None
    )
    s4_dax_sit["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "min": 0,
                "max": 1,
                "count": 2,
                "index": 1,
            }
        ]
    ]
    s4_dax = Simulation(situation=s4_dax_sit)
    _csra_dax = s4_dax.calculate("medicaid_ltss_csra", "2026-02")
    _elig_dax = s4_dax.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
    assert float(_csra_dax[0]) == 0.0 and float(_csra_dax[2]) == 0.0
    assert not bool(_elig_dax[0]) and not bool(_elig_dax[2])

    # R82 P2 #3: _batch4_sim isolates get_variables().items() AND parameter metadata edits.
    _orig_emp_def = system.variables["employment_income"].default_value
    _orig_cpi_meta = dict(system.parameters.gov.bls.cpi.cpi_u.metadata)

    class _MutVarsAndMetaR82(Reform):
        def apply(self):
            for _k_v, _v_obj in self.get_variables().items():
                if _k_v == "employment_income":
                    _v_obj.default_value = 43
                    break

            def _mod_meta(params):
                params.gov.bls.cpi.cpi_u.metadata["unit"] = "MUTATED_TEST"
                return params

            self.modify_parameters(_mod_meta)

    _ = _batch4_sim(
        reform=_MutVarsAndMetaR82,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert system.variables["employment_income"].default_value == _orig_emp_def
    assert system.parameters.gov.bls.cpi.cpi_u.metadata == _orig_cpi_meta

    # R83 P2 #1a: a has "2026-02": True while b has "month:2026-02": False -> a stays $0 / False.
    s4_r83_1a_sit = _copy_r80.deepcopy(s4_sit)
    s4_r83_1a_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-02": True}
    s4_r83_1a_sit["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"month:2026-02": False}
    s4_r83_1a = Simulation(situation=s4_r83_1a_sit)
    assert float(s4_r83_1a.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert not bool(
        s4_r83_1a.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )
    assert float(s4_r83_1a.calculate("medicaid_ltss_csra", "2026-02")[1]) > 32_000.0
    assert bool(
        s4_r83_1a.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[1]
    )

    # R83 P2 #1b: target="b" axis sweeps Core's default index 0 (a), preserving b's carried Jan True.
    s4_r83_1b_sit = _copy_r80.deepcopy(s4_sit)
    s4_r83_1b_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    s4_r83_1b_sit["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    s4_r83_1b_sit["people"]["b"]["medicaid_ltss_individual_countable_resources"] = {
        "2026-02": 30_000
    }
    s4_r83_1b_sit["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "min": 0,
                "max": 1,
                "count": 2,
                "target": "b",
            }
        ]
    ]
    s4_r83_1b = Simulation(situation=s4_r83_1b_sit)
    _csra_1b = list(s4_r83_1b.calculate("medicaid_ltss_csra", "2026-02"))
    assert (
        _csra_1b[0] > 32_000.0
        and _csra_1b[1] == 0.0
        and _csra_1b[2] == 0.0
        and _csra_1b[3] == 0.0
    )
    assert list(
        s4_r83_1b.calculate("medicaid_ltss_csra_resource_eligible", "2026-02").astype(
            bool
        )
    ) == [True, False, False, False]

    # R83 P2 #1c: scalar default_period="2026-01" True on a + indexed Feb sweep on a honors False cell.
    s4_r83_1c_sit = _copy_r80.deepcopy(s4_sit)
    s4_r83_1c_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = True
    s4_r83_1c_sit["people"]["b"].pop(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization", None
    )
    s4_r83_1c_sit["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "min": 0,
                "max": 1,
                "count": 2,
                "index": 0,
            }
        ]
    ]
    _sb_r83 = SimulationBuilder()
    _sb_r83.set_default_period("2026-01")
    s4_r83_1c = _sb_r83.build_from_dict(system, s4_r83_1c_sit)
    _el_1c = list(
        s4_r83_1c.calculate("medicaid_ltss_csra_resource_eligible", "2026-02").astype(
            bool
        )
    )
    assert (_el_1c[0], _el_1c[2]) == (True, False)

    # R83 P2 #2: child.get_holder(flag).delete_arrays("2026-03", branch_name="default")
    # invalidates child's cached CSRA & eligibility while preserving parent's override.
    s4_r83_2_sit = _copy_r80.deepcopy(s4_sit)
    s4_r83_2_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True, "2026-03": False}
    s4_r83_2 = Simulation(situation=s4_r83_2_sit)
    ch_r83_2 = s4_r83_2.get_branch("ch_r83_2")
    assert bool(
        ch_r83_2.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    ch_r83_2.get_holder(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ).delete_arrays("2026-03", branch_name="default")
    assert float(ch_r83_2.calculate("medicaid_ltss_csra", "2026-03")[0]) == 0.0
    assert not bool(
        ch_r83_2.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    assert bool(
        s4_r83_2.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )

    # R83 P2 #3: _batch4_sim isolates values_list[0].value.append AND supports get_variables(entity=...).
    _orig_un_len = len(
        system.parameters.gov.ssa.ssi.income.sources.unearned.values_list[0].value
    )

    class _MutValListAndEntityVarsR83(Reform):
        def apply(self):
            self.parameters.gov.ssa.ssi.income.sources.unearned.values_list[
                0
            ].value.append("r83_isolated_entry")
            _p_vars = self.get_variables(entity=Person)
            assert isinstance(_p_vars, dict) and "employment_income" in _p_vars

    _ = _batch4_sim(
        reform=_MutValListAndEntityVarsR83,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        len(system.parameters.gov.ssa.ssi.income.sources.unearned.values_list[0].value)
        == _orig_un_len
    )

    # R84 P2 #1-#3: Null period alias skips None, tuple axes & negative index
    # match Core, and COW helper preserves bracket cache invalidation & isolates
    # indexed scale mutations.
    _s84_base = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                "medicaid_ltss_has_community_spouse": {"2026-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-02": False
                },
                "medicaid_ltss_individual_countable_resources": {"2026-02": 10_000.0},
                "medicaid_ltss_csra_resources_awaiting_transfer": {"2026-02": 8_000.0},
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                "medicaid_ltss_has_community_spouse": {"2026-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-02": False
                },
                "medicaid_ltss_individual_countable_resources": {"2026-02": 10_000.0},
                "medicaid_ltss_csra_resources_awaiting_transfer": {"2026-02": 8_000.0},
            },
        },
        "marital_units": {"ma": {"members": ["a"]}, "mb": {"members": ["b"]}},
        "households": {
            "ha": {"members": ["a"], "state_code": {YEAR: "AZ"}},
            "hb": {"members": ["b"], "state_code": {YEAR: "AZ"}},
        },
    }
    _s84_null = _copy_r80.deepcopy(_s84_base)
    _s84_null["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {
        "2026-02": True,
        "month:2026-02": None,
    }
    _s84_null["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-02": False}
    _sim84_n = Simulation(situation=_s84_null)
    assert float(_sim84_n.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert list(
        _sim84_n.calculate("medicaid_ltss_csra_resource_eligible", "2026-02").astype(
            bool
        )
    ) == [False, True]

    _s84_tup = _copy_r80.deepcopy(_s84_base)
    _s84_tup["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    _s84_tup["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    _s84_tup["axes"] = (
        (
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "index": 0,
                "min": 0,
                "max": 1,
                "count": 2,
            },
        ),
    )
    assert list(
        Simulation(situation=_s84_tup)
        .calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
        .astype(bool)
    ) == [True, False, False, False]

    _s84_neg = _copy_r80.deepcopy(_s84_base)
    _s84_neg["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    _s84_neg["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    _s84_neg["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "index": -1,
                "min": 0,
                "max": 0,
                "count": 1,
            }
        ]
    ]
    assert list(
        Simulation(situation=_s84_neg)
        .calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
        .astype(bool)
    ) == [False, True]

    _orig_eitc_b0 = float(
        system.parameters.gov.irs.credits.eitc.max[0].amount.values_list[0].value
    )

    class _BracketAndIdxIsoR84(Reform):
        def apply(self):
            scale = self.parameters.gov.irs.credits.eitc.max
            br0 = scale.brackets[0]
            _ = float(scale("2026-01-01").calc(np.array([0]))[0])
            br0.amount.update(period="2026", value=999)
            assert float(scale("2026-01-01").calc(np.array([0]))[0]) == pytest.approx(
                999.0, abs=0.01
            )
            self.parameters.gov.irs.credits.eitc.max[0].amount.values_list[
                0
            ].value = 12_345

    _ = _batch4_sim(
        reform=_BracketAndIdxIsoR84,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        float(system.parameters.gov.irs.credits.eitc.max[0].amount.values_list[0].value)
        == _orig_eitc_b0
    )

    # R85 P2 #1-#5: Perpendicular negative-index & np.int64 pre-1989 axes,
    # tuple monthly_age=0 axis, isolated bracket metadata, native get_child
    # bracket path traversal, and cached proxy identity across two refs.
    _s85_perp = _copy_r80.deepcopy(_s84_neg)
    _s85_perp["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "index": -1,
                "min": 1,
                "max": 1,
                "count": 1,
            }
        ],
        [
            {
                "name": "age",
                "period": YEAR,
                "index": 0,
                "min": 75,
                "max": 76,
                "count": 2,
            }
        ],
    ]
    assert list(
        Simulation(situation=_s85_perp)
        .calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
        .astype(bool)
    ) == [False, False, False, False]

    _s85_np = _copy_r80.deepcopy(_s84_neg)
    _s85_np["axes"][0][0]["index"] = np.int64(1)
    assert list(
        SimulationBuilder()
        .build_from_entities(system, _s85_np)
        .calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
        .astype(bool)
    ) == [False, True]

    _s85_ma_tup = {
        "people": {
            "p": {
                "age": {YEAR: 40},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "medicaid_ltss_is_hospital_inpatient": {"2026-07": True},
                "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                    "2026-07": True
                },
                "medicaid_ltss_countable_income": {"2026-07": 1_000.0},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        "axes": (
            (
                {
                    "name": "monthly_age",
                    "period": "2026-07",
                    "index": 0,
                    "min": 0,
                    "max": 0,
                    "count": 1,
                },
            ),
        ),
    }
    _sim85_ma = Simulation(situation=_s85_ma_tup)
    assert (
        _sim85_ma.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _sim85_ma.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-07")[
            0
        ]
    )

    _orig_meta_int = system.parameters.gov.irs.credits.eitc.max.brackets[
        0
    ].amount.metadata["uprating"]["rounding"]["interval"]
    _orig_2026_b0 = float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    )

    class _CowHardeningR85(Reform):
        def apply(self):
            self.parameters.gov.irs.credits.eitc.max.brackets[0].amount.metadata[
                "uprating"
            ]["rounding"]["interval"] = 7
            self.parameters.get_child("gov.irs.credits.eitc.max[0]").amount.update(
                period="2026", value=999
            )
            assert (
                self.parameters.get_child("gov.irs.credits.eitc.max[0].amount")
                is self.parameters.gov.irs.credits.eitc.max.brackets[0].amount
            )
            r1 = self.parameters.gov.irs.credits.eitc.max
            r2 = self.parameters.gov.irs.credits.eitc.max
            r1.brackets[0].amount.update(period="2026", value=999)
            r2.brackets[1].amount.update(period="2026", value=111)
            calc_v = self.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(
                np.array([0, 1])
            )
            assert [float(calc_v[0]), float(calc_v[1])] == pytest.approx(
                [999.0, 111.0], abs=0.01
            )

    _ = _batch4_sim(
        reform=_CowHardeningR85,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        system.parameters.gov.irs.credits.eitc.max.brackets[0].amount.metadata[
            "uprating"
        ]["rounding"]["interval"]
        == _orig_meta_int
    )
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # Round-86 regressions:
    # (1) Empty perpendicular axis slice (index=4 on 4 rows) must not erase
    #     AZ pre-1989 carry-forward from January into February.
    _s86_empty_ax = _copy_r80.deepcopy(_s85_perp)
    _s86_empty_ax["axes"][0][0]["index"] = 4
    _sim86_empty = Simulation(situation=_s86_empty_ax)
    assert list(
        _sim86_empty.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-02"
        ).astype(bool)
    ) == [False, False, False, False]

    # (2) Negative bracket path in Reform.from_dict must not mutate global scale.
    _orig_2026_last = float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([3]))[0]
    )
    _r86_neg = Reform.from_dict(
        {"gov.irs.credits.eitc.max[-1].amount": {"2026-01-01.2026-12-31": 555}},
        country_id="us",
    )
    _sim86_neg = _batch4_sim(
        reform=_r86_neg,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        _sim86_neg.tax_benefit_system.parameters.gov.irs.credits.eitc.max(
            "2026-01-01"
        ).calc(np.array([3]))[0]
    ) == pytest.approx(555.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([3]))[0]
    ) == pytest.approx(_orig_2026_last, abs=0.01)

    # (3) Two .children["max"] lookups share one cached proxy and retain both updates.
    class _CowChildrenR86(Reform):
        def apply(self):
            c1 = self.parameters.gov.irs.credits.eitc.children["max"]
            c2 = self.parameters.gov.irs.credits.eitc.children["max"]
            assert c1 is c2
            c1.brackets[0].amount.update(period="2026", value=999)
            c2.brackets[1].amount.update(period="2026", value=111)
            cv = self.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(
                np.array([0, 1])
            )
            assert [float(cv[0]), float(cv[1])] == pytest.approx(
                [999.0, 111.0], abs=0.01
            )

    _ = _batch4_sim(
        reform=_CowChildrenR86,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # (4) ParameterScale bracket `base` sub-parameter metadata stays isolated.
    from policyengine_core.parameters import ParameterScale as _PeScale

    _synth_scale = _PeScale(
        name="synthetic_base_scale",
        file_path="synthetic_base_scale.yaml",
        data={
            "brackets": [
                {
                    "threshold": {"2026-01-01": 0},
                    "rate": {"2026-01-01": 0.1},
                    "base": {"2026-01-01": 100},
                }
            ]
        },
    )
    _synth_scale.brackets[0].base.metadata = {"uprating": {"interval": 1}}
    system.parameters.gov.children["_ltss_r86_synth_scale"] = _synth_scale
    try:

        class _CowBaseMetaR86(Reform):
            def apply(self):
                self.parameters.gov._ltss_r86_synth_scale.brackets[0].base.metadata[
                    "uprating"
                ]["interval"] = 7

        _ = _batch4_sim(
            reform=_CowBaseMetaR86,
            situation={
                "people": {"p": {"age": {YEAR: 70}}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            },
        )
        assert _synth_scale.brackets[0].base.metadata["uprating"]["interval"] == 1
    finally:
        system.parameters.gov.children.pop("_ltss_r86_synth_scale", None)

    # Round-87 regressions:
    # (1) Core-accepted int() bracket forms ("max[+3].amount", "max[ -1 ].amount")
    #     materialize the cloned scale without mutating global parameters.
    for _bp87 in (
        "gov.irs.credits.eitc.max[+3].amount",
        "gov.irs.credits.eitc.max[ -1 ].amount",
    ):
        _r87_bp = Reform.from_dict(
            {_bp87: {"2026-01-01.2026-12-31": 555}}, country_id="us"
        )
        _s87_bp = _batch4_sim(
            reform=_r87_bp,
            situation={
                "people": {"p": {"age": {YEAR: 70}}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            },
        )
        assert float(
            _s87_bp.tax_benefit_system.parameters.gov.irs.credits.eitc.max(
                "2026-01-01"
            ).calc(np.array([3]))[0]
        ) == pytest.approx(555.0, abs=0.01)
        assert float(
            system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(
                np.array([3])
            )[0]
        ) == pytest.approx(_orig_2026_last, abs=0.01)

    # (2) Renaming a child via children.pop("max") -> children["moved_max"] must
    #     not restore "max" when updating through a fresh children["moved_max"] lookup.
    class _CowMoveChildR87(Reform):
        def apply(self):
            eitc_ch = self.parameters.gov.irs.credits.eitc.children
            moved = eitc_ch.pop("max")
            eitc_ch["moved_max"] = moved
            self.parameters.gov.irs.credits.eitc.children["moved_max"].brackets[
                0
            ].amount.update(period="2026", value=777)

    _s87_mv = _batch4_sim(
        reform=_CowMoveChildR87,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    _eitc87 = _s87_mv.tax_benefit_system.parameters.gov.irs.credits.eitc
    assert "max" not in _eitc87.children
    assert float(
        _eitc87.children["moved_max"]("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(777.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # Round-88 regressions:
    # (1) Core-accepted non-closing bracket path ("max[3x.amount") stays isolated.
    _r88_bp = Reform.from_dict(
        {"gov.irs.credits.eitc.max[3x.amount": {"2026-01-01.2026-12-31": 556}},
        country_id="us",
    )
    _s88_bp = _batch4_sim(
        reform=_r88_bp,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        _s88_bp.tax_benefit_system.parameters.gov.irs.credits.eitc.max(
            "2026-01-01"
        ).calc(np.array([3]))[0]
    ) == pytest.approx(556.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([3]))[0]
    ) == pytest.approx(_orig_2026_last, abs=0.01)

    # (2) Updating through retained `moved` reference after pop/reassign updates
    #     ONLY "moved_max" and never restores "max".
    class _CowMoveRetainedR88(Reform):
        def apply(self):
            eitc_ch = self.parameters.gov.irs.credits.eitc.children
            moved = eitc_ch.pop("max")
            eitc_ch["moved_max"] = moved
            moved.brackets[0].amount.update(period="2026", value=778)

    _s88_mv = _batch4_sim(
        reform=_CowMoveRetainedR88,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    _eitc88 = _s88_mv.tax_benefit_system.parameters.gov.irs.credits.eitc
    assert "max" not in _eitc88.children
    assert float(
        _eitc88.children["moved_max"]("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(778.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # Round-89 regressions:
    # (1) Missing-key pop() with an attached proxy default must NOT detach default.
    class _CowMissingPopR89(Reform):
        def apply(self):
            eitc_ch = self.parameters.gov.irs.credits.eitc.children
            kept = eitc_ch.pop("missing_r89_key", eitc_ch["max"])
            kept.brackets[0].amount.update(period="2026", value=778)

    _s89_mp = _batch4_sim(
        reform=_CowMissingPopR89,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        _s89_mp.tax_benefit_system.parameters.gov.irs.credits.eitc.max(
            "2026-01-01"
        ).calc(np.array([0]))[0]
    ) == pytest.approx(778.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # (2) Detach -> edit while detached -> rebind -> warm owner cache -> edit
    #     retained handle invalidates owner cache; detached ParameterNode edit
    #     never mutates global ancestor change_count or cache.
    _credits_orig = system.parameters.gov.irs.credits
    _ = _credits_orig("2026-01-01")
    _orig_cc = getattr(_credits_orig, "_change_count", 0)
    _orig_cache_len = len(getattr(_credits_orig, "_at_instant_cache", {}))

    class _CowDetachRebindParentR89(Reform):
        def apply(self):
            eitc = self.parameters.gov.irs.credits.eitc
            eitc_ch = eitc.children
            moved = eitc_ch.pop("max")
            moved.brackets[0].amount.update(period="2026", value=777)
            eitc_ch["moved_max"] = moved
            _ = eitc("2026-01-01")
            moved.brackets[0].amount.update(period="2026", value=778)
            assert float(
                eitc("2026-01-01").moved_max.calc(np.array([0]))[0]
            ) == pytest.approx(778.0, abs=0.01)

            credits_ch = self.parameters.gov.irs.credits.children
            detached_sub = credits_ch.pop("eitc")
            detached_sub.moved_max.brackets[0].amount.update(period="2026", value=779)

    _s89_dr = _batch4_sim(
        reform=_CowDetachRebindParentR89,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert "eitc" not in _s89_dr.tax_benefit_system.parameters.gov.irs.credits.children
    assert getattr(_credits_orig, "_change_count", 0) == _orig_cc
    assert len(getattr(_credits_orig, "_at_instant_cache", {})) >= _orig_cache_len
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # Round-90 regressions (all 4 Round-89 _CowParamProxy P2s):
    # (1) Empty scale key "" via gov.irs.credits.eitc.[0].amount isolates baseline.
    _orig_eitc_ch = system.parameters.gov.irs.credits.eitc.children
    _orig_empty_scale = _orig_eitc_ch.get("")
    _orig_eitc_ch[""] = system.parameters.gov.irs.credits.eitc.max
    try:

        class _CowEmptyKeyScaleR90(Reform):
            def apply(self):
                self.parameters.get_child("gov.irs.credits.eitc.[0].amount").update(
                    period="2026", value=200
                )

        _s90_ek = _batch4_sim(
            reform=_CowEmptyKeyScaleR90,
            situation={
                "people": {"p": {"age": {YEAR: 70}}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            },
        )
        assert float(
            _s90_ek.tax_benefit_system.parameters.gov.irs.credits.eitc.children[""](
                "2026-01-01"
            ).calc(np.array([0]))[0]
        ) == pytest.approx(200.0, abs=0.01)
        assert float(
            system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(
                np.array([0])
            )[0]
        ) == pytest.approx(_orig_2026_b0, abs=0.01)
    finally:
        if _orig_empty_scale is None:
            _orig_eitc_ch.pop("", None)
        else:
            _orig_eitc_ch[""] = _orig_empty_scale

    # (2) Second retained `children` mapping sees live removals and never detaches moved child.
    class _CowTwoChildrenViewsR90(Reform):
        def apply(self):
            eitc = self.parameters.gov.irs.credits.eitc
            ch1 = eitc.children
            ch2 = eitc.children
            moved = ch1.pop("max")
            ch1["moved_max"] = moved
            assert ch2.pop("max", None) is None
            moved.brackets[0].amount.update(period="2026", value=778)

    _s90_tv = _batch4_sim(
        reform=_CowTwoChildrenViewsR90,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        _s90_tv.tax_benefit_system.parameters.gov.irs.credits.eitc.children[
            "moved_max"
        ]("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(778.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # (3) Reinserting a popped proxy via add_child unwraps proxy cleanly for fresh lookups.
    class _CowAddChildR90(Reform):
        def apply(self):
            eitc = self.parameters.gov.irs.credits.eitc
            moved = eitc.children.pop("max")
            _ = moved.brackets
            eitc.add_child("moved_max", moved)
            eitc.children["moved_max"].brackets[0].amount.update(
                period="2026", value=778
            )

    _s90_ac = _batch4_sim(
        reform=_CowAddChildR90,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        _s90_ac.tax_benefit_system.parameters.gov.irs.credits.eitc.children[
            "moved_max"
        ]("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(778.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # (4) Renaming after prewarming materialized owner & ancestor invalidates both caches.
    class _CowPrewarmedRenameR90(Reform):
        def apply(self):
            credits = self.parameters.gov.irs.credits
            eitc = credits.eitc
            _ = eitc.metadata
            _ = eitc("2026-01-01")
            _ = credits("2026-01-01")
            moved = eitc.children.pop("max")
            eitc.children["moved_max"] = moved
            snap_eitc = eitc("2026-01-01")
            snap_credits = credits("2026-01-01").eitc
            assert not hasattr(snap_eitc, "max")
            assert hasattr(snap_eitc, "moved_max")
            assert not hasattr(snap_credits, "max")
            assert hasattr(snap_credits, "moved_max")

    _s90_pw = _batch4_sim(
        reform=_CowPrewarmedRenameR90,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        "moved_max"
        in _s90_pw.tax_benefit_system.parameters.gov.irs.credits.eitc.children
    )
    assert (
        "max" not in _s90_pw.tax_benefit_system.parameters.gov.irs.credits.eitc.children
    )
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # Round-91 regressions (all 3 Round-90 _CowParamProxy P2s):
    # (1) children.popitem() uses LIFO last-entry ordering matching native dict.
    _expected_last_eitc_k = next(
        reversed(system.parameters.gov.irs.credits.eitc.children)
    )

    class _CowPopitemLifoR91(Reform):
        def apply(self):
            k_popped, _ = self.parameters.gov.irs.credits.eitc.children.popitem()
            assert k_popped == _expected_last_eitc_k

    _s91_pi = _batch4_sim(
        reform=_CowPopitemLifoR91,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        _expected_last_eitc_k
        not in _s91_pi.tax_benefit_system.parameters.gov.irs.credits.eitc.children
    )
    assert _expected_last_eitc_k in system.parameters.gov.irs.credits.eitc.children

    # (2) Removing an alias preserves the surviving child's raw parent link so
    #     subsequent edits invalidate warmed ancestor snapshots.
    class _CowAliasDeleteSurvivesR91(Reform):
        def apply(self):
            credits = self.parameters.gov.irs.credits
            eitc = credits.eitc
            eitc.children["alias_max"] = eitc.children["max"]
            del eitc.children["alias_max"]
            _ = credits("2026-01-01")
            eitc.children["max"].brackets[0].amount.update(period="2026", value=778)
            assert float(
                credits("2026-01-01").eitc.max.calc(np.array([0]))[0]
            ) == pytest.approx(778.0, abs=0.01)

    _s91_al = _batch4_sim(
        reform=_CowAliasDeleteSurvivesR91,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        _s91_al.tax_benefit_system.parameters.gov.irs.credits(
            "2026-01-01"
        ).eitc.max.calc(np.array([0]))[0]
    ) == pytest.approx(778.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_2026_b0, abs=0.01)

    # (3) _replace_child() on an unmaterialized proxy isolates global baseline.
    _orig_2026_b3 = float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([3]))[0]
    )

    class _CowReplaceChildR91(Reform):
        def apply(self):
            import copy as _cp91

            eitc = self.parameters.gov.irs.credits.eitc
            cloned_max = _cp91.deepcopy(system.parameters.gov.irs.credits.eitc.max)
            cloned_max.brackets[3].amount.update(period="2026", value=778)
            eitc._replace_child("max", cloned_max)

    _s91_rc = _batch4_sim(
        reform=_CowReplaceChildR91,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        _s91_rc.tax_benefit_system.parameters.gov.irs.credits.eitc.max(
            "2026-01-01"
        ).calc(np.array([3]))[0]
    ) == pytest.approx(778.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([3]))[0]
    ) == pytest.approx(_orig_2026_b3, abs=0.01)

    # Batch 4 Round-92 regressions:
    # (1) _link_child detaches stale handles & unwraps proxies; attach_to_parent
    #     stores raw parent and updates proxy .parent cleanly.
    # (2) _replace_child clones attached raw baseline scales without mutating
    #     baseline and never caches one proxy under two keys on same-parent alias.
    class _CowLinkAttachReplaceR92(Reform):
        def apply(self):
            import copy as _cp92

            credits = self.parameters.gov.irs.credits
            eitc = credits.eitc
            # (a) _link_child detaches retained old handle so editing it does
            #     not overwrite the $777 replacement, and unwraps proxy children.
            old_h = eitc.max
            rep_sc = _cp92.deepcopy(system.parameters.gov.irs.credits.eitc.max)
            rep_sc.brackets[0].amount.update(period="2026", value=777)
            eitc._link_child("max", rep_sc)
            old_h.brackets[0].amount.update(period="2026", value=778)
            assert float(
                eitc("2026-01-01").max.calc(np.array([0]))[0]
            ) == pytest.approx(777.0, abs=0.01)
            eitc._link_child("alias_link", eitc.max)
            assert float(
                eitc.alias_link("2026-01-01").calc(np.array([0]))[0]
            ) == pytest.approx(777.0, abs=0.01)
            del eitc.children["alias_link"]
            assert eitc.max.parent is eitc
            # (b) attach_to_parent writes raw parent and updates exposed .parent.
            elig_node = eitc.eligibility
            elig_node.attach_to_parent(credits)
            assert elig_node.parent is credits
            assert elig_node._materialize().parent is credits._materialize()
            elig_node.attach_to_parent(eitc)
            # (c) _replace_child with raw attached baseline scale clones it
            #     without reparenting or mutating global baseline.
            eitc._replace_child("max", system.parameters.gov.irs.credits.eitc.max)
            eitc.max.brackets[3].amount.update(period="2026", value=778)
            # (d) _replace_child with same-parent proxy under a second key
            #     keeps distinct proxies so deleting alias preserves surviving parent.
            eitc._link_child(
                "alias_rc", _cp92.deepcopy(system.parameters.gov.irs.credits.eitc.max)
            )
            eitc._replace_child("alias_rc", eitc.max)
            surv = eitc.max
            del eitc.children["alias_rc"]
            assert surv.parent is eitc

    _s92_cow = _batch4_sim(
        reform=_CowLinkAttachReplaceR92,
        situation={
            "people": {"p": {"age": {YEAR: 70}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        _s92_cow.tax_benefit_system.parameters.gov.irs.credits.eitc.max(
            "2026-01-01"
        ).calc(np.array([3]))[0]
    ) == pytest.approx(778.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([3]))[0]
    ) == pytest.approx(_orig_2026_b3, abs=0.01)
    assert system.parameters.gov.irs.credits.eitc.max.parent is (
        system.parameters.gov.irs.credits.eitc
    )
