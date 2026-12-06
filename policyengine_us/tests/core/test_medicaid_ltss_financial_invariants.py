"""Property checks for the opt-in Medicaid LTSS financial-threshold screen.

The screen's YAML tests pin boundaries for hand-built households. These tests
check properties that must hold for every input, over a seeded random
population evaluated in one vectorized simulation, and check that the derived
limits agree with the parameters they are derived from.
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
        invalid_all_income_qit = or_invalid_qit or ok_invalid_qit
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

    for st in ("NJ", "FL", "CO", "OH", "OR", "AL", "GA", "IN", "ID", "OK", "KY", "AR"):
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

    for st in ("NJ", "OH", "OR", "AL", "IN", "ID", "OK", "KY", "AR"):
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
        ("OK", home_min),
        ("KY", home_min),
        ("AR", home_min),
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
    br_earned.set_input("ssi_earned_income", YEAR, [0.0])
    assert bool(br_earned.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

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
    br_unearned.set_input("ssi_unearned_income", YEAR, [0.0])
    assert bool(br_unearned.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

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
        sim_ae = Simulation(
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

        sim_au = Simulation(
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
    sim_ps = Simulation(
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
    b.set_input("medicaid_ltss_special_income_limit", PERIOD, [2_500.0])
    assert float(
        b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(1_350.0, abs=0.01)
    assert bool(b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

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
    mb.set_input(
        "medicaid_ltss_special_income_limit", PERIOD, [2_500.0, 2_982.0, 2_485.0]
    )
    assert float(
        mb.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(1_350.0, abs=0.01)
    assert bool(mb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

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

    # 6 (P2). Indiana separate annual pension components ($32,780.19 + $32,760.21 - $2,479.70 QIT = $2,982).
    in_pensions = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 32_780.19},
                    "tax_exempt_private_pension_income": {YEAR: 32_760.21},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 2_479.70
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IN"}}},
        }
    )
    assert float(
        in_pensions.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(in_pensions.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 7 (P2). June-only restitution (IN), VA A&A (GA), and separation-month False (ID) do not carry into July.
    in_rest = Simulation(
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000,
                        PERIOD: 3_000,
                    },
                    "medicaid_ltss_excluded_non_income": {"2026-06": 30},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IN"}}},
        }
    )
    assert bool(in_rest.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])
    assert not bool(in_rest.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    ga_va = Simulation(
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000,
                        PERIOD: 3_000,
                    },
                    "medicaid_ltss_va_aid_and_attendance_income": {"2026-06": 30},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "GA"}}},
        }
    )
    assert bool(ga_va.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])
    assert not bool(ga_va.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    id_sep = Simulation(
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 1_000,
                        PERIOD: 1_000,
                    },
                    "id_medicaid_ltss_applying_in_separation_month": {"2026-06": False},
                },
                "s2": {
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
                    "medicaid_ltss_ssi_income": {"2026-06": 500, PERIOD: 500},
                    "id_medicaid_ltss_applying_in_separation_month": {"2026-06": False},
                },
            },
            "marital_units": {"m": {"members": ["s1", "s2"]}},
            "households": {"h": {"members": ["s1", "s2"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert bool(id_sep.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])
    assert not bool(id_sep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 8 (P2). Initial spousal resources $33,587.93 + $131,072.08 = $164,660.01 fails in GA, IN, ID.
    for st in ("GA", "IN", "ID"):
        csra_over = Simulation(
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
                        "medicaid_ltss_countable_resources": {PERIOD: 33_587.93},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 131_072.08
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            }
        )
        assert not bool(
            csra_over.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )

    # 9 (P2). Exact-share home equity preserves representable debt $131,072.03125 -> exact $752,000 passes.
    tx_debt = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_market_value": {PERIOD: 900_000},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_encumbrances": {PERIOD: 131_072.03125},
                    "medicaid_ltss_home_ownership_share_numerator": {
                        PERIOD: 24_064_000
                    },
                    "medicaid_ltss_home_ownership_share_denominator": {
                        PERIOD: 24_605_695
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert bool(tx_debt.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])


def test_batch3_round20_regressions():
    """Guard all 7 Batch 3 Round-20 findings (2 P1 + 5 P2)."""
    from policyengine_core.reforms import Reform

    # 1 (P1 #1). Separation-month ID non-FSI couple ($1,000 / $7,000) without CP election fails closed (UNMODELED).
    id_sep_couple = Simulation(
        situation={
            "people": {
                "s1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 7_000},
                },
                "s2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 7_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 1_000},
                },
            },
            "marital_units": {"m": {"members": ["s1", "s2"]}},
            "households": {"h": {"members": ["s1", "s2"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert list(
        id_sep_couple.calculate(
            "medicaid_ltss_financial_pathway", PERIOD, decode_enums=True
        )
    ) == [
        "UNMODELED",
        "UNMODELED",
    ]
    assert list(
        id_sep_couple.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ) == [
        False,
        False,
    ]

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
    de_b.set_input("medicaid_ltss_individual_countable_income", PERIOD, [2_485.0, 0.0])
    assert list(de_b.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [1, 1]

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
    tx_b.set_input("ssi_earned_income", YEAR, [36_000.0])
    assert float(
        tx_b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(tx_b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 5 (P2 #4). Idaho shared CP respects direct medicaid_ltss_assistance_unit_size=1.
    id_direct_au = Simulation(
        situation={
            "people": {
                "s1": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_assistance_unit_size": {PERIOD: 1},
                    "id_medicaid_ltss_applying_in_separation_month": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 5_000},
                },
                "s2": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_assistance_unit_size": {PERIOD: 1},
                    "id_medicaid_ltss_applying_in_separation_month": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0},
                },
            },
            "marital_units": {"m": {"members": ["s1", "s2"]}},
            "households": {"h": {"members": ["s1", "s2"], "state_code": {YEAR: "ID"}}},
        }
    )
    np.testing.assert_allclose(
        id_direct_au.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_500.0, 2_500.0],
        atol=0.01,
    )
    assert list(id_direct_au.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]

    # 6 (P2 #5). June-only spouse income (ID), rational home share (TX), and exempt QIT deposit (GA) do not carry into July.
    id_cs_carry = Simulation(
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_has_community_spouse": {
                        "2026-06": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000,
                        PERIOD: 4_000,
                    },
                    "medicaid_ltss_community_spouse_countable_income": {"2026-06": 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    assert bool(id_cs_carry.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])
    assert not bool(
        id_cs_carry.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    tx_share_carry = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                    "medicaid_ltss_home_market_value": {
                        "2026-06": 900_000,
                        PERIOD: 900_000,
                    },
                    "medicaid_ltss_home_ownership_share_numerator": {"2026-06": 1},
                    "medicaid_ltss_home_ownership_share_denominator": {"2026-06": 2},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert bool(
        tx_share_carry.calculate("medicaid_ltss_home_equity_eligible", "2026-06")[0]
    )
    assert not bool(
        tx_share_carry.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )

    ga_exempt_carry = Simulation(
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_100,
                        PERIOD: 3_100,
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200,
                        PERIOD: 200,
                    },
                    "medicaid_ltss_va_aid_and_attendance_income": {"2026-06": 200},
                    "medicaid_ltss_exempt_unearned_income_deposited_to_qit": {
                        "2026-06": 200
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "GA"}}},
        }
    )
    assert bool(
        ga_exempt_carry.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0]
    )
    assert bool(
        ga_exempt_carry.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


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

    # 1 (P2 #4). Metadata-only reforms (default_value / defined_for with matching ID person)
    # on medicaid_ltss_individual_countable_income must not CycleError in mixed ID+DE.
    class DefaultValueOnlyReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(BaseIndivIncome):
                default_value = 1.0

            self.update_variable(medicaid_ltss_individual_countable_income)

    class DefinedForMatchingIDReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(BaseIndivIncome):
                defined_for = "is_ssi_aged_blind_disabled"

            self.update_variable(medicaid_ltss_individual_countable_income)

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
    for ref_cls in (DefaultValueOnlyReform, DefinedForMatchingIDReform):
        sim = Simulation(reform=ref_cls, situation=mixed_meta_sit)
        assert list(sim.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
            1,
            1,
            1,
        ]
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
        reformed_tbs = reform_cls(system)
        sim = Simulation(tax_benefit_system=reformed_tbs, situation=situation)
        assert (
            float(sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
            == 0.0
        )
        assert bool(sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Baseline composite pension + $192.01 annual interest must retain exact
    # float64 leaf sums ($4,000.02 - $0.00 -> half-combined ($4,000.02 + $1,963.98)/2 = $2,982).
    az_exact_sim = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {
                        PERIOD: 1_963.98
                    },
                    "taxable_pension_income": {YEAR: 20_000},
                    "tax_exempt_pension_income": {YEAR: 28_000.24},
                    "taxable_interest_income": {YEAR: 192.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    assert float(
        az_exact_sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=0.001)
    assert bool(az_exact_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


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
        sim = Simulation(
            tax_benefit_system=reform_cls(system), situation=pension_situation
        )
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
    reformed_tbs = system.clone()
    no_int_reform.apply(reformed_tbs)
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
    sim_no_int = Simulation(tax_benefit_system=reformed_tbs, situation=int_situation)
    assert float(
        sim_no_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_no_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Direct $3,000 monthly gross override with $240 annual interest -> $3,000.
    direct_gross_sim = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_000},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    assert float(
        direct_gross_sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[
            0
        ]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        direct_gross_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_arizona_future_end_date_abolition_param_ssi_reform_dividends_and_rental_loss():
    """Verify Batch 4 Round-11 edge cases: future end date does not suppress AZ
    interest exclusion early; gov.abolitions parameter is respected; reformed
    ssi_unearned_income does not deduct unincluded interest; ordinary_dividend_income
    in unearned sources is excluded; and rental losses do not offset pensions."""
    from policyengine_us.model_api import Variable

    # 1. Future end date (2026-12-31) must NOT suppress AZ interest exclusion in 2026-07.
    import datetime

    tbs_future = system.clone()
    tbs_future.variables[
        "medicaid_ltss_qit_adjusted_unearned_income"
    ].end = datetime.date(2026, 12, 31)
    sim_future = Simulation(
        tax_benefit_system=tbs_future,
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
    tbs_abol = system.clone()
    abol_reform.apply(tbs_abol)
    sim_abol = Simulation(
        tax_benefit_system=tbs_abol,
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

    sim_ssi_ref = Simulation(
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
    tbs_swap = system.clone()
    swap_reform.apply(tbs_swap)
    sim_swap = Simulation(
        tax_benefit_system=tbs_swap,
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

    # 5. Rental losses must not offset pension income in AZ, TN, or NM.
    sim_rental = Simulation(
        situation={
            "people": {
                st: {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                    "rental_income": {YEAR: -1_200},
                }
                for st in ("az", "tn", "nm")
            },
            "marital_units": {
                f"m_{st}": {"members": [st]} for st in ("az", "tn", "nm")
            },
            "households": {
                f"h_{st}": {"members": [st], "state_code": {YEAR: st.upper()}}
                for st in ("az", "tn", "nm")
            },
        }
    )
    np.testing.assert_allclose(
        sim_rental.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [3_000.0, 3_000.0, 3_000.0],
        atol=0.01,
    )
    assert not any(sim_rental.calculate("is_medicaid_ltss_income_eligible", PERIOD))


def test_batch4_round12_regressions():
    """Guard all 5 Batch 4 Round-12 P2 findings."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1. AL initial CSRA boundary ($131,072 + $0.07 > $131,072.06 -> False, matches base).
    al_sim = Simulation(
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
                        PERIOD: 258_144.12
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 131_072.00},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 0.07
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AL"}}},
        }
    )
    assert not bool(al_sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 2. AZ community-spouse attribution respects effective medicaid_ltss_special_income_limit.
    az_sil = Simulation(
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
                    "medicaid_ltss_special_income_limit": {PERIOD: 3_050},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    assert float(
        az_sil.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert bool(az_sil.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Named-branch SIL override also invalidates AZ cached budget.
    az_branch_base = Simulation(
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

    # 3. AZ retains interest exclusion when ssi_unearned_income.adds explicitly includes interest_income.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Pension and interest SSI unearned"
        adds = ["pension_income", "interest_income"]

    class PensionAndInterestAddsReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    sim_adds = Simulation(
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

    # 4a. NM exact-cap annual wages + pension + community-spouse income ($2,982 -> True).
    nm_cap = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "employment_income": {YEAR: 9_600.56},
                    "taxable_private_pension_income": {YEAR: 49_966.96},
                    "medicaid_ltss_community_spouse_countable_income": {
                        PERIOD: 1_000.04
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert float(
        nm_cap.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(nm_cap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4b. TN exact-cap annual wages + pension - QIT deposit ($2,982 -> True).
    tn_cap = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 9_600.02},
                    "taxable_private_pension_income": {YEAR: 27_385.54},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 100.13},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TN"}}},
        }
    )
    assert float(
        tn_cap.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(tn_cap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch4_round13_regressions():
    """Guard non-YAML Batch 4 Round-13 findings (named-branch SIL & cross-entity adds reform)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1 (P2 #2). AZ named-branch SIL override invalidates cache even with TX and DE in same simulation.
    mixed = Simulation(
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

    sim_ce = Simulation(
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
    mixed_ep = Simulation(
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

    az_ce_loss = Simulation(
        reform=CrossEntityAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                    "rental_income": {YEAR: -1_200},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_ce_loss.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(az_ce_loss.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    az_ce_exact = Simulation(
        reform=CrossEntityAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 20_784},
                    "taxable_interest_income": {YEAR: 40_000.01},
                    "rental_income": {YEAR: 15_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_ce_exact.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(az_ce_exact.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch4_round15_regressions():
    """Guard Batch 4 Round-15 mixed-state and reform findings (P1 #1, P2 #1, #2, #4)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Person, Variable

    # 1 (P1 #1). AZ + DE in the same simulation must not raise CycleError.
    az_de = Simulation(
        situation={
            "people": {
                "az_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                },
                "de_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000},
                },
            },
            "marital_units": {
                "m_az": {"members": ["az_p"]},
                "m_de": {"members": ["de_p"]},
            },
            "households": {
                "h_az": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h_de": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            },
        }
    )
    assert list(az_de.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        False,
        True,
    ]

    # 2 (P2 #1). AZ unearned adds reform with parameter path preserves per-source zero flooring.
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

    az_u_param = Simulation(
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

    az_tu_cents = Simulation(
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

    # 4 (P2 #4). TX and AZ explicitly reported monthly income work when annual SSI unearned list is genuinely retired.
    class RetireSsiUnearnedReform(Reform):
        def apply(self):
            self.neutralize_variable("ssi_unearned_income")

            def modify_params(params):
                params.gov.ssa.ssi.income.sources.children.pop("unearned", None)
                if hasattr(params.gov.ssa.ssi.income.sources, "unearned"):
                    delattr(params.gov.ssa.ssi.income.sources, "unearned")
                return params

            self.modify_parameters(modify_params)

    tx_az_reported = Simulation(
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

    # 5 (Round-16 P2 #5). Cross-entity group-to-group adds (hud_gross_rent: household -> spm_unit) uses Core's allocation.
    class HudGrossRentReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["hud_gross_rent"]

            self.update_variable(ssi_unearned_income)

    hud_sim = Simulation(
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

    # 6 (Round-16 P2 #6). AZ parameter-backed adds list on ssi_unearned_income preserves interest exclusion.
    class ParamBackedAddsReform(Reform):
        def apply(self):
            def modify_params(params):
                params.gov.ssa.ssi.income.sources.unearned.update(
                    period=f"{YEAR}-01-01",
                    value=["taxable_private_pension_income", "taxable_interest_income"],
                )
                return params

            self.modify_parameters(modify_params)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = "gov.ssa.ssi.income.sources.unearned"

            self.update_variable(ssi_unearned_income)

    az_param_list = Simulation(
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


def test_batch5_reformed_csra_not_bypassed_by_exact_snapshot():
    """Guard Batch 5 Round-10 P2 #3: exact snapshot cents must not bypass a reformed CSRA formula."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH as PE_MONTH
    from policyengine_us.model_api import Person, Variable

    class FixedCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH

                def formula(person, period, parameters):
                    return 100_000.0

            self.update_variable(medicaid_ltss_csra)

    sim = Simulation(
        reform=FixedCsraReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 30_000_010
                    },
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_005},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "SD"}}},
        },
    )
    assert float(sim.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        100_000.0, abs=0.01
    )
    assert not bool(sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])


def _batch6_sim(situation=None, reform=None, **kwargs):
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
            old_p = object.__getattribute__(owner, "_child_proxies").pop(key, None)
            if isinstance(old_p, _CowParamProxy):
                object.__setattr__(old_p, "_parent", None)
                object.__setattr__(old_p, "_key", None)
                _cl_rm = object.__getattribute__(old_p, "_cloned")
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
                    _lb = part.find("[")
                    base_k = part[:_lb]
                    if isinstance(node, _CowParamProxy):
                        nxt = node._child(base_k)
                        if nxt is not None:
                            nxt._materialize()
                    c_n = (
                        node._materialize()
                        if isinstance(node, _CowParamProxy)
                        else node
                    )
                    node = c_n.get_child(part)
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
                old_p = object.__getattribute__(self, "_child_proxies").pop(name, None)
                if isinstance(old_p, _CowParamProxy) and old_p is not value:
                    object.__setattr__(old_p, "_parent", None)
                    object.__setattr__(old_p, "_key", None)
            setattr(c, name, raw)
            _invalidate_cow_caches(c)

        def __delattr__(self, name):
            c = self._materialize()
            if isinstance(c, ParameterNode):
                c.children.pop(name, None)
            old_p = object.__getattribute__(self, "_child_proxies").pop(name, None)
            if isinstance(old_p, _CowParamProxy):
                object.__setattr__(old_p, "_parent", None)
                object.__setattr__(old_p, "_key", None)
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
                # Match CountryTaxBenefitSystem._apply_reforms backdating for
                # newly added/materialized parameters (without walking unchanged
                # shared subtrees).
                from policyengine_core import periods as _bd_pe_periods
                from policyengine_core.periods import instant as _bd_str_to_instant
                from policyengine_us.system import (
                    FIRST_MODELED_YEAR,
                    backdate_parameters,
                )

                _bd_first_str = f"{FIRST_MODELED_YEAR}-01-01"
                _bd_first_inst = _bd_str_to_instant(_bd_first_str)

                def _bd_one(p_obj):
                    if isinstance(p_obj, ParameterNode):
                        backdate_parameters(p_obj, first_instant=_bd_first_str)
                    elif hasattr(p_obj, "brackets"):
                        for _br_bd in p_obj.brackets:
                            _seen_bd = set()
                            for _bk_bd in (
                                "amount",
                                "threshold",
                                "rate",
                                "base",
                                "average_rate",
                            ):
                                _sp_bd = getattr(_br_bd, _bk_bd, None)
                                if _sp_bd is not None and id(_sp_bd) not in _seen_bd:
                                    _seen_bd.add(id(_sp_bd))
                                    _bd_one(_sp_bd)
                            for _bk_bd, _sp_bd in getattr(
                                _br_bd, "__dict__", {}
                            ).items():
                                if (
                                    _bk_bd == "parent"
                                    or _sp_bd is None
                                    or id(_sp_bd) in _seen_bd
                                ):
                                    continue
                                if hasattr(_sp_bd, "values_list"):
                                    _seen_bd.add(id(_sp_bd))
                                    _bd_one(_sp_bd)
                    elif hasattr(p_obj, "values_list") and p_obj.values_list:
                        earliest = p_obj.values_list[-1]
                        earliest_inst = _bd_str_to_instant(earliest.instant_str)
                        if _bd_first_inst < earliest_inst:
                            num_days = (earliest_inst.date - _bd_first_inst.date).days
                            p_obj.update(
                                period=_bd_pe_periods.Period(
                                    ("day", _bd_first_inst, num_days)
                                ),
                                value=earliest.value,
                            )

                def _bd_walk(proxy_n):
                    cl_n = object.__getattribute__(proxy_n, "_cloned")
                    if cl_n is None:
                        return
                    orig_n = object.__getattribute__(proxy_n, "_orig")
                    if isinstance(cl_n, ParameterNode):
                        orig_ch = (
                            orig_n.children if isinstance(orig_n, ParameterNode) else {}
                        )
                        cps_n = object.__getattribute__(proxy_n, "_child_proxies")
                        for k_c, v_c in list(cl_n.children.items()):
                            _cp_c = cps_n.get(k_c)
                            if k_c not in orig_ch:
                                _bd_one(v_c)
                            elif _cp_c is not None and object.__getattribute__(
                                _cp_c, "_orig"
                            ) is not orig_ch.get(k_c):
                                _bd_one(v_c)
                            elif (
                                _cp_c is not None
                                and object.__getattribute__(_cp_c, "_cloned")
                                is not None
                            ):
                                _bd_walk(_cp_c)
                            elif v_c is not orig_ch.get(k_c):
                                _bd_one(v_c)
                    else:
                        _bd_one(cl_n)

                _bd_walk(cow_root)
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
    # Match production Simulation(reform=...) metadata, current-law comparison,
    # and baseline branch attachment without paying a full 30k-node tree rebuild.
    sim_out.reform = reform
    if hasattr(sim_out, "_current_law"):
        sim_out._current_law = type(sim_out._current_law)(sim_out, compares=True)
    if "baseline" not in sim_out.branches:
        _bl_b6 = sim_out.get_branch("baseline")
        _bl_b6.tax_benefit_system = system
        if hasattr(_bl_b6, "_drop_holders_built_for_another_policy"):
            _bl_b6._drop_holders_built_for_another_policy()
        if hasattr(_bl_b6, "_rebind_holders"):
            _bl_b6._rebind_holders()
        _bl_b6.baseline = None
        sim_out.baseline = _bl_b6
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


def test_batch6_round8_per_person_direct_csra_override_isolation():
    """Guard Batch 6 Round-8 & Round-9 P1: per-person isolation of direct
    medicaid_ltss_csra dollar overrides (including explicit $0 vs monthly None,
    both medicaid_ltss_csra_cents and exact snapshot cents, full-array
    set_input() overrides, and branch isolation after drop_computed_arrays())."""
    for h1_csra, h1_elig in [(100_000, True), (0, False)]:
        for h2_extra in (
            {
                "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                "medicaid_ltss_csra": {PERIOD: None},
            },
            {
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                    PERIOD: 18_000_000
                },
                "medicaid_ltss_csra": {PERIOD: None},
            },
        ):
            sim = Simulation(
                situation={
                    "people": {
                        "h1_applicant": {
                            "is_ssi_aged_blind_disabled": {YEAR: True},
                            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                            "medicaid_ltss_waiver": {PERIOD: "NONE"},
                            "medicaid_ltss_non_delaware_assistance_unit_size": {
                                PERIOD: 1
                            },
                            "medicaid_ltss_has_community_spouse": {PERIOD: True},
                            "medicaid_ltss_is_initial_eligibility_determination": {
                                PERIOD: True
                            },
                            "medicaid_ltss_csra": {PERIOD: h1_csra},
                            "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                            "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                            "medicaid_ltss_community_spouse_countable_resources": {
                                PERIOD: 90_000
                            },
                        },
                        "h2_cents_only": {
                            "is_ssi_aged_blind_disabled": {YEAR: True},
                            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                            "medicaid_ltss_waiver": {PERIOD: "NONE"},
                            "medicaid_ltss_non_delaware_assistance_unit_size": {
                                PERIOD: 1
                            },
                            "medicaid_ltss_has_community_spouse": {PERIOD: True},
                            "medicaid_ltss_is_initial_eligibility_determination": {
                                PERIOD: True
                            },
                            "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                            "medicaid_ltss_community_spouse_countable_resources": {
                                PERIOD: 90_000
                            },
                            **h2_extra,
                        },
                    },
                    "marital_units": {
                        "m1": {"members": ["h1_applicant"]},
                        "m2": {"members": ["h2_cents_only"]},
                    },
                    "households": {
                        "h1": {"members": ["h1_applicant"], "state_code": {YEAR: "OK"}},
                        "h2": {
                            "members": ["h2_cents_only"],
                            "state_code": {YEAR: "OK"},
                        },
                    },
                }
            )
            assert list(
                sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [h1_elig, True]
            assert list(
                sim.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
            ) == [h1_elig, True]

            # Child branch set_input([101_000, 0]) applies explicit $0 to h2 on child only.
            child = sim.get_branch("csra_override_child")
            child.set_input("medicaid_ltss_csra", PERIOD, [101_000.0, 0.0])
            assert list(
                child.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [True, False]
            assert list(
                child.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
            ) == [True, False]
            # Unmodified sibling child branch must remain isolated from parent set_input.
            sibling = sim.get_branch("csra_override_sibling")
            assert list(
                sibling.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [h1_elig, True]
            sim.set_input("medicaid_ltss_csra", PERIOD, [101_000.0, 0.0])
            assert list(
                sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [True, False]
            assert list(
                sim.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
            ) == [True, False]
            sibling.drop_computed_arrays()
            assert list(
                sibling.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
            ) == [h1_elig, True]


def test_batch6_round10_regressions():
    """Guard Round-10 P1 findings: 1-point axis CSRA override isolation, root set_input preserving explicit eligibility inputs, and dataset-supplied [101_000, 0] precedence."""
    from policyengine_core.data import Dataset
    from policyengine_core.periods import period as pe_period
    from policyengine_us import Microsimulation

    # 1. One-point axis (count=1) preserves Household 2's exact-cent CSRA ([False, True]).
    for h2_key, h2_val in (
        ("medicaid_ltss_csra_cents", 9_000_000),
        (
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
            18_000_000,
        ),
    ):
        sim_ax1 = Simulation(
            situation={
                "people": {
                    "h1_app": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_csra": {PERIOD: 0},
                        "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 90_000
                        },
                    },
                    "h2_app": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 90_000
                        },
                        h2_key: {PERIOD: h2_val},
                    },
                },
                "marital_units": {
                    "m1": {"members": ["h1_app"]},
                    "m2": {"members": ["h2_app"]},
                },
                "households": {
                    "h1": {"members": ["h1_app"], "state_code": {YEAR: "OK"}},
                    "h2": {"members": ["h2_app"], "state_code": {YEAR: "OK"}},
                },
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_reported_gross_unearned_income",
                            "period": PERIOD,
                            "min": 1_000,
                            "max": 1_000,
                            "count": 1,
                        }
                    ]
                ],
            }
        )
        assert list(
            sim_ax1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
        ) == [False, True]
        assert list(
            sim_ax1.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
        ) == [False, True]

    # 2. Root set_input("medicaid_ltss_csra", ...) preserves caller-supplied eligibility inputs.
    sim_explicit_out = Simulation(
        situation={
            "people": {
                "h1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 90_000
                    },
                },
                "h2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 90_000
                    },
                    "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["h1"]},
                "m2": {"members": ["h2"]},
            },
            "households": {
                "hh1": {"members": ["h1"], "state_code": {YEAR: "OK"}},
                "hh2": {"members": ["h2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    sim_explicit_out.set_input(
        "medicaid_ltss_csra_resource_eligible", PERIOD, [True, True]
    )
    sim_explicit_out.set_input(
        "is_medicaid_ltss_financial_threshold_eligible", PERIOD, [True, True]
    )
    sim_explicit_out.set_input("medicaid_ltss_csra", PERIOD, [101_000.0, 0.0])
    assert list(
        sim_explicit_out.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
    ) == [True, True]
    assert list(
        sim_explicit_out.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        )
    ) == [True, True]
    assert (
        pe_period(PERIOD)
        in sim_explicit_out.get_holder(
            "medicaid_ltss_csra_resource_eligible"
        ).get_input_periods()
    )

    # 3. Dataset-supplied [101_000, 0] honors explicit $0 in both Simulation and Microsimulation.
    class LtssCsraDataset(Dataset):
        name = "ltss_csra_r10_test"
        label = "LTSS CSRA R10 dataset"
        file_path = "ltss_csra_r10_test.h5"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026

        def generate(self):
            pass

        def load(self, *args, **kwargs):
            return self.load_dataset()

        def load_dataset(self):
            return self.load()

        def load(self):
            return {
                "person_id": {2026: np.array([1, 2])},
                "person_household_id": {2026: np.array([10, 20])},
                "person_marital_unit_id": {2026: np.array([100, 200])},
                "person_family_id": {2026: np.array([10, 20])},
                "person_tax_unit_id": {2026: np.array([10, 20])},
                "person_spm_unit_id": {2026: np.array([10, 20])},
                "household_id": {2026: np.array([10, 20])},
                "marital_unit_id": {2026: np.array([100, 200])},
                "family_id": {2026: np.array([10, 20])},
                "tax_unit_id": {2026: np.array([10, 20])},
                "spm_unit_id": {2026: np.array([10, 20])},
                "state_fips": {2026: np.array([40, 40])},
                "is_ssi_aged_blind_disabled": {2026: np.array([True, True])},
                "medicaid_ltss_setting": {
                    PERIOD: np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
                },
                "medicaid_ltss_waiver": {PERIOD: np.array(["NONE", "NONE"])},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    PERIOD: np.array([1, 1])
                },
                "medicaid_ltss_has_community_spouse": {PERIOD: np.array([True, True])},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    PERIOD: np.array([True, True])
                },
                "medicaid_ltss_countable_resources": {
                    PERIOD: np.array([2_000.0, 2_000.0])
                },
                "medicaid_ltss_community_spouse_countable_resources": {
                    PERIOD: np.array([90_000.0, 90_000.0])
                },
                "medicaid_ltss_csra": {PERIOD: np.array([101_000.0, 0.0])},
                "medicaid_ltss_csra_cents": {PERIOD: np.array([9_000_000, 9_000_000])},
            }

    for sim_cls in (Simulation, Microsimulation):
        ds_sim = sim_cls(dataset=LtssCsraDataset())
        assert list(
            ds_sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
        ) == [True, False]
        assert list(
            ds_sim.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
        ) == [True, False]


def test_batch6_round11_regressions():
    """Guard Round-11 P1 findings: sparse CSRA ordinary snapshot preservation, explicit dataset -0.0, AR carry-forward & axis isolation, OK exact annual ceiling & exempt earned QIT deposit, OK/KY continuing minor separation, and KY non-community separation-month spouse."""
    from policyengine_core.data import Dataset
    from policyengine_us import Microsimulation

    # 1 (P1 #1): Sparse CSRA override on HH1 preserves HH2 ordinary $200k snapshot CSRA ($100k -> True).
    sim_sparse = Simulation(
        situation={
            "people": {
                "h1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 50_000
                    },
                    "medicaid_ltss_csra": {PERIOD: 50_000},
                },
                "h2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 200_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["h1"]},
                "m2": {"members": ["h2"]},
            },
            "households": {
                "hh1": {"members": ["h1"], "state_code": {YEAR: "OK"}},
                "hh2": {"members": ["h2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_sparse.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
    ) == [True, True]
    assert list(
        sim_sparse.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [True, True]

    # 2 (P1 #2): Dataset-supplied [101_000, -0.0] honors explicit -0.0 in both Simulation and Microsimulation.
    class LtssCsraNegZeroDataset(Dataset):
        name = "ltss_csra_r11_negzero_test"
        label = "LTSS CSRA R11 negzero dataset"
        file_path = "ltss_csra_r11_negzero_test.h5"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2026

        def generate(self):
            pass

        def load(self, *args, **kwargs):
            return self.load_dataset()

        def load_dataset(self):
            return self.load()

        def load(self):
            return {
                "person_id": {2026: np.array([1, 2])},
                "person_household_id": {2026: np.array([10, 20])},
                "person_marital_unit_id": {2026: np.array([100, 200])},
                "person_family_id": {2026: np.array([10, 20])},
                "person_tax_unit_id": {2026: np.array([10, 20])},
                "person_spm_unit_id": {2026: np.array([10, 20])},
                "household_id": {2026: np.array([10, 20])},
                "marital_unit_id": {2026: np.array([100, 200])},
                "family_id": {2026: np.array([10, 20])},
                "tax_unit_id": {2026: np.array([10, 20])},
                "spm_unit_id": {2026: np.array([10, 20])},
                "state_fips": {2026: np.array([40, 40])},
                "is_ssi_aged_blind_disabled": {2026: np.array([True, True])},
                "medicaid_ltss_setting": {
                    PERIOD: np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
                },
                "medicaid_ltss_waiver": {PERIOD: np.array(["NONE", "NONE"])},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    PERIOD: np.array([1, 1])
                },
                "medicaid_ltss_has_community_spouse": {PERIOD: np.array([True, True])},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    PERIOD: np.array([True, True])
                },
                "medicaid_ltss_countable_resources": {
                    PERIOD: np.array([2_000.0, 2_000.0])
                },
                "medicaid_ltss_community_spouse_countable_resources": {
                    PERIOD: np.array([90_000.0, 90_000.0])
                },
                "medicaid_ltss_csra": {PERIOD: np.array([101_000.0, np.float32(-0.0)])},
                "medicaid_ltss_csra_cents": {PERIOD: np.array([9_000_000, 9_000_000])},
            }

    for sim_cls in (Simulation, Microsimulation):
        ds_sim = sim_cls(dataset=LtssCsraNegZeroDataset())
        assert list(
            ds_sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
        ) == [True, False]


def test_batch6_round13_set_input_cents_invalidation():
    """Guard non-YAML post-calculate Simulation.set_input invalidation on exact-cent overrides, sparse CSRA reforms, and varying timing axes."""
    from policyengine_core.periods import MONTH as PE_MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person

    sit_cont_csra = {
        "people": {
            "hh1": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: False},
                "medicaid_ltss_csra": {PERIOD: 50_000},
                "medicaid_ltss_individual_countable_resources": {PERIOD: 52_000},
                "medicaid_ltss_csra_resources_awaiting_transfer": {PERIOD: 50_000},
            },
            "hh2": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: False},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    PERIOD: 200_000
                },
                "medicaid_ltss_individual_countable_resources": {PERIOD: 102_000},
                "medicaid_ltss_csra_resources_awaiting_transfer": {PERIOD: 100_000},
            },
        },
        "marital_units": {"m1": {"members": ["hh1"]}, "m2": {"members": ["hh2"]}},
        "households": {
            "h1": {"members": ["hh1"], "state_code": {YEAR: "OK"}},
            "h2": {"members": ["hh2"], "state_code": {YEAR: "OK"}},
        },
    }
    sim = Simulation(situation=sit_cont_csra)
    assert list(sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]
    sim.set_input("medicaid_ltss_csra_cents", PERIOD, [-1, 0])
    assert list(sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        False,
    ]

    # Round-14 P1 #1a: Clearing medicaid_ltss_csra_cents to -1 invalidates cached medicaid_ltss_csra and eligibility.
    sit_clear_csra = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    PERIOD: 40_000
                },
                "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000},
                "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 90_000},
                "medicaid_ltss_csra_cents": {PERIOD: 10_000_000},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
    }
    sim_clear = Simulation(situation=sit_clear_csra)
    assert float(sim_clear.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        100_000.0, abs=0.01
    )
    assert bool(
        sim_clear.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_clear.set_input("medicaid_ltss_csra_cents", PERIOD, [-1])
    assert float(sim_clear.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        32_532.0, abs=0.01
    )
    assert not bool(
        sim_clear.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # Round-14 P1 #1b: Updating medicaid_ltss_home_market_value_cents invalidates home-equity and composite eligibility.
    sit_he_cents = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                "medicaid_ltss_home_market_value_cents": {PERIOD: 75_200_000},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
    }
    sim_he = Simulation(situation=sit_he_cents)
    assert bool(sim_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    assert bool(
        sim_he.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_he.set_input("medicaid_ltss_home_market_value_cents", PERIOD, [75_200_001])
    assert not bool(sim_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    assert not bool(
        sim_he.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # Round-14 P1 #2: Sparse direct CSRA input with KY-only defined_for CSRA reform must not leak into SD applicant.
    class KyOnlyCsraReform(Reform):
        def apply(self):
            class is_ky_csra_resident(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "KY resident flag for CSRA reform"

                def formula(person, period, parameters):
                    st = person.household("state_code", period)
                    return st == st.possible_values.KY

            class medicaid_ltss_csra(Variable):
                defined_for = "is_ky_csra_resident"

                def formula_2026_01_01(person, period, parameters):
                    return np.full(person.count, 100_000.0, dtype=np.float32)

            if "is_ky_csra_resident" in self.variables:
                self.update_variable(is_ky_csra_resident)
            else:
                self.add_variable(is_ky_csra_resident)
            self.update_variable(medicaid_ltss_csra)

    sim_ref = _batch6_sim(
        reform=KyOnlyCsraReform,
        situation={
            "people": {
                "ky_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 50_000},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 50_000
                    },
                },
                "sd_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 80_000},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                },
            },
            "marital_units": {"m1": {"members": ["ky_p"]}, "m2": {"members": ["sd_p"]}},
            "households": {
                "h1": {"members": ["ky_p"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["sd_p"], "state_code": {YEAR: "SD"}},
            },
        },
    )
    assert list(sim_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        False,
    ]

    # Round-14 P1 #3: Two-point False/True timing axes preserve per-cell values across June->July carry-forward and same-month sparse flags.
    sim_2pt_june = Simulation(
        situation={
            "people": {
                "ok_minor": {
                    "age": {YEAR: 15},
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
                },
                "other_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "ok_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ok_minor"]},
                "m2": {"members": ["other_p"]},
            },
            "households": {
                "h1": {"members": ["ok_minor"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["other_p"], "state_code": {YEAR: "OK"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_initial_eligibility_determination",
                        "period": "2026-06",
                        "index": 0,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_2pt_june.calculate(
            "medicaid_ltss_is_initial_eligibility_determination", PERIOD
        )
    )[0::2] == [False, True]
    assert list(
        sim_2pt_june.calculate(
            "ok_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
        )
    )[0::2] == [False, True]

    sim_2pt_july = Simulation(
        situation={
            "people": {
                "ok_minor": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "other_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ok_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ok_minor"]},
                "m2": {"members": ["other_p"]},
            },
            "households": {
                "h1": {"members": ["ok_minor"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["other_p"], "state_code": {YEAR: "OK"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_initial_eligibility_determination",
                        "period": PERIOD,
                        "index": 0,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_2pt_july.calculate(
            "ok_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
        )
    )[0::2] == [False, True]

    # Round-15 P1 #1: Updating medicaid_ltss_countable_resources_cents clears Idaho's CP income & pathway cache.
    sit_id_cp = {
        "people": {
            "sp_a": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: False},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: False},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                "medicaid_ltss_countable_resources": {PERIOD: 1_000},
            },
            "sp_b": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: False},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: False},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
                "medicaid_ltss_countable_resources": {PERIOD: 1_000},
            },
        },
        "marital_units": {"m": {"members": ["sp_a", "sp_b"]}},
        "households": {"h": {"members": ["sp_a", "sp_b"], "state_code": {YEAR: "ID"}}},
    }
    sim_id_cached = Simulation(situation=sit_id_cp)
    assert not bool(
        sim_id_cached.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        )[0]
    )
    sim_id_cached.set_input(
        "medicaid_ltss_countable_resources_cents", PERIOD, [300_000, 0]
    )
    sit_id_fresh = {
        **sit_id_cp,
        "people": {
            "sp_a": {
                **sit_id_cp["people"]["sp_a"],
                "medicaid_ltss_countable_resources_cents": {PERIOD: 300_000},
            },
            "sp_b": {
                **sit_id_cp["people"]["sp_b"],
                "medicaid_ltss_countable_resources_cents": {PERIOD: 0},
            },
        },
    }
    sim_id_fresh = Simulation(situation=sit_id_fresh)
    for var_name in (
        "medicaid_ltss_individual_countable_income",
        "is_medicaid_ltss_income_eligible",
        "medicaid_ltss_csra_resource_eligible",
        "is_medicaid_ltss_financial_threshold_eligible",
    ):
        assert list(sim_id_cached.calculate(var_name, PERIOD)) == list(
            sim_id_fresh.calculate(var_name, PERIOD)
        )
    assert bool(
        sim_id_cached.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        )[0]
    )

    # Round-16 P1 #1a: Year-wide cents write preserves explicit monthly income inputs.
    sit_yr_keep = {
        "people": {
            "sp_a": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {YEAR: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {YEAR: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {YEAR: 1},
                "medicaid_ltss_individual_countable_income": {PERIOD: 999},
                "medicaid_ltss_countable_resources": {YEAR: 1_000},
            },
            "sp_b": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {YEAR: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {YEAR: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {YEAR: 1},
                "medicaid_ltss_individual_countable_income": {PERIOD: 998},
                "medicaid_ltss_countable_resources": {YEAR: 1_000},
            },
        },
        "marital_units": {"m": {"members": ["sp_a", "sp_b"]}},
        "households": {"h": {"members": ["sp_a", "sp_b"], "state_code": {YEAR: "ID"}}},
    }
    sim_yr_keep = Simulation(situation=sit_yr_keep)
    _ = sim_yr_keep.calculate("medicaid_ltss_individual_countable_income", YEAR)
    sim_yr_keep.set_input("medicaid_ltss_countable_resources_cents", YEAR, [300_000, 0])
    assert list(
        sim_yr_keep.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == [999.0, 998.0]

    # Round-16 P1 #1b: July-only cents write invalidates cached annual sum.
    sit_ann_inv = {
        "people": {
            "sp_a": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {YEAR: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {YEAR: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {YEAR: 1},
                "medicaid_ltss_reported_gross_unearned_income": {YEAR: 3_100},
                "medicaid_ltss_countable_resources": {YEAR: 1_000},
            },
            "sp_b": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {YEAR: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {YEAR: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {YEAR: 1},
                "medicaid_ltss_reported_gross_unearned_income": {YEAR: 0},
                "medicaid_ltss_countable_resources": {YEAR: 1_000},
            },
        },
        "marital_units": {"m": {"members": ["sp_a", "sp_b"]}},
        "households": {"h": {"members": ["sp_a", "sp_b"], "state_code": {YEAR: "ID"}}},
    }
    sim_ann_cached = Simulation(situation=sit_ann_inv)
    _ = sim_ann_cached.calculate("medicaid_ltss_individual_countable_income", YEAR)
    sim_ann_cached.set_input(
        "medicaid_ltss_countable_resources_cents", PERIOD, [300_000, 0]
    )
    sit_ann_fresh = {
        **sit_ann_inv,
        "people": {
            "sp_a": {
                **sit_ann_inv["people"]["sp_a"],
                "medicaid_ltss_countable_resources_cents": {PERIOD: 300_000},
            },
            "sp_b": {
                **sit_ann_inv["people"]["sp_b"],
                "medicaid_ltss_countable_resources_cents": {PERIOD: 0},
            },
        },
    }
    sim_ann_fresh = Simulation(situation=sit_ann_fresh)
    assert list(
        sim_ann_cached.calculate("medicaid_ltss_individual_countable_income", YEAR)
    ) == list(
        sim_ann_fresh.calculate("medicaid_ltss_individual_countable_income", YEAR)
    )

    # Round-16 P1 #2: Oklahoma trust validator honors reformed ssi_unearned_income.
    class OkHalfPensionReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                def formula(person, period, parameters):
                    return person("taxable_private_pension_income", period) * 0.5

            self.update_variable(ssi_unearned_income)

    sim_ok_ref = _batch6_sim(
        reform=OkHalfPensionReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 96_000},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 4_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        },
    )
    assert not bool(
        sim_ok_ref.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
    )
    assert bool(sim_ok_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Round-16 P1 #3: Under a Kentucky-only CSRA reform, SD csra_cents does not diverge from reformed $0 CSRA.
    class KyOnlyCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula(person, period, parameters):
                    state = person.household("state_code", period)
                    return np.where(state == state.possible_values.KY, 100_000.0, 0.0)

            self.update_variable(medicaid_ltss_csra)

    sim_sd_ref = _batch6_sim(
        reform=KyOnlyCsraReform,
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
                    "medicaid_ltss_countable_resources": {PERIOD: 80_000},
                    "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "SD"}}},
        },
    )
    assert float(sim_sd_ref.calculate("medicaid_ltss_csra", PERIOD)[0]) == 0.0
    assert not bool(
        sim_sd_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # 8 (R17 P1 #1): Fast-cache eviction on July cents update (cache opt-out / _fast_cache).
    sim_fc = Simulation(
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
                        PERIOD: 300_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_001},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "ID"}}},
        }
    )
    sim_fc.opt_out_cache = True
    orig_bl = sim_fc.tax_benefit_system.cache_blacklist
    sim_fc.tax_benefit_system.cache_blacklist = {"medicaid_ltss_csra_resource_eligible"}
    try:
        assert not bool(
            sim_fc.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )
        sim_fc.set_input(
            "medicaid_ltss_countable_resources_cents", PERIOD, np.array([15_200_000])
        )
        assert bool(sim_fc.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    finally:
        sim_fc.tax_benefit_system.cache_blacklist = orig_bl

    # 9 (R17 P1 #2): OK trust accepts full $4,000 deposit when gross_unearned_income is reformed directly.
    class OkDirectGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 4_000.0)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_ok_g = _batch6_sim(
        reform=OkDirectGrossReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 96_000},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 4_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        },
    )
    assert bool(sim_ok_g.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 10 (R17 P1 #3): Metadata-only CSRA default_value reform preserves exact-cent precision.
    class CsraMetaReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                default_value = 1.0

            self.update_variable(medicaid_ltss_csra)

    sim_meta = _batch6_sim(
        reform=CsraMetaReform,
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
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
                    "medicaid_ltss_csra_cents": {PERIOD: 15_000_002},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        },
    )
    assert bool(sim_meta.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 11 (R17 P1 #4): Sparse CSRA inputs with two-argument CSRA reform do not raise TypeError.
    class TwoArgCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula(person, period):
                    return np.full(person.count, 50_000.0)

            self.update_variable(medicaid_ltss_csra)

    sim_2arg = _batch6_sim(
        reform=TwoArgCsraReform,
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 80_000},
                    "medicaid_ltss_csra": {PERIOD: 80_000},
                },
                "p2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(sim_2arg.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]


def test_batch6_round18_regressions():
    """Verify all 8 Batch 6 Round-18 P1 fixes."""
    import numpy as np
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    # 1 (P1 #1): OK separation timing update invalidates cached pathway.
    sim1 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert (
        sim1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    sim1.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", PERIOD, np.array([True])
    )
    sim1.set_input(
        "ok_medicaid_ltss_is_month_of_separation_from_parents", PERIOD, np.array([True])
    )
    assert (
        sim1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )

    # 2 (P1 #2): Setting July home value to $800,000 invalidates cached August eligibility.
    sim2 = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {"2026-06": 700_000},
                    "medicaid_ltss_home_ownership_share": {"2026-06": 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(sim2.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])
    sim2.set_input("medicaid_ltss_home_market_value", "2026-07", np.array([800_000.0]))
    assert not bool(sim2.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])

    # 3 (P1 #3): Metadata-only default_value reform on gross_unearned does not approve OK trust at strict ceiling.
    class OkDefaultOnlyReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                default_value = 1.0

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim3 = _batch6_sim(
        reform=OkDefaultOnlyReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 12_000.01},
                    "taxable_private_pension_income": {YEAR: 79_643.99},
                    "medicaid_ltss_earned_income_deposited_to_qit": {PERIOD: 1_000.01},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 6_637.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        },
    )
    assert not bool(sim3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4 (P1 #4): Sparse CSRA handles keyword-only params in formula(person, period, *, amount=50_000.0).
    class KwOnlyCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_01_01(person, period, *, amount=50_000.0):
                    return np.full(person.count, amount)

            self.update_variable(medicaid_ltss_csra)

    sim4 = _batch6_sim(
        reform=KwOnlyCsraReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 80_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 82_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(sim4.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]

    # 5 (P1 #5): Sparse CSRA handles adds-only replacement.
    class AddsCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                adds = [
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
                ]
                formula = None

            self.update_variable(medicaid_ltss_csra)

    sim5 = _batch6_sim(
        reform=AddsCsraReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 50_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 80_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 82_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(sim5.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]

    # 6 (P1 #6): CSRA defined_for reform preserves exact cents when applicant satisfies mask.
    class DefinedForCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                defined_for = "medicaid_ltss_has_community_spouse"

            self.update_variable(medicaid_ltss_csra)

    sim6 = _batch6_sim(
        reform=DefinedForCsraReform,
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
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
                    "medicaid_ltss_csra_cents": {PERIOD: 15_000_002},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        },
    )
    assert bool(sim6.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 7 (P1 #7): Sparse KY timing input does not override active reform for unrelated minor.
    class KySepFalseReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    sim7 = _batch6_sim(
        reform=KySepFalseReform,
        situation={
            "people": {
                "minor": {
                    "age": {YEAR: 16},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
                "adult": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["minor"]},
                "m2": {"members": ["adult"]},
            },
            "households": {
                "h1": {"members": ["minor"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["adult"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert (
        sim7.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 8 (P1 #8): AR honors formula-derived qualifying LTCI reimbursements.
    class ArLtciFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 1_000.0)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim8 = _batch6_sim(
        reform=ArLtciFormulaReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert (
        float(sim8.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
        == 2_500.0
    )
    assert bool(sim8.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch6_round19_regressions():
    """Verify all 6 Batch 6 Round-19 P1 fixes."""
    import numpy as np
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable, Person, MaritalUnit, MONTH, USD

    # 1 (P1 #1): Post-build updates on KY ICF/IID, OK initial flag, & pre-2006 grandfathering invalidate cached LTSS eligibility.
    sim1 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_home_market_value": {PERIOD: 900_000},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert (
        sim1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert not bool(sim1.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    sim1.set_input("ky_medicaid_ltss_is_icf_iid", PERIOD, np.array([True]))
    assert (
        sim1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    sim1.set_input(
        "medicaid_ltss_grandfathered_pre_2006_home_equity", PERIOD, np.array([True])
    )
    assert bool(sim1.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # 2 (P1 #2): Exact CSRA snapshot respects false defined_for mask on medicaid_ltss_csra.
    class CsraDefinedForFalseReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                defined_for = "is_blind"

            self.update_variable(medicaid_ltss_csra)

    sim2 = _batch6_sim(
        reform=CsraDefinedForFalseReform,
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 10_000_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 50_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        },
    )
    assert float(sim2.calculate("medicaid_ltss_csra", PERIOD)[0]) == 0.0
    assert not bool(sim2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 3 (P1 #3): Sparse CSRA fallback handles cross-entity MaritalUnit adds reform without ValueError.
    class CsraMaritalUnitAddsReform(Reform):
        def apply(self):
            class custom_mu_csra_addon(Variable):
                value_type = float
                entity = MaritalUnit
                definition_period = MONTH
                unit = USD
                label = "Custom MU CSRA addon"

                def formula(marital_unit, period, parameters):
                    return np.full(marital_unit.count, 50_000.0)

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Medicaid LTSS CSRA"
                adds = ["custom_mu_csra_addon"]

            if "custom_mu_csra_addon" not in self.variables:
                self.add_variable(custom_mu_csra_addon)
            self.replace_variable(medicaid_ltss_csra)

    sim3 = _batch6_sim(
        reform=CsraMaritalUnitAddsReform,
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
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000},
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
                    "medicaid_ltss_csra": {PERIOD: 40_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 42_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(sim3.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]

    # 4 (P1 #4): Sparse KY timing input respects defined_for mask on omitted row.
    class KyTimingDefinedForReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                defined_for = "is_blind"

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    sim4 = _batch6_sim(
        reform=KyTimingDefinedForReform,
        situation={
            "people": {
                "minor": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
                "other": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["minor"]},
                "m2": {"members": ["other"]},
            },
            "households": {
                "h1": {"members": ["minor"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["other"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert (
        sim4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 5 (P1 #5): Sparse AR LTCI input on another applicant does NOT suppress formula-derived LTCI reimbursement.
    class ArLtciSparseFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 1_000.0)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim5 = _batch6_sim(
        reform=ArLtciSparseFormulaReform,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert (
        float(sim5.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
        == 2_500.0
    )
    assert list(sim5.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        False,
    ]

    # 6 (P1 #6): OK trust validator honors effective special_income_limit on a reformed branch ($2,500 limit, $2,750 full deposit -> valid).
    sim6 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_750},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_750},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    br6 = sim6.get_branch("low_sil")
    br6.set_input("medicaid_ltss_special_income_limit", PERIOD, np.array([2_500.0]))
    assert bool(br6.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch6_round20_regressions():
    """Verify all 5 Batch 6 Round-20 P1 fixes (OK deposit update cache invalidation, mixed DE+OK order independence with reformed SIL, KY adds/defined_for sparse timing, AR abolished LTCI fallback, and KY float32 sparse CSRA sum parity)."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import (
        Variable,
        Person,
        MaritalUnit,
        Household,
        MONTH,
        USD,
    )

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P1 #1): Updating OK QIT deposit via set_input invalidates cached trust & eligibility.
    sim1 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 3_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(
        sim1.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim1.set_input(
        "medicaid_ltss_unearned_income_deposited_to_qit", PERIOD, np.array([3_499.0])
    )
    assert not bool(
        sim1.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # 2 (P1 #2): Mixed DE+OK with reformed $2,500 SIL is calculation-order-independent.
    class _LowSilReform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0)

            self.update_variable(medicaid_ltss_special_income_limit)

    mixed_sit = {
        "people": {
            "ok_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_750},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_750},
            },
            "de_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
            },
        },
        "marital_units": {"m1": {"members": ["ok_p"]}, "m2": {"members": ["de_p"]}},
        "households": {
            "h1": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            "h2": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
        },
    }
    sim2a = _batch6_sim(reform=_LowSilReform, situation=mixed_sit)
    assert bool(
        sim2a.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim2b = _batch6_sim(reform=_LowSilReform, situation=mixed_sit)
    sim2b.calculate("medicaid_ltss_special_income_limit", PERIOD)
    assert bool(
        sim2b.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # 3 (P1 #3): Sparse KY timing respects formula-free adds=['is_blind'] AND defined_for on direct calc.
    class _KyAddsReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "KY minor sep adds"
                default_value = False
                adds = ["is_blind"]

            self.replace_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    ky_sparse_sit = {
        "people": {
            "minor": {
                "age": {YEAR: 15},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
            },
            "other": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "ky_medicaid_ltss_is_month_of_separation_from_parents": {PERIOD: False},
            },
        },
        "marital_units": {
            "m1": {"members": ["minor"]},
            "m2": {"members": ["other"]},
        },
        "households": {
            "h1": {"members": ["minor"], "state_code": {YEAR: "KY"}},
            "h2": {"members": ["other"], "state_code": {YEAR: "KY"}},
        },
    }
    sim3a = _batch6_sim(reform=_KyAddsReform, situation=ky_sparse_sit)
    assert (
        sim3a.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    class _KyDefForReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                defined_for = "is_blind"

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    sim3b = _batch6_sim(reform=_KyDefForReform, situation=ky_sparse_sit)
    assert not bool(
        sim3b.calculate("ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD)[
            0
        ]
    )

    # 4 (P1 #4): Sparse AR LTCI fallback does NOT restore an abolished formula.
    class _ArLtciAbolishedReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 1_000.0)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)
            abol_p = Parameter(
                "gov.abolitions.medicaid_ltss_long_term_care_insurance_income",
                data={"values": {"2026-01-01": True}},
            )
            if (
                "medicaid_ltss_long_term_care_insurance_income"
                not in self.parameters.gov.abolitions.children
            ):
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_long_term_care_insurance_income", abol_p
                )

    sim4 = _batch6_sim(
        reform=_ArLtciAbolishedReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert not bool(sim4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 5 (P1 #5): Sparse CSRA adds matches Core's float32 sum ($150,000.015625 -> fail at $152,000.02).
    class _KyCsraAddsReform(Reform):
        def apply(self):
            class ky_mu_comp(Variable):
                value_type = float
                entity = MaritalUnit
                definition_period = MONTH
                unit = USD
                label = "KY MU CSRA component"
                default_value = 100_000.01

            class ky_hh_comp(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                unit = USD
                label = "KY HH CSRA component"
                default_value = 50_000.01

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Medicaid LTSS CSRA"
                adds = ["ky_mu_comp", "ky_hh_comp"]

            if "ky_mu_comp" not in self.variables:
                self.add_variable(ky_mu_comp)
            if "ky_hh_comp" not in self.variables:
                self.add_variable(ky_hh_comp)
            self.replace_variable(medicaid_ltss_csra)

    sim5_base = _batch6_sim(
        reform=_KyCsraAddsReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
        },
    )
    sim5_sparse = _batch6_sim(
        reform=_KyCsraAddsReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_csra": {PERIOD: 100_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert bool(
        sim5_base.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    ) == bool(sim5_sparse.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    assert not bool(
        sim5_sparse.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch6_round21_regressions():
    """Guard all 6 P1 findings + 1 P2 finding from Batch 6 Round-21 review."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, USD, Household, Person, Variable

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P1 #1): Raising OK reported_gross_unearned_income via set_input invalidates
    # computed gross_unearned_income and updates trust/income eligibility.
    sim1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(sim1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim1.set_input("medicaid_ltss_reported_gross_unearned_income", PERIOD, [3_501.0])
    assert not bool(sim1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #2): Mixed DE+OK with a $2,500 SIL reform reading assistance_unit_size
    # works identically regardless of whether eligibility or SIL is calculated first.
    class _DeOkSilReform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                def formula(person, period, parameters):
                    unit = person("medicaid_ltss_assistance_unit_size", period)
                    return np.where(unit >= 1, 2_500.0, 2_500.0)

            self.update_variable(medicaid_ltss_special_income_limit)

    de_ok_sit = {
        "people": {
            "de_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
            },
            "ok_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_750.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_750.0},
            },
        },
        "marital_units": {"m1": {"members": ["de_p"]}, "m2": {"members": ["ok_p"]}},
        "households": {
            "h1": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
        },
    }
    sim2_elig_first = _batch6_sim(reform=_DeOkSilReform, situation=de_ok_sit)
    assert bool(
        sim2_elig_first.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1]
    )
    sim2_sil_first = _batch6_sim(reform=_DeOkSilReform, situation=de_ok_sit)
    assert float(
        sim2_sil_first.calculate("medicaid_ltss_special_income_limit", PERIOD)[1]
    ) == pytest.approx(2_500.0)
    assert bool(sim2_sil_first.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # 3 (P1 #3): KY direct timing flag under defined_for="is_blind" matches
    # single-household behavior both with sparse other households and post-construction apply_reform.
    class _KyDefinedForBlindReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                defined_for = "is_blind"

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    def _ky_minor_sit(blind, with_other_hh=False):
        people = {
            "a": {
                "age": {YEAR: 10},
                "is_blind": {YEAR: blind},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
            }
        }
        mus = {"m1": {"members": ["a"]}}
        hhs = {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}}
        if with_other_hh:
            people["b"] = {
                "age": {YEAR: 10},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "ky_medicaid_ltss_is_month_of_separation_from_parents": {PERIOD: False},
            }
            mus["m2"] = {"members": ["b"]}
            hhs["h2"] = {"members": ["b"], "state_code": {YEAR: "KY"}}
        return {"people": people, "marital_units": mus, "households": hhs}

    sim3_single = _batch6_sim(
        reform=_KyDefinedForBlindReform, situation=_ky_minor_sit(True, False)
    )
    sim3_sparse = _batch6_sim(
        reform=_KyDefinedForBlindReform, situation=_ky_minor_sit(True, True)
    )
    assert (
        bool(
            sim3_single.calculate(
                "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
            )[0]
        )
        is True
    )
    assert (
        bool(
            sim3_sparse.calculate(
                "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
            )[0]
        )
        is True
    )
    sim3_post = Simulation(situation=_ky_minor_sit(False, True))
    sim3_post.apply_reform(_KyDefinedForBlindReform)
    assert (
        bool(
            sim3_post.calculate(
                "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
            )[0]
        )
        is False
    )

    # 4 (P1 #4): KY sparse timing flag preserves inherited-formula precedence over
    # adds AND casts negative subtracts totals via != 0 (True), matching Core.
    class _KyAddsInheritedReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                adds = ["is_blind"]

            self.update_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    class _KySubtractsNegativeReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "KY minor sep negative subtracts"
                default_value = False
                subtracts = ["monthly_age"]

            self.replace_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    for ref_cls in (_KyAddsInheritedReform, _KySubtractsNegativeReform):
        s_one = _batch6_sim(reform=ref_cls, situation=_ky_minor_sit(False, False))
        s_two = _batch6_sim(reform=ref_cls, situation=_ky_minor_sit(False, True))
        assert (
            s_one.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
                0
            ]
            == s_two.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
            == "UNMODELED"
        )

    # 5 (P1 #5): AR LTCI sparse adds/subtracts matches Core's sequential float32 arithmetic.
    class _ArLtciSeqReform(Reform):
        def apply(self):
            for name, val in (
                ("ar_c1", 520.12),
                ("ar_c2", 778.29),
                ("ar_c3", 139.43),
                ("ar_c4", 919.84),
            ):
                cls = type(
                    name,
                    (Variable,),
                    {
                        "value_type": float,
                        "entity": Person,
                        "definition_period": MONTH,
                        "unit": USD,
                        "label": name,
                        "default_value": val,
                    },
                )
                if name not in self.variables:
                    self.add_variable(cls)

            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "AR LTCI seq"
                adds = ["ar_c1", "ar_c2", "ar_c3"]
                subtracts = ["ar_c4"]

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    def _ar_sit(with_sparse):
        people = {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
            }
        }
        mus = {"m1": {"members": ["a"]}}
        hhs = {"h1": {"members": ["a"], "state_code": {YEAR: "AR"}}}
        if with_sparse:
            people["b"] = {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
            }
            mus["m2"] = {"members": ["b"]}
            hhs["h2"] = {"members": ["b"], "state_code": {YEAR: "AR"}}
        return {"people": people, "marital_units": mus, "households": hhs}

    sim5a = _batch6_sim(reform=_ArLtciSeqReform, situation=_ar_sit(False))
    sim5b = _batch6_sim(reform=_ArLtciSeqReform, situation=_ar_sit(True))
    assert float(
        sim5a.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == float(sim5b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
    assert bool(sim5a.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) == bool(
        sim5b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # 6 (P1 #6): Sparse CSRA single component ($100,000.01) & sequential subtraction
    # ($150,000.03 - $0.01 - $0.01) match Core identically with and without sparse override.
    class _CsraSingleCompReform(Reform):
        def apply(self):
            class csra_s1(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                unit = USD
                label = "CSRA single"
                default_value = 100_000.01

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Medicaid LTSS CSRA"
                adds = ["csra_s1"]

            if "csra_s1" not in self.variables:
                self.add_variable(csra_s1)
            self.replace_variable(medicaid_ltss_csra)

    class _CsraSeqSubReform(Reform):
        def apply(self):
            for name, val in (
                ("csra_b1", 150_000.03),
                ("csra_d1", 0.01),
                ("csra_d2", 0.01),
            ):
                cls = type(
                    name,
                    (Variable,),
                    {
                        "value_type": float,
                        "entity": Person,
                        "definition_period": MONTH,
                        "unit": USD,
                        "label": name,
                        "default_value": val,
                    },
                )
                if name not in self.variables:
                    self.add_variable(cls)

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Medicaid LTSS CSRA"
                adds = ["csra_b1"]
                subtracts = ["csra_d1", "csra_d2"]

            self.replace_variable(medicaid_ltss_csra)

    for ref_cls, res_cents, expected in (
        (_CsraSingleCompReform, 10_200_001, True),
        (_CsraSeqSubReform, 15_200_001, False),
    ):
        base_s = {
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources_cents": {PERIOD: res_cents},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
        }
        sparse_s = {
            "people": {
                **base_s["people"],
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_csra": {PERIOD: 50_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        }
        r_base = bool(
            _batch6_sim(reform=ref_cls, situation=base_s).calculate(
                "medicaid_ltss_csra_resource_eligible", PERIOD
            )[0]
        )
        r_sparse = bool(
            _batch6_sim(reform=ref_cls, situation=sparse_s).calculate(
                "medicaid_ltss_csra_resource_eligible", PERIOD
            )[0]
        )
        assert r_base == r_sparse == expected


def test_batch6_round22_regressions():
    """Verify all 6 Batch 6 Round-22 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # 1 (P1 #1): Mixed DE+OK with direct DE qit_adjusted_earned_income avoids CycleError under baseline & $2,500 SIL reform.
    class _Sil2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $2,500 SIL"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_special_income_limit)

    de_ok_sit = {
        "people": {
            "de_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_qit_adjusted_earned_income": {PERIOD: 500},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500},
            },
            "ok_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 1_000},
            },
        },
        "marital_units": {"m1": {"members": ["de_p"]}, "m2": {"members": ["ok_p"]}},
        "households": {
            "h1": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
        },
    }
    for ref in (None, _Sil2500Reform):
        s_do = _batch6_sim(reform=ref, situation=de_ok_sit)
        assert list(s_do.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
            1,
            1,
        ]

    # 2 (P1 #2): TX couple at exact $5,964 via annual income + QIT keeps [2, 2] with unrelated OK household.
    tx_base = {
        "a": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
            "taxable_private_pension_income": {YEAR: 500_000},
            "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 37_036},
        },
        "b": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
            "taxable_private_pension_income": {YEAR: 16_000},
        },
    }
    s_tx_ok = Simulation(
        situation={
            "people": {
                **tx_base,
                "c": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                },
            },
            "marital_units": {
                "m_tx": {"members": ["a", "b"]},
                "m_ok": {"members": ["c"]},
            },
            "households": {
                "h_tx": {"members": ["a", "b"], "state_code": {YEAR: "TX"}},
                "h_ok": {"members": ["c"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        s_tx_ok.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    ) == [
        2,
        2,
    ]
    assert list(
        s_tx_ok.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(bool)
    ) == [True, True]

    # 3 (P1 #3): Sparse KY timing preserves Core carry-over (June True -> July True) under formula-free reform.
    class _KyFormulaFreeReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "KY formula-free minor sep"
                default_value = False

            self.replace_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    s_ky_co = _batch6_sim(
        reform=_KyFormulaFreeReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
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
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        "2026-06": True
                    },
                },
                "b": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert list(
        s_ky_co.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]

    # 4 (P1 #4): set_input(is_initial_eligibility_determination=False) invalidates cached KY minor separation flag.
    s_ky_inv = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert (
        s_ky_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    s_ky_inv.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", PERIOD, [False]
    )
    assert (
        s_ky_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 5 (P1 #5): Unrelated same-month LTCI input does not activate a reformed $1,000 formula-free default for omitted AR applicant.
    class _ArLtciDefault1000Reform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "AR LTCI default 1000"
                default_value = 1_000.0

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    s_ar_def = _batch6_sim(
        reform=_ArLtciDefault1000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert not bool(s_ar_def.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 6 (P1 #6): Sparse KY CSRA default $150,000.02 with all-false defined_for uses Core's float32 cast (matching alone=False).
    class _KyCsraDefCastReform(Reform):
        def apply(self):
            class ky_always_false(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Always false"
                default_value = False

            if "ky_always_false" not in self.variables:
                self.add_variable(ky_always_false)

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "KY CSRA default 150000.02"
                default_value = 150_000.02
                defined_for = "ky_always_false"

                def formula(person, period, parameters):
                    return np.full(person.count, 50_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_csra)

    ky_csra_alone = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_countable_resources_cents": {PERIOD: 15_200_002},
            }
        },
        "marital_units": {"m1": {"members": ["a"]}},
        "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
    }
    ky_csra_sparse = {
        "people": {
            **ky_csra_alone["people"],
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_csra": {PERIOD: 50_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
        },
    }
    assert (
        bool(
            _batch6_sim(reform=_KyCsraDefCastReform, situation=ky_csra_alone).calculate(
                "medicaid_ltss_csra_resource_eligible", PERIOD
            )[0]
        )
        == bool(
            _batch6_sim(
                reform=_KyCsraDefCastReform, situation=ky_csra_sparse
            ).calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )
        is False
    )


def test_batch6_round23_regressions():
    """Verify all 8 Batch 6 Round-23 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # 1 (P1 #1): Default-only QIT reform preserves active formula without CycleError in DE+OK.
    class _DefaultOnlyQitEarnedReform(Reform):
        def apply(self):
            self.variables[
                "medicaid_ltss_qit_adjusted_earned_income"
            ].default_value = 1.0

    de_ok_sit = {
        "people": {
            "de_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_earned_income": {PERIOD: 500},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500},
            },
            "ok_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 1_000},
            },
        },
        "marital_units": {"m1": {"members": ["de_p"]}, "m2": {"members": ["ok_p"]}},
        "households": {
            "h1": {"members": ["de_p"], "state_code": {YEAR: "DE"}},
            "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
        },
    }
    assert list(
        _batch6_sim(reform=_DefaultOnlyQitEarnedReform, situation=de_ok_sit).calculate(
            "medicaid_ltss_assistance_unit_size", PERIOD
        )
    ) == [1, 1]

    # 2 (P1 #2): Direct DE qit_adjusted_unearned_income preserves needs-based QIT deposit cap with OK present.
    de_couple = {
        "s1": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_800},
            "medicaid_ltss_needs_based_income": {PERIOD: 3_780},
            "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 60},
            "medicaid_ltss_needs_based_income_deposited_to_qit": {PERIOD: 60},
            "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 3_740},
        },
        "s2": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0},
        },
    }
    de_m1 = {
        "members": ["s1", "s2"],
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
            PERIOD: True
        },
        "medicaid_ltss_spouses_months_in_same_institutional_facility": {PERIOD: 6},
    }
    de_alone = {
        "people": de_couple,
        "marital_units": {"m1": de_m1},
        "households": {"h1": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}}},
    }
    de_with_ok = {
        "people": {**de_couple, "ok_p": de_ok_sit["people"]["ok_p"]},
        "marital_units": {
            "m1": de_m1,
            "m2": {"members": ["ok_p"]},
        },
        "households": {
            "h1": {"members": ["s1", "s2"], "state_code": {YEAR: "DE"}},
            "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
        },
    }
    s_de_a = Simulation(situation=de_alone)
    s_de_b = Simulation(situation=de_with_ok)
    assert list(s_de_a.calculate("medicaid_ltss_assistance_unit_size", PERIOD)) == [
        2,
        2,
    ]
    assert list(s_de_b.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]) == [
        2,
        2,
    ]
    assert list(s_de_a.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    assert list(s_de_b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]) == [
        True,
        True,
    ]

    # 3 (P1 #3): TX investment-interest arithmetic matches between unit selection and eligibility both alone and with OK.
    tx_int_people = {
        "t1": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 42_000.02},
            "medicaid_ltss_interest_income": {PERIOD: 40_000.02},
            "tx_medicaid_ltss_countable_interest_and_dividends": {PERIOD: 39_000.0},
            "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 35_036.0},
        },
        "t2": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {PERIOD: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
            "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0.0},
        },
    }
    s_tx_int_alone = Simulation(
        situation={
            "people": tx_int_people,
            "marital_units": {"m1": {"members": ["t1", "t2"]}},
            "households": {"h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}}},
        }
    )
    s_tx_int_ok = Simulation(
        situation={
            "people": {**tx_int_people, "ok_p": de_ok_sit["people"]["ok_p"]},
            "marital_units": {
                "m1": {"members": ["t1", "t2"]},
                "m2": {"members": ["ok_p"]},
            },
            "households": {
                "h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        s_tx_int_alone.calculate("medicaid_ltss_assistance_unit_size", PERIOD)
    ) == [
        2,
        2,
    ]
    assert list(
        s_tx_int_ok.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    ) == [
        2,
        2,
    ]
    assert list(
        s_tx_int_alone.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ) == [
        True,
        True,
    ]
    assert list(
        s_tx_int_ok.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]
    ) == [
        True,
        True,
    ]

    # 4 (P1 #4): TX gross unearned income update invalidates cached couple countable income.
    tx_upd = Simulation(
        situation={
            "people": {
                "t1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 6_000.0},
                },
                "t2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0.0},
                },
                "ok_p": de_ok_sit["people"]["ok_p"],
            },
            "marital_units": {
                "m1": {"members": ["t1", "t2"]},
                "m2": {"members": ["ok_p"]},
            },
            "households": {
                "h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(tx_upd.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]) == [
        False,
        True,
    ]
    tx_upd.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [5_900.0, 0.0, 3_500.0]
    )
    assert list(tx_upd.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]) == [
        2,
        2,
    ]
    assert list(tx_upd.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2]) == [
        True,
        True,
    ]

    # 5 (P1 #5): KY formula-free timing preserves June carry-over into August after July mixed batch.
    class _KyFormulaFreeSepReform(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_separation_from_parents(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Formula-free KY minor sep"
                default_value = False

            self.replace_variable(ky_medicaid_ltss_is_month_of_separation_from_parents)

    ky_aug_sit = {
        "people": {
            "a": {
                "age": {YEAR: 15},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-06": "NONE",
                    "2026-07": "NONE",
                    "2026-08": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                    "2026-06": True
                },
            },
            "b": {
                "age": {YEAR: 15},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-06": "NONE",
                    "2026-07": "NONE",
                    "2026-08": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                    "2026-07": False
                },
            },
        },
        "marital_units": {
            "m1": {"members": ["a"]},
            "m2": {"members": ["b"]},
        },
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
        },
    }
    s_ky_aug = _batch6_sim(reform=_KyFormulaFreeSepReform, situation=ky_aug_sit)
    assert list(
        s_ky_aug.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    assert list(
        s_ky_aug.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]

    # 6 (P1 #6): Updating June initial_eligibility_determination propagates to July in sparse batch.
    ky_jun_upd = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-06": False
                    },
                },
                "b": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert list(
        ky_jun_upd.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    ky_jun_upd.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-06", [True, True]
    )
    assert list(
        ky_jun_upd.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]

    # 7 (P1 #7): AR annual LTCI is isolated from unrelated monthly LTCI & set_input=None annual default.
    ar_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert (
        float(ar_mix.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
        == 2_500.0
    )
    assert bool(ar_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True

    class _LtciNoSetInputReform(Reform):
        def apply(self):
            v = self.variables["medicaid_ltss_long_term_care_insurance_income"]
            v.default_value = 1_000.0
            v.set_input = None

    ar_no_si = _batch6_sim(
        reform=_LtciNoSetInputReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert (
        float(
            ar_no_si.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        )
        == 3_500.0
    )
    assert (
        bool(ar_no_si.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )

    # 8 (P1 #8): Sparse KY CSRA input preserves prior June explicit allowance under formula-free reform.
    class _FormulaFreeCsraReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Formula-free CSRA"
                default_value = 0.0

            self.replace_variable(medicaid_ltss_csra)

    ky_csra_ff_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-06": "NONE",
                    "2026-07": "NONE",
                    "2026-08": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-06": True,
                    "2026-07": True,
                    "2026-08": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-06": True,
                    "2026-07": True,
                    "2026-08": True,
                },
                "medicaid_ltss_countable_resources": {
                    "2026-06": 40_000.0,
                    "2026-07": 40_000.0,
                    "2026-08": 40_000.0,
                },
                "medicaid_ltss_csra": {"2026-06": 50_000.0},
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-06": "NONE",
                    "2026-07": "NONE",
                    "2026-08": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-06": True,
                    "2026-07": True,
                    "2026-08": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-06": True,
                    "2026-07": True,
                    "2026-08": True,
                },
                "medicaid_ltss_csra": {"2026-07": 10_000.0},
            },
        },
        "marital_units": {
            "m1": {"members": ["a"]},
            "m2": {"members": ["b"]},
        },
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
        },
    }
    s_ky_csra_ff = _batch6_sim(reform=_FormulaFreeCsraReform, situation=ky_csra_ff_sit)
    assert (
        bool(
            s_ky_csra_ff.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0]
        )
        is True
    )
    assert (
        bool(
            s_ky_csra_ff.calculate("medicaid_ltss_csra_resource_eligible", "2026-08")[0]
        )
        is True
    )


def test_batch6_round24_regressions():
    """Verify both Batch 6 Round-24 P1 fixes (P1-A dynamic LTSS invalidation & P1-B Microsimulation parity)."""
    import pandas as pd
    from policyengine_us.data import USSingleYearDataset
    from policyengine_us.system import Microsimulation

    # P1-A (1): Updating medicaid_ltss_reported_interest_income invalidates cached medicaid_ltss_interest_income.
    tx_int_upd = Simulation(
        situation={
            "people": {
                "t1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 42_000.02},
                    "tx_medicaid_ltss_countable_interest_and_dividends": {
                        PERIOD: 39_000.0
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 35_036.0
                    },
                },
                "t2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 0.0},
                },
                "ok_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["t1", "t2"]},
                "m2": {"members": ["ok_p"]},
            },
            "households": {
                "h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        tx_int_upd.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(
            bool
        )
    ) == [False, True]
    tx_int_upd.set_input(
        "medicaid_ltss_reported_interest_income", PERIOD, [40_000.02, 0.0, 0.0]
    )
    assert list(
        tx_int_upd.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]
    ) == [2, 2]
    assert list(
        tx_int_upd.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(
            bool
        )
    ) == [True, True]

    # P1-A (2): Updating annual interest_income / taxable_interest_income invalidates
    # cached medicaid_ltss_interest_income & tx_medicaid_ltss_excluded_interest_and_dividends.
    tx_ann_int = Simulation(
        situation={
            "people": {
                "t1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "pension_income": {YEAR: 24_000.0},
                    "tx_medicaid_ltss_countable_interest_and_dividends": {
                        PERIOD: 39_001.0
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 35_036.0
                    },
                },
                "t2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                },
            },
            "marital_units": {"m1": {"members": ["t1", "t2"]}},
            "households": {"h1": {"members": ["t1", "t2"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert list(
        tx_ann_int.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    assert tx_ann_int.calculate("medicaid_ltss_interest_income", PERIOD)[0] == 0.0
    tx_ann_int.set_input("taxable_interest_income", YEAR, [480_012.0, 0.0])
    assert np.isclose(
        tx_ann_int.calculate("medicaid_ltss_interest_income", PERIOD)[0], 40_001.0
    )
    assert np.isclose(
        tx_ann_int.calculate(
            "tx_medicaid_ltss_excluded_interest_and_dividends", PERIOD
        )[0],
        1_000.0,
    )
    assert list(
        tx_ann_int.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]
    tx_ann_int.set_input("interest_income", YEAR, [468_000.0, 0.0])
    assert np.isclose(
        tx_ann_int.calculate("medicaid_ltss_interest_income", PERIOD)[0], 39_000.0
    )
    assert list(
        tx_ann_int.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # P1-B: Microsimulation.set_input shares invalidation & explicit-marker updates with Simulation.
    # Person 0 & 1: TX couple (household 0, marital_unit 0); Person 2: KY minor (household 1, marital_unit 1).
    ds = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [0, 1, 2],
                "person_household_id": [0, 0, 1],
                "person_tax_unit_id": [0, 0, 1],
                "person_spm_unit_id": [0, 0, 1],
                "person_family_id": [0, 0, 1],
                "person_marital_unit_id": [0, 0, 1],
                "age": [75.0, 75.0, 15.0],
                "is_ssi_aged_blind_disabled": [True, True, True],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [0, 1],
                "state_fips": [48, 21],  # TX=48, KY=21
                "household_weight": [1.0, 1.0],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [0, 1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [0, 1]}),
        family=pd.DataFrame({"family_id": [0, 1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [0, 1]}),
        time_period=2026,
    )
    msim = Microsimulation(dataset=ds)
    msim.set_input(
        "medicaid_ltss_setting",
        "2026-06",
        ["INSTITUTIONAL", "INSTITUTIONAL", "INSTITUTIONAL"],
    )
    msim.set_input("medicaid_ltss_waiver", "2026-06", ["NONE", "NONE", "NONE"])
    msim.set_input(
        "medicaid_ltss_non_delaware_assistance_unit_size", "2026-06", [2, 2, 1]
    )
    msim.set_input(
        "medicaid_ltss_reported_gross_unearned_income",
        PERIOD,
        [6_000.0, 0.0, 500.0],
    )
    msim.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        "2026-06",
        [False, False, False],
    )
    # Warm TX couple income cache (fails at $6,000) & KY minor pathway (SPECIAL_INCOME at False).
    assert list(
        msim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(bool)
    ) == [False, True]
    assert (
        str(msim.calculate("medicaid_ltss_financial_pathway", PERIOD).iloc[2])
        == "SPECIAL_INCOME"
    )
    # Update TX income -> invalidates couple_countable_income & passes both spouses!
    msim.set_input(
        "medicaid_ltss_reported_gross_unearned_income",
        PERIOD,
        [5_900.0, 0.0, 500.0],
    )
    assert list(msim.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[:2]) == [
        2,
        2,
    ]
    assert list(
        msim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[:2].astype(bool)
    ) == [True, True]
    # P2 #1: Explicitly test that Microsimulation.set_input writes the initial-determination
    # marker on June so July's mixed sparse batch (where person 0 has explicit July False
    # while person 2 omits July) resolves person 2 from June's explicit write!
    msim.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        PERIOD,
        [False, False, False],
    )
    msim.get_holder("medicaid_ltss_initial_determination_explicit_marker").set_input(
        PERIOD, np.array([True, False, False], dtype=bool)
    )
    msim.get_holder("medicaid_ltss_initial_determination_explicit_marker").set_input(
        "2026-06", np.array([False, False, False], dtype=bool)
    )
    # Before June is explicitly set, person 2 has no explicit timing flag -> defaults to True (UNMODELED).
    assert (
        str(msim.calculate("medicaid_ltss_financial_pathway", PERIOD).iloc[2])
        == "UNMODELED"
    )
    # Setting June initial determination to False via Microsimulation.set_input writes the June
    # explicit marker AND invalidates cached July KY pathway so person 2 resolves to SPECIAL_INCOME!
    msim.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        "2026-06",
        [False, False, False],
    )
    assert bool(
        msim.get_holder(
            "medicaid_ltss_initial_determination_explicit_marker"
        ).get_array("2026-06")[2]
    )
    assert (
        str(msim.calculate("medicaid_ltss_financial_pathway", PERIOD).iloc[2])
        == "SPECIAL_INCOME"
    )


def test_batch6_round25_regressions():
    """Verify all 4 Batch 6 Round-25 P1 fixes (_fast_cache-only trigger, upstream ordinary_dividend_income & monthly_age invalidation, mixed DE/OK QIT defined_for CycleError fix, and sparse KY timing flag cache warming)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1 / R26 P2 #1: Genuinely _fast_cache-only LTSS results (zero LTSS holder
    # inputs and holder storage disabled via _do_not_store=True) are invalidated when
    # annual interest_income is updated.
    sim_fc = Simulation(
        situation={
            "people": {"a": {"age": {YEAR: 75}}},
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "TX"}}},
        }
    )
    for v_name in list(sim_fc.tax_benefit_system.variables):
        if "medicaid_ltss" in v_name:
            h_fc = sim_fc.get_holder(v_name)
            if h_fc is not None:
                h_fc._do_not_store = True
    assert float(sim_fc.calculate("medicaid_ltss_interest_income", PERIOD)[0]) == 0.0
    # Confirm holder storage has zero known periods for medicaid_ltss_interest_income while _fast_cache holds it!
    assert (
        len(
            sim_fc.get_holder("medicaid_ltss_interest_income").get_known_periods(
                branch_name="default"
            )
        )
        == 0
    )
    assert any(
        isinstance(k, tuple) and k[0] == "medicaid_ltss_interest_income"
        for k in getattr(sim_fc, "_fast_cache", {})
    )
    sim_fc.set_input("interest_income", YEAR, [1_200.0])
    assert np.isclose(
        float(sim_fc.calculate("medicaid_ltss_interest_income", PERIOD)[0]), 100.0
    )

    # P1 #2a: Updating qualified_dividend_income invalidates ordinary_dividend_income & medicaid_ltss_dividend_income.
    sim_div = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert float(sim_div.calculate("medicaid_ltss_dividend_income", PERIOD)[0]) == 0.0
    sim_div.set_input("qualified_dividend_income", YEAR, [1_200.0])
    assert np.isclose(
        float(sim_div.calculate("medicaid_ltss_dividend_income", PERIOD)[0]), 100.0
    )

    # P1 #2b: Updating KY age from 17 to 18 invalidates monthly_age and makes the screen eligible.
    sim_ky_age = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 17},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert not bool(
        sim_ky_age.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_ky_age.set_input("age", YEAR, [18.0])
    assert float(sim_ky_age.calculate("monthly_age", PERIOD)[0]) == 18.0
    assert bool(
        sim_ky_age.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # P1 #3: QIT reform with defined_for in mixed DE/OK simulation does NOT raise CycleError.
    class _DefinedForQitReform(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_earned_income(Variable):
                defined_for = "is_ssi_aged_blind_disabled"

            self.update_variable(medicaid_ltss_qit_adjusted_earned_income)

    sim_cyc = _batch6_sim(
        reform=_DefinedForQitReform,
        situation={
            "people": {
                "de_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "de_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "ok_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {
                "m1": {
                    "members": ["de_a", "de_b"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                    "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                        PERIOD: 7
                    },
                },
                "m2": {"members": ["ok_p"]},
            },
            "households": {
                "h1": {"members": ["de_a", "de_b"], "state_code": {YEAR: "DE"}},
                "h2": {"members": ["ok_p"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(
        sim_cyc.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, True]

    # P1 #4: Warming a sparse KY timing flag caches the resolved [True, False] and keeps UNMODELED.
    class _NoFormulaKySep(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_institutional_separation(Variable):
                formula = None

            self.update_variable(ky_medicaid_ltss_is_month_of_institutional_separation)

    sim_warm = _batch6_sim(
        reform=_NoFormulaKySep,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        "2026-06": True
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        "2026-06": False,
                        "2026-07": False,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "KY"}}},
        },
    )
    assert list(
        sim_warm.calculate(
            "ky_medicaid_ltss_is_month_of_institutional_separation", "2026-08"
        ).astype(bool)
    ) == [True, False]
    assert list(
        sim_warm.calculate(
            "ky_medicaid_ltss_is_month_of_institutional_separation", "2026-08"
        ).astype(bool)
    ) == [True, False]
    assert (
        sim_warm.calculate(
            "medicaid_ltss_financial_pathway", "2026-08"
        ).decode_to_str()[0]
        == "UNMODELED"
    )


def test_batch6_round26_regressions():
    """Verify all 4 Batch 6 Round-26 P1 fixes (DE/OK trust-first & qit-first no CycleError, order-independent OK $2,500 SIL reform, KY age/unemployment/state_fips invalidation, and read-only sparse timing resolution)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Requesting OK trust validity or QIT-adjusted earned income FIRST in a mixed DE/OK
    # simulation with a defined_for QIT reform does NOT raise CycleError (tracing on and off).
    class _DefinedForQitReform26(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_earned_income(Variable):
                defined_for = "is_ssi_aged_blind_disabled"

            self.update_variable(medicaid_ltss_qit_adjusted_earned_income)

    mixed_sit = {
        "people": {
            "de_a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
            },
            "de_b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
            },
            "ok_a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 4_000.0},
            },
        },
        "marital_units": {
            "m_de": {
                "members": ["de_a", "de_b"],
                "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                    PERIOD: True
                },
                "medicaid_ltss_spouses_months_in_same_institutional_facility": {
                    PERIOD: 7
                },
            },
            "m_ok": {"members": ["ok_a"]},
        },
        "households": {
            "h_de": {"members": ["de_a", "de_b"], "state_code": {YEAR: "DE"}},
            "h_ok": {"members": ["ok_a"], "state_code": {YEAR: "OK"}},
        },
    }
    for first_var in (
        "ok_medicaid_ltss_income_trust_invalid",
        "medicaid_ltss_qit_adjusted_earned_income",
    ):
        for trace_flag in (False, True):
            s_ord = _batch6_sim(
                reform=_DefinedForQitReform26,
                situation=mixed_sit,
            )
            if trace_flag:
                s_ord.trace = True
            s_ord.calculate(first_var, PERIOD)
            assert list(
                s_ord.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
            ) == [True, True, True]

    # P1 #2: Reformed $2,500 special income limit with $2,700 OK income deposited to QIT
    # produces identical eligibility regardless of whether assistance_unit_size or
    # special_income_limit is calculated first!
    class _Sil2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $2,500 SIL"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_special_income_limit)

    ok_sil_sit = {
        "people": {
            "de_a": mixed_sit["people"]["de_a"],
            "de_b": mixed_sit["people"]["de_b"],
            "ok_a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_700.0},
            },
        },
        "marital_units": mixed_sit["marital_units"],
        "households": mixed_sit["households"],
    }
    s_aus_first = _batch6_sim(reform=_Sil2500Reform, situation=ok_sil_sit)
    s_aus_first.calculate("medicaid_ltss_assistance_unit_size", PERIOD)
    ok_elig_aus_first = bool(
        s_aus_first.calculate("is_medicaid_ltss_income_eligible", PERIOD)[2]
    )

    s_sil_first = _batch6_sim(reform=_Sil2500Reform, situation=ok_sil_sit)
    s_sil_first.calculate("medicaid_ltss_special_income_limit", PERIOD)
    ok_elig_sil_first = bool(
        s_sil_first.calculate("is_medicaid_ltss_income_eligible", PERIOD)[2]
    )
    assert ok_elig_aus_first is True
    assert ok_elig_sil_first is True

    # P1 #3: Upstream edits (age 64->65 via is_ssi_aged, unemployment_compensation ->
    # total_unemployment_compensation, and state_fips CA->OK via state_code) invalidate cached LTSS eligibility.
    sim_ky_up = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 64},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_fips": {YEAR: 6}}},
        }
    )
    assert not bool(
        sim_ky_up.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    # CA (6) -> OK (40): still age 64 (not ABD) -> False
    sim_ky_up.set_input("state_fips", YEAR, [40])
    assert sim_ky_up.calculate("state_code", YEAR).decode_to_str()[0] == "OK"
    assert not bool(
        sim_ky_up.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    # Age 64 -> 65: activates is_ssi_aged -> True!
    sim_ky_up.set_input("age", YEAR, [65.0])
    assert bool(
        sim_ky_up.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    # Add $48,000 annual unemployment compensation ($4,000/mo > $2,982) -> False!
    sim_ky_up.set_input("unemployment_compensation", YEAR, [48_000.0])
    assert not bool(
        sim_ky_up.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # P1 #4: Read-only sparse timing resolution returns non-writeable array and keeps _fast_cache populated.
    class _NoFormulaKySep26(Reform):
        def apply(self):
            class ky_medicaid_ltss_is_month_of_institutional_separation(Variable):
                formula = None

            self.update_variable(ky_medicaid_ltss_is_month_of_institutional_separation)

    sim_ro = _batch6_sim(
        reform=_NoFormulaKySep26,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        "2026-06": True
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        "2026-06": False,
                        "2026-07": False,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "KY"}}},
        },
    )
    arr_ro = sim_ro.calculate(
        "ky_medicaid_ltss_is_month_of_institutional_separation", "2026-08"
    )
    assert list(arr_ro.astype(bool)) == [True, False]
    assert arr_ro.flags.writeable is False
    # Fast-cache entry remains populated after holder cache write.
    from policyengine_core import periods as _pe_p

    assert (
        "ky_medicaid_ltss_is_month_of_institutional_separation",
        _pe_p.period("2026-08"),
    ) in getattr(sim_ro, "_fast_cache", {})


def test_batch6_round27_regressions():
    """Verify all 4 Batch 6 Round-27 fixes (metadata-only SIL reform & abolition, sparse KY timing fast-cache invalidation, non-input cache preservation, read-only equal-valued sparse result)."""
    from policyengine_core import periods as pe_p
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: Metadata-only defined_for + default_value=$2,500 SIL reform is honored by OK trust validator in both orders.
    class _OkMetaSilReform(Reform):
        def apply(self):
            class ok_never_true(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Never true"
                default_value = False

            if "ok_never_true" not in self.variables:
                self.add_variable(ok_never_true)

            class medicaid_ltss_special_income_limit(Variable):
                defined_for = "ok_never_true"
                default_value = 2_500.0

            self.update_variable(medicaid_ltss_special_income_limit)

    ok_meta_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_700.0},
            }
        },
        "marital_units": {"m": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
    }
    for first_v in (
        "ok_medicaid_ltss_income_trust_invalid",
        "is_medicaid_ltss_income_eligible",
    ):
        s_m = _batch6_sim(reform=_OkMetaSilReform, situation=ok_meta_sit)
        _ = s_m.calculate(first_v, PERIOD)
        assert not bool(
            s_m.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
        )
        assert bool(s_m.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #1b: Direct SIL input does NOT bypass Core's abolition of medicaid_ltss_special_income_limit.
    class _OkSilAbolReform(Reform):
        def apply(self):
            self.parameters.gov.abolitions.medicaid_ltss_special_income_limit.update(
                start="2026-01-01", value=True
            )

    s_ab = _batch6_sim(
        reform=_OkSilAbolReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_special_income_limit": {PERIOD: 2_982.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        },
    )
    # With SIL abolished (0), $2,000 > $0 -> trust is valid (not invalid)!
    assert not bool(s_ab.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0])

    # P1 #2: Sparse KY timing flag refreshes after changing initial_eligibility_determination to False.
    sim_ky_sp = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
                "b": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert [
        bool(x)
        for x in sim_ky_sp.calculate(
            "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
        )
    ] == [False, True]
    sim_ky_sp.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", PERIOD, [False, False]
    )
    assert [
        bool(x)
        for x in sim_ky_sp.calculate(
            "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
        )
    ] == [False, False]

    # P1 #3: Broad invalidation does NOT promote a raw cache entry into to_input_dict().
    sim_raw = Simulation(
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
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OR"}}},
        }
    )
    or_h = sim_raw.get_holder("medicaid_ltss_reported_gross_unearned_income")
    or_h.put_in_cache(np.array([33.0], dtype=np.float32), pe_p.period(PERIOD))
    or_h.put_in_cache(
        np.array([396.0], dtype=np.float32), pe_p.period(YEAR), derived=True
    )
    sim_raw.set_input("age", YEAR, [76])
    inp_dict = sim_raw.to_input_dict()
    assert "medicaid_ltss_reported_gross_unearned_income" not in inp_dict
    assert (
        "medicaid_ltss_reported_gross_unearned_income",
        "default",
        pe_p.period(PERIOD),
    ) not in getattr(sim_raw, "_user_input_keys", set())
    assert float(or_h.get_array(pe_p.period(PERIOD))[0]) == 33.0

    # P2 #4: Equal-valued sparse timing result is read-only after make_read_only().
    sim_eq = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                },
                "b": {
                    "age": {YEAR: 15},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    if hasattr(sim_eq, "make_read_only"):
        sim_eq.make_read_only()
    arr_eq = sim_eq.calculate(
        "ky_medicaid_ltss_is_month_of_separation_from_parents", PERIOD
    )
    assert arr_eq.flags.writeable is False


def test_batch6_round28_regressions():
    """Verify Batch 6 Round-28/29/30 fixes: OK exact $0 SIL (end reform / direct zero) & abolition+default=$2,500, disk-backed & same-tier raw cache provenance, child-branch monthly input preservation on annual invalidation, AR annual LTCI axis isolation with mixed monthly inputs, and KY CSRA formula-free uprating reform."""
    from policyengine_core import periods as pe_p
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: OK end reform making SIL=$0 honors $0 (trust valid for $2,700).
    class _OkEndSilReform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                end = "2025-12-31"

            self.update_variable(medicaid_ltss_special_income_limit)

    ok_sit_base = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_700.0},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 2_700.0},
            }
        },
        "marital_units": {"m": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
    }
    for first_v in (
        "medicaid_ltss_special_income_limit",
        "ok_medicaid_ltss_income_trust_invalid",
    ):
        s_end = _batch6_sim(reform=_OkEndSilReform, situation=ok_sit_base)
        _ = s_end.calculate(first_v, PERIOD)
        assert not bool(
            s_end.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
        )

    # P1 #1b: Direct zero SIL input honors $0 (trust valid for $2,700).
    s_zero = Simulation(
        situation={
            "people": {
                "a": {
                    **ok_sit_base["people"]["a"],
                    "medicaid_ltss_special_income_limit": {PERIOD: 0.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert not bool(
        s_zero.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
    )

    # P1 #1c: Abolition + reformed default_value=$2,500 uses $2,500 (invalid for $2,000, valid for $2,700).
    class _OkAbolDef2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_special_income_limit(Variable):
                default_value = 2_500.0

            self.update_variable(medicaid_ltss_special_income_limit)
            self.parameters.gov.abolitions.medicaid_ltss_special_income_limit.update(
                start="2026-01-01", value=True
            )

    for inc, expected_invalid in ((2_000.0, True), (2_700.0, False)):
        s_ad = _batch6_sim(
            reform=_OkAbolDef2500Reform,
            situation={
                "people": {
                    "a": {
                        **ok_sit_base["people"]["a"],
                        "medicaid_ltss_reported_gross_unearned_income": {PERIOD: inc},
                        "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: inc},
                    }
                },
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
            },
        )
        assert (
            bool(s_ad.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0])
            is expected_invalid
        )

    # P1 #2: Genuine disk user input (123) shadowed by raw memory cache (999) is NOT overwritten by 999 during invalidation.
    class _DiskMock:
        def __init__(self):
            self._data = {}
            self._derived = {}
            self._files = {}
            self._sequence_numbers = {}

        def put(
            self,
            value,
            period,
            branch_name="default",
            derived=False,
            sequence_number=None,
        ):
            self._data[(branch_name, period)] = value.copy()
            self._derived[(branch_name, period)] = bool(derived)
            self._files[f"{branch_name}_{period}"] = True
            if sequence_number is not None:
                self._sequence_numbers[(branch_name, period)] = sequence_number

        def get(self, period, branch_name="default"):
            return self._data.get((branch_name, period))

        def has(self, period, branch_name="default"):
            return (branch_name, period) in self._data

        def is_derived(self, period, branch_name="default"):
            return self._derived.get((branch_name, period), False)

        def delete(self, period=None, branch_name="default"):
            for k in list(self._data.keys()):
                if k[0] == branch_name and (
                    period is None
                    or (k[1].start >= period.start and k[1].stop <= period.stop)
                ):
                    self._data.pop(k, None)
                    self._derived.pop(k, None)
                    self._files.pop(f"{k[0]}_{k[1]}", None)

        def get_known_periods(self, branch_name="default"):
            return [k[1] for k in self._data.keys() if k[0] == branch_name]

        def get_known_branch_periods(self):
            return list(self._data.keys())

        def _forget_dropped_keys(self):
            pass

    sim_dm = Simulation(situation=ok_sit_base)
    h_u = sim_dm.get_holder("medicaid_ltss_reported_gross_unearned_income")
    h_u._disk_storage = _DiskMock()
    sim_dm.set_input("medicaid_ltss_reported_gross_unearned_income", PERIOD, [123.0])
    h_u._disk_storage.put(
        np.array([123.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    h_u._user_input_storage = {("default", PERIOD): (pe_p.period(PERIOD), {"disk"})}
    h_u._memory_storage.put(
        np.array([999.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    h_u.put_in_cache(
        np.array([1476.0], dtype=np.float32), pe_p.period(YEAR), derived=True
    )
    sim_dm.set_input("age", YEAR, [76])
    assert float(h_u.get_array(pe_p.period(PERIOD))[0]) == 123.0

    # R29 P1 #1: Overwriting a $123 user input with a raw $999 cache value in the SAME
    # tier + overlapping annual cache must NOT promote $999 to an exported user input
    # after an age update (`to_input_dict()` must continue to omit the monthly slot).
    sim_same_tier = Simulation(situation=ok_sit_base)
    h_st = sim_same_tier.get_holder("medicaid_ltss_reported_gross_unearned_income")
    sim_same_tier.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [123.0]
    )
    h_st.put_in_cache(
        np.array([999.0], dtype=np.float32), pe_p.period(PERIOD), derived=False
    )
    h_st.put_in_cache(
        np.array([1476.0], dtype=np.float32), pe_p.period(YEAR), derived=True
    )
    in_before = sim_same_tier.to_input_dict()
    assert PERIOD not in in_before.get(
        "medicaid_ltss_reported_gross_unearned_income", {}
    )
    sim_same_tier.set_input("age", YEAR, [76])
    in_after = sim_same_tier.to_input_dict()
    assert PERIOD not in in_after.get(
        "medicaid_ltss_reported_gross_unearned_income", {}
    )
    # Also confirm the raw $999 cache survived (was preserved, not deleted).
    assert float(h_st.get_array(pe_p.period(PERIOD))[0]) == 999.0

    # R30 P1 #1: Annual cache invalidation on child branch preserves child's July override ($4,321) over parent ($123).
    sim_ch_p1 = Simulation(
        situation={
            "people": {
                "a": {
                    **ok_sit_base["people"]["a"],
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 123.0 for m in range(1, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    ch_b = sim_ch_p1.get_branch("child_july_ov")
    ch_b.set_input("medicaid_ltss_reported_gross_unearned_income", PERIOD, [4_321.0])
    _ = ch_b.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)
    ch_b.set_input("unemployment_compensation", YEAR, [1_000.0])
    assert float(
        ch_b.calculate("medicaid_ltss_reported_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_321.0)

    # R30 P1 #2: Annual LTCI axis on applicant A ($12,000/yr -> $1,000/mo) is NOT zeroed in July by applicant B's July $100 input.
    sim_ltci_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 74},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "index": 0,
                        "count": 1,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                    }
                ]
            ],
        }
    )
    # A gets $1,000 July LTCI -> $3,500 - $1,000 = $2,500 <= $2,982 -> PASS.
    assert bool(sim_ltci_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R30 P1 #3: KY CSRA formula-free uprating reform ($50,000 June -> $51,158.39 July) passes $52,500 resources.
    class _KyCsraUprateReform(Reform):
        def apply(self):
            from policyengine_us.entities import Person as _Person
            from policyengine_core.periods import MONTH as _MONTH

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = _Person
                definition_period = _MONTH
                label = "Medicaid LTSS CSRA"
                uprating = "gov.hhs.medicaid.eligibility.long_term_care.financial.federal.mmmna.minimum"

            self.variables.pop("medicaid_ltss_csra", None)
            self.add_variable(medicaid_ltss_csra)

    sim_ky_up = _batch6_sim(
        reform=_KyCsraUprateReform,
        situation={
            "people": {
                "a": {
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
                    "medicaid_ltss_csra": {"2026-06": 50_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 52_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 40_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 30_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    assert bool(sim_ky_up.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # R31 P1 #1: Backdated June 2026 edit on same variable preserves explicit 2027 monthly inputs after caching 2027 aggregate.
    sim_bd = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2026": 75, "2027": 76},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {"2027-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2027-07": "NONE"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2027-{m:02d}": 4_321.0 for m in range(1, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2026": "AR", "2027": "AR"}}
            },
        }
    )
    sim_bd.calculate("medicaid_ltss_reported_gross_unearned_income", "2027")
    sim_bd.set_input("medicaid_ltss_reported_gross_unearned_income", "2026-06", [100.0])
    assert float(
        sim_bd.calculate("medicaid_ltss_reported_gross_unearned_income", "2027-07")[0]
    ) == pytest.approx(4_321.0)

    # R31 P1 #2, #3, #5: Annual input + annual axis with B's July input; parallel annual + July axes preserving July; non-January year:2026-02 axis.
    sim_ax_23 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_900.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": PERIOD,
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": YEAR,
                        "index": 0,
                    },
                ]
            ],
        }
    )
    ar_jul_ltci = sim_ax_23.calculate(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD
    )
    assert float(ar_jul_ltci[0]) == pytest.approx(800.0)
    assert float(ar_jul_ltci[2]) == pytest.approx(1_000.0)
    ar_elig = sim_ax_23.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    # Scenario 0: $3,900 - $800 = $3,100 > $2,982 -> FAIL; Scenario 1: $3,900 - $1,000 = $2,900 <= $2,982 -> PASS.
    assert (not bool(ar_elig[0])) and bool(ar_elig[2])

    # R31 P1 #5: Non-January year:2026-02 axis expands to Feb 2026..Jan 2027 (not Jan 2026).
    sim_ax_feb = Simulation(
        situation={
            "people": {
                "a": {"age": {"2026": 75, "2027": 76}},
                "b": {
                    "age": {"2026": 75, "2027": 76},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2026": "AR", "2027": "AR"}},
                "h2": {"members": ["b"], "state_code": {"2026": "AR", "2027": "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": "year:2026-02",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert float(
        sim_ax_feb.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-01"
        )[0]
    ) == pytest.approx(0.0)
    assert float(
        sim_ax_feb.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2027-01"
        )[0]
    ) == pytest.approx(1_000.0)

    # R31 P1 #6 & #7: Explicit CSRA uprating works with auto_carry_over_input_variables=False
    # AND keeps float32 NEP-50 multiplication so $49,435.51 -> $50,580.8244 fails $52,580.83 exact-cent resources.
    sim_ky_up.tax_benefit_system.auto_carry_over_input_variables = False
    sim_ky_no_co = Simulation(
        tax_benefit_system=sim_ky_up.tax_benefit_system,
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
                    "medicaid_ltss_csra": {"2026-06": 50_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 52_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {"2026-06": 49_435.51},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 52_580.83},
                },
                "c": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 40_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 30_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
                "m3": {"members": ["c"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "KY"}},
                "h3": {"members": ["c"], "state_code": {YEAR: "KY"}},
            },
        },
    )
    res_up = sim_ky_no_co.calculate(
        "medicaid_ltss_csra_resource_eligible", PERIOD
    ).astype(bool)
    assert bool(res_up[0]) and (not bool(res_up[1])) and bool(res_up[2])


def test_batch6_ltci_axis_regressions():
    """Verify Batch 6 Round-32/33 LTCI axis preprocessing (fully covered sole/dual annual axes,
    1D and independent 2D annual+monthly axes in both dimension orders, scalar monthly input with
    default_input_period, and multi-year year:2026:2 applicant isolation)."""
    YEAR = "2026"
    PERIOD = "2026-07"

    # R32 P1 #1: Fully covered annual axis (12 parallel monthly axes on A + static $12k annual on B).
    sim_full_cov = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 0,
                    },
                    *[
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 1_000.0,
                            "max": 1_000.0,
                            "period": f"2026-{m:02d}",
                            "index": 0,
                        }
                        for m in range(1, 13)
                    ],
                ]
            ],
        }
    )
    assert list(
        sim_full_cov.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([12_000.0, 12_000.0, 12_000.0, 12_000.0])

    # R32 P1 #2: Static $12,000 annual LTCI on B + July axis [$800, $1,000] preserves $12,000 total
    # on BOTH sweep endpoints (point 0: Aug=$1,018.18 -> AR pass; point 1: Aug=$1,000 -> AR fail).
    sim_stat_mo = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 4_000.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": PERIOD,
                        "index": 1,
                    }
                ]
            ],
        }
    )
    b_yr = sim_stat_mo.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    assert float(b_yr[1]) == pytest.approx(12_000.0, abs=0.05)
    assert float(b_yr[3]) == pytest.approx(12_000.0, abs=0.05)
    b_aug = sim_stat_mo.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-08"
    )
    assert float(b_aug[1]) == pytest.approx((12_000.0 - 800.0) / 11.0, abs=0.05)
    assert float(b_aug[3]) == pytest.approx(1_000.0, abs=0.05)
    b_elig = sim_stat_mo.calculate(
        "is_medicaid_ltss_income_eligible", "2026-08"
    ).astype(bool)
    assert bool(b_elig[1]) and (not bool(b_elig[3]))

    # R32 P1 #3: Scalar $800 LTCI input with default_input_period="2026-07" + annual axis [$12k, $24k].
    sim_scalar_mo = Simulation(
        default_input_period=PERIOD,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": "INSTITUTIONAL",
                    "medicaid_ltss_waiver": "NONE",
                    "medicaid_ltss_non_delaware_assistance_unit_size": 1,
                    "medicaid_ltss_reported_gross_unearned_income": 3_900.0,
                    "medicaid_ltss_long_term_care_insurance_income": 800.0,
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_scalar_mo.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([800.0, 800.0])
    assert not any(
        sim_scalar_mo.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    )

    # R33 P1 #1a: Static $12,000 annual + independent 2D July [$800, $1,000] x Aug [$1,000, $1,200].
    sim_2d_mo = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_200.0,
                        "period": "2026-08",
                        "index": 0,
                    }
                ],
            ],
        }
    )
    assert list(
        sim_2d_mo.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([12_000.0, 12_000.0, 12_000.0, 12_000.0], abs=0.05)
    jun_2d = sim_2d_mo.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-06"
    )
    assert float(jun_2d[0]) == pytest.approx(1_020.0, abs=0.05)
    assert bool(sim_2d_mo.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])

    # R33 P1 #1b: Independent Annual x July axes match regardless of dimension order.
    ax_ann = {
        "name": "medicaid_ltss_long_term_care_insurance_income",
        "count": 2,
        "min": 12_000.0,
        "max": 24_000.0,
        "period": YEAR,
        "index": 0,
    }
    ax_jul = {
        "name": "medicaid_ltss_long_term_care_insurance_income",
        "count": 2,
        "min": 800.0,
        "max": 1_000.0,
        "period": "2026-07",
        "index": 0,
    }
    res_orders = []
    for axes_ord in ([[ax_ann], [ax_jul]], [[ax_jul], [ax_ann]]):
        s_ord = Simulation(
            situation={
                "people": {"a": {"age": {YEAR: 75}}},
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
                "axes": axes_ord,
            }
        )
        res_orders.append(
            sorted(
                zip(
                    np.round(
                        s_ord.calculate(
                            "medicaid_ltss_long_term_care_insurance_income", YEAR
                        ),
                        2,
                    ).tolist(),
                    np.round(
                        s_ord.calculate(
                            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
                        ),
                        2,
                    ).tolist(),
                    np.round(
                        s_ord.calculate(
                            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
                        ),
                        2,
                    ).tolist(),
                )
            )
        )
    assert res_orders[0] == res_orders[1]

    # R33 P1 #2a & #2b: Fully covered sole annual axis and two fully covered annual axes in one dimension.
    sim_sole_cov = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        f"2026-{m:02d}": 1_000.0 for m in range(1, 13)
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_sole_cov.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([12_000.0, 12_000.0, 12_000.0, 12_000.0])

    sim_dual_cov = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        f"2026-{m:02d}": 1_000.0 for m in range(1, 13)
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        f"2026-{m:02d}": 1_000.0 for m in range(1, 13)
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 1,
                    },
                ]
            ],
        }
    )
    assert list(
        sim_dual_cov.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([12_000.0, 12_000.0, 12_000.0, 12_000.0])

    # R33 P1 #3: Multi-year LTCI input ("year:2026:2": 24_000) on B stays isolated ($1,000/mo -> PASS)
    # when A adds a July axis.
    sim_my_iso = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_980.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": PERIOD,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    b_jul_ltci = sim_my_iso.calculate(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD
    )
    assert float(b_jul_ltci[1]) == pytest.approx(1_000.0, abs=0.05)
    assert float(b_jul_ltci[3]) == pytest.approx(1_000.0, abs=0.05)
    b_jul_elig = sim_my_iso.calculate(
        "is_medicaid_ltss_income_eligible", PERIOD
    ).astype(bool)
    assert bool(b_jul_elig[1]) and bool(b_jul_elig[3])

    # R34 P1 #1: Second applicant B with $500 June LTCI in A's July x August 2D sweep
    # must NOT leave A's June explicit marker False (A's $1,020 June LTCI excludes -> pass).
    sim_r34_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_200.0,
                        "period": "2026-08",
                        "index": 0,
                    }
                ],
            ],
        }
    )
    a_jun_ltci = sim_r34_1.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-06"
    )[0::2]
    a_jun_elig = sim_r34_1.calculate(
        "is_medicaid_ltss_income_eligible", "2026-06"
    ).astype(bool)[0::2]
    assert list(a_jun_ltci) == pytest.approx(
        [1_020.0, 1_000.0, 1_000.0, 980.0], abs=0.05
    )
    assert list(a_jun_elig) == [True, False, False, False]

    # R34 P1 #2: Dropping A's fully covered 1-point annual dimension before B's July & annual
    # dimensions must remap B's dimension index without IndexError.
    all_12_a = {f"2026-{m:02d}": 1_000.0 for m in range(1, 13)}
    sim_r34_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": all_12_a,
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 1,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 13_100.0,
                        "period": YEAR,
                        "index": 1,
                    }
                ],
            ],
        }
    )
    b_jun_r2 = sim_r34_2.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-06"
    )[1::2]
    assert len(b_jun_r2) == 4
    assert sorted(round(float(x), 2) for x in b_jun_r2) == pytest.approx(
        [1_000.0, 1_018.18, 1_100.0, 1_118.18], abs=0.05
    )

    # R34 P1 #3: 12 monthly axes in dim 0 + consistent annual axis in dim 0 + 2nd dim
    # must NOT overwrite January's genuine $800-$1,000 sweep (and inconsistent annual
    # totals are rejected just like plain Core).
    dim0_12 = [
        {
            "name": "medicaid_ltss_long_term_care_insurance_income",
            "count": 2,
            "min": 800.0 if m == 1 else 1_000.0,
            "max": 1_000.0,
            "period": f"2026-{m:02d}",
            "index": 0,
        }
        for m in range(1, 13)
    ] + [
        {
            "name": "medicaid_ltss_long_term_care_insurance_income",
            "count": 2,
            "min": 11_800.0,
            "max": 12_000.0,
            "period": YEAR,
            "index": 0,
        }
    ]
    sim_r34_3 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_980.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                dim0_12,
                [
                    {
                        "name": "age",
                        "count": 2,
                        "min": 75,
                        "max": 76,
                        "period": YEAR,
                        "index": 0,
                    }
                ],
            ],
        }
    )
    jan_ltci_r3 = sim_r34_3.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-01"
    )
    jan_elig_r3 = sim_r34_3.calculate(
        "is_medicaid_ltss_income_eligible", "2026-01"
    ).astype(bool)
    assert sorted(round(float(x), 2) for x in jan_ltci_r3) == pytest.approx(
        [800.0, 800.0, 1_000.0, 1_000.0], abs=0.05
    )
    assert sum(bool(x) for x in jan_elig_r3) == 2

    # R34 P1 #4: Multi-year "year:2026:2": 24,000 + explicit "2026": 18,000 leaves
    # exact $6,000 ($500/mo) in 2027 even when another person adds a 2026 monthly axis.
    sim_r34_4 = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0,
                        "2026": 18_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": PERIOD,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    b_2027_jan = sim_r34_4.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2027-01"
    )[1::2]
    assert list(b_2027_jan) == pytest.approx([500.0, 500.0], abs=0.05)

    # R34 P1 #5: Rejected simulation after LTCI preprocessing must NOT contaminate
    # the next valid simulation in the same context.
    with pytest.raises(Exception):
        Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "medicaid_ltss_long_term_care_insurance_income": {
                            YEAR: 12_000.0
                        },
                    }
                },
                "households": {
                    "h": {"members": ["missing_person"], "state_code": {YEAR: "AR"}}
                },
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 800.0,
                            "max": 1_000.0,
                            "period": "2026-07",
                            "index": 0,
                        }
                    ],
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 1_000.0,
                            "max": 1_200.0,
                            "period": "2026-08",
                            "index": 0,
                        }
                    ],
                ],
            }
        )
    sim_r34_5 = Simulation(
        situation={
            "people": {"a": {}},
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "age",
                        "count": 2,
                        "min": 65,
                        "max": 75,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r34_5.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")
    ) == pytest.approx([0.0, 0.0], abs=1e-6)

    # R35 P1 #1 & R36 P2 #1: Rejected US multidim LTCI build (missing_person ->
    # SituationParsingError) clears _PENDING_LTCI_MULTIDIM and must NOT break a
    # subsequent plain Core age sweep.
    from policyengine_core.entities import Entity as _CoreEntity
    from policyengine_core.errors import SituationParsingError
    from policyengine_core.periods import YEAR as _CORE_YEAR
    from policyengine_core.simulations import Simulation as _CoreSimulation
    from policyengine_core.taxbenefitsystems import TaxBenefitSystem as _CoreTBS
    from policyengine_core.variables import Variable as _CoreVariable
    from policyengine_us.system import _PENDING_LTCI_MULTIDIM

    _CorePerson = _CoreEntity("person", "people", "Person", "")

    class age(_CoreVariable):
        value_type = int
        entity = _CorePerson
        definition_period = _CORE_YEAR
        label = "Age"

    class _PlainCoreTBS(_CoreTBS):
        def __init__(self):
            super().__init__([_CorePerson])
            self.add_variable(age)

    with pytest.raises(SituationParsingError):
        Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "medicaid_ltss_long_term_care_insurance_income": {
                            YEAR: 12_000.0
                        },
                    }
                },
                "households": {
                    "h": {"members": ["missing_person"], "state_code": {YEAR: "AR"}}
                },
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 800.0,
                            "max": 1_000.0,
                            "period": "2026-07",
                            "index": 0,
                        }
                    ],
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 1_000.0,
                            "max": 1_200.0,
                            "period": "2026-08",
                            "index": 0,
                        }
                    ],
                ],
            }
        )
    assert _PENDING_LTCI_MULTIDIM.get() is None
    plain_sim = _CoreSimulation(
        tax_benefit_system=_PlainCoreTBS(),
        situation={
            "people": {"a": {}},
            "axes": [
                [{"name": "age", "count": 2, "min": 65, "max": 75, "period": YEAR}]
            ],
        },
    )
    assert list(plain_sim.calculate("age", YEAR)) == [65, 75]

    # R35 P1 #2a: Overlapping multi-year totals (year:2026:3=$36,000 + year:2027:2=$18,000)
    # with unrelated B July sweep yield $1,500/mo in 2026 and $750/mo in 2027-28.
    sim_r35_2a = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:3": 36_000.0,
                        "year:2027:2": 18_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r35_2a.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
        )[0::2]
    ) == pytest.approx([1_500.0, 1_500.0], abs=0.05)
    assert list(
        sim_r35_2a.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2027-01"
        )[0::2]
    ) == pytest.approx([750.0, 750.0], abs=0.05)

    # R35 P1 #2b: Partial calendar-year overlap (year:2026-07:2=$24,000 + 2026=$18,000)
    # with unrelated B July sweep gives $1,500 in July 2026 and $833.33 in Jan 2027.
    sim_r35_2b = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_200.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026-07:2": 24_000.0,
                        "2026": 18_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r35_2b.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
        )[0::2]
    ) == pytest.approx([1_500.0, 1_500.0], abs=0.05)
    assert list(
        sim_r35_2b.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2027-01"
        )[0::2]
    ) == pytest.approx([833.3333, 833.3333], abs=0.05)
    assert list(
        sim_r35_2b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0::2].astype(
            bool
        )
    ) == [True, True]

    # R35 P1 #3a & #3b: Multi-year remainder reflects A's own July sweep ($1,008.70 / $991.30
    # in BOTH June 2026 & June 2027) AND A's annual 2026 sweep ($1,000 / $500 in Jan 2027).
    sim_r35_3a = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_200.0,
                        "period": "2026-07",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r35_3a.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")
    ) == pytest.approx([23_200.0 / 23.0, 22_800.0 / 23.0], abs=0.05)
    assert list(
        sim_r35_3a.calculate("medicaid_ltss_long_term_care_insurance_income", "2027-06")
    ) == pytest.approx([23_200.0 / 23.0, 22_800.0 / 23.0], abs=0.05)

    sim_r35_3b = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0,
                        "2026": 18_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 18_000.0,
                        "period": "2026",
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ],
            ],
        }
    )
    assert sorted(
        list(
            sim_r35_3b.calculate(
                "medicaid_ltss_long_term_care_insurance_income", "2027-01"
            )[0::2]
        )
    ) == pytest.approx([500.0, 500.0, 1_000.0, 1_000.0], abs=0.05)

    # R35 P1 #4: A's two-year LTCI sweep ($24,000-$26,400) with B's July sweep yields
    # $1,000/$1,100 for A in July (passing at $3,980 gross) and $0 (never negative) for B in June.
    sim_r35_4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_980.0},
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 24_000.0,
                        "max": 26_400.0,
                        "period": "year:2026:2",
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ],
            ],
        }
    )
    assert sorted(
        list(
            sim_r35_4.calculate(
                "medicaid_ltss_long_term_care_insurance_income", "2026-07"
            )[0::2]
        )
    ) == pytest.approx([1_000.0, 1_000.0, 1_100.0, 1_100.0], abs=0.05)
    assert list(
        sim_r35_4.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
            1::2
        ]
    ) == pytest.approx([0.0, 0.0, 0.0, 0.0], abs=1e-6)
    assert list(
        sim_r35_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0::2].astype(
            bool
        )
    ) == [True, True, True, True]

    # R35 P1 #5: Fiscal-year LTCI (year:2026-07=$12,000) keeps July explicit marker True
    # even when B supplies a June LTCI receipt outside A's period.
    sim_r35_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_980.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026-07": 12_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert bool(
        sim_r35_5.calculate("medicaid_ltss_ltci_explicit_input_marker", PERIOD)[0]
    )
    assert bool(sim_r35_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R36 P1 #1: Overlapping annual & multi-year inputs without 1-month inputs
    # must NOT zero or negate another applicant's LTCI.
    sim_r36_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_950.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert list(
        sim_r36_1.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 1_000.0], abs=1e-4)
    sim_r36_1_a_iso = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        }
    )
    a_2027_iso = float(
        sim_r36_1_a_iso.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2027-07"
        )[0]
    )
    assert list(
        sim_r36_1.calculate("medicaid_ltss_long_term_care_insurance_income", "2027-07")
    ) == pytest.approx([a_2027_iso, 1_000.0], abs=1e-2)
    assert bool(
        sim_r36_1.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[1]
    )

    # R36 P1 #2: Equal-length overlapping periods preserve Core insertion order.
    sim_r36_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 100.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026-07": 12_000.0,
                        "2026": 18_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert float(
        sim_r36_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(1_000.0, abs=1e-4)
    assert not bool(sim_r36_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R36 P1 #3: Exact remainder arithmetic agrees alone and with unrelated A.
    for with_a in (False, True):
        ppl_r36_3 = {
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_982.0},
                "medicaid_ltss_long_term_care_insurance_income": {
                    "2025": 12_000.02,
                    "year:2025:2": 24_000.02,
                },
            }
        }
        mus_r36_3 = {"m2": {"members": ["b"]}}
        hhs_r36_3 = {"h2": {"members": ["b"], "state_code": {YEAR: "AR"}}}
        if with_a:
            ppl_r36_3["a"] = {
                "age": {YEAR: 75},
                "medicaid_ltss_long_term_care_insurance_income": {"2025-06": 100.0},
            }
            mus_r36_3["m1"] = {"members": ["a"]}
            hhs_r36_3["h1"] = {"members": ["a"], "state_code": {YEAR: "AR"}}
        sim_r36_3 = Simulation(
            situation={
                "people": ppl_r36_3,
                "marital_units": mus_r36_3,
                "households": hhs_r36_3,
            }
        )
        assert float(
            sim_r36_3.calculate(
                "medicaid_ltss_long_term_care_insurance_income", PERIOD
            )[0]
        ) == pytest.approx(1_000.0, abs=1e-6)
        assert bool(sim_r36_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R36 P1 #4 & #5: Core numeric expressions ("100 + 100") and equivalent period
    # keys ({"2026": 24000, "year:2026:1": 12000}) parse cleanly without crash.
    sim_r36_45 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-06": "100 + 100"
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026": 24_000.0,
                        "year:2026:1": 12_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert list(
        sim_r36_45.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")
    ) == pytest.approx([200.0, 1_000.0], abs=1e-4)

    # R36 P1 #6: Formula-free (set_input=None) annual LTCI axis retains uncovered June.
    class _NoSetInputLtciReform(Reform):
        def apply(self):
            self.variables[
                "medicaid_ltss_long_term_care_insurance_income"
            ].set_input = None

    sim_r36_6 = _batch6_sim(
        reform=_NoSetInputLtciReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_500.0,
                        "period": YEAR,
                        "index": 1,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r36_6.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
            1::2
        ]
    ) == pytest.approx([1_000.0, 1_500.0], abs=1e-4)
    assert list(
        sim_r36_6.calculate("is_medicaid_ltss_income_eligible", "2026-06")[1::2]
    ) == [True, True]

    # R36 P1 #7: AR annual LTCI input preserves CO July->August LTCI carry-forward.
    sim_r36_7 = Simulation(
        situation={
            "people": {
                "ar_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ar_p"]},
                "m2": {"members": ["co_p"]},
            },
            "households": {
                "h1": {"members": ["ar_p"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_r36_7.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            1
        ]
    ) == pytest.approx(1_000.0, abs=1e-4)
    assert float(
        sim_r36_7.calculate("medicaid_ltss_countable_income", "2026-08")[1]
    ) == pytest.approx(2_500.0, abs=1e-4)
    assert bool(sim_r36_7.calculate("is_medicaid_ltss_income_eligible", "2026-08")[1])

    # R37 P1 #7: Updating CO July LTCI via set_input ($1,000 -> $2,000) updates synthetic August carry.
    sim_r36_7.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [1_000.0, 2_000.0]
    )
    assert float(
        sim_r36_7.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            1
        ]
    ) == pytest.approx(2_000.0, abs=1e-4)

    # R37 P1 #2: Axis override preserves replaced static entry's insertion position
    # ({"2026": 200, "year:2026-07": 18000} + 2026 axis $12k-$24k -> July [1000, 2000]).
    sim_r37_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026": 200.0,
                        "year:2026-07": 18_000.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "period": "2026",
                        "index": 0,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r37_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-07")
    ) == pytest.approx([1_000.0, 2_000.0], abs=1e-4)

    # R37 P1 #3a: Equivalent static periods {"2026": 24000, "month:2026-01:12": 12000} -> July $1,000.
    sim_r37_3a = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026": 24_000.0,
                        "month:2026-01:12": 12_000.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-07": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert float(
        sim_r37_3a.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
        )[0]
    ) == pytest.approx(1_000.0, abs=1e-4)

    # R37 P1 #3b & #4: Under set_input=None, year:2026:1 builds cleanly without KeyError,
    # and overlapping Feb-start ($5k-$6k) vs Jan-start ($1k-$1.5k) picks Feb-start in July.
    sim_r37_3b = _batch6_sim(
        reform=_NoSetInputLtciReform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-07": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "period": "year:2026:1",
                        "index": 0,
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "count": 2,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r37_3b.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
        )[0::2]
    ) == pytest.approx([1_000.0, 2_000.0], abs=1e-4)

    sim_r37_4 = _batch6_sim(
        reform=_NoSetInputLtciReform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-07": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "period": "year:2026-02",
                        "index": 0,
                        "min": 5_000.0,
                        "max": 6_000.0,
                        "count": 2,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "period": "2026",
                        "index": 0,
                        "min": 1_000.0,
                        "max": 1_500.0,
                        "count": 2,
                    },
                ]
            ],
        },
    )
    assert list(
        sim_r37_4.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-07")[
            0::2
        ]
    ) == pytest.approx([5_000.0, 6_000.0], abs=1e-4)

    # R37 P1 #5: CO 2025 annual $12k carries $1,000 into Aug 2026 alongside AR 2026 + third Sept input.
    sim_r37_5 = Simulation(
        situation={
            "people": {
                "ar_p": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "co_25": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "co_jul": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
                "other_sep": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-09": 500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ar_p"]},
                "m2": {"members": ["co_25"]},
                "m3": {"members": ["co_jul"]},
                "m4": {"members": ["other_sep"]},
            },
            "households": {
                "h1": {"members": ["ar_p"], "state_code": {"2025": "AR", YEAR: "AR"}},
                "h2": {"members": ["co_25"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h3": {"members": ["co_jul"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h4": {
                    "members": ["other_sep"],
                    "state_code": {"2025": "AR", YEAR: "AR"},
                },
            },
        }
    )
    sim_r37_5_co25_iso = Simulation(
        situation={
            "people": {
                "co_25": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["co_25"]}},
            "households": {
                "h": {"members": ["co_25"], "state_code": {"2025": "CO", YEAR: "CO"}}
            },
        }
    )
    expected_co25_aug = float(
        sim_r37_5_co25_iso.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[0]
    )
    assert float(
        sim_r37_5.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            1
        ]
    ) == pytest.approx(expected_co25_aug, abs=1e-2)
    assert [
        float(
            sim_r37_5.calculate("medicaid_ltss_long_term_care_insurance_income", m)[2]
        )
        for m in ("2026-08", "2026-09", "2026-10")
    ] == pytest.approx([1_000.0, 1_000.0, 1_000.0], abs=1e-4)

    # R37 P1 #6: Synthetic carry never overrides auto_carry_over_input_variables=False or an active formula.
    class _LtciFormula250Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 250.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r37_6f = _batch6_sim(
        reform=_LtciFormula250Reform,
        situation={
            "people": {
                "ar_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["ar_p"]}, "m2": {"members": ["co_p"]}},
            "households": {
                "h1": {"members": ["ar_p"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_r37_6f.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[1]
    ) == pytest.approx(250.0, abs=1e-4)

    class _NoCarryReform(Reform):
        def apply(self):
            self.auto_carry_over_input_variables = False
            self.variables[
                "medicaid_ltss_long_term_care_insurance_income"
            ].uprating = None

    sim_r37_6nc = _batch6_sim(
        reform=_NoCarryReform,
        situation={
            "people": {
                "ar_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["ar_p"]}, "m2": {"members": ["co_p"]}},
            "households": {
                "h1": {"members": ["ar_p"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_r37_6nc.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[1]
    ) == pytest.approx(0.0, abs=1e-4)

    # R38 P1 #2: Repeated parallel axis preserves original insertion position
    # (calendar year, July-start year, calendar year again -> July [$1,000, $2,000]).
    sim_r38_2 = Simulation(
        situation={
            "people": {"a": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 6_000.0,
                        "max": 6_000.0,
                        "period": "2026",
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 18_000.0,
                        "max": 18_000.0,
                        "period": "year:2026-07:1",
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": "2026",
                        "index": 0,
                    },
                ]
            ],
        }
    )
    assert list(
        sim_r38_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 2_000.0], abs=1e-4)

    # R38 P1 #3: Same-unit multi-month input ("month:2026-06:2": $2,000) is NOT
    # divided when batched with another applicant's July input.
    sim_r38_3 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 2_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert list(
        sim_r38_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([2_000.0, 500.0], abs=1e-4)

    # R38 P1 #4: Lone noncanonical axis ("year:2026:1") with set_input=None succeeds.
    sim_r38_4 = _batch6_sim(
        reform=_NoSetInputLtciReform,
        situation={
            "people": {"a": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "period": "year:2026:1",
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r38_4.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 2_000.0], abs=1e-4)

    # R38 P1 #5: Under set_input=None, same-unit month:2026-01:8 beats year:2026-02:1
    # AND static 2026 copy does not mask later-start year:2026-02:1 sweep.
    class _NoSetNoUprateReform(Reform):
        def apply(self):
            v = self.variables["medicaid_ltss_long_term_care_insurance_income"]
            v.set_input = None
            v.uprating = None

    sim_r38_5a = _batch6_sim(
        reform=_NoSetNoUprateReform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 5_000.0,
                        "max": 6_000.0,
                        "period": "month:2026-01:8",
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_500.0,
                        "period": "year:2026-02:1",
                        "index": 0,
                    },
                ]
            ],
        },
    )
    assert list(
        sim_r38_5a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[
            0::2
        ]
    ) == pytest.approx([5_000.0, 6_000.0], abs=1e-4)

    sim_r38_5b = _batch6_sim(
        reform=_NoSetNoUprateReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_500.0,
                        "period": "year:2026-02:1",
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r38_5b.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[
            0::2
        ]
    ) == pytest.approx([1_000.0, 1_500.0], abs=1e-4)

    # R38 P1 #6: set_input=None respects auto_carry_over=False (0.0) and active
    # monthly formula ($750) even when another applicant supplies a July input.
    class _NoSetNoCarryReform(Reform):
        def apply(self):
            self.auto_carry_over_input_variables = False
            v = self.variables["medicaid_ltss_long_term_care_insurance_income"]
            v.set_input = None
            v.uprating = None

    sim_r38_6a = _batch6_sim(
        reform=_NoSetNoCarryReform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r38_6a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[
            0::2
        ]
    ) == pytest.approx([0.0, 0.0], abs=1e-4)

    from policyengine_us.model_api import (
        MONTH,
        USD,
        Person,
        Variable,
        set_input_divide_by_period,
    )

    class _NoSetFormula750Reform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                label = "Medicaid LTSS LTCI income (test no-set formula)"
                definition_period = MONTH
                unit = USD
                default_value = 0
                set_input = None

                def formula(person, period, parameters):
                    return np.full(person.count, 750.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r38_6b = _batch6_sim(
        reform=_NoSetFormula750Reform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r38_6b.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[
            0::2
        ]
    ) == pytest.approx([750.0, 750.0], abs=1e-4)

    # R38 P1 #7: Cross-year 2025 annual sweep ($12k-$24k) and static $12k carry &
    # uprate identically to isolated Core into August 2026 alongside unrelated 2026 rewrite.
    sim_r38_7_iso = Simulation(
        situation={
            "people": {
                "co_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["co_p"]}},
            "households": {
                "h": {"members": ["co_p"], "state_code": {"2025": "CO", YEAR: "CO"}}
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": "2025",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    expected_co_aug = list(
        sim_r38_7_iso.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )
    )
    sim_r38_7_mix = Simulation(
        situation={
            "people": {
                "co_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                },
                "co_stat": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "ar_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        YEAR: 12_000.0,
                        "2026-07": 1_000.0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["co_p"]},
                "m2": {"members": ["co_stat"]},
                "m3": {"members": ["ar_p"]},
            },
            "households": {
                "h1": {"members": ["co_p"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {
                    "members": ["co_stat"],
                    "state_code": {"2025": "CO", YEAR: "CO"},
                },
                "h3": {"members": ["ar_p"], "state_code": {"2025": "AR", YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": "2025",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r38_7_mix.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[0::3]
    ) == pytest.approx(expected_co_aug, abs=1e-2)
    assert list(
        sim_r38_7_mix.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[1::3]
    ) == pytest.approx([expected_co_aug[0], expected_co_aug[0]], abs=1e-2)
    assert list(
        sim_r38_7_mix.calculate("is_medicaid_ltss_income_eligible", "2026-08")[
            0::3
        ].astype(bool)
    ) == [True, True]

    # R38 P1 #8: Reformed formula LTCI updates live after set_input on employment_income,
    # AND parameter-backed adds item evaluates to SSI FBR ($994) in mixed simulation.
    class _EmpFormulaLtciReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                label = "Medicaid LTSS LTCI income (test emp formula)"
                definition_period = MONTH
                unit = USD
                default_value = 0
                set_input = set_input_divide_by_period

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) * 0.01

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r38_8a = _batch6_sim(
        reform=_EmpFormulaLtciReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        YEAR: 12_000.0,
                        "2026-07": 1_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}, "employment_income": {YEAR: 10_000.0}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert float(
        sim_r38_8a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(100.0, abs=1e-4)
    sim_r38_8a.set_input("employment_income", YEAR, [0.0, 20_000.0])
    assert float(
        sim_r38_8a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(200.0, abs=1e-4)

    class _ParamAddsLtciReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                label = "Medicaid LTSS LTCI income (test param adds)"
                definition_period = MONTH
                unit = USD
                default_value = 0
                set_input = set_input_divide_by_period
                adds = ["gov.ssa.ssi.amount.individual"]

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r38_8b = _batch6_sim(
        reform=_ParamAddsLtciReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        YEAR: 12_000.0,
                        "2026-07": 1_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert float(
        sim_r38_8b.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(994.0, abs=1e-4)

    # R38 P1 #9: Annual set_input succeeds when B only explicitly supplied July
    # (despite A's rewritten 12 months), filling B's remaining 11 months at $1,000.
    sim_r38_9 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    sim_r38_9.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [12_000.0, 12_000.0]
    )
    assert list(
        sim_r38_9.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")
    ) == pytest.approx([1_000.0, 1_000.0], abs=1e-4)
    with pytest.raises(ValueError):
        sim_r38_9.set_input(
            "medicaid_ltss_long_term_care_insurance_income", YEAR, [15_000.0, 12_000.0]
        )

    # R38 P2 #1: Contradictory static 12-month + annual total AND out-of-range
    # parallel annual axis are preserved for Core to reject (never silently dropped).
    all_12_contra = {f"2026-{m:02d}": 1_000.0 for m in range(1, 13)}
    all_12_contra[YEAR] = 24_000.0
    with pytest.raises(ValueError):
        Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "medicaid_ltss_long_term_care_insurance_income": all_12_contra,
                    }
                },
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            }
        )
    with pytest.raises(Exception):
        Simulation(
            situation={
                "people": {"a": {"age": {YEAR: 75}}},
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 800.0,
                            "max": 1_000.0,
                            "period": PERIOD,
                            "index": 0,
                        },
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 12_000.0,
                            "max": 24_000.0,
                            "period": YEAR,
                            "index": 5,
                        },
                    ]
                ],
            }
        )

    # R37 P2 #1: Fresh-interpreter check verifies malformed first axis build clears
    # _PENDING_LTCI_MULTIDIM before any earlier axis build has installed hooks.
    import subprocess
    import sys

    fresh_code = (
        "import pytest\n"
        "from policyengine_core.errors import SituationParsingError\n"
        "from policyengine_us import Simulation\n"
        "from policyengine_us.system import _PENDING_LTCI_MULTIDIM\n"
        "with pytest.raises(SituationParsingError):\n"
        "    Simulation(situation={\n"
        "        'people': {'a': {'age': {'2026': 75}, 'medicaid_ltss_long_term_care_insurance_income': {'2026-07': 500.0}}},\n"
        "        'marital_units': {'m': {'members': ['a', 'missing_person']}},\n"
        "        'households': {'h': {'members': ['a'], 'state_code': {'2026': 'AR'}}},\n"
        "        'axes': [[{'name': 'medicaid_ltss_long_term_care_insurance_income', 'period': '2026', 'index': 0, 'min': 12000.0, 'max': 24000.0, 'count': 2}]],\n"
        "    })\n"
        "assert _PENDING_LTCI_MULTIDIM.get() is None\n"
    )
    proc_fresh = subprocess.run(
        [sys.executable, "-c", fresh_code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_fresh.returncode == 0, proc_fresh.stderr

    # R39 P1 #2: Cross-year divided LTCI isolation — A's 2025 $12,000 annual LTCI
    # still carries/uprates to $1,047.04 in Aug 2026 alongside B's 2026 $24,000.
    sim_r39_2_iso = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "CO"}}},
        }
    )
    sim_r39_2_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {"2026": 24_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    iso_aug = float(
        sim_r39_2_iso.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[0]
    )
    mix_aug = float(
        sim_r39_2_mix.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[0]
    )
    assert mix_aug == pytest.approx(iso_aug, abs=0.01)
    assert bool(
        sim_r39_2_mix.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    ) is bool(sim_r39_2_iso.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])

    # R39 P1 #3: Raw annual update under set_input=None updates synthetic July row.
    class _NoSetNoFormulaLtciR39(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                label = "LTCI no set_input no formula R39"
                definition_period = MONTH
                set_input = None
                default_value = 0.0

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r39_3 = _batch6_sim(
        reform=_NoSetNoFormulaLtciR39,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert list(
        sim_r39_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([12_000.0, 500.0])
    sim_r39_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [15_000.0, 12_000.0]
    )
    assert list(
        sim_r39_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([15_000.0, 500.0])

    # R39 P2 #4: 1-point out-of-range LTCI axis (index=5, count=1) raises ValueError.
    with pytest.raises(ValueError):
        Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "medicaid_ltss_long_term_care_insurance_income": {
                            PERIOD: 500.0
                        },
                    }
                },
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "period": YEAR,
                            "index": 5,
                            "min": 0.0,
                            "max": 0.0,
                            "count": 1,
                        }
                    ]
                ],
            }
        )

    # R39 P2 #5: Wrong-length annual array [12000] on 2-person sim raises ValueError.
    sim_r39_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    with pytest.raises(ValueError):
        sim_r39_5.set_input(
            "medicaid_ltss_long_term_care_insurance_income", YEAR, [12_000.0]
        )

    # R40 P1 #1 + R41 P2 #3 + R42 P2 #1: Start with nonpregnant spouse's MAGI flag
    # supplied (True) and pregnant spouse's omitted (inferred MAGI via
    # is_pregnant_for_medicaid) so marker starts [True, False]; calling
    # set_input("ky_medicaid_ltss_receives_magi_medicaid", ..., [False, False])
    # sets the explicit marker to [True, True] and routes both spouses to UNMODELED
    # (if marker registration were disabled, marker would stay [True, False] and
    # pregnant spouse would remain SPECIAL_INCOME).
    sim_r40_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 35},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "ky_medicaid_ltss_receives_magi_medicaid": {PERIOD: True},
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        PERIOD: False
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "b": {
                    "age": {YEAR: 32},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_pregnant": {YEAR: True},
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        PERIOD: False
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["a", "b"],
                    "ky_medicaid_ltss_spouses_share_same_room": {PERIOD: True},
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                }
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert list(
        sim_r40_1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    sim_r40_1.set_input(
        "ky_medicaid_ltss_receives_magi_medicaid", PERIOD, [False, False]
    )
    assert list(
        sim_r40_1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]

    # R40 P1 #2: Raw two-month LTCI input (month:2026-06:2) for B does not erase
    # A's 2025 -> 2026-07 uprated carry ($1,047.04) in CO.
    class _UprateLtciR40(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                uprating = "gov.ssa.uprating"

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r40_2 = _batch6_sim(
        reform=_UprateLtciR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {"2025": "CO", YEAR: "CO"}},
            },
        },
    )
    sim_r40_2_solo = _batch6_sim(
        reform=_UprateLtciR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}}
            },
        },
    )
    solo_a = float(
        sim_r40_2_solo.calculate(
            "medicaid_ltss_long_term_care_insurance_income", PERIOD
        )[0]
    )
    ltci_r40_2 = sim_r40_2.calculate(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD
    )
    assert solo_a > 1_020.0
    assert float(ltci_r40_2[0]) == pytest.approx(solo_a, abs=0.05)
    assert float(ltci_r40_2[1]) == pytest.approx(500.0, abs=0.01)

    # R40 P1 #3: Raw annual set_input=None update to 2025 neither overwrites newer
    # 2026 annual $24,000 nor uprates cross-unit annual->month carry ($15,000 exact).
    class _RawAnnualUprateR40(Reform):
        def apply(self):
            v = self.variables["medicaid_ltss_long_term_care_insurance_income"]
            v.set_input = None
            v.uprating = "gov.ssa.uprating"

    sim_r40_3a = _batch6_sim(
        reform=_RawAnnualUprateR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2025": 12_000.0,
                        "2026": 24_000.0,
                    },
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "AR", YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {"2025": "AR", YEAR: "AR"}},
            },
        },
    )
    sim_r40_3a.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2025", [15_000.0, 0.0]
    )
    assert float(
        sim_r40_3a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(24_000.0, abs=0.01)

    sim_r40_3b = _batch6_sim(
        reform=_RawAnnualUprateR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "AR", YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {"2025": "AR", YEAR: "AR"}},
            },
        },
    )
    sim_r40_3b.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2025", [15_000.0, 0.0]
    )
    assert float(
        sim_r40_3b.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(15_000.0, abs=0.01)

    # R40 P2 #4: Boolean LTCI axis index (True) raises ValueError.
    with pytest.raises(ValueError):
        Simulation(
            situation={
                "people": {"a": {"age": {YEAR: 75}}},
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "period": YEAR,
                            "index": True,
                            "min": 0.0,
                            "max": 0.0,
                            "count": 1,
                        }
                    ]
                ],
            }
        )

    # R41 P1 #1 & #2: Unrelated non-divisible two-month inputs (A Mar-Apr $1,000 + B Jun-Jul $500)
    # preserve A's uprated carry in July (~$1,047.04) and raw set_input on B's Jun-Jul ($700)
    # updates July to $700.
    sim_r41_12 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_900.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-03:2": 1_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    ltci_r41_init = sim_r41_12.calculate(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD
    )
    assert float(ltci_r41_init[0]) == pytest.approx(1_000.0, abs=0.01)
    assert float(ltci_r41_init[1]) == pytest.approx(500.0, abs=0.01)
    assert bool(sim_r41_12.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    assert not bool(sim_r41_12.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])
    sim_r41_12.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "month:2026-06:2", [0.0, 700.0]
    )
    assert float(
        sim_r41_12.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(700.0, abs=0.01)
    assert bool(sim_r41_12.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R41 P1 #3: Same-unit monthly uprating (Dec 2025 -> Jul 2026) takes precedence over
    # cross-unit raw annual (2026) even when another applicant adds a July input.
    sim_r41_3 = _batch6_sim(
        reform=_RawAnnualUprateR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2025-12": 1_000.0,
                        "2026": 24_000.0,
                    },
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {"2025": "CO", YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_r41_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(1_027.65, abs=0.5)
    assert not bool(sim_r41_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R42 P1 #1: Cross-year LTCI span (2025-12..2026-01, $1,000) preserves Core
    # uprating ($1,047.04 in Jan 2026 -> CO eligible at $4,015 gross) alongside B.
    sim_r42_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 4_015.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2025-12:2": 1_000.0
                    },
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-01": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {"2025": "CO", YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_r42_1.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-01")[
            0
        ]
    ) == pytest.approx(1_047.04, abs=1.0)
    assert bool(sim_r42_1.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])
    # R43 P2: Updating the cross-year Dec-Jan span to $1,200 must also update
    # January with Core uprating ($1,256.45).
    sim_r42_1.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "month:2025-12:2",
        [1_200.0, 0.0],
    )
    assert float(
        sim_r42_1.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-01")[
            0
        ]
    ) == pytest.approx(1_256.45, abs=1.0)

    # R42 P1 #2: Explicit July input for A ($1,000) alongside B's raw June-July span
    # ($500): updating raw month:2026-06:2 to [0, 700] updates B's July to $700
    # (flipping B CO-eligible at $3,600 gross) while keeping A at $1,000.
    sim_r42_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert not bool(sim_r42_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])
    sim_r42_2.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "month:2026-06:2", [0.0, 700.0]
    )
    assert list(
        sim_r42_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 700.0], abs=0.01)
    assert bool(sim_r42_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R42 P1 #3: Under set_input=None and SSA uprating, A's raw 2025 ($12,000) and
    # 2026 ($24,000) annual inputs yield $24,000 in July 2026 alongside B's June-July
    # 2025 span (not shadowed by synthetic 2025 monthly carry -> CO eligible at $16,500).
    sim_r42_3 = _batch6_sim(
        reform=_RawAnnualUprateR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 16_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2025": 12_000.0,
                        YEAR: 24_000.0,
                    },
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2025-06:2": 500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {"2025": "CO", YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_r42_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(24_000.0, abs=0.01)
    assert bool(sim_r42_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R43 P1 #4: Extending sim_r42_3 into Jan 2027 must carry A's raw 2026 annual
    # $24,000 (not uprate synthesized 2026-12 to $24,868.50), and a live 2027 annual
    # set_input of $36,000 must immediately update Jan 2027 to $36,000.
    assert float(
        sim_r42_3.calculate("medicaid_ltss_long_term_care_insurance_income", "2027-01")[
            0
        ]
    ) == pytest.approx(24_000.0, abs=0.01)
    sim_r42_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2027", [36_000.0, 0.0]
    )
    assert float(
        sim_r42_3.calculate("medicaid_ltss_long_term_care_insurance_income", "2027-01")[
            0
        ]
    ) == pytest.approx(36_000.0, abs=0.01)

    # R43 P1 #1: Arkansas preserves B's qualifying $700 June-July LTCI span alongside
    # A's exact July LTCI input ($3,600 gross -> $2,900 countable -> eligible).
    sim_r43_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 700.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert float(
        sim_r43_1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[1]
    ) == pytest.approx(2_900.0, abs=0.01)
    assert bool(sim_r43_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R43 P1 #2: Newer exact June LTCI ($500) must beat older Jan-Aug span ($1,000)
    # in July for A even when B supplies an exact July input ($3,700 gross -> ineligible).
    sim_r43_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0,
                        "2026-06": 500.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_r43_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(500.0, abs=0.01)
    assert not bool(sim_r43_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R43 P1 #3: Exact June LTCI ($200) must not block live updates to a same-start
    # June-July span ($500 -> $700) from propagating to A's July when B has exact July.
    sim_r43_3 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-06": 200.0,
                        "month:2026-06:2": 500.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_r43_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(500.0, abs=0.01)
    sim_r43_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "month:2026-06:2",
        [700.0, 0.0],
    )
    assert float(
        sim_r43_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(700.0, abs=0.01)
    assert bool(sim_r43_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch6_round44_regressions():
    """Verify all 4 Batch 6 Round-44 P1 fixes."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: AR applicant with $3,700 July gross, $500 Jan-Aug span, $1,000 June-only input,
    # alongside B's exact July input must exclude ONLY the qualifying $500 Jan-Aug amount
    # ($3,200 countable > $2,982 -> False), never the carried June $1,000.
    sim_p1_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 500.0,
                        "2026-06": 1_000.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert float(
        sim_p1_1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_200.0, abs=0.01)
    assert not bool(sim_p1_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: CO applicant A ($200 May, $500 Jun-Jul span) alongside B's exact June input:
    # live update of month:2026-06:2 to $700 must keep A's June at $200 (failing at $3,600 gross).
    sim_p1_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_600.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-05": 200.0,
                        "month:2026-06:2": 500.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_p1_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
            0
        ]
    ) == pytest.approx(200.0, abs=0.01)
    sim_p1_2.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "month:2026-06:2",
        [700.0, 0.0],
    )
    assert float(
        sim_p1_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
            0
        ]
    ) == pytest.approx(200.0, abs=0.01)
    assert not bool(
        sim_p1_2.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0]
    )

    # P1 #3: Divided annual input ($8,400 -> $700/mo) for A must NOT suppress B's reformed $750 monthly LTCI formula.
    class _Ltci750MonthlyR44(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $750 LTCI R44"

                def formula(person, period, parameters):
                    return np.full(person.count, 750.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_p1_3 = _batch6_sim(
        reform=_Ltci750MonthlyR44,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 8_400.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_p1_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 750.0], abs=0.01)
    assert list(
        sim_p1_3.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # P1 #4: Annual-flow LTCI reform ($12,000 annual input) must divide to $1,000 for July (not $12,000).
    class _LtciAnnualFlowR44(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "Annual flow LTCI R44"

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_p1_4 = _batch6_sim(
        reform=_LtciAnnualFlowR44,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_p1_4.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 0.0], abs=0.01)
    assert list(
        sim_p1_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]


def test_batch6_round45_regressions():
    """Verify all 5 Batch 6 Round-45 P1 fixes."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person, set_input_divide_by_period

    YEAR = "2026"
    PERIOD = "2026-07"

    class _AnnualFlowLtciR45(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                set_input = set_input_divide_by_period
                label = "Annual-flow LTCI R45"

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    # P1 #1: AR under annual-flow reform ($12,000/yr) deducts $1,000 in July (not $12,000).
    sim_1 = _batch6_sim(
        reform=_AnnualFlowLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_500.0, abs=0.01)
    assert not bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: AR after LTCI abolition (gov.abolitions) or neutralization reform must NOT restore LTCI from stored span.
    from policyengine_core.parameters import Parameter as CoreParameter

    class _AbolishParamLtciR45(Reform):
        def apply(self):
            def _add_ab(params):
                if (
                    "medicaid_ltss_long_term_care_insurance_income"
                    not in params.gov.abolitions.children
                ):
                    params.gov.abolitions.add_child(
                        "medicaid_ltss_long_term_care_insurance_income",
                        CoreParameter(
                            name="gov.abolitions.medicaid_ltss_long_term_care_insurance_income",
                            data={"values": {"0000-01-01": False, "2026-01-01": True}},
                        ),
                    )
                else:
                    params.gov.abolitions.medicaid_ltss_long_term_care_insurance_income.update(
                        start="2026-01-01", value=True
                    )
                return params

            self.modify_parameters(_add_ab)

    sim_2a = _batch6_sim(
        reform=_AbolishParamLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_2a.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_700.0, abs=0.01)
    assert not bool(sim_2a.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    class _AbolishLtciR45(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_long_term_care_insurance_income")

    sim_2 = _batch6_sim(
        reform=_AbolishLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_2.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_700.0, abs=0.01)
    assert not bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #3: With uprating enabled & carry disabled, updating June-start span must NOT raise June from $0 to $700.
    class _UpratingNoCarryLtciR45(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                uprating = "gov.ssa.ssi.benefit_rate.individual"
                label = "Uprating LTCI R45"

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)
            self.auto_carry_over_input_variables = False

    sim_3 = _batch6_sim(
        reform=_UpratingNoCarryLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_600.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 500.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_3.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[0]
    ) == pytest.approx(0.0, abs=0.01)
    sim_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "month:2026-06:2",
        [700.0, 0.0],
    )
    assert float(
        sim_3.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert not bool(sim_3.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])

    # P1 #4: Live annual update accepts B's first explicit input ($12,000 -> $1,000/mo) after B was formula-filled.
    class _Ltci750MonthlyR45(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $750 LTCI R45"

                def formula(person, period, parameters):
                    return np.full(person.count, 750.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_4 = _batch6_sim(
        reform=_Ltci750MonthlyR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 8_400.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_4.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 750.0], abs=0.01)
    sim_4.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [8_400.0, 12_000.0]
    )
    assert list(
        sim_4.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 1_000.0], abs=0.01)

    # P1 #5: Staggered annual inputs (A in 2026, B in 2027) under annual-flow reform must NOT divide A twice.
    sim_5 = _batch6_sim(
        reform=_AnnualFlowLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2027": 6_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_5.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    assert float(
        sim_5.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_600.0, abs=0.01)
    assert bool(sim_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch6_round46_regressions():
    """Verify Batch 6 Round-46 P1 regressions (annual-flow multi-month span +
    unrelated monthly input; AR LTCI past end date; child branch annual LTCI override)."""
    from policyengine_core.holders import set_input_divide_by_period
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Annual-flow reform with A on month:2026-01:2 ($12,000) and B on 2026-02 ($1,200)
    # must NOT rewrite A's span into two $6,000 monthly inputs (July must stay $1,000 -> $2,600 eligible).
    class _AnnualFlowLtciR46(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                quantity_type = QuantityType.FLOW
                set_input = set_input_divide_by_period
                default_value = 0.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_1 = _batch6_sim(
        reform=_AnnualFlowLtciR46,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:2": 12_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-02": 1_200.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_1.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    assert float(
        sim_1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_600.0, abs=0.01)
    assert bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: AR must NOT deduct LTCI after the reformed variable ends (end = "2026-06-30")
    # even when a stored $1,000 span covers Jan-Aug.
    class _EndedLtciR46(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                end = "2026-06-30"
                default_value = 0.0

                def formula(person, period, parameters):
                    return 0.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_2 = _batch6_sim(
        reform=_EndedLtciR46,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-06": 1_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert list(
        sim_2.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == pytest.approx([3_700.0, 3_700.0], abs=0.01)
    assert not any(
        sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    )

    # P1 #3: Child branch accepts annual LTCI override [9600, 12000] without
    # treating inherited parent markers as already assigned on the child.
    class _FormulaLtciR46(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                set_input = set_input_divide_by_period
                default_value = 0.0

                def formula(person, period, parameters):
                    return 750.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_3 = _batch6_sim(
        reform=_FormulaLtciR46,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-01": 700.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    sim_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [8_400.0, 12_000.0]
    )
    child_3 = sim_3.get_branch("child_r46")
    child_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [9_600.0, 12_000.0]
    )
    assert list(
        child_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([800.0, 1_000.0], abs=0.01)
    assert list(
        sim_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 1_000.0], abs=0.01)


def test_batch6_round47_regressions():
    """Verify Batch 6 Round-47 fixes (P1 #1 annual-flow LTCI span + Dec 2025 without Inconsistent input, P1 #2 child-branch formula-filled LTCI marker sync, P1 #3 AR expired LTCI with nonzero default_value, P1 #4 AR covering-span defined_for gate, P2 #1 low-level derived=False cache write excluded via get_stored_input, P2 #2 OK csra_cents preserved alongside unrelated dollar override)."""
    import gc

    from policyengine_core.periods import MONTH, YEAR as PE_YEAR, period as pe_period
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Annual-flow LTCI with month:2026-01:2 ($12k) + Dec 2025 ($1.2k) constructs cleanly.
    class _AnnualFlowLtciR47(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                quantity_type = QuantityType.FLOW
                default_value = 0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_1 = _batch6_sim(
        reform=_AnnualFlowLtciR47,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:2": 12_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2025-12": 1_200.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert (
        sim_1.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
        is not None
    )
    del sim_1
    gc.collect()

    # P1 #2: Unrelated child-branch employment_income update keeps annual LTCI override at [800, 1000].
    class _FormulaLtciR47(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) * 0.01

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_2 = _batch6_sim(
        reform=_FormulaLtciR47,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 10_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-01": 700.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 10_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    child_2 = sim_2.get_branch("child_r47_emp")
    child_2.set_input("employment_income", YEAR, [20_000.0, 20_000.0])
    assert list(
        child_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-01")
    ) == pytest.approx([700.0, 200.0], abs=0.01)
    # R48 P2 #1: Rejected annual LTCI update must leave refreshed branch state intact.
    with pytest.raises(ValueError):
        child_2.set_input(
            "medicaid_ltss_long_term_care_insurance_income",
            YEAR,
            [float("nan"), 12_000.0],
        )
    assert list(
        child_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-01")
    ) == pytest.approx([700.0, 200.0], abs=0.01)
    child_2.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [9_600.0, 12_000.0]
    )
    assert list(
        child_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([800.0, 1_000.0], abs=0.01)
    del child_2, sim_2
    gc.collect()

    # P1 #3: AR LTCI with end="2026-06-30" and default_value=750 deducts $0 in July (not $750).
    class _EndDefaultLtciR47(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                end = "2026-06-30"
                default_value = 750.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_3 = _batch6_sim(
        reform=_EndDefaultLtciR47,
        situation={
            "people": {
                "ar": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["ar"]}},
            "households": {"h": {"members": ["ar"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_3.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_700.0, abs=0.01)
    assert not bool(sim_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_3
    gc.collect()

    # P1 #4: AR covering-span lookup honors defined_for (is_disabled=False -> $0 deduction).
    class _DefinedForLtciR47(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                defined_for = "is_disabled"
                default_value = 0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_4 = _batch6_sim(
        reform=_DefinedForLtciR47,
        situation={
            "people": {
                "ar": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["ar"]}},
            "households": {"h": {"members": ["ar"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_4.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_700.0, abs=0.01)
    assert not bool(sim_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_4
    gc.collect()

    # P2 #1: Low-level put_in_cache(derived=False) excluded from annual LTCI override via get_stored_input.
    sim_5 = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    ltci_h5 = sim_5.get_holder("medicaid_ltss_long_term_care_insurance_income")
    ltci_h5.put_in_cache(
        np.array([975.0, 1_500.0], dtype=np.float32),
        pe_period("2026-02"),
        derived=False,
    )
    sim_5.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [8_400.0, 12_000.0]
    )
    assert list(
        sim_5.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 1_000.0], abs=0.01)
    del sim_5
    gc.collect()

    # P2 #2: OK exact-cent CSRA ($90,000) reports $90,000 alongside unrelated dollar override.
    sim_6 = Simulation(
        situation={
            "people": {
                "ok_cents": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 92_000.0},
                },
                "other_dollar": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra": {PERIOD: 50_000.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ok_cents"]},
                "m2": {"members": ["other_dollar"]},
            },
            "households": {
                "h1": {"members": ["ok_cents"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["other_dollar"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert float(sim_6.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        90_000.0, abs=0.01
    )
    assert bool(sim_6.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    # R48 P2 #2: Live cents update refreshes reported medicaid_ltss_csra (and child branches).
    child_6 = sim_6.get_branch("child_r48_csra")
    child_6.set_input("medicaid_ltss_csra_cents", PERIOD, [9_500_000, -1])
    assert list(child_6.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [95_000.0, 50_000.0], abs=0.01
    )
    assert list(sim_6.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [90_000.0, 50_000.0], abs=0.01
    )
    sim_6.set_input("medicaid_ltss_csra_cents", PERIOD, [9_500_000, -1])
    assert list(sim_6.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [95_000.0, 50_000.0], abs=0.01
    )
    assert bool(sim_6.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    # R49 P2 #2a: Clearing cents award to -1 restores statutory $32,532 (not $0) alongside unrelated dollar override.
    sim_6.set_input("medicaid_ltss_csra_cents", PERIOD, [-1, -1])
    assert list(sim_6.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_532.0, 50_000.0], abs=0.01
    )
    del child_6, sim_6
    gc.collect()

    # R49 P2 #1: Annual LTCI set_input accepts valid Core string expression "8400 / 2" -> $350/mo.
    sim_r49_expr = Simulation(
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
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "CO"}}},
        },
    )
    sim_r49_expr.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, "8400 / 2"
    )
    assert float(
        sim_r49_expr.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-01"
        )[0]
    ) == pytest.approx(350.0, abs=0.01)
    del sim_r49_expr
    gc.collect()

    # R49 P2 #2b: defined_for reform excludes ok_cents ($0, not $90,000) even alongside unrelated dollar override.
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import MONTH as PE_MONTH, Person

    class _CsraDefinedForR49(Reform):
        def apply(self):
            class r49_csra_allow(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "R49 CSRA defined_for mask"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 80

            class medicaid_ltss_csra(Variable):
                defined_for = "r49_csra_allow"

            if "r49_csra_allow" not in self.variables:
                self.add_variable(r49_csra_allow)
            self.update_variable(medicaid_ltss_csra)

    sim_r49_df = _batch6_sim(
        reform=_CsraDefinedForR49,
        situation={
            "people": {
                "ok_excluded": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                },
                "other_dollar": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra": {PERIOD: 50_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ok_excluded"]},
                "m2": {"members": ["other_dollar"]},
            },
            "households": {
                "h1": {"members": ["ok_excluded"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["other_dollar"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(sim_r49_df.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 50_000.0], abs=0.01
    )
    del sim_r49_df
    gc.collect()

    # R50 P2 #1: Annual LTCI set_input supports Core numexpr expressions ("70 ** 2 - 700")
    # on synthetic-month paths, and a rejected NaN write never mutates _inputs_set,
    # _input_epoch, or macro_cache_read on a refresh-only child branch.
    sim_r50_expr = Simulation(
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
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "CO"}}},
        },
    )
    sim_r50_expr.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        pe_period(PERIOD), [0.0], branch_name="default"
    )
    sim_r50_expr.get_holder("medicaid_ltss_ltci_explicit_input_marker").set_input(
        pe_period(PERIOD), [False], branch_name="default"
    )
    sim_r50_expr.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, "70 ** 2 - 700"
    )
    assert float(
        sim_r50_expr.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-01"
        )[0]
    ) == pytest.approx(350.0, abs=0.01)
    # Refresh-only child branch: rejected NaN must leave _inputs_set, _input_epoch,
    # and macro_cache_read completely untouched.
    sim_r50_nan = Simulation(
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
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        },
    )
    child_nan = sim_r50_nan.get_branch("child_r50_nan")
    child_nan.set_input(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD, [400.0]
    )
    ltci_h_nan = child_nan.get_holder("medicaid_ltss_long_term_care_insurance_income")
    ltci_h_nan._ltss_formula_refresh_only = {(child_nan.branch_name, pe_period(PERIOD))}
    child_nan.macro_cache_read = True
    pre_inputs_set = getattr(child_nan, "_inputs_set", None)
    pre_epoch = getattr(child_nan, "_input_epoch", None)
    with pytest.raises(ValueError):
        child_nan.set_input(
            "medicaid_ltss_long_term_care_insurance_income", YEAR, [float("nan")]
        )
    assert getattr(child_nan, "_inputs_set", None) == pre_inputs_set
    assert getattr(child_nan, "_input_epoch", None) == pre_epoch
    assert child_nan.macro_cache_read is True
    del child_nan, sim_r50_nan, sim_r50_expr
    gc.collect()

    # R50 P2 #2: Mixed CSRA reporting matches solo Core under (a) defined_for excluding
    # all non-override rows (formula must not run), (b) variadic *args formula
    # (co_argcount == 2 -> 2 args, returning 123), and (c) adds reform (returning 43210).
    class _CsraR50DefinedForSkip(Reform):
        def apply(self):
            class r50_allow_none(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "R50 defined_for skip"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 90

            class medicaid_ltss_csra(Variable):
                defined_for = "r50_allow_none"

                def formula_2026_01_01(person, period, parameters):
                    raise RuntimeError("must not run when non-override rows excluded")

            if "r50_allow_none" not in self.variables:
                self.add_variable(r50_allow_none)
            self.update_variable(medicaid_ltss_csra)

    class _CsraR50Variadic(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_01_01(person, period, *args):
                    return 123.0 if len(args) == 0 else 456.0

            self.update_variable(medicaid_ltss_csra)

    class _CsraR50Adds(Reform):
        def apply(self):
            class r50_csra_addend(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "R50 CSRA addend"

                def formula(person, period, parameters):
                    return 43_210.0

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "CSRA adds reform"
                adds = ["r50_csra_addend"]

            if "r50_csra_addend" not in self.variables:
                self.add_variable(r50_csra_addend)
            self.replace_variable(medicaid_ltss_csra)

    _r50_mixed_sit = {
        "people": {
            "ok_non_override": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
            },
            "other_dollar": {
                "age": {YEAR: 95},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_csra": {PERIOD: 50_000.0},
            },
        },
        "marital_units": {
            "m1": {"members": ["ok_non_override"]},
            "m2": {"members": ["other_dollar"]},
        },
        "households": {
            "h1": {"members": ["ok_non_override"], "state_code": {YEAR: "OK"}},
            "h2": {"members": ["other_dollar"], "state_code": {YEAR: "OK"}},
        },
    }
    sim_r50_df = _batch6_sim(reform=_CsraR50DefinedForSkip, situation=_r50_mixed_sit)
    assert list(sim_r50_df.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 50_000.0], abs=0.01
    )
    # Round-52 P2 #1a: CSRA resource eligibility must not invoke formula when
    # all non-overridden rows are excluded by defined_for.
    assert list(
        sim_r50_df.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
    ) == [True, True]
    sim_r50_var = _batch6_sim(reform=_CsraR50Variadic, situation=_r50_mixed_sit)
    assert list(sim_r50_var.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [123.0, 50_000.0], abs=0.01
    )
    sim_r50_adds = _batch6_sim(reform=_CsraR50Adds, situation=_r50_mixed_sit)
    assert list(sim_r50_adds.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [43_210.0, 50_000.0], abs=0.01
    )
    del sim_r50_df, sim_r50_var, sim_r50_adds
    gc.collect()

    # Round-52 P2 #1b: AR countable income must not invoke LTCI formula when
    # all non-overridden rows are excluded by defined_for.
    class _LtciR52DefinedForSkip(Reform):
        def apply(self):
            class is_over_80_ltci_r52(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Over 80 LTCI R52 helper"
                default_value = False

                def formula(person, period, parameters):
                    return person("age", period.this_year) > 80

            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Medicaid LTSS LTCI income (R52 defined_for test)"
                defined_for = "is_over_80_ltci_r52"
                default_value = 0

                def formula(person, period, parameters):
                    raise RuntimeError("LTCI formula must not run when excluded")

            if "is_over_80_ltci_r52" not in self.variables:
                self.add_variable(is_over_80_ltci_r52)
            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r52_ar_df = _batch6_sim(
        reform=_LtciR52DefinedForSkip,
        situation={
            "people": {
                "ar_excl": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "ar_ov": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 400.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ar_excl"]},
                "m2": {"members": ["ar_ov"]},
            },
            "households": {
                "h1": {"members": ["ar_excl"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["ar_ov"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert list(
        sim_r52_ar_df.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([0.0, 400.0], abs=0.01)
    assert list(
        sim_r52_ar_df.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == pytest.approx([2_000.0, 0.0], abs=0.01)
    del sim_r52_ar_df
    gc.collect()

    # Round-52 P2 #2: Formula-free CSRA reporting preserves Jan $200 carry-forward
    # in Feb and Mar when another applicant supplies a Feb $50,000 override, and
    # does not reintroduce medicaid_ltss_csra_cents.
    class _CsraR52FormulaFree(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Medicaid LTSS CSRA (R52 formula-free test)"
                default_value = 0

            self.replace_variable(medicaid_ltss_csra)

    sim_r52_ff = _batch6_sim(
        reform=_CsraR52FormulaFree,
        situation={
            "people": {
                "jan_200": {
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
                    "medicaid_ltss_csra": {"2026-01": 200.0},
                    "medicaid_ltss_csra_cents": {"2026-02": 99_999},
                },
                "feb_50k": {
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
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["jan_200"]},
                "m2": {"members": ["feb_50k"]},
            },
            "households": {
                "h1": {"members": ["jan_200"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["feb_50k"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(sim_r52_ff.calculate("medicaid_ltss_csra", "2026-02")) == pytest.approx(
        [200.0, 50_000.0], abs=0.01
    )
    assert list(sim_r52_ff.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [200.0, 50_000.0], abs=0.01
    )
    del sim_r52_ff
    gc.collect()

    # Round-52 P2 #3: Sparse LTCI filling delegates variadic formula(person, period, *args)
    # to Core _run_formula (passing 2 args, not parameters).
    class _LtciR52Variadic(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Medicaid LTSS LTCI income (R52 variadic test)"
                default_value = 0

                def formula(person, period, *args):
                    return np.full(
                        person.count,
                        750.0 if len(args) == 0 else 0.0,
                        dtype=np.float32,
                    )

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r52_var = _batch6_sim(
        reform=_LtciR52Variadic,
        situation={
            "people": {
                "co_omitted": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "co_explicit": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 700.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["co_omitted"]},
                "m2": {"members": ["co_explicit"]},
            },
            "households": {
                "h1": {"members": ["co_omitted"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["co_explicit"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_r52_var.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([750.0, 700.0], abs=0.01)
    del sim_r52_var
    gc.collect()

    # Round-52 P2 #4: Ignored annual LTCI write on neutralized or expired variable
    # leaves explicit marker, _inputs_set, and macro_cache_read untouched on child branch.
    class _LtciR52Neutralized(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_long_term_care_insurance_income")

    sim_r52_neut = _batch6_sim(
        reform=_LtciR52Neutralized,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        },
    )
    ch_r52_neut = sim_r52_neut.get_branch("ch_r52_neut")
    in_set_before = getattr(ch_r52_neut, "_inputs_set", 0)
    mc_before = getattr(ch_r52_neut, "macro_cache_read", True)
    ch_r52_neut.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [1_200.0]
    )
    assert getattr(ch_r52_neut, "_inputs_set", 0) == in_set_before
    assert getattr(ch_r52_neut, "macro_cache_read", True) == mc_before
    mk_h_neut = ch_r52_neut.get_holder("medicaid_ltss_ltci_explicit_input_marker")
    assert len(mk_h_neut.get_input_periods(branch_name="ch_r52_neut")) == 0
    del ch_r52_neut, sim_r52_neut
    gc.collect()

    # Round-53 P2 #1, #2, #3: Formula-free CSRA carry-forward respects defined_for,
    # Core uprating & raw annual inputs, and updates holder cache (get_array == calculate).
    from policyengine_us.model_api import USD

    class _CsraR53UprateAndDefFor(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            if "r53_csra_idx" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r53_csra_idx",
                    Parameter(
                        "gov.r53_csra_idx",
                        data={
                            "values": {
                                "2026-01-01": 1.0,
                                "2026-02-01": 1.5,
                                "2026-03-01": 2.0,
                            }
                        },
                    ),
                )

            class r53_csra_elig(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R53 CSRA defined_for"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 80

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                uprating = "gov.r53_csra_idx"
                defined_for = "r53_csra_elig"
                label = "R53 formula-free uprated CSRA"

            if "r53_csra_elig" not in self.variables:
                self.add_variable(r53_csra_elig)
            self.replace_variable(medicaid_ltss_csra)

    sim_r53_csra = _batch6_sim(
        reform=_CsraR53UprateAndDefFor,
        situation={
            "people": {
                "p_jan_excl": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_csra": {"2026-01": 90_000.0},
                    "medicaid_ltss_csra_cents": {"2026-02": 12_345},
                },
                "p_feb_incl": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_jan_excl"]},
                "m2": {"members": ["p_feb_incl"]},
            },
            "households": {
                "h1": {"members": ["p_jan_excl"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p_feb_incl"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    mar_c = sim_r53_csra.calculate("medicaid_ltss_csra", "2026-03")
    # Row 0 excluded by defined_for (age 75 < 80 -> 0); row 1 uprated 50k * (2.0/1.5) = 66666.67.
    assert list(mar_c) == pytest.approx([0.0, 66_666.67], abs=0.05)
    # Holder cache matches calculate (P2 #3).
    assert list(
        sim_r53_csra.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([0.0, 66_666.67], abs=0.05)
    del sim_r53_csra
    gc.collect()

    # Round-53 P2 #2: Uprating without defined_for exclusion gives [180000, 66666.67]
    # and raw annual input carries for omitted row.
    class _CsraR53UprateOnly(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            if "r53_csra_idx2" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r53_csra_idx2",
                    Parameter(
                        "gov.r53_csra_idx2",
                        data={
                            "values": {
                                "2026-01-01": 1.0,
                                "2026-02-01": 1.5,
                                "2026-03-01": 2.0,
                            }
                        },
                    ),
                )

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                uprating = "gov.r53_csra_idx2"
                label = "R53 uprated CSRA"

            self.replace_variable(medicaid_ltss_csra)

    sim_r53_up = _batch6_sim(
        reform=_CsraR53UprateOnly,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "medicaid_ltss_csra": {"2026-01": 90_000.0},
                    "medicaid_ltss_csra_cents": {"2026-02": 12_345},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(sim_r53_up.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [180_000.0, 66_666.671875], abs=1e-4
    )
    del sim_r53_up
    gc.collect()

    class _CsraR53NoFormula(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                set_input = None
                label = "R53 formula-free CSRA"

            self.replace_variable(medicaid_ltss_csra)

    sim_r53_ann = _batch6_sim(
        reform=_CsraR53NoFormula,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "medicaid_ltss_csra": {YEAR: 90_000.0},
                    "medicaid_ltss_csra_cents": {"2026-02": 12_345},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(
        sim_r53_ann.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([90_000.0, 50_000.0], abs=0.05)
    del sim_r53_ann
    gc.collect()

    # Round-53 P2 #4: Sparse annual LTCI write with midyear expiration (end="2026-04-30")
    # preserves exact $1,200 annual allocation for both sparse and omitted rows.
    class _LtciR53MidyearEnd(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                end = "2026-04-30"

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r53_end = _batch6_sim(
        reform=_LtciR53MidyearEnd,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-02": 200.0},
                },
                "p2": {
                    "age": {YEAR: 75},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    sim_r53_end.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [1_200.0, 1_200.0]
    )
    ltci_end_in_ps = {
        str(p)
        for p in sim_r53_end.get_holder(
            "medicaid_ltss_long_term_care_insurance_income"
        ).get_input_periods()
    }
    assert {f"2026-{m:02d}" for m in range(1, 13)}.issubset(ltci_end_in_ps)
    assert list(
        sim_r53_end.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([1_200.0, 1_200.0], abs=0.05)
    del sim_r53_end
    gc.collect()

    # Round-54/55 P1 #4 & P2 #1 (Python API / formula-free CSRA reform):
    # (a) Unreformed & formula-free mixed-period CSRA override collision:
    #     p1 annual 2026 $90k + p2 Jan 2026-01 $50k -> in Feb 2026-02, p1 keeps
    #     $90k and passes $50k combined resources; p2 runs statutory formula
    #     (unreformed) or carries $50k (formula-free).
    # (b) Formula-free 2025 ($90k) + 2026 ($50k) + Feb 2026 ($70k) -> March
    #     2026-03 returns [90000, 50000, 70000] across calculate, get_array,
    #     AND medicaid_ltss_csra_resource_eligible.
    sim_r55_mix_unref = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-02": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True
                    },
                    "medicaid_ltss_csra": {YEAR: 90_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-02": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-02": 48_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-02": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True
                    },
                    "medicaid_ltss_csra": {"2026-01": 50_000.0},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-02": 200_000.0
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-02": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-02": 90_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_r55_mix_unref.calculate("medicaid_ltss_csra", "2026-02")
    ) == pytest.approx([90_000.0, 100_000.0], abs=0.01)
    assert [
        bool(x)
        for x in sim_r55_mix_unref.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-02"
        )
    ] == [True, True]
    del sim_r55_mix_unref

    sim_r55_mix_nf = _batch6_sim(
        reform=_CsraR53NoFormula,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 84, YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_csra": {2025: 90_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-03": 48_000.0
                    },
                },
                "p2": {
                    "age": {2025: 84, YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_csra": {YEAR: 50_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-03": 48_000.0
                    },
                },
                "p3": {
                    "age": {2025: 84, YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_csra": {"2026-02": 70_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-03": 68_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
                "m3": {"members": ["p3"]},
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {2025: "OK", YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {2025: "OK", YEAR: "OK"}},
                "h3": {"members": ["p3"], "state_code": {2025: "OK", YEAR: "OK"}},
            },
        },
    )
    assert list(
        sim_r55_mix_nf.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([90_000.0, 50_000.0, 70_000.0], abs=0.01)
    assert list(
        sim_r55_mix_nf.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([90_000.0, 50_000.0, 70_000.0], abs=0.01)
    assert [
        bool(x)
        for x in sim_r55_mix_nf.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-03"
        )
    ] == [True, True, True]
    del sim_r55_mix_nf

    # R56 P1 #2b: Runtime set_input("current_pregnancy_month", "2026-07", [0])
    # overrides annual is_pregnant=True even with no pregnancy-month key in situation.
    sim_r56_preg_rt = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 30},
                    "is_pregnant": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert bool(
        sim_r56_preg_rt.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-07"
        )[0]
    )
    sim_r56_preg_rt.set_input("current_pregnancy_month", "2026-07", [0])
    assert not bool(
        sim_r56_preg_rt.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-07"
        )[0]
    )

    # R56 P1 #3: Scalar CSRA with annual default_input_period, annual CSRA axis,
    # and key-order invariance for overlapping annual + 2-month keys.
    sit_r56_scalar = {
        "people": {
            "p1": {
                "age": 85,
                "is_ssi_aged_blind_disabled": True,
                "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                "medicaid_ltss_has_community_spouse": {"2026-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {"2026-02": True},
                "medicaid_ltss_csra": 90_000.0,
                "medicaid_ltss_individual_countable_resources": {"2026-02": 2_000.0},
                "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                    "2026-02": 88_000.0
                },
            },
            "p2": {
                "age": 85,
                "is_ssi_aged_blind_disabled": True,
                "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                "medicaid_ltss_has_community_spouse": {"2026-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {"2026-02": True},
                "medicaid_ltss_csra": {"2026-01": 50_000.0},
                "medicaid_ltss_individual_countable_resources": {"2026-02": 2_000.0},
                "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                    "2026-02": 48_000.0
                },
            },
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": "OK"},
            "h2": {"members": ["p2"], "state_code": "OK"},
        },
    }
    for ref_s in (None, _CsraR53NoFormula):
        sim_r56_sc = _batch6_sim(
            reform=ref_s, situation=sit_r56_scalar, default_input_period=YEAR
        )
        assert float(
            sim_r56_sc.calculate("medicaid_ltss_csra", "2026-02")[0]
        ) == pytest.approx(90_000.0, abs=0.01)
        assert bool(
            sim_r56_sc.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
        )
        del sim_r56_sc
        gc.collect()

    # R57 P1 #3a: Multi-person runtime set_input("current_pregnancy_month", "2026-07", [9, 0])
    # clears the second KY applicant even when an initial July input existed.
    sim_r57_preg2 = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 30},
                    "is_pregnant": {YEAR: True},
                    "current_pregnancy_month": {"2026-07": 9},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
                "p2": {
                    "age": {YEAR: 30},
                    "is_pregnant": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    sim_r57_preg2.set_input("current_pregnancy_month", "2026-07", [9, 0])
    assert list(
        sim_r57_preg2.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED"]
    del sim_r57_preg2

    # R57 P1 #3b: Unrelated earnings axis must NOT disqualify OK applicant turning 65.
    sim_r57_ax_age = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 64},
                    "monthly_age": {"2026-07": 65},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
                "p2": {
                    "age": {YEAR: 64},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "period": YEAR,
                        "index": 0,
                        "min": 0,
                        "max": 1_000,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r57_ax_age.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    del sim_r57_ax_age

    # R57 P2 #1: Resolved CSRA get_array cache must be simulation-local (no cross-clone leak).
    sim_r57_orig = _batch6_sim(
        reform=_CsraR53NoFormula,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-01": 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    sim_r57_clone = sim_r57_orig.clone()
    sim_r57_orig.set_input("medicaid_ltss_csra", "2026-01", [0.0, 200.0])
    sim_r57_clone.set_input("medicaid_ltss_csra", "2026-01", [0.0, 300.0])
    assert list(
        sim_r57_orig.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 200.0], abs=0.01)
    assert list(
        sim_r57_clone.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 300.0], abs=0.01)
    assert list(
        sim_r57_orig.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 200.0], abs=0.01)
    assert list(
        sim_r57_clone.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 300.0], abs=0.01)
    del sim_r57_orig, sim_r57_clone

    # R58 P1 #1: Annual CSRA axis must NOT overwrite a narrower fixed February
    # award on the same person, and two parallel CSRA axes (annual vs 2-month)
    # on the same person must be order-independent (narrower 2-month wins Feb).
    sim_r58_fix_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "2026",
                        "min": 80_000,
                        "max": 100_000,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r58_fix_ax.calculate("medicaid_ltss_csra", "2026-02")
    ) == pytest.approx([50_000.0, 50_000.0], abs=0.01)
    assert list(
        sim_r58_fix_ax.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([80_000.0, 100_000.0], abs=0.01)
    del sim_r58_fix_ax

    _ax_ann = {
        "name": "medicaid_ltss_csra",
        "period": "2026",
        "min": 80_000,
        "max": 100_000,
        "count": 2,
    }
    _ax_2m = {
        "name": "medicaid_ltss_csra",
        "period": "month:2026-01:2",
        "min": 40_000,
        "max": 60_000,
        "count": 2,
    }
    for _ax_pair in ([_ax_ann, _ax_2m], [_ax_2m, _ax_ann]):
        sim_r58_par = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 85},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
                "axes": [_ax_pair],
            }
        )
        assert list(
            sim_r58_par.calculate("medicaid_ltss_csra", "2026-02")
        ) == pytest.approx([40_000.0, 60_000.0], abs=0.01)
        assert list(
            sim_r58_par.calculate("medicaid_ltss_csra", "2026-03")
        ) == pytest.approx([80_000.0, 100_000.0], abs=0.01)
        del sim_r58_par

    # R58 P1 #2: Index-scoped pregnancy / ABD axes must NOT disqualify untargeted
    # applicants in the same simulation.
    sim_r58_preg_ax = Simulation(
        situation={
            "people": {
                "p_swept": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                },
                "p_other": {
                    "age": {YEAR: 30},
                    "is_pregnant": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_swept"]},
                "m2": {"members": ["p_other"]},
            },
            "households": {
                "h1": {"members": ["p_swept"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["p_other"], "state_code": {YEAR: "KY"}},
            },
            "axes": [
                [
                    {
                        "name": "current_pregnancy_month",
                        "period": "2026-07",
                        "index": 0,
                        "min": 0,
                        "max": 9,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r58_preg_ax.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r58_preg_ax

    sim_r58_abd_ax = Simulation(
        situation={
            "people": {
                "p_turns65": {
                    "age": {YEAR: 64},
                    "monthly_age": {"2026-07": 65},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                },
                "p_swept_abd": {
                    "age": {YEAR: 45},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_turns65"]},
                "m2": {"members": ["p_swept_abd"]},
            },
            "households": {
                "h1": {"members": ["p_turns65"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p_swept_abd"], "state_code": {YEAR: "OK"}},
            },
            "axes": [
                [
                    {
                        "name": "is_ssi_aged_blind_disabled",
                        "period": "2026",
                        "index": 1,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r58_abd_ax.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r58_abd_ax

    # R58 P2 #1: Warmed clone keeps isolated CSRA resolved cache (clone-only
    # writes/deletes never corrupt original), and direct holder writes on a
    # warmed original invalidate both calculate() and get_array().
    sim_r58_warm = _batch6_sim(
        reform=_CsraR53NoFormula,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-01": 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(
        sim_r58_warm.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 100.0], abs=0.01)
    sim_r58_wclone = sim_r58_warm.clone()
    assert list(
        sim_r58_wclone.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 100.0], abs=0.01)
    sim_r58_wclone.get_holder("medicaid_ltss_csra").set_input(
        "2026-01", np.array([0.0, 300.0], dtype=np.float32)
    )
    assert list(
        sim_r58_warm.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 100.0], abs=0.01)
    assert list(
        sim_r58_wclone.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 300.0], abs=0.01)
    assert list(
        sim_r58_wclone.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 300.0], abs=0.01)
    sim_r58_warm.get_holder("medicaid_ltss_csra").set_input(
        "2026-01", np.array([0.0, 250.0], dtype=np.float32)
    )
    assert list(
        sim_r58_warm.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 250.0], abs=0.01)
    assert list(
        sim_r58_warm.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 250.0], abs=0.01)

    # Round-59 P1 #1: Fully shadowed CSRA axis preserves count without IndexError.
    sim_r59_shad = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {
                        "2026-01": 45_000.0,
                        "2026-02": 50_000.0,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "OK"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "count": 2,
                        "min": 10_000.0,
                        "max": 90_000.0,
                        "period": "month:2026-01:2",
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r59_shad.calculate("medicaid_ltss_csra", "2026-01")
    ) == pytest.approx([45_000.0, 45_000.0], abs=0.01)
    assert list(
        sim_r59_shad.calculate("medicaid_ltss_csra", "2026-02")
    ) == pytest.approx([50_000.0, 50_000.0], abs=0.01)
    del sim_r59_shad

    # Round-59 P2 #2 (get_array BEFORE calculate after direct Jan write),
    # P1 #2 (direct March write overrides sparse mask), P2 #1 (clone after
    # cents override never revives stale cache), and positional delete_arrays(p, bn).
    sim_r58_warm.get_holder("medicaid_ltss_csra").set_input(
        "2026-01", np.array([0.0, 275.0], dtype=np.float32)
    )
    assert list(
        sim_r58_warm.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 275.0], abs=0.01)
    assert list(
        sim_r58_warm.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 275.0], abs=0.01)
    # P2 #1: Change a formula-backed CSRA input and immediately clone -> clone's
    # first get_array and calculate must both see fresh $80,000 (not stale $100,000).
    sim_r59_f = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(sim_r59_f.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 100_000.0], abs=0.01
    )
    sim_r59_f.set_input(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
        "2026-03",
        [-1, 16_000_000],
    )
    sim_r59_fcl = sim_r59_f.clone()
    assert list(
        sim_r59_fcl.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 80_000.0], abs=0.01)
    assert list(
        sim_r59_fcl.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 80_000.0], abs=0.01)
    del sim_r59_f, sim_r59_fcl
    sim_r59_cl = sim_r58_warm.clone()
    # P1 #2: Direct March holder write overrides sparse explicit mask -> [50000, 350] on both APIs.
    sim_r59_cl.get_holder("medicaid_ltss_csra").set_input(
        "2026-03", np.array([50_000.0, 350.0], dtype=np.float32)
    )
    assert list(sim_r59_cl.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 350.0], abs=0.01
    )
    assert list(
        sim_r59_cl.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 350.0], abs=0.01)
    # P2 #2 positional delete_arrays(period, branch_name)
    br_r59 = sim_r59_cl.get_branch("br_r59")
    br_r59.get_holder("medicaid_ltss_csra").set_input(
        "2026-03", np.array([50_000.0, 400.0], dtype=np.float32), branch_name="br_r59"
    )
    assert list(br_r59.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 400.0], abs=0.01
    )
    br_r59.get_holder("medicaid_ltss_csra").delete_arrays("2026-03", "br_r59")
    assert list(br_r59.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 350.0], abs=0.01
    )

    del sim_r56_preg_rt, sim_r58_warm, sim_r58_wclone, sim_r59_cl, br_r59

    # --- Batch 6 Round-60 regressions (2 P1 + 4 P2) ---
    # P1 #1a: Shadowed CSRA 2nd axis dimension must NOT overwrite winning 1st-dim Jan sweep.
    sim_r60_ax = Simulation(
        situation={
            "people": {
                "p1": {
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
                }
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "2026-01",
                        "min": 45_000,
                        "max": 46_000,
                        "count": 2,
                    },
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "2026-02",
                        "min": 50_000,
                        "max": 51_000,
                        "count": 2,
                    },
                ],
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "month:2026-01:2",
                        "min": 60_000,
                        "max": 70_000,
                        "count": 2,
                    }
                ],
            ],
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert list(sim_r60_ax.calculate("medicaid_ltss_csra", "2026-01")) == pytest.approx(
        [45_000.0, 46_000.0, 45_000.0, 46_000.0], abs=0.01
    )
    assert list(sim_r60_ax.calculate("medicaid_ltss_csra", "2026-02")) == pytest.approx(
        [50_000.0, 51_000.0, 50_000.0, 51_000.0], abs=0.01
    )
    # P1 #1b: Shadowed CSRA axis must NOT zero a valid Core expression "45000 + 1".
    sim_r60_expr = Simulation(
        situation={
            "people": {
                "p1": {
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
                    "medicaid_ltss_csra": {
                        "2026-01": "45000 + 1",
                        "2026-02": 50_000,
                    },
                }
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "month:2026-01:2",
                        "min": 60_000,
                        "max": 70_000,
                        "count": 2,
                    }
                ]
            ],
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert list(
        sim_r60_expr.calculate("medicaid_ltss_csra", "2026-01")
    ) == pytest.approx([45_001.0, 45_001.0], abs=0.01)
    del sim_r60_ax, sim_r60_expr

    # P1 #2: KY shared-room guard honors explicit medicaid_category=SENIOR_OR_DISABLED.
    sim_r60_ky = Simulation(
        situation={
            "people": {
                "sp1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 1_500},
                },
                "sp2": {
                    "age": {YEAR: 60},
                    "medicaid_category": {YEAR: "SENIOR_OR_DISABLED"},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 1_500},
                },
            },
            "marital_units": {
                "m1": {
                    "members": ["sp1", "sp2"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        "2026-07": True
                    },
                    "ky_medicaid_ltss_spouses_share_same_room": {"2026-07": True},
                }
            },
            "households": {
                "h1": {"members": ["sp1", "sp2"], "state_code": {YEAR: "KY"}}
            },
        }
    )
    assert list(
        sim_r60_ky.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    del sim_r60_ky

    # P2 #1: Deleting cents snapshot override invalidates CSRA resolved cache for clones.
    sim_r60_del = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_r60_del.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 100_000.0], abs=0.01)
    sim_r60_del.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).delete_arrays("2026-03")
    cl_r60_del = sim_r60_del.clone()
    assert list(
        cl_r60_del.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 80_000.0], abs=0.01)
    assert list(cl_r60_del.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 80_000.0], abs=0.01
    )
    del sim_r60_del, cl_r60_del

    # P2 #2: Ignored write to neutralized medicaid_ltss_csra must NOT create marker or bump _inputs_set.
    class _NeutCsraR60(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_csra")

    sim_r60_neut = _batch6_sim(
        reform=_NeutCsraR60,
        situation={
            "people": {"p1": {"age": {YEAR: 75}}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "OK"}}},
        },
    )
    pre_ins = getattr(sim_r60_neut, "_inputs_set", 0)
    sim_r60_neut.get_holder("medicaid_ltss_csra").set_input("2026-03", [50_000.0])
    assert getattr(sim_r60_neut, "_inputs_set", 0) == pre_ins
    assert (
        sim_r60_neut.get_holder("medicaid_ltss_csra_explicit_input_marker").get_array(
            "2026-03"
        )
        is None
    )
    del sim_r60_neut

    # P2 #3: Sparse variable-map and situation loading order ([True, False] before
    # or after dollar input) preserves [50000, 100000] without overwriting marker.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem

    tbs_r60_ord = CountryTaxBenefitSystem()
    for _ord_mode in ("marker_first", "csra_first"):
        vmap_r60 = {
            "person_id": {YEAR: np.array([0, 1])},
            "person_household_id": {YEAR: np.array([0, 1])},
            "person_marital_unit_id": {YEAR: np.array([0, 1])},
            "person_tax_unit_id": {YEAR: np.array([0, 1])},
            "person_spm_unit_id": {YEAR: np.array([0, 1])},
            "person_family_id": {YEAR: np.array([0, 1])},
            "household_id": {YEAR: np.array([0, 1])},
            "marital_unit_id": {YEAR: np.array([0, 1])},
            "tax_unit_id": {YEAR: np.array([0, 1])},
            "spm_unit_id": {YEAR: np.array([0, 1])},
            "family_id": {YEAR: np.array([0, 1])},
            "state_code": {YEAR: np.array(["OK", "OK"])},
            "age": {YEAR: np.array([75, 75])},
            "is_ssi_aged_blind_disabled": {YEAR: np.array([True, True])},
            "medicaid_ltss_setting": {
                "2026-03": np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
            },
            "medicaid_ltss_waiver": {"2026-03": np.array(["NONE", "NONE"])},
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-03": np.array([1, 1])
            },
            "medicaid_ltss_has_community_spouse": {"2026-03": np.array([True, True])},
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                "2026-03": np.array([0.0, 200_000.0])
            },
        }
        if _ord_mode == "marker_first":
            vmap_r60["medicaid_ltss_csra_explicit_input_marker"] = {
                "2026-03": np.array([True, False])
            }
            vmap_r60["medicaid_ltss_csra"] = {"2026-03": np.array([50_000.0, 0.0])}
        else:
            vmap_r60["medicaid_ltss_csra"] = {"2026-03": np.array([50_000.0, 0.0])}
            vmap_r60["medicaid_ltss_csra_explicit_input_marker"] = {
                "2026-03": np.array([True, False])
            }
        sim_vmap_r60 = SimulationBuilder().build_from_variables(tbs_r60_ord, vmap_r60)
        assert list(
            sim_vmap_r60.calculate("medicaid_ltss_csra", "2026-03")
        ) == pytest.approx([50_000.0, 100_000.0], abs=0.01)
        del sim_vmap_r60
    del tbs_r60_ord
    sim_r60_ord = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_csra_explicit_input_marker": {"2026-03": True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_csra_explicit_input_marker": {"2026-03": False},
                    "medicaid_ltss_csra": {"2026-03": 0.0},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 200_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_r60_ord.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 100_000.0], abs=0.01)
    del sim_r60_ord, SimulationBuilder

    # P2 #4: Direct Holder.set_input on current_pregnancy_month & is_ssi_aged_blind_disabled
    # updates qualification masks identically to Simulation.set_input.
    sim_r60_dir = Simulation(
        situation={
            "people": {
                "ky1": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "current_pregnancy_month": {"2026-07": 0},
                },
                "ky2": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
                "ok1": {
                    "monthly_age": {"2026-07": 65},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["ky1"]},
                "m2": {"members": ["ky2"]},
                "m3": {"members": ["ok1"]},
            },
            "households": {
                "h1": {"members": ["ky1", "ky2"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["ok1"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_r60_dir.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED", "SPECIAL_INCOME"]
    sim_r60_dir.get_holder("current_pregnancy_month").set_input(
        "2026-07", np.array([0, 8, 0], dtype=np.int32)
    )
    sim_r60_dir.get_holder("is_ssi_aged_blind_disabled").set_input(
        YEAR, np.array([False, False, False], dtype=bool)
    )
    assert list(
        sim_r60_dir.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    del sim_r60_dir

    # Round-61/62 regressions (P1 + 6 P2s):
    # P1 & R62 P2 #6: KY ongoing shared-room couple with BOTH marital-unit flags
    # explicitly true: 1 ABD + 1 non-ABD pregnant with medicaid_category=MEDICALLY_NEEDY
    # returns [SPECIAL_INCOME, SPECIAL_INCOME]; both-ABD control returns [UNMODELED, UNMODELED].
    sim_r61_ky_mn = Simulation(
        situation={
            "people": {
                "s1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": False
                    },
                },
                "s2": {
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "is_pregnant": {YEAR: True},
                    "medicaid_category": {YEAR: "MEDICALLY_NEEDY"},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": False
                    },
                },
                "c1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": False
                    },
                },
                "c2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": False
                    },
                },
            },
            "marital_units": {
                "m0": {
                    "members": ["s1", "s2"],
                    "ky_medicaid_ltss_spouses_share_same_room": {"2026-03": True},
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        "2026-03": True
                    },
                },
                "m_ctrl": {
                    "members": ["c1", "c2"],
                    "ky_medicaid_ltss_spouses_share_same_room": {"2026-03": True},
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        "2026-03": True
                    },
                },
            },
            "households": {
                "h0": {
                    "members": ["s1", "s2", "c1", "c2"],
                    "state_code": {YEAR: "KY"},
                }
            },
        }
    )
    assert list(
        sim_r61_ky_mn.calculate(
            "medicaid_ltss_financial_pathway", "2026-03"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME", "UNMODELED", "UNMODELED"]

    # P2 #1: Snapshot cents deletion invalidates warmed CSRA, resource, and composite screens.
    sim_r61_del = Simulation(
        situation={
            "people": {
                "p0": {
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 10_000_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 50_000.0
                    },
                },
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 90_000.0
                    },
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "KY"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert list(
        sim_r61_del.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 100_000.0], abs=0.02)
    assert list(
        sim_r61_del.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")
    ) == [True, True]
    assert list(
        sim_r61_del.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-03"
        )
    ) == [True, True]
    sim_r61_del.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).delete_arrays("2026-03")
    cl_r61_del = sim_r61_del.clone()
    for _s_d in (sim_r61_del, cl_r61_del):
        assert list(_s_d.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
            [50_000.0, 80_000.0], abs=0.02
        )
        assert list(
            _s_d.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")
        ) == [True, False]
        assert list(
            _s_d.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-03")
        ) == [True, False]

    # P2 #2: Core-built SimulationBuilder + reused simulation variable-map load
    from policyengine_core.simulations.simulation_builder import (
        SimulationBuilder as _SB61,
    )

    _tbs61 = sim_r61_ky_mn.tax_benefit_system
    _sb61 = _SB61()
    _sb61.set_default_period("2026-07")
    _csim61 = _sb61.build_from_entities(
        _tbs61,
        {
            "people": {
                "ky1": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "current_pregnancy_month": {"2026-07": 0},
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 200_000.0
                    },
                    "medicaid_ltss_csra": {"2026-07": 50_000.0},
                },
                "ky2": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 200_000.0
                    },
                },
                "ok1": {
                    "monthly_age": {"2026-07": 65},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["ky1"]},
                "m2": {"members": ["ky2"]},
                "m3": {"members": ["ok1"]},
            },
            "households": {
                "h1": {"members": ["ky1", "ky2"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["ok1"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(
        _csim61.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()
    ) == ["UNMODELED", "UNMODELED", "SPECIAL_INCOME"]
    _csim61.get_holder("current_pregnancy_month").set_input(
        "2026-07", np.array([0, 8, 0], dtype=np.int32)
    )
    _csim61.get_holder("is_ssi_aged_blind_disabled").set_input(
        YEAR, np.array([False, False, False], dtype=bool)
    )
    assert list(
        _csim61.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    _csim61.get_holder("medicaid_ltss_csra").set_input(
        "2026-07", np.array([50_000.0, 400.0, 0.0], dtype=np.float32)
    )
    assert list(
        _csim61.calculate("medicaid_ltss_csra", "2026-07")[:2]
    ) == pytest.approx([50_000.0, 400.0], abs=0.02)
    _rsb61 = _SB61()
    _rsim61 = _rsb61.build_from_variables(
        _tbs61,
        {
            "person_id": {YEAR: np.array([0, 1])},
            "marital_unit_id": {YEAR: np.array([0, 1])},
            "person_marital_unit_id": {YEAR: np.array([0, 1])},
            "household_id": {YEAR: np.array([0, 1])},
            "person_household_id": {YEAR: np.array([0, 1])},
            "state_code": {YEAR: np.array(["KY", "KY"])},
            "is_ssi_aged_blind_disabled": {YEAR: np.array([True, True])},
            "medicaid_ltss_setting": {
                "2026-03": np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
            },
            "medicaid_ltss_waiver": {"2026-03": np.array(["NONE", "NONE"])},
            "medicaid_ltss_has_community_spouse": {"2026-03": np.array([True, True])},
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                "2026-03": np.array([200_000.0, 200_000.0])
            },
            "medicaid_ltss_csra_explicit_input_marker": {
                "2026-03": np.array([True, False])
            },
            "medicaid_ltss_csra": {"2026-03": np.array([50_000.0, 0.0])},
        },
        simulation=Simulation(
            situation={
                "people": {"x": {"is_ssi_aged_blind_disabled": {YEAR: True}}},
                "marital_units": {"mx": {"members": ["x"]}},
                "households": {"hx": {"members": ["x"], "state_code": {YEAR: "KY"}}},
            }
        ),
    )
    assert list(_rsim61.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 100_000.0], abs=0.02
    )

    # P2 #3 & #4 & #5: scalar/annual False markers, all-False first holder read,
    # and January 1900 VA axis preserved when no CSRA sentinel was inserted.
    for _m_in in (False, {YEAR: False}):
        _sm61 = Simulation(
            situation={
                "people": {
                    "p0": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {"2026-03": "NONE"},
                        "medicaid_ltss_has_community_spouse": {"2026-03": True},
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            "2026-03": 200_000.0
                        },
                        "medicaid_ltss_csra": {"2026-03": 50_000.0},
                        "medicaid_ltss_csra_explicit_input_marker": (
                            True if _m_in is False else {YEAR: True}
                        ),
                    },
                    "p1": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {"2026-03": "NONE"},
                        "medicaid_ltss_has_community_spouse": {"2026-03": True},
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            "2026-03": 200_000.0
                        },
                        "medicaid_ltss_csra": {"2026-03": 0.0},
                        "medicaid_ltss_csra_explicit_input_marker": _m_in,
                    },
                },
                "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
                "households": {
                    "h0": {"members": ["p0"], "state_code": {YEAR: "KY"}},
                    "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
                },
            }
        )
        assert list(_sm61.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
            [50_000.0, 100_000.0], abs=0.02
        )
    _saf61 = Simulation(
        situation={
            "people": {
                "p0": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 40_000.0
                    },
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                    "medicaid_ltss_csra_explicit_input_marker": {"2026-03": False},
                },
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 200_000.0
                    },
                    "medicaid_ltss_csra": {"2026-03": 0.0},
                    "medicaid_ltss_csra_explicit_input_marker": {"2026-03": False},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "KY"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert list(
        _saf61.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([32_532.0, 100_000.0], abs=0.02)
    _sva61 = Simulation(
        situation={
            "people": {"p0": {"is_ssi_aged_blind_disabled": {YEAR: True}}},
            "marital_units": {"m0": {"members": ["p0"]}},
            "households": {"h0": {"members": ["p0"], "state_code": {YEAR: "KY"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_va_aid_and_attendance_income",
                        "period": "1900-01",
                        "min": 100,
                        "max": 200,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        _sva61.calculate("medicaid_ltss_va_aid_and_attendance_income", "1900-01")
    ) == pytest.approx([100.0, 200.0], abs=0.01)

    # Round-62 regressions (all 6 R61 P2s):
    # R62 P2 #1a: Deleting inherited snapshot cents on a warmed named branch AND
    # direct Holder.set_input snapshot cents write on default branch invalidate CSRA & eligibility.
    sim_r62_br = Simulation(
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 90_000.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    br_r62 = sim_r62_br.get_branch("br_r62_del")
    assert float(br_r62.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        100_000.0, abs=0.02
    )
    assert bool(br_r62.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    assert bool(
        br_r62.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-03")[0]
    )
    br_r62.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).delete_arrays("2026-03")
    assert float(br_r62.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        80_000.0, abs=0.02
    )
    assert not bool(
        br_r62.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    assert not bool(
        br_r62.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-03")[0]
    )
    # Direct Holder.set_input on warmed default branch updates CSRA immediately.
    sim_r62_def = Simulation(
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert float(
        sim_r62_def.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(100_000.0, abs=0.02)
    sim_r62_def.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).set_input("2026-03", np.array([12_000_000], dtype=np.int64))
    assert float(
        sim_r62_def.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(60_000.0, abs=0.02)
    del sim_r62_def

    # R62 P2 #3: CoreSimulation.build_from_dataset marks _ltss_init_done so live
    # direct Holder.set_input of [51000, 52000] overwrites old False marker.
    from pathlib import Path as _Path62
    from policyengine_core.data import Dataset as _DS62
    from policyengine_core.simulations.simulation import Simulation as _CoreSim62

    class _MiniDS62(_DS62):
        name = "mini_b6_r62"
        label = "Mini B6 R62"
        data_format = _DS62.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = _Path62("/tmp/mini_b6_r62_unused.h5")

        def generate(self):
            pass

        def load(self, *args, **kwargs):
            return self.load_dataset()

        def load_dataset(self):
            d = {
                "person_id": {YEAR: np.array([0, 1])},
                "state_code": {YEAR: np.array(["KY", "KY"])},
                "is_ssi_aged_blind_disabled": {YEAR: np.array([True, True])},
                "medicaid_ltss_setting": {
                    "2026-03": np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
                },
                "medicaid_ltss_waiver": {"2026-03": np.array(["NONE", "NONE"])},
                "medicaid_ltss_has_community_spouse": {
                    "2026-03": np.array([True, True])
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-03": np.array([200_000.0, 200_000.0])
                },
                "medicaid_ltss_csra_explicit_input_marker": {
                    "2026-03": np.array([True, False])
                },
                "medicaid_ltss_csra": {"2026-03": np.array([50_000.0, 0.0])},
            }
            for _ge in _tbs61.group_entities:
                d[f"{_ge.key}_id"] = {YEAR: np.array([0, 1])}
                d[f"person_{_ge.key}_id"] = {YEAR: np.array([0, 1])}
            return d

    _ds_sim62 = _CoreSim62(tax_benefit_system=_tbs61, dataset=_MiniDS62())
    assert list(_ds_sim62.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 100_000.0], abs=0.02
    )
    _ds_sim62.get_holder("medicaid_ltss_csra").set_input(
        "2026-03", np.array([51_000.0, 52_000.0], dtype=np.float32)
    )
    assert list(_ds_sim62.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [51_000.0, 52_000.0], abs=0.02
    )
    del _ds_sim62

    # R62 P2 #1b: Deleting a $700k home-equity override on a warmed simulation
    # invalidates medicaid_ltss_home_equity_eligible and composite when $800k fallback takes effect.
    sim_r62_he = Simulation(
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_home_ownership_share": {"2026-03": 1.0},
                    "medicaid_ltss_home_market_value": {
                        "2026-02": 800_000.0,
                        "2026-03": 700_000.0,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert bool(
        sim_r62_he.calculate("medicaid_ltss_home_equity_eligible", "2026-03")[0]
    )
    assert bool(
        sim_r62_he.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-03"
        )[0]
    )
    sim_r62_he.get_holder("medicaid_ltss_home_market_value").delete_arrays("2026-03")
    assert not bool(
        sim_r62_he.calculate("medicaid_ltss_home_equity_eligible", "2026-03")[0]
    )
    assert not bool(
        sim_r62_he.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-03"
        )[0]
    )

    # R62 P2 #4: Annual null marker {"2026": None} behaves like omitted marker ([50000, 100000]).
    _snull62 = Simulation(
        situation={
            "people": {
                "p0": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 200_000.0
                    },
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                    "medicaid_ltss_csra_explicit_input_marker": {YEAR: None},
                },
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 200_000.0
                    },
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "KY"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert list(_snull62.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 100_000.0], abs=0.02
    )

    # R62 P2 #5: Shadowed CSRA axis never erases genuine January 1900 VA sweep in either order.
    for _va_first in (True, False):
        _ax_va = [
            {
                "name": "medicaid_ltss_va_aid_and_attendance_income",
                "period": "1900-01",
                "min": 100,
                "max": 200,
                "count": 2,
            }
        ]
        _ax_csra = [
            {
                "name": "medicaid_ltss_csra",
                "period": YEAR,
                "min": 40_000,
                "max": 60_000,
                "count": 2,
            }
        ]
        _s1900 = Simulation(
            situation={
                "people": {
                    "p0": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_csra": {
                            f"{YEAR}-{m:02d}": 50_000.0 for m in range(1, 13)
                        },
                    }
                },
                "marital_units": {"m0": {"members": ["p0"]}},
                "households": {"h0": {"members": ["p0"], "state_code": {YEAR: "KY"}}},
                "axes": [_ax_va, _ax_csra] if _va_first else [_ax_csra, _ax_va],
            }
        )
        _va_vals = sorted(
            float(x)
            for x in _s1900.calculate(
                "medicaid_ltss_va_aid_and_attendance_income", "1900-01"
            )
        )
        assert _va_vals == pytest.approx([100.0, 100.0, 200.0, 200.0], abs=0.01)
        del _s1900

    # Round-63 P2 #1-#3: nested-branch CSRA/eligibility invalidation, direct
    # Holder write to intermediate medicaid_ltss_individual_countable_income,
    # and default_input_period="1900-01" shadowed CSRA + VA axis preservation.
    _s63_nb = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 20_000_000
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 90_000.0
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    _p63 = _s63_nb.get_branch("parent_r63")
    assert float(_p63.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        100_000.0
    )
    assert bool(_p63.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    assert bool(
        _p63.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _c63 = _p63.get_branch("child_r63")
    _c63.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).delete_arrays(PERIOD, branch_name="default")
    assert float(_c63.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        80_000.0
    )
    assert not bool(_c63.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    assert not bool(
        _c63.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _c63, _p63, _s63_nb

    _s63_hi = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert float(
        _s63_hi.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(_s63_hi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    _s63_hi.get_holder("medicaid_ltss_individual_countable_income").set_input(
        PERIOD, [5_000.0]
    )
    assert float(
        _s63_hi.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(5_000.0)
    assert not bool(_s63_hi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    assert not bool(
        _s63_hi.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s63_hi

    for _va_first_63 in (True, False):
        _ax_va63 = [
            {
                "name": "medicaid_ltss_va_aid_and_attendance_income",
                "min": 100.0,
                "max": 200.0,
                "count": 2,
            }
        ]
        _ax_csra63 = [
            {
                "name": "medicaid_ltss_csra",
                "min": 40_000.0,
                "max": 50_000.0,
                "count": 2,
                "period": YEAR,
            }
        ]
        _s63_def = Simulation(
            situation={
                "people": {
                    "p0": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_csra": {
                            f"{YEAR}-{m:02d}": 50_000.0 for m in range(1, 13)
                        },
                    }
                },
                "marital_units": {"m0": {"members": ["p0"]}},
                "households": {"h0": {"members": ["p0"], "state_code": {YEAR: "KY"}}},
                "axes": (
                    [_ax_va63, _ax_csra63] if _va_first_63 else [_ax_csra63, _ax_va63]
                ),
            },
            default_input_period="1900-01",
        )
        _va_exp63 = (
            [100.0, 200.0, 100.0, 200.0]
            if _va_first_63
            else [100.0, 100.0, 200.0, 200.0]
        )
        assert [
            float(x)
            for x in _s63_def.calculate(
                "medicaid_ltss_va_aid_and_attendance_income", "1900-01"
            )
        ] == pytest.approx(_va_exp63, abs=0.01)
        del _s63_def

    # Batch 6 R64 P1 #1: Holder invalidation never rewrites disk-backed inputs or
    # mutates parent branch exports when child_br deletes an input.
    class _DiskMock64:
        def __init__(self):
            self._data = {}
            self._derived = {}
            self._files = {}

        def put(
            self,
            value,
            period,
            branch_name="default",
            derived=False,
            sequence_number=None,
        ):
            self._data[(branch_name, period)] = value.copy()
            self._derived[(branch_name, period)] = bool(derived)
            self._files[f"{branch_name}_{period}"] = True

        def get(self, period, branch_name="default"):
            return self._data.get((branch_name, period))

        def has(self, period, branch_name="default"):
            return (branch_name, period) in self._data

        def is_derived(self, period, branch_name="default"):
            return self._derived.get((branch_name, period), False)

        def get_known_periods(self, branch_name="default"):
            return [k[1] for k in self._data.keys() if k[0] == branch_name]

        def get_known_branch_periods(self):
            return list(self._data.keys())

        def _forget_dropped_keys(self):
            pass

    _s64_disk = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 123.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    _hu64 = _s64_disk.get_holder("medicaid_ltss_reported_gross_unearned_income")
    _hu64._disk_storage = _DiskMock64()
    _hu64._disk_storage.put(
        np.array([123.0], dtype=np.float32),
        pe_period(PERIOD),
        "default",
        derived=False,
    )
    _hu64._user_input_storage = {("default", PERIOD): (pe_period(PERIOD), {"disk"})}
    _hu64._memory_storage.put(
        np.array([999.0], dtype=np.float32),
        pe_period(PERIOD),
        "default",
        derived=False,
    )
    _hu64.put_in_cache(
        np.array([1476.0], dtype=np.float32), pe_period(YEAR), derived=True
    )
    _s64_disk.get_holder("medicaid_ltss_countable_resources").set_input(
        PERIOD, np.array([1_500.0], dtype=np.float32)
    )
    assert (
        float(
            _s64_disk.to_input_dict()["medicaid_ltss_reported_gross_unearned_income"][
                PERIOD
            ][0]
        )
        == 123.0
    )
    del _s64_disk

    _s64_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 123.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    _hub64 = _s64_br.get_holder("medicaid_ltss_reported_gross_unearned_income")
    _hub64._memory_storage.put(
        np.array([999.0], dtype=np.float32),
        pe_period("2026-06"),
        "default",
        derived=False,
    )
    _hub64.put_in_cache(
        np.array([1476.0], dtype=np.float32), pe_period(YEAR), derived=True
    )
    _ch64 = _s64_br.get_branch("child_br")
    _ch64.get_holder("medicaid_ltss_countable_resources").set_input(
        PERIOD, np.array([1_600.0], dtype=np.float32), branch_name="child_br"
    )
    _ch64.get_holder("medicaid_ltss_countable_resources").delete_arrays(
        PERIOD, branch_name="child_br"
    )
    assert (
        "2026-06"
        not in _s64_br.to_input_dict()["medicaid_ltss_reported_gross_unearned_income"]
    )
    del _ch64, _s64_br

    # Batch 6 R65 P2 #1: Nested child delete_arrays preserves parent's stored Holder.get_array() result.
    _s65_p = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 90_000.0},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 20_000_000
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(
        _s65_p.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _ch65_p = _s65_p.get_branch("child_r65")
    _ch65_p.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
        PERIOD,
    )
    _p_cached_arr = _s65_p.get_holder(
        "is_medicaid_ltss_financial_threshold_eligible"
    ).get_array(PERIOD)
    assert _p_cached_arr is not None and bool(_p_cached_arr[0]) is True
    assert not bool(
        _ch65_p.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _ch65_p, _s65_p

    # Batch 6 R65 P1 #1: Repeated July LTCI updates carry into synthesized August month (never freeze at first update).
    _s65_co = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0,
                        "2026-08": 1_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    _s65_co.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [2_000.0, 2_000.0]
    )
    assert bool(_s65_co.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    _s65_co.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [100.0, 100.0]
    )
    assert float(
        _s65_co.calculate("medicaid_ltss_countable_income", "2026-08")[0]
    ) == pytest.approx(3_400.0, abs=0.01)
    assert not bool(_s65_co.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del _s65_co

    # Batch 6 R64/R65 P2 #2: Annual CSRA axis fully shadowed by all 12 fixed months
    # exercises sentinel selection and preserves fixed scalar & "1900-1" VA $137.
    _all_12_csra = {f"2026-{m:02d}": 50_000.0 for m in range(1, 13)}
    for _va64 in (137.0, {"1900-1": 137.0}):
        _s64_va = Simulation(
            default_input_period="1900-01",
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 70},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_csra": _all_12_csra,
                        "medicaid_ltss_va_aid_and_attendance_income": _va64,
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_csra",
                            "period": YEAR,
                            "min": 10_000,
                            "max": 20_000,
                            "count": 2,
                        }
                    ]
                ],
            },
        )
        np.testing.assert_allclose(
            _s64_va.calculate("medicaid_ltss_csra", PERIOD), [50_000.0, 50_000.0]
        )
        np.testing.assert_allclose(
            _s64_va.calculate("medicaid_ltss_va_aid_and_attendance_income", "1900-01"),
            [137.0, 137.0],
        )
        del _s64_va

    # Batch 6 R64 P2 #3 & #4: Direct Holder.set_input updates KY sparse separation marker
    # AND invalidates KY eligibility when monthly_age changes 20 -> 21.
    _s64_ky = Simulation(
        situation={
            "people": {
                "m1": {
                    "age": {YEAR: 15},
                    "is_ssi_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                },
                "m2": {
                    "age": {YEAR: 15},
                    "is_ssi_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"mu1": {"members": ["m1"]}, "mu2": {"members": ["m2"]}},
            "households": {
                "h1": {"members": ["m1"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["m2"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    _s64_ky.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    _s64_ky.get_holder(
        "ky_medicaid_ltss_is_month_of_separation_from_parents"
    ).set_input(PERIOD, np.array([False, False], dtype=bool))
    assert list(
        _s64_ky.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [
        True,
        True,
    ]
    del _s64_ky

    _s64_ma = Simulation(
        situation={
            "people": {
                "p": {
                    "monthly_age": {PERIOD: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert (
        _s64_ma.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s64_ma.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s64_ma.get_holder("monthly_age").set_input(
        PERIOD, np.array([21.0], dtype=np.float32)
    )
    assert (
        _s64_ma.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        _s64_ma.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s64_ma

    # Batch 6 R66 P1 #1: Direct Holder.set_input & Holder.delete_arrays on July LTCI refresh August.
    _sit66_co = {
        "people": {
            "a": {
                "age": {YEAR: 70},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_reported_gross_unearned_income": {
                    "2026-07": 3_500.0,
                    "2026-08": 3_500.0,
                },
                "medicaid_ltss_long_term_care_insurance_income": {"2026-07": 1_000.0},
            },
            "b": {
                "age": {YEAR: 70},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_reported_gross_unearned_income": {
                    "2026-07": 3_500.0,
                    "2026-08": 3_500.0,
                },
                "medicaid_ltss_long_term_care_insurance_income": {
                    "2026-07": 1_000.0,
                    "2026-08": 1_000.0,
                },
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
        },
    }
    _s66_hset = Simulation(situation=_sit66_co)
    _s66_hset.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [2_000.0, 2_000.0]
    )
    assert bool(_s66_hset.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    _s66_hset.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        "2026-07", [100.0, 100.0]
    )
    assert float(
        _s66_hset.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            0
        ]
    ) == pytest.approx(100.0, abs=0.01)
    assert float(
        _s66_hset.calculate("medicaid_ltss_countable_income", "2026-08")[0]
    ) == pytest.approx(3_400.0, abs=0.01)
    assert not bool(
        _s66_hset.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )
    del _s66_hset

    _s66_hdel = Simulation(situation=_sit66_co)
    _s66_hdel.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [2_000.0, 2_000.0]
    )
    assert bool(_s66_hdel.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    _s66_hdel.get_holder("medicaid_ltss_long_term_care_insurance_income").delete_arrays(
        "2026-07"
    )
    assert float(
        _s66_hdel.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            0
        ]
    ) == pytest.approx(0.0, abs=0.01)
    assert not bool(
        _s66_hdel.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )
    del _s66_hdel

    # Batch 6 R66 P1 #2: KY caretaker rejects adult 27yo offspring in separate tax unit.
    _s66_ky_ad = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {YEAR: 50},
                    "own_children_in_household": {YEAR: 1},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_500.0},
                },
                "adult_child": {"age": {YEAR: 27}},
            },
            "tax_units": {
                "t1": {"members": ["parent"]},
                "t2": {"members": ["adult_child"]},
            },
            "marital_units": {
                "m1": {"members": ["parent"]},
                "m2": {"members": ["adult_child"]},
            },
            "households": {
                "h": {"members": ["parent", "adult_child"], "state_code": {YEAR: "KY"}}
            },
        }
    )
    assert (
        _s66_ky_ad.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        _s66_ky_ad.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s66_ky_ad

    # Batch 6 R66 P2 #1: Direct Holder.set_input on annual age=21 invalidates monthly_age & KY eligibility.
    _s66_age = Simulation(
        situation={
            "people": {
                "y": {
                    "age": {YEAR: 20},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_500.0},
                }
            },
            "marital_units": {"m": {"members": ["y"]}},
            "households": {"h": {"members": ["y"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert (
        _s66_age.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s66_age.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s66_age.get_holder("age").set_input(YEAR, [21])
    assert float(_s66_age.calculate("monthly_age", PERIOD)[0]) == pytest.approx(
        21.0, abs=0.01
    )
    assert (
        _s66_age.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        _s66_age.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s66_age

    # Batch 6 R67 regressions (P1 #1 build_from_variables explicit Aug LTCI,
    # P1 #2 KY nonresident parent_1_id & 8yo non-tax-dependent, P2 #1 direct
    # Holder.set_input age 64<->65, P2 #2/#3 COW merge/scale/reform parity).
    from policyengine_core.parameters import Parameter, ParameterNode
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.variables import Variable

    def _make_bv_r67():
        return SimulationBuilder().build_from_variables(
            system,
            {
                "state_code": {YEAR: ["CO"]},
                "age": {YEAR: [75]},
                "is_ssi_aged_blind_disabled": {YEAR: [True]},
                "medicaid_ltss_setting": {
                    "2026-07": ["INSTITUTIONAL"],
                    "2026-08": ["INSTITUTIONAL"],
                },
                "medicaid_ltss_waiver": {"2026-07": ["NONE"], "2026-08": ["NONE"]},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-07": [1],
                    "2026-08": [1],
                },
                "medicaid_ltss_long_term_care_insurance_income": {
                    "2026-07": [2_000.0],
                    "2026-08": [1_000.0],
                },
            },
        )

    _s67_bv1 = _make_bv_r67()
    _s67_bv1.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        "2026-07", np.array([100.0])
    )
    assert (
        float(
            _s67_bv1.calculate(
                "medicaid_ltss_long_term_care_insurance_income", "2026-08"
            )[0]
        )
        == 1_000.0
    )
    _s67_bv2 = _make_bv_r67()
    _s67_bv2.get_holder("medicaid_ltss_long_term_care_insurance_income").delete_arrays(
        "2026-07"
    )
    assert (
        float(
            _s67_bv2.calculate(
                "medicaid_ltss_long_term_care_insurance_income", "2026-08"
            )[0]
        )
        == 1_000.0
    )
    del _s67_bv1, _s67_bv2

    # Round-68 P1 #1: Flat builder must preserve caller-supplied LTCI marker
    # mask [True, False] rather than overwriting it with [True, True].
    _s68_bv_mk = SimulationBuilder().build_from_variables(
        system,
        {
            "state_code": {YEAR: ["CO", "CO"]},
            "age": {YEAR: [75, 75]},
            "is_ssi_aged_blind_disabled": {YEAR: [True, True]},
            "medicaid_ltss_setting": {
                "2026-07": ["INSTITUTIONAL", "INSTITUTIONAL"],
                "2026-08": ["INSTITUTIONAL", "INSTITUTIONAL"],
            },
            "medicaid_ltss_waiver": {
                "2026-07": ["NONE", "NONE"],
                "2026-08": ["NONE", "NONE"],
            },
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-07": [1, 1],
                "2026-08": [1, 1],
            },
            "medicaid_ltss_long_term_care_insurance_income": {
                "2026-07": [2_000.0, 200.0],
                "2026-08": [1_000.0, 200.0],
            },
            "medicaid_ltss_ltci_explicit_input_marker": {
                "2026-08": [True, False],
            },
        },
    )
    _s68_bv_mk.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        "2026-07", np.array([100.0, 50.0])
    )
    assert list(
        _s68_bv_mk.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")
    ) == pytest.approx([1_000.0, 50.0], abs=0.01)
    del _s68_bv_mk

    # Round-68 P2 #3: Deleting a warmed age=65 input resets KY eligibility to UNMODELED / False.
    _s67_age65 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 64},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert not bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s67_age65.get_holder("age").set_input(YEAR, np.array([65]))
    assert bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s67_age65.get_holder("age").delete_arrays(YEAR)
    assert (
        _s67_age65.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s67_age65.get_holder("age").set_input(YEAR, np.array([65]))
    assert bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s67_age65.get_holder("age").set_input(YEAR, np.array([64]))
    assert not bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    # Round-69 P2 #3: Nested branch (root -> mid -> leaf) warming SSI ABD at 65
    # in mid then deleting inherited age in leaf must evict mid's branch key in
    # leaf without touching mid (recalculating age=40 from birth_year=1986).
    _s69_root = Simulation(
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 1986},
                    "age": {YEAR: 64},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    _s69_mid = _s69_root.get_branch("r69_mid")
    _s69_mid.get_holder("age").set_input(YEAR, np.array([65]))
    assert bool(_s69_mid.calculate("is_ssi_aged_blind_disabled", PERIOD)[0])
    assert bool(
        _s69_mid.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s69_leaf = _s69_mid.get_branch("r69_leaf")
    _s69_leaf.get_holder("age").delete_arrays(YEAR)
    assert float(_s69_leaf.calculate("age", YEAR)[0]) == pytest.approx(40.0, abs=0.01)
    assert not bool(_s69_leaf.calculate("is_ssi_aged_blind_disabled", PERIOD)[0])
    assert (
        _s69_leaf.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        _s69_leaf.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    assert bool(
        _s69_mid.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s69_leaf, _s69_mid, _s69_root, _s67_age65

    from policyengine_core.parameters import ParameterScale as _PeScale68

    class _CowR67Ref(Reform):
        def apply(self):
            self.parameters.gov.merge(
                ParameterNode(
                    "extra", data={"r67_probe": {"values": {"2026-01-01": 1}}}
                )
            )
            # Round-68 P2 #4: parameters.gov and parameters.children["gov"] share one proxy.
            assert self.parameters.gov is self.parameters.children["gov"]
            sc = self.parameters.gov.irs.credits.eitc.max
            _ = float(sc("2026-01-01").calc(np.array([0]))[0])
            sc.brackets[0].amount.update(period="2026", value=999)
            assert float(sc("2026-01-01").calc(np.array([0]))[0]) == pytest.approx(
                999.0, abs=0.01
            )
            # Round-68 P2 #5: Standalone added ParameterScale backdates to FIRST_MODELED_YEAR.
            new_sc = _PeScale68(
                name="r68_added_scale",
                file_path="r68_added_scale.yaml",
                data={
                    "brackets": [
                        {
                            "threshold": {"2026-01-01": 0},
                            "rate": {"2026-01-01": 0.25},
                        }
                    ]
                },
            )
            self.parameters.gov.add_child("r68_added_scale", new_sc)
            # Round-69 P2 #4: Replacing an existing scale through children[key]
            # must backdate the replacement scale to FIRST_MODELED_YEAR.
            rep_sc = _PeScale68(
                name="max",
                file_path="r69_replaced_scale.yaml",
                data={
                    "brackets": [
                        {
                            "threshold": {"2026-01-01": 0},
                            "rate": {"2026-01-01": 0.25},
                        }
                    ]
                },
            )
            self.parameters.gov.irs.credits.eitc.children["max"] = rep_sc
            # Round-69 P2 #5: Deleting a child key while holding a proxy handle
            # must not restore the deleted key when the held handle is edited.
            _eitc_ch = self.parameters.gov.irs.credits.eitc.children
            _held_sc = _eitc_ch["phase_in_rate"]
            del _eitc_ch["phase_in_rate"]
            _held_sc.brackets[0].amount.update(period="2026", value=0.99)

            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 1_000.0)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)
            abol_p = Parameter(
                "gov.abolitions.medicaid_ltss_long_term_care_insurance_income",
                data={"values": {"2026-01-01": True}},
            )
            if (
                "medicaid_ltss_long_term_care_insurance_income"
                not in self.parameters.gov.abolitions.children
            ):
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_long_term_care_insurance_income", abol_p
                )

    _s67_cow = _batch6_sim(
        reform=_CowR67Ref,
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert "extra" not in system.parameters.gov.children
    assert "r68_added_scale" not in system.parameters.gov.children
    assert _s67_cow.reform is _CowR67Ref
    assert "baseline" in _s67_cow.branches
    _vl67 = [
        str(x.instant_str)
        for x in _s67_cow.tax_benefit_system.parameters.gov.abolitions.medicaid_ltss_long_term_care_insurance_income.values_list
    ]
    assert "2015-01-01" in _vl67 and "2026-01-01" in _vl67
    _vl68_sc = [
        str(x.instant_str)
        for x in _s67_cow.tax_benefit_system.parameters.gov.r68_added_scale.brackets[
            0
        ].rate.values_list
    ]
    assert "2015-01-01" in _vl68_sc and "2026-01-01" in _vl68_sc
    _vl69_rep = [
        str(x.instant_str)
        for x in _s67_cow.tax_benefit_system.parameters.gov.irs.credits.eitc.max.brackets[
            0
        ].rate.values_list
    ]
    assert "2015-01-01" in _vl69_rep and "2026-01-01" in _vl69_rep
    assert float(
        _s67_cow.tax_benefit_system.parameters.gov.irs.credits.eitc.max.brackets[
            0
        ].rate("2015-01-01")
    ) == pytest.approx(0.25, abs=1e-6)
    assert (
        "phase_in_rate"
        not in _s67_cow.tax_benefit_system.parameters.gov.irs.credits.eitc.children
    )
    assert "phase_in_rate" in system.parameters.gov.irs.credits.eitc.children
    del _s67_cow

    # Batch 6 Round-70 regressions (all Round-69 P1/P2 dynamic findings):
    # (1) P1 #1: Flat builder preserves annual 2026 LTCI marker mask [True, False]
    #     instead of shadowing with synthesized all-True monthly masks.
    from policyengine_core.simulations.simulation_builder import (
        SimulationBuilder as _Sb70,
    )

    _s70_ltci = _Sb70().build_from_variables(
        system,
        {
            "age": {YEAR: np.array([70, 70])},
            "state_code": {YEAR: np.array(["AR", "AR"])},
            "household_id": {YEAR: np.array([1, 2])},
            "family_id": {YEAR: np.array([1, 2])},
            "tax_unit_id": {YEAR: np.array([1, 2])},
            "spm_unit_id": {YEAR: np.array([1, 2])},
            "marital_unit_id": {YEAR: np.array([1, 2])},
            "person_household_id": {YEAR: np.array([1, 2])},
            "person_family_id": {YEAR: np.array([1, 2])},
            "person_tax_unit_id": {YEAR: np.array([1, 2])},
            "person_spm_unit_id": {YEAR: np.array([1, 2])},
            "person_marital_unit_id": {YEAR: np.array([1, 2])},
            "medicaid_ltss_ltci_explicit_input_marker": {YEAR: np.array([True, False])},
            "medicaid_ltss_long_term_care_insurance_income": {
                PERIOD: np.array([10.0, 20.0]),
                "2026-08": np.array([1_000.0, 200.0]),
            },
        },
    )
    _s70_ltci.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        PERIOD, np.array([100.0, 50.0])
    )
    _aug70_ltci = _s70_ltci.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-08"
    )
    assert list(np.asarray(_aug70_ltci, dtype=float)) == pytest.approx(
        [1_000.0, 50.0], abs=0.01
    )
    del _s70_ltci

    # (2) P2 #1: Direct Holder.set_input on is_in_foster_care invalidates warmed KY result.
    _s70_foster = Simulation(
        situation={
            "people": {
                "p": {
                    "person_id": {YEAR: 401},
                    "age": {YEAR: 50},
                    "own_children_in_household": {YEAR: 1},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
                "a27": {"person_id": {YEAR: 402}, "age": {YEAR: 27}},
                "c8": {"person_id": {YEAR: 403}, "age": {YEAR: 8}},
            },
            "tax_units": {
                "t1": {"members": ["p"]},
                "t2": {"members": ["a27"]},
                "t3": {"members": ["c8"]},
            },
            "marital_units": {
                "m1": {"members": ["p"]},
                "m2": {"members": ["a27"]},
                "m3": {"members": ["c8"]},
            },
            "households": {
                "h": {"members": ["p", "a27", "c8"], "state_code": {YEAR: "KY"}}
            },
        }
    )
    assert (
        str(
            _s70_foster.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
        )
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s70_foster.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
            0
        ]
    )
    _s70_foster.get_holder("is_in_foster_care").set_input(
        PERIOD, np.array([False, False, True])
    )
    assert (
        str(
            _s70_foster.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
        )
        == "UNMODELED"
    )
    assert not bool(
        _s70_foster.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
            0
        ]
    )
    del _s70_foster

    # (3) P2 #2: Deleting a named-branch ABD override via Holder.delete_arrays
    #     discards _ltss_set_inputs for that branch and restores sparse [False, True].
    _s70_abd = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 64},
                    "monthly_age": {PERIOD: 65},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
                "p2": {
                    "age": {YEAR: 64},
                    "monthly_age": {PERIOD: 65},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "tax_units": {
                "t1": {"members": ["p1"]},
                "t2": {"members": ["p2"]},
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert list(
        _s70_abd.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, True]
    _br70 = _s70_abd.get_branch("r70_abd_br")
    _br70.get_holder("is_ssi_aged_blind_disabled").set_input(
        YEAR, np.array([False, False]), branch_name="r70_abd_br"
    )
    assert list(
        _br70.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, False]
    _br70.get_holder("is_ssi_aged_blind_disabled").delete_arrays(
        YEAR, branch_name="r70_abd_br"
    )
    assert list(
        _br70.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, True]
    del _br70, _s70_abd

    # (4) P2 #3: Replacing a scale after warming the enclosing node invalidates
    #     dated parent snapshots (_at_instant_cache) on both Cores.
    class _CowWarmReplaceScaleR70(Reform):
        def apply(self):
            eitc = self.parameters.gov.irs.credits.eitc
            _ = eitc.metadata
            _ = eitc("2026-01-01")
            rep_sc = _PeScale68(
                name="max",
                file_path="r70_replaced_scale.yaml",
                data={
                    "brackets": [
                        {
                            "threshold": {"2026-01-01": 0},
                            "rate": {"2026-01-01": 0.33},
                        }
                    ]
                },
            )
            eitc.children["max"] = rep_sc
            assert float(
                eitc("2026-01-01").max.calc(np.array([100.0]))[0]
            ) == pytest.approx(33.0, abs=0.01)

    _s70_cow = _batch6_sim(
        reform=_CowWarmReplaceScaleR70,
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        _s70_cow.tax_benefit_system.parameters.gov.irs.credits.eitc(
            "2026-01-01"
        ).max.calc(np.array([100.0]))[0]
    ) == pytest.approx(33.0, abs=0.01)
    del _s70_cow

    # Batch 6 Round-71 regressions covering all 5 Round-70 findings (1 P1 / 4 P2):
    # (1) P1: Covering two-month LTCI marker (month:2026-07:2) preserves explicit August reimbursement ($1,000) after July write [100, 50].
    _s71_ltci = _batch6_sim(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-08": 1_000.0
                    },
                    "medicaid_ltss_ltci_explicit_input_marker": {
                        "month:2026-07:2": True
                    },
                },
                "p2": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_ltci_explicit_input_marker": {
                        "month:2026-07:2": False
                    },
                },
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    _s71_ltci.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        "2026-07", np.array([100.0, 50.0])
    )
    assert list(
        _s71_ltci.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")
    ) == pytest.approx([1_000.0, 50.0], abs=0.01)
    del _s71_ltci

    # (2) P2 #1: Covering-period deletion ("year:2026:2") clears named-branch ABD _ltss_set_inputs entry.
    _s71_abd = _batch6_sim(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 45},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
                "p2": {
                    "age": {YEAR: 64},
                    "monthly_age": {PERIOD: 65},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "tax_units": {"t1": {"members": ["p1"]}, "t2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    _br71 = _s71_abd.get_branch("r71_abd_br")
    _br71.get_holder("is_ssi_aged_blind_disabled").set_input(
        YEAR, np.array([False, False]), branch_name="r71_abd_br"
    )
    assert list(
        _br71.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, False]
    _br71.get_holder("is_ssi_aged_blind_disabled").delete_arrays(
        "year:2026:2", branch_name="r71_abd_br"
    )
    assert list(
        _br71.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, True]
    del _br71, _s71_abd

    # (3) P2 #2 & #3: Direct Holder.set_input on is_child_of_medicaid_caretaker refreshes warmed KY eligibility,
    #     AND August-effective caretaker abolition turns July=SPECIAL_INCOME/True -> August=UNMODELED/False.
    _sit_ky_r71 = {
        "people": {
            "parent": {
                "age": {YEAR: 35},
                "medicaid_ltss_setting": {
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_countable_income": {"2026-07": 1_000, "2026-08": 1_000},
            },
            "child": {"age": {YEAR: 10}},
        },
        "families": {"f": {"members": ["parent", "child"]}},
        "marital_units": {"m": {"members": ["parent"]}},
        "tax_units": {"t": {"members": ["parent", "child"]}},
        "spm_units": {"s": {"members": ["parent", "child"]}},
        "households": {
            "h": {"members": ["parent", "child"], "state_code": {YEAR: "KY"}}
        },
    }
    _s71_cm = _batch6_sim(situation=_sit_ky_r71)
    assert (
        _s71_cm.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert (
        _s71_cm.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    _s71_cm.get_holder("is_child_of_medicaid_caretaker").set_input(
        YEAR, np.array([False, False])
    )
    assert (
        _s71_cm.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert (
        _s71_cm.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    del _s71_cm

    from policyengine_core.periods import instant as _inst71

    class _KyAugCaretakerAbolR71(Reform):
        def apply(self):
            def _mod(parameters):
                parameters.gov.abolitions.is_child_of_medicaid_caretaker.update(
                    start=_inst71("2026-08-01"), value=True
                )
                return parameters

            self.modify_parameters(_mod)

    _s71_ab = _batch6_sim(reform=_KyAugCaretakerAbolR71, situation=_sit_ky_r71)
    assert (
        _s71_ab.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s71_ab.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-07")[0]
    )
    assert (
        _s71_ab.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        _s71_ab.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-08")[0]
    )
    del _s71_ab

    # (4) P2 #4: Assigning an attached raw baseline scale through children[...] clones it without mutating baseline.
    _orig_rate_sc_val = float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    )

    class _CowAttachedBaselineScaleR71(Reform):
        def apply(self):
            eitc = self.parameters.gov.irs.credits.eitc
            eitc.children["max"] = system.parameters.gov.irs.credits.eitc.max
            eitc.children["max"].brackets[0].amount.update(period="2026", value=555)

    _s71_cow = _batch6_sim(
        reform=_CowAttachedBaselineScaleR71,
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        _s71_cow.tax_benefit_system.parameters.gov.irs.credits.eitc(
            "2026-01-01"
        ).max.calc(np.array([0]))[0]
    ) == pytest.approx(555.0, abs=0.01)
    assert float(
        system.parameters.gov.irs.credits.eitc.max("2026-01-01").calc(np.array([0]))[0]
    ) == pytest.approx(_orig_rate_sc_val, abs=0.01)
    assert (
        system.parameters.gov.irs.credits.eitc.max.parent
        is system.parameters.gov.irs.credits.eitc
    )
    del _s71_cow

    del (
        sim_r61_ky_mn,
        sim_r61_del,
        cl_r61_del,
        _csim61,
        _rsim61,
        _saf61,
        _sva61,
        br_r62,
        sim_r62_br,
        sim_r62_he,
        _snull62,
    )
    gc.collect()
