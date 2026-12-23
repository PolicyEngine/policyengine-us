"""Property checks for the opt-in Medicaid LTSS financial-threshold screen.

The screen's YAML tests pin boundaries for hand-built households. These tests
check properties that must hold for every input, over a seeded random
population evaluated in one vectorized simulation, and check that the derived
limits agree with the parameters they are derived from.

The review-round regression checks for batches 4, 6 and 7 are in
test_medicaid_ltss_batch4_a_invariants.py and the other
test_medicaid_ltss_batch*_invariants.py files, each run in its own process.
"""

import gc

import numpy as np
import pytest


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
STATES = [
    "TX",
    "DE",
    "WA",
    "NJ",
    "FL",
    "CO",
    "OH",
    "OR",
    "AL",
    "GA",
    "IN",
    "ID",
    "OK",
    "KY",
    "AR",
    "IA",
    "NV",
    "SC",
    "CA",
]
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
        mmmna[
            receives
            & (
                (column("state") == "TX")
                | (column("state") == "GA")
                | (column("state") == "OK")
            )
        ]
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
    ok_mipt_ceiling = FINANCIAL.ok.income_trust.maximum_monthly_income(f"{PERIOD}-01")
    ia_mait_ceiling = FINANCIAL.ia.income_trust.maximum_monthly_income(f"{PERIOD}-01")
    ok_sil = FINANCIAL.ok.special_income_limit.rate(
        f"{PERIOD}-01"
    ) * system.parameters.gov.ssa.ssi.amount.individual(f"{PERIOD}-01")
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
        deposited_any = person["earned_qit"] > 0 or person["unearned_qit"] > 0
        total_pre_qit = round(
            float(person["earned_income"]) + float(person["unearned_income"]), 2
        )
        total_deposited = round(
            min(float(person["earned_qit"]), float(person["earned_income"]))
            + min(float(person["unearned_qit"]), float(person["unearned_income"])),
            2,
        )
        or_invalid_qit = (
            person["state"] == "OR"
            and deposited_any
            and total_deposited < total_pre_qit
        )
        ok_invalid_qit = (
            person["state"] == "OK"
            and deposited_any
            and (
                total_pre_qit <= round(float(ok_sil), 2)
                or total_pre_qit >= round(float(ok_mipt_ceiling), 2)
                or total_deposited < total_pre_qit
            )
        )
        ia_invalid_qit = person["state"] == "IA" and total_pre_qit >= round(
            float(ia_mait_ceiling), 2
        )
        invalid_all_income_qit = or_invalid_qit or ok_invalid_qit or ia_invalid_qit
        earned_qit = (
            person["earned_qit"]
            if (
                has_qit_exception
                and person["state"] != "CO"
                and not invalid_all_income_qit
            )
            else 0
        )
        unearned_qit = (
            person["unearned_qit"]
            if (has_qit_exception and not co_invalid_qit and not invalid_all_income_qit)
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
        ("OK", 1): FINANCIAL.ok.special_income_limit.rate(instant) * individual,
        ("KY", 1): FINANCIAL.ky.special_income_limit.rate(instant) * individual,
        ("AR", 1): FINANCIAL.ar.special_income_limit.rate(instant) * individual,
        ("IA", 1): FINANCIAL.ia.special_income_limit.rate(instant) * individual,
        ("NV", 1): FINANCIAL.nv.special_income_limit.rate(instant) * individual,
        ("SC", 1): FINANCIAL.sc.special_income_limit.rate(instant) * individual,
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

    for st in (
        "NJ",
        "FL",
        "CO",
        "OH",
        "OR",
        "AL",
        "GA",
        "IN",
        "ID",
        "OK",
        "KY",
        "AR",
        "IA",
        "NV",
        "SC",
    ):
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

    for st in ("NJ", "OH", "OR", "AL", "IN", "ID", "OK", "KY", "AR", "IA"):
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

    sc_spouse = (state == "SC") & has_spouse
    sc_floor = max(FINANCIAL.sc.csra.state_minimum(f"{PERIOD}-01"), csra_min)
    expected_sc_csra = np.minimum(
        np.maximum(column("snapshot")[sc_spouse] / 2, sc_floor), csra_max
    )
    np.testing.assert_allclose(
        base["medicaid_ltss_csra"][sc_spouse], expected_sc_csra, rtol=1e-6, atol=0.01
    )

    flat_max_spouse = ((state == "FL") | (state == "GA") | (state == "NV")) & has_spouse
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
        ("OK", home_min),
        ("KY", home_min),
        ("AR", home_min),
        ("IA", home_min),
        ("NV", home_min),
        ("SC", home_min),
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
    """Build a Simulation for Batch 4 tests using PolicyEngine US's native
    isolated reform machinery (no custom test-only parameter proxy)."""
    return Simulation(situation=situation, reform=reform, **kwargs)
