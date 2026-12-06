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


@pytest.fixture(autouse=True)
def _release_simulation_memory():
    yield
    gc.collect()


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
    "AZ",
    "TN",
    "NM",
    "SD",
    "AK",
    "MS",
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
                | (column("state") == "AK")
                | (column("state") == "MS")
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
        nv_invalid_qit = person["state"] == "NV" and person["earned_qit"] > 0
        invalid_all_income_qit = (
            or_invalid_qit or ok_invalid_qit or ia_invalid_qit or nv_invalid_qit
        )
        earned_qit = (
            person["earned_qit"]
            if (
                has_qit_exception
                and person["state"] not in ("CO", "NV")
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
        ("AZ", 1): FINANCIAL.az.special_income_limit.rate(instant) * individual,
        ("TN", 1): FINANCIAL.tn.special_income_limit.rate(instant) * individual,
        ("NM", 1): FINANCIAL.nm.special_income_limit.rate(instant) * individual,
        ("SD", 1): FINANCIAL.sd.special_income_limit.rate(instant) * individual,
        ("AK", 1): FINANCIAL.ak.special_income_limit.rate(instant) * individual,
        ("MS", 1): FINANCIAL.ms.special_income_limit.rate(instant) * individual,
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
        "AZ",
        "TN",
        "NM",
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

    for st in (
        "NJ",
        "OH",
        "OR",
        "AL",
        "IN",
        "ID",
        "AZ",
        "TN",
        "NM",
        "OK",
        "KY",
        "AR",
        "IA",
    ):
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
        ("AZ", home_min),
        ("TN", home_min),
        ("NM", home_min),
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
    del sim_ep
    gc.collect()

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
    del in_pensions
    gc.collect()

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
    del in_rest
    gc.collect()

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
    del ga_va
    gc.collect()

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
    del id_sep
    gc.collect()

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
    del id_sep_couple
    gc.collect()

    # 2 (P1 #2). Indiana acute-only hospital inpatient is exempt from federal LTSS home-equity bar (42 USC 1396p(f)).
    in_hosp = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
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
        }
    )
    assert bool(in_hosp.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    assert bool(
        in_hosp.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del in_hosp
    gc.collect()

    # 3 (P2 #1). Delaware assistance_unit_size respects named-branch overrides and abolition of individual_countable_income.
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
    del tx_b
    gc.collect()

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
    del id_direct_au
    gc.collect()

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
    del id_cs_carry
    gc.collect()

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
    del tx_share_carry
    gc.collect()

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
    del al_sim
    gc.collect()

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
    del az_sil
    gc.collect()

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
    del az_branch_base
    gc.collect()
    az_b.set_input("medicaid_ltss_special_income_limit", PERIOD, [3_050.0])
    assert float(
        az_b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert bool(az_b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_b
    gc.collect()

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
    del sim_adds
    gc.collect()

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
    del nm_cap
    gc.collect()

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
    """Guard all 7 Batch 4 Round-13 findings (2 P1 + 5 P2)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1 (P1). TN hospital inpatient must NOT deduct QIT on annual unearned or earned inputs.
    tn_hosp = Simulation(
        situation={
            "people": {
                "u": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 42_000},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 600},
                },
                "e": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "employment_income": {YEAR: 42_000},
                    "medicaid_ltss_earned_income_deposited_to_qit": {PERIOD: 600},
                },
            },
            "marital_units": {"mu": {"members": ["u"]}, "me": {"members": ["e"]}},
            "households": {"h": {"members": ["u", "e"], "state_code": {YEAR: "TN"}}},
        }
    )
    np.testing.assert_allclose(
        tn_hosp.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [3_500.0, 3_500.0],
        atol=0.01,
    )
    assert not any(tn_hosp.calculate("is_medicaid_ltss_income_eligible", PERIOD))
    del tn_hosp
    gc.collect()

    # 2 (P1). TN declined CSRMA cannot reduce statutory initial CSRA under 42 USC 1396r-5(c)(2)(B).
    tn_dec = Simulation(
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
                        PERIOD: 200_000
                    },
                    "tn_medicaid_ltss_declined_csrma": {PERIOD: 100_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 10_000},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TN"}}},
        }
    )
    assert bool(tn_dec.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del tn_dec
    gc.collect()

    # 3 (P2 #1). Shared cent recovery preserves fail for $131,072.07 wages + $0.10 pension - $7,940.68 QIT.
    for st in ("TX", "NJ", "FL", "OH", "AL", "IN", "ID"):
        sim_w = Simulation(
            situation={
                "people": {
                    "p": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "employment_income": {YEAR: 131_072.07},
                        "taxable_private_pension_income": {YEAR: 0.10},
                        "medicaid_ltss_earned_income_deposited_to_qit": {
                            PERIOD: 7_940.68
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            }
        )
        assert not bool(sim_w.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4 (P2 #2). AZ named-branch SIL override invalidates cache even with TX and DE in same simulation.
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
    del mixed
    gc.collect()
    mb.set_input(
        "medicaid_ltss_special_income_limit", PERIOD, [3_050.0, 2_982.0, 2_485.0]
    )
    assert float(
        mb.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert bool(mb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del mb
    gc.collect()

    # 5 (P2 #3). AZ ssi_unearned_income.adds with cross-entity tax_unit_rental_income does not crash.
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
    del sim_ce
    gc.collect()

    # 6 (P2 #4). Split annual pensions reach exact $2,982 in TN and NM.
    tn_split = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 18_492.80},
                    "tax_exempt_private_pension_income": {YEAR: 18_492.76},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 100.13},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TN"}}},
        }
    )
    assert float(
        tn_split.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(tn_split.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del tn_split
    gc.collect()

    nm_split = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "employment_income": {YEAR: 9_600.56},
                    "taxable_private_pension_income": {YEAR: 12_491.74},
                    "tax_exempt_private_pension_income": {YEAR: 12_491.74},
                    "taxable_public_pension_income": {YEAR: 12_491.74},
                    "tax_exempt_public_pension_income": {YEAR: 12_491.74},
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
        nm_split.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(nm_split.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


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

    # 4 (P2 #4). TX explicitly reported monthly income works even if annual SSI unearned list is retired.
    class RetireSsiUnearnedReform(Reform):
        def apply(self):
            self.neutralize_variable("ssi_unearned_income")

            def modify_params(params):
                params.gov.ssa.ssi.income.sources.unearned.values_list = [
                    v
                    for v in params.gov.ssa.ssi.income.sources.unearned.values_list
                    if str(v.instant_str) < "2026-01-01"
                ]
                return params

            self.modify_parameters(modify_params)

    tx_reported = Simulation(
        reform=RetireSsiUnearnedReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "TX"}}},
        },
    )
    assert float(
        tx_reported.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_000.0, abs=0.01)
    assert bool(tx_reported.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch5_one_month_inputs_do_not_carry_forward_and_co_ak_boundaries():
    """Verify Round-5 Batch 5 invariants:
    1) One-month SD/AK/cents inputs do not carry into subsequent months.
    2) SD parental deeming covers unmarried children ages 18-20 (< 21).
    3) AK collection expenses require related payment and respect QIT overlap.
    4) AK continuing transfer cap preserves exact float64 cents ($167,660.02).
    5) CO initial CSRA recovers legacy cents when combined with cents overrides.
    """
    # 1a. SD joint entry in Jan does NOT leave Feb UNMODELED;
    #     SD delayed app entry-month=False in Jan does NOT bypass Feb entry guard;
    #     SD unmarried 19-year-old fails closed, 21-year-old is SPECIAL_INCOME.
    sd_sim = Simulation(
        situation={
            "people": {
                "sp1": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                },
                "sp2": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                },
                "child_19": {
                    "age": {YEAR: 19},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "sd_medicaid_ltss_is_month_of_institutional_entry": {
                        "2026-01": False,
                    },
                },
                "adult_21": {
                    "age": {YEAR: 21},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                },
            },
            "marital_units": {
                "couple": {
                    "members": ["sp1", "sp2"],
                    "sd_medicaid_ltss_spouses_begin_services_in_same_month": {
                        "2026-01": True
                    },
                },
                "m_child": {"members": ["child_19"]},
                "m_adult": {"members": ["adult_21"]},
            },
            "households": {
                "h": {
                    "members": ["sp1", "sp2", "child_19", "adult_21"],
                    "state_code": {YEAR: "SD"},
                }
            },
        }
    )
    jan_pw = sd_sim.calculate(
        "medicaid_ltss_financial_pathway", "2026-01"
    ).decode_to_str()
    feb_pw = sd_sim.calculate(
        "medicaid_ltss_financial_pathway", "2026-02"
    ).decode_to_str()
    assert list(jan_pw) == [
        "UNMODELED",
        "UNMODELED",
        "SPECIAL_INCOME",
        "SPECIAL_INCOME",
    ]
    assert list(feb_pw)[:3] == ["SPECIAL_INCOME", "SPECIAL_INCOME", "UNMODELED"]

    # 1b + 3. AK collection expenses: no carry-forward to Feb; omitted related
    #         payment yields $0 deduction; QIT-deposited settlement blocks
    #         deduction against pension; explicit 0 overlap allows deduction.
    ak_sim = Simulation(
        situation={
            "people": {
                "omitted_rel": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_200,
                        "2026-02": 3_000,
                    },
                    "ak_medicaid_ltss_unearned_income_collection_expenses": {
                        "2026-01": 250
                    },
                },
                "qit_settlement": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-01": 3_200},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {"2026-01": 200},
                    "ak_medicaid_ltss_unearned_income_collection_expenses": {
                        "2026-01": 50
                    },
                    "ak_medicaid_ltss_unearned_income_subject_to_collection_expenses": {
                        "2026-01": 200
                    },
                },
                "jan_valid_no_feb_carry": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_000,
                        "2026-02": 3_000,
                    },
                    "ak_medicaid_ltss_unearned_income_collection_expenses": {
                        "2026-01": 50
                    },
                    "ak_medicaid_ltss_unearned_income_subject_to_collection_expenses": {
                        "2026-01": 200
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["omitted_rel"]},
                "m2": {"members": ["qit_settlement"]},
                "m3": {"members": ["jan_valid_no_feb_carry"]},
            },
            "households": {
                "h": {
                    "members": [
                        "omitted_rel",
                        "qit_settlement",
                        "jan_valid_no_feb_carry",
                    ],
                    "state_code": {YEAR: "AK"},
                }
            },
        }
    )
    jan_inc = ak_sim.calculate("medicaid_ltss_individual_countable_income", "2026-01")
    feb_inc = ak_sim.calculate("medicaid_ltss_individual_countable_income", "2026-02")
    np.testing.assert_allclose(jan_inc, [3_200.0, 3_000.0, 2_950.0], atol=0.01)
    assert float(feb_inc[2]) == pytest.approx(3_000.0, abs=0.01)

    # 1c + 4 + 5. Jan cents override does not carry to Feb explicit dollars;
    #             AK continuing $169,660.02 cents - $167,660.02 cap passes;
    #             CO initial CSRA $0.05 cents + $70,000.01 legacy = $70,000.06.
    res_sim = Simulation(
        situation={
            "people": {
                "ak_cents_no_carry": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_countable_resources_cents": {"2026-01": 200_000},
                    "medicaid_ltss_individual_countable_resources": {"2026-02": 2_001},
                },
                "ak_cap_precision": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-01": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 400_000
                    },
                    "medicaid_ltss_countable_resources_cents": {"2026-01": 16_966_002},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-01": 168_000
                    },
                    "ak_medicaid_ltss_additional_csra_allowance": {"2026-01": 5_000.02},
                },
                "co_mixed_csra": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-01": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                    "medicaid_ltss_countable_resources_cents": {"2026-01": 5},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-01": 70_000.01
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ak_cents_no_carry"]},
                "m2": {"members": ["ak_cap_precision"]},
                "m3": {"members": ["co_mixed_csra"]},
            },
            "households": {
                "h_ak": {
                    "members": ["ak_cents_no_carry", "ak_cap_precision"],
                    "state_code": {YEAR: "AK"},
                },
                "h_co": {"members": ["co_mixed_csra"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    jan_res = res_sim.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")
    feb_res = res_sim.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
    co_csra = res_sim.calculate("medicaid_ltss_csra", "2026-01")
    assert bool(jan_res[0]) is True
    assert bool(feb_res[0]) is False
    assert bool(jan_res[1]) is True
    assert float(co_csra[2]) == pytest.approx(70_000.06, abs=0.005)


def test_batch5_round6_ak_continuing_and_sd_ak_ms_non_carryover():
    """Verify Round-6 Batch 5 invariants:
    1) AK continuing $164,000.08 applicant resources minus $162,000.08 awaiting
       transfer passes at exact $2,000 (both legacy and cents overrides).
    2) SD & AK Jan $100 QIT distribution does not carry into Feb ($2,900 -> true).
    3) MS Jan valid-trust flag & QIT deposit do not carry into Feb ($7,000 -> false).
    """
    ak_res_sim = Simulation(
        situation={
            "people": {
                "ak_legacy": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-01": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 400_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-01": 164_000.08
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-01": 162_000.08
                    },
                },
                "ak_cents": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-01": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 400_000
                    },
                    "medicaid_ltss_countable_resources_cents": {"2026-01": 16_400_008},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-01": 162_000.08
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ak_legacy"]},
                "m2": {"members": ["ak_cents"]},
            },
            "households": {
                "h": {
                    "members": ["ak_legacy", "ak_cents"],
                    "state_code": {YEAR: "AK"},
                }
            },
        }
    )
    assert list(
        ak_res_sim.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")
    ) == [
        True,
        True,
    ]

    # SD/AK distribution non-carryover & MS valid-trust + deposit non-carryover
    carry_sim = Simulation(
        situation={
            "people": {
                "sd_p": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 2_900,
                        "2026-02": 2_900,
                    },
                    "medicaid_ltss_qit_countable_distributions": {"2026-01": 100},
                },
                "ak_p": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 2_900,
                        "2026-02": 2_900,
                    },
                    "medicaid_ltss_qit_countable_distributions": {"2026-01": 100},
                },
                "ms_p": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 4_000,
                        "2026-02": 7_000,
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-01": 1_500
                    },
                    "ms_medicaid_ltss_has_valid_income_trust": {"2026-01": True},
                },
            },
            "marital_units": {
                "m1": {"members": ["sd_p"]},
                "m2": {"members": ["ak_p"]},
                "m3": {"members": ["ms_p"]},
            },
            "households": {
                "h_sd": {"members": ["sd_p"], "state_code": {YEAR: "SD"}},
                "h_ak": {"members": ["ak_p"], "state_code": {YEAR: "AK"}},
                "h_ms": {"members": ["ms_p"], "state_code": {YEAR: "MS"}},
            },
        }
    )
    assert list(carry_sim.calculate("is_medicaid_ltss_income_eligible", "2026-01")) == [
        False,
        False,
        True,
    ]
    assert list(carry_sim.calculate("is_medicaid_ltss_income_eligible", "2026-02")) == [
        True,
        True,
        False,
    ]


def test_batch5_tn_legacy_transfer_cap_and_non_carryover_exclusions_and_ms_rental():
    """Verify Batch 5 Round-7 regressions: TN legacy transfer cap stays exact
    against Batch 4 ($300,000.16 snapshot / $0.04 declined / $150,000.04 awaiting
    / $152,000.05 resources -> False); one-month ANCSA & VA A&A exclusions do not
    carry into later months; AK installment carryover works when reported in the
    installment month; and MS annual fallback does not offset pensions with rental
    losses."""
    tn_sim = Simulation(
        situation={
            "people": {
                "tn_p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.16
                    },
                    "tn_medicaid_ltss_declined_csrma": {PERIOD: 0.04},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.04
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.05},
                }
            },
            "marital_units": {"m": {"members": ["tn_p"]}},
            "households": {"h": {"members": ["tn_p"], "state_code": {YEAR: "TN"}}},
        }
    )
    assert not bool(tn_sim.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    ak_sim = Simulation(
        situation={
            "people": {
                "ancsa": {
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_000,
                        "2026-02": 3_000,
                    },
                    "medicaid_ltss_excluded_non_income": {"2026-01": 300},
                },
                "va_aa": {
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_000,
                        "2026-02": 3_000,
                    },
                    "medicaid_ltss_va_aid_and_attendance_income": {"2026-01": 300},
                },
                "installment": {
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_000,
                        "2026-02": 3_000,
                    },
                    "ak_medicaid_ltss_unearned_income_subject_to_collection_expenses": {
                        "2026-01": 200,
                        "2026-02": 200,
                    },
                    "ak_medicaid_ltss_unearned_income_collection_expenses": {
                        "2026-01": 250,
                        "2026-02": 50,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ancsa"]},
                "m2": {"members": ["va_aa"]},
                "m3": {"members": ["installment"]},
            },
            "households": {
                "h_ak": {
                    "members": ["ancsa", "va_aa", "installment"],
                    "state_code": {YEAR: "AK"},
                }
            },
        }
    )
    assert list(ak_sim.calculate("is_medicaid_ltss_income_eligible", "2026-01")) == [
        True,
        True,
        True,
    ]
    assert list(ak_sim.calculate("is_medicaid_ltss_income_eligible", "2026-02")) == [
        False,
        False,
        True,
    ]
    np.testing.assert_allclose(
        ak_sim.calculate("medicaid_ltss_countable_income", "2026-02"),
        [3_000.0, 3_000.0, 2_950.0],
        atol=0.01,
    )

    ms_rental_sim = Simulation(
        situation={
            "people": {
                "ms_p": {
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                    "rental_income": {YEAR: -1_200},
                }
            },
            "marital_units": {"m": {"members": ["ms_p"]}},
            "households": {"h": {"members": ["ms_p"], "state_code": {YEAR: "MS"}}},
        }
    )
    assert float(
        ms_rental_sim.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        ms_rental_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_batch7_round2_ia_mait_reform_compatibility():
    """Guard Batch 7 Round-2 P2 #1: Iowa MAIT exact ceiling honors ssi_unearned_income reforms."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Person, Variable

    class IaUnearnedReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR

                def formula(person, period, parameters):
                    return 42_000.0

            self.update_variable(ssi_unearned_income)

    sim = Simulation(
        reform=IaUnearnedReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 145_200},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 800},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert not bool(sim.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0])
    assert float(
        sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_700.0, abs=0.01)
    assert bool(sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim
    gc.collect()

    # Round-3 P2 #1: Neutralizing pension_income must not reconstruct pension in IA MAIT ceiling.
    class NeutralizePensionReform(Reform):
        def apply(self):
            self.neutralize_variable("pension_income")

    sim_neut = Simulation(
        reform=NeutralizePensionReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 145_200},
                    "social_security_retirement": {YEAR: 42_000},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 800},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert not bool(sim_neut.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0])
    assert float(
        sim_neut.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_700.0, abs=0.01)
    assert bool(sim_neut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_neut
    gc.collect()

    # Round-3 P1 #5: Ohio carry-forward on a branch invalidates August when July refusal is set later.
    oh_sim = Simulation(
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_has_community_spouse": {
                        "2026-07": True,
                        "2026-08": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": True,
                        "2026-08": True,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 2_000,
                        "2026-08": 2_000,
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-07": 300_000,
                        "2026-08": 300_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OH"}}},
        }
    )
    oh_branch = oh_sim.get_branch("oh_refusal_update")
    del oh_sim
    gc.collect()
    assert not bool(
        oh_branch.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-08"
        )[0]
    )
    assert not bool(
        oh_branch.calculate("medicaid_ltss_csra_resource_eligible", "2026-08")[0]
    )
    oh_branch.set_input(
        "medicaid_ltss_community_spouse_refusal_exception", "2026-07", [True]
    )
    assert bool(
        oh_branch.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-08"
        )[0]
    )
    assert bool(
        oh_branch.calculate("medicaid_ltss_csra_resource_eligible", "2026-08")[0]
    )
    del oh_branch
    gc.collect()

    # 3 (Round-4 P1 #5). Ohio carry-forward across year boundary (2025-12 -> 2026-01
    # branch invalidation and fresh 2025-12 -> 2026-12 without intermediate months).
    oh_yb_sim = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2025": 75, "2026": 76},
                    "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                    "medicaid_ltss_setting": {
                        "2025-12": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                        "2026-12": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2025-12": "NONE",
                        "2026-01": "NONE",
                        "2026-12": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2025-12": 1,
                        "2026-01": 1,
                        "2026-12": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-01": True,
                        "2026-12": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2025-12": True,
                        "2026-01": True,
                        "2026-12": True,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2025-12": 2_000,
                        "2026-01": 2_000,
                        "2026-12": 2_000,
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2025-12": 300_000,
                        "2026-01": 300_000,
                        "2026-12": 300_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {"2025": "OH", "2026": "OH"}}
            },
        }
    )
    oh_yb_branch = oh_yb_sim.get_branch("oh_dec_2025_update")
    del oh_yb_sim
    gc.collect()
    assert not bool(
        oh_yb_branch.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-01"
        )[0]
    )
    assert not bool(
        oh_yb_branch.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")[0]
    )
    oh_yb_branch.set_input(
        "medicaid_ltss_community_spouse_refusal_exception", "2025-12", [True]
    )
    assert bool(
        oh_yb_branch.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-01"
        )[0]
    )
    assert bool(
        oh_yb_branch.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")[0]
    )
    del oh_yb_branch
    gc.collect()
    oh_fresh_12mo = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2025": 75, "2026": 76},
                    "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                    "medicaid_ltss_setting": {
                        "2025-12": "INSTITUTIONAL",
                        "2026-12": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2025-12": "NONE", "2026-12": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2025-12": 1,
                        "2026-12": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-12": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2025-12": True,
                        "2026-12": True,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2025-12": 2_000,
                        "2026-12": 2_000,
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2025-12": 300_000,
                        "2026-12": 300_000,
                    },
                    "medicaid_ltss_community_spouse_refusal_exception": {
                        "2025-12": True
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {"2025": "OH", "2026": "OH"}}
            },
        }
    )
    assert bool(
        oh_fresh_12mo.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-12"
        )[0]
    )
    assert bool(
        oh_fresh_12mo.calculate("medicaid_ltss_csra_resource_eligible", "2026-12")[0]
    )
    del oh_fresh_12mo
    gc.collect()

    # 4 (Round-4 additional P1). Iowa MAIT ceiling respects a reform returning
    # $3,500 in monthly medicaid_ltss_gross_unearned_income instead of rebuilding
    # $12,100 from annual pension inputs ($3,500 - $800 QIT = $2,700 passes).
    from policyengine_us.model_api import MONTH as PE_MONTH
    from policyengine_us.model_api import Person, Variable

    class IaMonthlyGrossUnearnedReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Reformed monthly gross unearned income"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), 3_500.0, dtype=np.float32
                    )

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_ia_monthly_reform = Simulation(
        reform=IaMonthlyGrossUnearnedReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 145_200},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 800},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert not bool(
        sim_ia_monthly_reform.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0]
    )
    assert float(
        sim_ia_monthly_reform.calculate(
            "medicaid_ltss_individual_countable_income", PERIOD
        )[0]
    ) == pytest.approx(2_700.0, abs=0.01)
    assert bool(
        sim_ia_monthly_reform.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_batch7_round5_regressions():
    """Guard Batch 7 Round-5 P1 #3/#4 (IA MAIT parameter-backed SSI sources & IA/SC exact-cent snapshot vs reformed CSRA)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH as PE_MONTH, Person, Variable

    # 1 (Round-5 P1 #3): Parameter-backed SSI source-list reform adding $994
    # gov.ssa.ssi.amount.individual to $143,100 annual pension -> $12,007.83/mo
    # >= $12,002.50 July 2026 IA MAIT ceiling -> invalid (False).
    ia_param_src_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.unearned": {
                "2026-01-01.2100-12-31": [
                    "taxable_private_pension_income",
                    "gov.ssa.ssi.amount.individual",
                ]
            }
        },
        country_id="us",
    )
    sim_ia_param = Simulation(
        reform=ia_param_src_reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 143_100},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 10_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert bool(sim_ia_param.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0])
    assert not bool(
        sim_ia_param.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # 2 (Round-5 P1 #4): Exact-cent snapshot ($200,000 -> baseline $100,000 CSRA)
    # must NOT override a reformed medicaid_ltss_csra = $120,000 in SC or IA
    # ($112,000 combined resources <= $122,000 -> True).
    class Csra120kReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Reformed $120,000 CSRA"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), 120_000.0, dtype=np.float32
                    )

            self.update_variable(medicaid_ltss_csra)

    for st in ("SC", "IA"):
        sim_csra_ref = Simulation(
            reform=Csra120kReform,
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
                            PERIOD: 20_000_000
                        },
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 110_000
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            },
        )
        assert float(
            sim_csra_ref.calculate("medicaid_ltss_csra", PERIOD)[0]
        ) == pytest.approx(120_000.0, abs=0.01)
        assert bool(
            sim_csra_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )


def test_batch8_round3_non_yaml_regressions():
    """Guard Batch 8 Round-3 non-YAML regressions: post-build countable_income override, pre-2026 preservation, VA tax-assessed 2-point axis precision, and direct-vs-reported residual isolation."""
    # 1 (P1 #10a): Post-build set_input on medicaid_ltss_countable_income updates VA pathway & eligibility.
    sim_va = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_900},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert (
        sim_va.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    sim_va.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    assert (
        sim_va.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_va.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #10b): Pre-2026 situation input on medicaid_ltss_countable_income stays intact (not zeroed).
    sim_pre26 = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_countable_income": {"2025-12": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2025: "VA"}}},
        }
    )
    assert float(
        sim_pre26.calculate("medicaid_ltss_countable_income", "2025-12")[0]
    ) == pytest.approx(3_000.0, abs=0.01)

    # 3 (P2 #1a): VA 2-point tax-assessed axis preserves exact float64 cent precision [752000.00, 752000.01].
    sim_va_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "va_medicaid_ltss_home_tax_assessed_value",
                        "period": PERIOD,
                        "index": 0,
                        "min": 752_000.00,
                        "max": 752_000.01,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(sim_va_ax.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        False,
    ]

    # 4 (P2 #1b): Reported gross residual must not pollute superseding direct gross input.
    sim_res_iso = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 140_441.96
                    },
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 4_000.00},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_558.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_res_iso.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round3_regressions():
    """Verify Batch 8 Round-3 fixes (P1 #3, P1 #4, P2 #1)."""
    import numpy as np

    # 1 (P1 #3): Unrelated household's August VA Aid & Attendance must NOT carry
    # another applicant's July-only VA Aid & Attendance into August.
    sim_wy = Simulation(
        situation={
            "people": {
                "wy_a": {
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
                        "2026-07": 3_500,
                        "2026-08": 3_500,
                    },
                    "medicaid_ltss_va_aid_and_attendance_income": {"2026-07": 1_000},
                },
                "wy_b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-08": 3_500},
                    "medicaid_ltss_va_aid_and_attendance_income": {"2026-08": 1_000},
                },
            },
            "marital_units": {"m1": {"members": ["wy_a"]}, "m2": {"members": ["wy_b"]}},
            "households": {
                "h1": {"members": ["wy_a"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["wy_b"], "state_code": {YEAR: "WY"}},
            },
        }
    )
    assert bool(sim_wy.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    assert not bool(sim_wy.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])

    # 2 (P1 #4a): Updating PA August countable_income invalidates cached July MNO eligibility.
    sim_pa = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 3_400},
                    "medicaid_ltss_cost_of_care": {"2026-07": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert bool(sim_pa.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    sim_pa.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", np.array([4_400.0])
    )
    assert not bool(sim_pa.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # 3 (P1 #4b): Direct Holder.set_input with string period must NOT erase explicit eligibility override.
    sim_ov = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "is_medicaid_ltss_income_eligible": {"2026-07": True},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    sim_ov.get_holder("medicaid_ltss_countable_income").set_input(
        "2026-07", np.array([9_999.0])
    )
    assert bool(sim_ov.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # 4 (P2 #1): Reported-income axis must NOT overwrite direct gross residual.
    sim_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 4_000.00},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_558.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "period": PERIOD,
                        "min": 140_441.96,
                        "max": 140_441.98,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(sim_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]


def test_batch8_round4_regressions():
    """Verify Batch 8 Round-4 mutation regressions (static WY/VA checks live in baseline YAML)."""
    import numpy as np

    # (Static sparse WY gross & VA Aug assessment isolation moved to YAML Cases 86 and 41.)
    # 3 (P1 #8a): Post-build PA August medicaid_ltss_va_aid_and_attendance_income update must invalidate cached July eligibility.
    sim_pa_aa = Simulation(
        situation={
            "people": {
                "pa_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["pa_p"]}},
            "households": {"h": {"members": ["pa_p"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(sim_pa_aa.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_pa_aa.set_input(
        "medicaid_ltss_va_aid_and_attendance_income", "2026-08", np.array([500.0])
    )
    assert bool(sim_pa_aa.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4 (P1 #8b): Post-build VA va_medicaid_ltss_home_tax_assessed_value update must invalidate cached home equity.
    sim_va_he = Simulation(
        situation={
            "people": {
                "va_p": {
                    "va_medicaid_ltss_home_tax_assessed_value": {PERIOD: 752_000.0},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["va_p"]}},
            "households": {"h": {"members": ["va_p"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_va_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    sim_va_he.set_input(
        "va_medicaid_ltss_home_tax_assessed_value", PERIOD, np.array([752_000.01])
    )
    assert not bool(
        sim_va_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )

    # 5 (P1 #9): Post-build correction to July gross must propagate to synthetically copied August slot.
    sim_pa_prop = Simulation(
        situation={
            "people": {
                "pa_a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_400},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                },
                "pa_b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-08": 3_000},
                },
            },
            "marital_units": {"m1": {"members": ["pa_a"]}, "m2": {"members": ["pa_b"]}},
            "households": {
                "h1": {"members": ["pa_a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["pa_b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert bool(sim_pa_prop.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_pa_prop.set_input(
        "medicaid_ltss_reported_gross_unearned_income",
        PERIOD,
        np.array([3_500.0, 0.0]),
    )
    assert not bool(
        sim_pa_prop.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # 6 (P2 #1): Canonical period string (month:2026-07:1) + parallel direct-gross axis + no July->Aug residual leak.
    sim_va_axis = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        PERIOD: "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {PERIOD: "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        PERIOD: 1,
                        "2026-08": 1,
                    },
                    "va_medicaid_ltss_locality_group": {
                        PERIOD: "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_gross_unearned_income": {"month:2026-07:1": 4_000},
                    "medicaid_ltss_cost_of_care": {
                        PERIOD: 3_558.06,
                        "2026-08": 131_558.07,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "min": 132_000.01,
                        "max": 132_000.01,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(sim_va_axis.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    assert list(
        sim_va_axis.calculate("is_medicaid_ltss_income_eligible", "2026-08")
    ) == [
        True,
        True,
    ]

    # 7 (P2 #2): Three-point VA tax-assessed home value axis preserves exact cents ($752,000.00..$752,000.02).
    sim_va_3pt = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "va_medicaid_ltss_home_tax_assessed_value",
                        "min": 752_000.00,
                        "max": 752_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(sim_va_3pt.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        False,
        False,
    ]


def test_batch8_round5_regressions():
    """Verify Batch 8 Round-5 fixes: direct-gross axis isolation, axis period/perpendicular fixes, swept & branch/intermediate carry-forward, and reform preservation."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable, Person, MONTH, USD

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P1 #6): Direct-gross axis on B does not zero A's reported gross in WY.
    sim_dg = Simulation(
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WY"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_gross_unearned_income",
                        "index": 1,
                        "min": 2_500,
                        "max": 2_500,
                        "count": 1,
                        "period": "month:2026-07:1",
                    }
                ]
            ],
        }
    )
    elig_dg = sim_dg.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    del sim_dg
    gc.collect()
    assert [bool(elig_dg[0]), bool(elig_dg[1])] == [False, True]

    # 2 (P1 #7b): Perpendicular 3-point VA assessment axis x 1-point age axis does not crash and keeps exact cents.
    sim_perp = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "va_medicaid_ltss_home_tax_assessed_value",
                        "min": 752_000.00,
                        "max": 752_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ],
                [
                    {
                        "name": "age",
                        "min": 70,
                        "max": 70,
                        "count": 1,
                        "period": YEAR,
                    }
                ],
            ],
        }
    )
    assert list(sim_perp.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        False,
        False,
    ]
    del sim_perp
    gc.collect()

    # 3 (P1 #8a & #8b): Swept July VA assessment carries into August when unrelated B supplies August,
    # and post-build correction propagates across ALL replicated axis cells.
    sim_sw = Simulation(
        situation={
            "people": {
                "a": {
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                },
                "b": {
                    "va_medicaid_ltss_home_tax_assessed_value": {"2026-08": 500_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-08": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "va_medicaid_ltss_home_tax_assessed_value",
                        "index": 0,
                        "min": 752_000.00,
                        "max": 752_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_sw.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0::2]
    ) == [
        True,
        False,
        False,
    ]
    assert list(
        sim_sw.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0::2]
    ) == [True, False, False]
    sim_sw.set_input(
        "va_medicaid_ltss_home_tax_assessed_value",
        PERIOD,
        np.array([752_100.0, 0.0, 752_100.0, 0.0, 752_100.0, 0.0]),
    )
    assert list(
        sim_sw.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0::2]
    ) == [False, False, False]
    del sim_sw
    gc.collect()

    # 4 (P1 #8c & #8d): Named-branch update propagates July -> August without mutating default branch,
    # and explicit August update propagates August -> synthesized September.
    sim_br = Simulation(
        situation={
            "people": {
                "a": {
                    "va_medicaid_ltss_home_tax_assessed_value": {PERIOD: 752_000.0},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                },
                "b": {
                    "va_medicaid_ltss_home_tax_assessed_value": {
                        "2026-08": 500_000.0,
                        "2026-09": 500_000.0,
                    },
                    "medicaid_ltss_home_ownership_share": {
                        "2026-08": 1.0,
                        "2026-09": 1.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert bool(sim_br.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])
    br = sim_br.get_branch("alt")
    br.set_input(
        "va_medicaid_ltss_home_tax_assessed_value",
        PERIOD,
        np.array([752_100.0, 0.0]),
    )
    assert not bool(br.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])
    del br
    gc.collect()
    assert bool(sim_br.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])
    sim_br.set_input(
        "va_medicaid_ltss_home_tax_assessed_value",
        "2026-08",
        np.array([752_100.0, 500_000.0]),
    )
    assert not bool(
        sim_br.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0]
    )
    del sim_br
    gc.collect()

    # 5 (P1 #9a): Reformed direct gross variable keeps caller's explicit $2,500 input (not redirected away).
    class _WyGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD

                def formula(person, period, parameters):
                    return 3_200.0

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_ref1 = Simulation(
        reform=_WyGrossReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 2_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert bool(sim_ref1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_ref1
    gc.collect()

    # 6 (P1 #9b): Reformed QIT-adjusted income ($4,000) does NOT add stale residual from $132,000.02 reported gross.
    class _VaQitReform(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD

                def formula(person, period, parameters):
                    return 4_000.0

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_ref2 = Simulation(
        reform=_VaQitReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 132_000.02
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_558.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert bool(sim_ref2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round6_regressions():
    """Guard all 8 P1 findings from Batch 8 Round-6 review."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, USD, Person, Variable

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P1 #1): VA birthday handling does not cross households when an unrelated
    # person supplies age while the ICF/IID applicant supplies birth_year/month/day.
    va_solo = {
        "people": {
            "a": {
                "birth_year": {YEAR: 2005},
                "social_security_birth_month": {YEAR: 8},
                "social_security_birth_day": {YEAR: 15},
                "va_medicaid_ltss_is_icf_iid": {"2026-08": True},
                "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
            }
        },
        "marital_units": {"m1": {"members": ["a"]}},
        "households": {"h1": {"members": ["a"], "state_code": {YEAR: "VA"}}},
    }
    va_mixed = {
        "people": {
            **va_solo["people"],
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
        },
    }
    assert (
        Simulation(situation=va_solo)
        .calculate("medicaid_ltss_financial_pathway", "2026-08")
        .decode_to_str()[0]
        == Simulation(situation=va_mixed)
        .calculate("medicaid_ltss_financial_pathway", "2026-08")
        .decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 2 (P1 #4): PA does not mix student calculations across different budget windows
    # (verifies BOTH rows: [True, False]).
    sim_pa_two_win = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 3_000.0,
                        "2026-07": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-07": 400.0},
                    "pa_medicaid_ltss_mno_budget_start_offset": {"2026-07": 0},
                },
                "b": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 3_000.0,
                        "2026-07": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-07": 400.0},
                    "pa_medicaid_ltss_mno_budget_start_offset": {"2026-07": 3},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    pa_win_res = list(
        sim_pa_two_win.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    )
    del sim_pa_two_win
    gc.collect()
    assert pa_win_res == [True, False]

    # 3 (P1 #6): New branch inherits parent's updated August carry-forward for September.
    sim_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-07": 750_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_home_market_value": {"2026-09": 700_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-09": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    sim_br.set_input(
        "medicaid_ltss_home_market_value", "2026-08", [751_000.0, 700_000.0]
    )
    br_child = sim_br.get_branch("child_edit_jul")
    del sim_br
    gc.collect()
    br_child.set_input(
        "medicaid_ltss_home_market_value", "2026-07", [752_100.0, 700_000.0]
    )
    assert bool(br_child.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0])
    del br_child
    gc.collect()

    # 7 (P1 #7): WY QIT precision works in both directions:
    # (a) reform setting gross to $265,126 does NOT inherit stale -$0.01 reported residual;
    # (b) direct post-build set_input of $265,125.99 preserves -$0.01 residual.
    class _WyGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 265_126.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_wy_ref = Simulation(
        reform=_WyGrossReform,
        situation={
            "people": {
                "w": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 265_125.99
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 262_144.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["w"]}},
            "households": {"h1": {"members": ["w"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert not bool(sim_wy_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_wy_ref
    gc.collect()

    sim_wy_post = Simulation(
        situation={
            "people": {
                "w": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 262_144.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["w"]}},
            "households": {"h1": {"members": ["w"], "state_code": {YEAR: "WY"}}},
        }
    )
    sim_wy_post.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [265_125.99])
    assert bool(sim_wy_post.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_wy_post
    gc.collect()

    # 8 (P1 #8): Countable-income inputs do not bypass reforms (June-ended formula OR
    # post-build write followed by delete_arrays).
    class _CiJuneEndedReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                end = "2026-06-30"

            self.update_variable(medicaid_ltss_countable_income)

    sim_ci_end = Simulation(
        reform=_CiJuneEndedReform,
        situation={
            "people": {
                "v": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_200.0},
                }
            },
            "marital_units": {"m1": {"members": ["v"]}},
            "households": {"h1": {"members": ["v"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert float(
        sim_ci_end.calculate("medicaid_ltss_countable_income_override", PERIOD)[0]
    ) == pytest.approx(-1.0)
    del sim_ci_end
    gc.collect()

    class _CiFixed3200Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula_2026_01_01(person, period, parameters):
                    return np.full(person.count, 3_200.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_ci_del = Simulation(
        reform=_CiFixed3200Reform,
        situation={
            "people": {
                "v": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m1": {"members": ["v"]}},
            "households": {"h1": {"members": ["v"], "state_code": {YEAR: "VA"}}},
        },
    )
    sim_ci_del.set_input("medicaid_ltss_countable_income", PERIOD, [2_500.0])
    sim_ci_del.get_holder("medicaid_ltss_countable_income").delete_arrays(PERIOD)
    assert (
        sim_ci_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )


def test_batch8_round7_regressions():
    """Verify Batch 8 Round-7 Core, mutation, branch, and reform invariants."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (VA prior-year birth_year test migrated to medicaid_ltss_financial_pathway.yaml)

    # 2 (P1 #6): Child forked BEFORE parent's August edit retains July->Sept carry-forward
    # independently of parent's post-fork mutation.
    sim_iso = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-07": 750_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_home_market_value": {"2026-09": 700_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-09": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    br_before = sim_iso.get_branch("forked_before_aug")
    sim_iso.set_input(
        "medicaid_ltss_home_market_value", "2026-08", [750_000.0, 700_000.0]
    )
    br_before.set_input(
        "medicaid_ltss_home_market_value", "2026-07", [752_100.0, 700_000.0]
    )
    assert not bool(
        br_before.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0]
    )
    del br_before
    gc.collect()
    assert bool(sim_iso.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0])
    del sim_iso
    gc.collect()

    # 3 (P1 #7): Direct $265,125.99 WY input retains -$0.01 residual even when a
    # gross-income reform is active -> $2,981.99 <= $2,982 passes.
    class _WyGrossReform2(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_wy_both = Simulation(
        reform=_WyGrossReform2,
        situation={
            "people": {
                "w": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 265_125.99},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 262_144.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["w"]}},
            "households": {"h1": {"members": ["w"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert bool(sim_wy_both.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_wy_both
    gc.collect()

    # 4 (P1 #8 & #9): Editing July care cost preserves submitted countable-income override;
    # full delete_arrays() clears stale pathway cache.
    sim_inv = Simulation(
        situation={
            "people": {
                "v": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_countable_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m1": {"members": ["v"]}},
            "households": {"h1": {"members": ["v"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert (
        sim_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    sim_inv.set_input("medicaid_ltss_cost_of_care", PERIOD, [2_900.0])
    assert (
        sim_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    sim_inv.get_holder("medicaid_ltss_countable_income").delete_arrays()
    assert (
        sim_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    del sim_inv
    gc.collect()

    # 5 (P1 #10): VA spenddown honors active countable-income reform even when reported gross > 0.
    class _Ci4500Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula_2026_01_01(person, period, parameters):
                    return np.full(person.count, 4_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_va_ref = Simulation(
        reform=_Ci4500Reform,
        situation={
            "people": {
                "v": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["v"]}},
            "households": {"h1": {"members": ["v"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert not bool(sim_va_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_va_ref
    gc.collect()

    # 6 (P1 #11): Future Jan 2027 reform does NOT disable July 2026 sparse redirection.
    class _CiFuture2027Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula_2027_01_01(person, period, parameters):
                    return np.full(person.count, 9_999.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_fut = Simulation(
        reform=_CiFuture2027Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 2_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert list(
        sim_fut.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]


def test_batch8_round8_regressions():
    """Verify all 8 Batch 8 Round-8 P1 fixes and P2 #2 WY direct-gross precision isolation."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (P1 #1): PA monthly ssi inputs consume student cap; VA explicit prior attendance consumes student cap.
    pa_ssi_months = {f"2026-{m:02d}": 100.0 for m in range(1, 6)}
    pa_earn_months = {f"2026-{m:02d}": 2_410.0 for m in range(1, 6)}
    pa_earn_months["2026-07"] = 2_410.0
    pa_att_months = {f"2026-{m:02d}": True for m in range(1, 8)}
    pa_ssi_sim = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 19},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi": pa_ssi_months,
                    "medicaid_ltss_is_ssi_regularly_attending_student": pa_att_months,
                    "medicaid_ltss_reported_gross_earned_income": pa_earn_months,
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 1_800.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert (
        bool(pa_ssi_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    del pa_ssi_sim
    gc.collect()

    # 2 (P1 #2 / R19 P1 #1): PA 10-year-old elementary student does NOT get grade 7-12
    # federal SSI student exclusion via fallback, whereas VA approved SPA VA-24-0004 § C
    # grants the 100% earned-income disregard to any medically needy child < 19 who is
    # a student (and denies it when is_full_time_student is False).
    va_pa_elem = Simulation(
        situation={
            "people": {
                "pa_elem": {
                    "age": {YEAR: 10},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 500.0},
                },
                "va_nonstudent": {
                    "age": {YEAR: 10},
                    "is_full_time_student": {YEAR: False},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 500.0},
                },
                "va_student": {
                    "age": {YEAR: 10},
                    "is_full_time_student": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["pa_elem"]},
                "m2": {"members": ["va_nonstudent"]},
                "m3": {"members": ["va_student"]},
            },
            "households": {
                "h1": {"members": ["pa_elem"], "state_code": {YEAR: "PA"}},
                "h2": {
                    "members": ["va_nonstudent", "va_student"],
                    "state_code": {YEAR: "VA"},
                },
            },
        }
    )
    assert list(
        va_pa_elem.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, True]
    del va_pa_elem
    gc.collect()

    # 3 (P1 #3): VA under-18 applicant with community spouse is exempt from resource test.
    va_u18_cs = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 17},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 250_000.0},
                },
                "b": {
                    "age": {YEAR: 17},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 250_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert list(
        va_u18_cs.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    ) == [True, True]
    del va_u18_cs
    gc.collect()

    # 4 (P1 #4): IRWE age check honors supplied birth_year (1950 -> 75 >= 65 -> no IRWE without prior receipt).
    va_irwe_by = Simulation(
        situation={
            "people": {
                "a": {
                    "birth_year": {YEAR: 1950},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_earned_income": {"2026-01": 3_000.0},
                    "medicaid_ltss_impairment_related_work_expenses": {
                        "2026-01": 200.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-01": 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert (
        float(
            va_irwe_by.calculate(
                "medicaid_ltss_excluded_impairment_related_work_expenses", "2026-01"
            )[0]
        )
        == 0.0
    )
    assert (
        bool(va_irwe_by.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])
        is False
    )
    del va_irwe_by
    gc.collect()

    # 5 (P1 #5): Full deletion in child branch clears inherited cached pathway.
    br_parent = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert (
        br_parent.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    br_child = br_parent.get_branch("child_del")
    del br_parent
    gc.collect()
    br_child.delete_arrays("medicaid_ltss_countable_income")
    assert (
        br_child.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    del br_child
    gc.collect()

    # 6 (P1 #6): Direct clone preserves carry-forward edits cleanly (no overwrite of explicit September).
    clone_src = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-07": 750_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-09": 500_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    clone_src.set_input(
        "medicaid_ltss_home_market_value", "2026-09", [700_000.0, 500_000.0]
    )
    cloned = clone_src.clone()
    del clone_src
    gc.collect()
    cloned.set_input(
        "medicaid_ltss_home_market_value", "2026-08", [900_000.0, 500_000.0]
    )
    assert (
        bool(cloned.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0])
        is True
    )

    # 7 (P1 #7): Sparse gross/countable income under active reform preserves other row's formula;
    # future 2027 countable-income axis does NOT disable July 2026 sparse redirection.
    class _WyGross5000Reform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $5,000 gross"

                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    wy_mix_ref = Simulation(
        reform=_WyGross5000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 2_500.0},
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
                "h1": {"members": ["a"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WY"}},
            },
        },
    )
    assert list(
        wy_mix_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del wy_mix_ref
    gc.collect()

    va_fut_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 2_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA", "2027": "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA", "2027": "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_countable_income",
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "count": 2,
                        "period": "2027-07",
                    }
                ]
            ],
        }
    )
    assert list(
        va_fut_ax.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]
    del va_fut_ax
    gc.collect()

    # 8 (P1 #8): VA branch formula reform on countable_income governs pathway selection too.
    va_base = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 2_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )

    class _VaCi4500Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $4,500 CI"

                def formula(person, period, parameters):
                    return np.full(person.count, 4_500.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_countable_income)

    va_br = va_base.get_branch("ci_4500")
    va_br.tax_benefit_system = _VaCi4500Reform(va_base.tax_benefit_system.clone())
    del va_base
    gc.collect()
    assert (
        va_br.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    del va_br
    gc.collect()

    # P2 #2: WY direct gross $265,126.00 does NOT inherit override's -$0.01 precision residual.
    wy_prec = Simulation(
        reform=_WyGross5000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 265_126.00},
                    "medicaid_ltss_gross_unearned_income_override": {
                        PERIOD: 265_125.99
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 262_144.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert (
        bool(wy_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )


def test_batch8_round9_regressions():
    """Verify all 11 Batch 8 Round-9 fixes (8 P1 + 3 P2)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: One VA applicant's explicit False on prior_month_student_exclusion_eligible
    # does NOT suppress another applicant's prior-month student-cap consumption.
    sim_stu = Simulation(
        situation={
            "people": {
                "explicit_false": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_ssi_regularly_attending_student": {
                        "2026-01": True,
                        "2026-02": True,
                        "2026-03": True,
                        "2026-04": True,
                        "2026-05": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_prior_month_student_exclusion_eligible": {
                        "2026-01": False,
                        "2026-02": False,
                        "2026-03": False,
                        "2026-04": False,
                        "2026-05": False,
                    },
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 2_410.0,
                        PERIOD: 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 200.0},
                },
                "omitted_flag": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_ssi_regularly_attending_student": {
                        "2026-01": True,
                        "2026-02": True,
                        "2026-03": True,
                        "2026-04": True,
                        "2026-05": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 2_410.0,
                        PERIOD: 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 200.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["explicit_false"]},
                "m2": {"members": ["omitted_flag"]},
            },
            "households": {
                "h1": {"members": ["explicit_false"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["omitted_flag"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    stu_elig = sim_stu.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    del sim_stu
    gc.collect()
    # explicit_false has full $2,410 July exclusion -> (3500-2410-85)/2 = 502.50 - 200 = 302.50 <= 421.94 -> True
    # omitted_flag exhausted $9,730 annual cap in Jan-May -> (3500-85)/2 = 1707.50 - 200 = 1507.50 > 421.94 -> False
    assert bool(stu_elig[0]) is True
    assert bool(stu_elig[1]) is False

    # P1 #2: Adding PA monthly SSI via set_input invalidates cached July eligibility.
    sim_pa_ssi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 2_410.0,
                        PERIOD: 5_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 100.0},
                    "pa_medicaid_ltss_mno_budget_months": {PERIOD: 1},
                    "pa_medicaid_ltss_mno_shortened_budget_permitted": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert (
        bool(sim_pa_ssi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )
    for pm in ("2026-01", "2026-02", "2026-03", "2026-04", "2026-05"):
        sim_pa_ssi.set_input("ssi", pm, [100.0])
    assert (
        bool(sim_pa_ssi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    del sim_pa_ssi
    gc.collect()

    # P1 #3: One applicant's explicit age=40 does NOT disable another applicant's birth_year=1950 for IRWE.
    sim_irwe = Simulation(
        situation={
            "people": {
                "young": {
                    "age": {YEAR: 40},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 500.0},
                    "medicaid_ltss_impairment_related_work_expenses": {PERIOD: 200.0},
                },
                "elder_by": {
                    "birth_year": {YEAR: 1950},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 500.0},
                    "medicaid_ltss_impairment_related_work_expenses": {PERIOD: 200.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["young"]},
                "m2": {"members": ["elder_by"]},
            },
            "households": {
                "h1": {"members": ["young"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["elder_by"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    irwe_vals = sim_irwe.calculate(
        "medicaid_ltss_excluded_impairment_related_work_expenses", PERIOD
    )
    del sim_irwe
    gc.collect()
    assert np.isclose(float(irwe_vals[0]), 200.0)
    assert np.isclose(float(irwe_vals[1]), 0.0)

    # P1 #4: Reopening an existing named branch does NOT reset its carry-forward metadata.
    sim_reopen = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-07": 750_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_home_market_value": {"2026-09": 700_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-09": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    b1 = sim_reopen.get_branch("b1")
    # Explicit Sept write detaches Sept from July/Aug carry-forward on b1.
    b1.set_input("medicaid_ltss_home_market_value", "2026-09", [700_000.0, 700_000.0])
    del b1
    gc.collect()
    # Reopen b1 via get_branch("b1") and update August -> MUST NOT overwrite Sept $700,000!
    b1_again = sim_reopen.get_branch("b1")
    del sim_reopen
    gc.collect()
    b1_again.set_input(
        "medicaid_ltss_home_market_value", "2026-08", [900_000.0, 700_000.0]
    )
    assert np.isclose(
        float(b1_again.calculate("medicaid_ltss_home_market_value", "2026-09")[0]),
        700_000.0,
    )
    del b1_again
    gc.collect()

    # P1 #5: Branch-local holder deletion on child does NOT erase inherited parent companion override.
    sim_del_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    child_del = sim_del_br.get_branch("child_del")
    del sim_del_br
    gc.collect()
    child_del.set_input("medicaid_ltss_countable_income", PERIOD, [2_000.0])
    assert (
        child_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    # Delete ONLY child_del's branch-local countable-income entry -> falls back to inherited $4,000!
    child_del.get_holder("medicaid_ltss_countable_income").delete_arrays(
        PERIOD, branch_name="child_del"
    )
    assert (
        child_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    del child_del
    gc.collect()

    # P1 #6: Income axes do NOT zero unswept applicants (with or without reform).
    class _WyGross5000(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $5,000"

                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    sim_wy_ax = Simulation(
        reform=_WyGross5000,
        situation={
            "people": {
                "swept": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "unswept": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["swept"]},
                "m2": {"members": ["unswept"]},
            },
            "households": {
                "h1": {"members": ["swept"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["unswept"], "state_code": {YEAR: "WY"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_gross_unearned_income",
                        "period": PERIOD,
                        "index": 0,
                        "min": 2_000.0,
                        "max": 2_500.0,
                        "count": 2,
                    }
                ]
            ],
        },
    )
    wy_ax_vals = list(
        sim_wy_ax.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    )
    del sim_wy_ax
    gc.collect()
    assert np.allclose(wy_ax_vals, [2_000.0, 5_000.0, 2_500.0, 5_000.0])

    # Same-month VA countable-income axis WITHOUT reform keeps unswept applicant's $3,500 income!
    sim_va_ax = Simulation(
        situation={
            "people": {
                "swept": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "unswept": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["swept"]},
                "m2": {"members": ["unswept"]},
            },
            "households": {
                "h1": {"members": ["swept"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["unswept"], "state_code": {YEAR: "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_countable_income",
                        "period": PERIOD,
                        "index": 0,
                        "min": 2_000.0,
                        "max": 2_500.0,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    va_ax_vals = list(sim_va_ax.calculate("medicaid_ltss_countable_income", PERIOD))
    del sim_va_ax
    gc.collect()
    assert np.allclose(va_ax_vals, [2_000.0, 3_500.0, 2_500.0, 3_500.0])

    # P1 #7: Sparse reform fallback respects defined_for and gov.abolitions.
    class _WyDefinedForReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "is_blind"
                label = "Blind-only $5,000"

                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    sim_df = Simulation(
        reform=_WyDefinedForReform,
        situation={
            "people": {
                "supplied": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "omitted_not_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "omitted_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["supplied"]},
                "m2": {"members": ["omitted_not_blind"]},
                "m3": {"members": ["omitted_blind"]},
            },
            "households": {
                "h1": {"members": ["supplied"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["omitted_not_blind"], "state_code": {YEAR: "WY"}},
                "h3": {"members": ["omitted_blind"], "state_code": {YEAR: "WY"}},
            },
        },
    )
    df_vals = list(sim_df.calculate("medicaid_ltss_gross_unearned_income", PERIOD))
    del sim_df
    gc.collect()
    assert np.allclose(df_vals, [2_000.0, 0.0, 5_000.0])

    # P1 #8: Pathway and special-income eligibility BOTH honor countable-income reform
    # lowering inherited $4,500 override to $2,500.
    class _VaCi2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $2,500 CI"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_countable_income)

    va_hi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 4_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    va_low_br = va_hi.get_branch("ci_2500")
    va_low_br.tax_benefit_system = _VaCi2500Reform(va_hi.tax_benefit_system.clone())
    del va_hi
    gc.collect()
    assert (
        va_low_br.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert (
        bool(va_low_br.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    )
    del va_low_br
    gc.collect()

    # P2 #2: VA spenddown reads direct gross precision residual for $131,072.01 (Jan Group I limit $410.05).
    sim_va_dir_g = Simulation(
        reform=_WyGross5000,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_gross_unearned_income": {"2026-01": 131_072.01},
                    "medicaid_ltss_cost_of_care": {"2026-01": 130_641.96},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        },
    )
    # $131,072.01 - $20 - $130,641.96 = $410.05 <= $410.05 -> True!
    assert (
        bool(sim_va_dir_g.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])
        is True
    )
    del sim_va_dir_g
    gc.collect()

    # P2 #3: Direct countable income and unused override have separate precision residuals.
    sim_va_ci_sep = Simulation(
        reform=_VaCi2500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 265_126.00},
                    "medicaid_ltss_countable_income_override": {PERIOD: 265_125.99},
                    "medicaid_ltss_cost_of_care": {PERIOD: 264_684.05},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        },
    )
    # $265,126.00 - $20 - $264,684.05 = $421.95 > $421.94 (July VA Group I limit) -> False!
    assert (
        bool(sim_va_ci_sep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )


def test_batch8_round10_regressions():
    """Verify all 5 Batch 8 Round-10 fixes (SSI source mutation/deletion, child deletion preserving inherited sparse reform mask, age=0 at construction, aliased person dict on axis, explicit QIT-adjusted income vs gross residual)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH, USD

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Editing & deleting annual ssi_unearned_income refreshes cached WY December LTSS result.
    sim_wy_ssi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-12": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-12": 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WY"}}},
        }
    )
    assert float(
        sim_wy_ssi.calculate("medicaid_ltss_gross_unearned_income", "2026-12")[0]
    ) == pytest.approx(0.0)
    assert bool(sim_wy_ssi.calculate("is_medicaid_ltss_income_eligible", "2026-12")[0])
    sim_wy_ssi.set_input("ssi_unearned_income", YEAR, [48_000.0])
    assert float(
        sim_wy_ssi.calculate("medicaid_ltss_gross_unearned_income", "2026-12")[0]
    ) == pytest.approx(4_000.0)
    assert not bool(
        sim_wy_ssi.calculate("is_medicaid_ltss_income_eligible", "2026-12")[0]
    )
    sim_wy_ssi.get_holder("ssi_unearned_income").delete_arrays(YEAR)
    assert float(
        sim_wy_ssi.calculate("medicaid_ltss_gross_unearned_income", "2026-12")[0]
    ) == pytest.approx(0.0)
    assert bool(sim_wy_ssi.calculate("is_medicaid_ltss_income_eligible", "2026-12")[0])
    del sim_wy_ssi
    gc.collect()

    # P1 #2: Child-local delete_arrays() & month-specific delete after dense child write preserve parent's sparse reform mask.
    class _VaCi4800Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed countable income"

                def formula(person, period, parameters):
                    return np.full(person.count, 4_800.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_par = Simulation(
        reform=_VaCi4800Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 2_200.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert list(
        sim_par.calculate("medicaid_ltss_countable_income", PERIOD)
    ) == pytest.approx([2_200.0, 4_800.0])
    child1 = sim_par.get_branch("b8_r10_c1")
    child1.get_holder("medicaid_ltss_countable_income").delete_arrays(
        branch_name="b8_r10_c1"
    )
    assert list(
        child1.calculate("medicaid_ltss_countable_income", PERIOD)
    ) == pytest.approx([2_200.0, 4_800.0])
    assert list(
        child1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    del child1
    gc.collect()

    child2 = sim_par.get_branch("b8_r10_c2")
    del sim_par
    gc.collect()
    child2.set_input("medicaid_ltss_countable_income", PERIOD, [1_000.0, 1_000.0])
    assert list(
        child2.calculate("medicaid_ltss_countable_income", PERIOD)
    ) == pytest.approx([1_000.0, 1_000.0])
    child2.get_holder("medicaid_ltss_countable_income").delete_arrays(
        PERIOD, branch_name="b8_r10_c2"
    )
    assert list(
        child2.calculate("medicaid_ltss_countable_income", PERIOD)
    ) == pytest.approx([2_200.0, 4_800.0])
    del child2
    gc.collect()

    # P1 #3: Explicit age=0 at construction with LTSS inputs added via set_input -> SPECIAL_INCOME.
    sim_age0 = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 0}, "is_ssi_aged_blind_disabled": {YEAR: True}}
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    sim_age0.set_input("medicaid_ltss_setting", "2026-01", ["INSTITUTIONAL"])
    sim_age0.set_input("medicaid_ltss_waiver", "2026-01", ["NONE"])
    sim_age0.set_input(
        "medicaid_ltss_non_delaware_assistance_unit_size", "2026-01", [1]
    )
    assert (
        sim_age0.calculate(
            "medicaid_ltss_financial_pathway", "2026-01"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    del sim_age0
    gc.collect()

    # P2 #1: Reusing the same person dict across two people does not alias student-axis markers.
    shared_p = {
        "age": {YEAR: 20},
        "is_ssi_aged_blind_disabled": {YEAR: True},
        "meets_ssi_disability_criteria": {YEAR: True},
        "is_full_time_student": {YEAR: True},
        "medicaid_ltss_is_ssi_regularly_attending_student": {
            "2026-01": True,
            "2026-02": True,
            "2026-03": True,
            "2026-04": True,
            "2026-05": True,
        },
        "medicaid_ltss_setting": {"2026-05": "INSTITUTIONAL"},
        "medicaid_ltss_waiver": {"2026-05": "NONE"},
        "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-05": 1},
        "medicaid_ltss_reported_gross_earned_income": {
            "2026-01": 2_410.0,
            "2026-02": 2_410.0,
            "2026-03": 2_410.0,
            "2026-04": 2_410.0,
            "2026-05": 3_200.0,
        },
        "medicaid_ltss_cost_of_care": {"2026-05": 20.0},
    }
    sim_alias = Simulation(
        situation={
            "people": {"a": shared_p, "b": shared_p},
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_prior_month_student_exclusion_eligible",
                        "period": "2026-01",
                        "index": 0,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    # Only person a's Jan prior-month flag is swept (False -> True, True -> False);
    # person b keeps omitted default (all 4 prior months count -> False in both cells).
    elig_alias = [
        bool(x)
        for x in sim_alias.calculate("is_medicaid_ltss_income_eligible", "2026-05")
    ]
    del sim_alias
    gc.collect()
    assert elig_alias == [True, False, False, False]

    # P2 #2: Gross-income residual does not alter explicitly supplied QIT-adjusted income.
    sim_va_qit_exp = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_gross_unearned_income": {"2026-01": 262_144.01},
                    "medicaid_ltss_qit_adjusted_unearned_income": {
                        "2026-01": 262_144.00
                    },
                    "medicaid_ltss_cost_of_care": {"2026-01": 261_713.95},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    # $262,144.00 - $20 - $261,713.95 = $410.05 <= $410.05 -> True!
    assert (
        bool(sim_va_qit_exp.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])
        is True
    )


def test_batch8_round11_regressions():
    """Verify all 4 Batch 8 Round-11 findings (nested-branch & containing-year delete_arrays sparse-mask inheritance, sparse QIT-adjusted override isolation, PA SSI-method interest exclusion, and non-LTSS age-marker zero cache eviction)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: Deleting a leaf override on a nested branch inherits immediate parent's
    # dense [1040, 1060] rather than applying grandparent's sparse mask.
    class _ReformedGrossUnearned(Variable):
        def formula(person, period, parameters):
            return person("medicaid_ltss_reported_gross_unearned_income", period) + 50.0

    class _ReformGross(Reform):
        def apply(self):
            self.update_variable(_ReformedGrossUnearned)

    _ReformedGrossUnearned.__name__ = "medicaid_ltss_gross_unearned_income"
    sim_nested = Simulation(
        reform=_ReformGross,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 1_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_800.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_800.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert list(
        sim_nested.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_000.0, 4_850.0])
    parent_br = sim_nested.get_branch("parent_dense")
    parent_br.set_input(
        "medicaid_ltss_gross_unearned_income", PERIOD, [1_040.0, 1_060.0]
    )
    assert list(
        parent_br.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_040.0, 1_060.0])
    leaf_br = parent_br.get_branch("leaf_override")
    del parent_br
    gc.collect()
    leaf_br.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [2_000.0, 2_100.0])
    assert list(
        leaf_br.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([2_000.0, 2_100.0])
    leaf_br.get_holder("medicaid_ltss_gross_unearned_income").delete_arrays(
        PERIOD, branch_name=leaf_br.branch_name
    )
    assert list(
        leaf_br.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_040.0, 1_060.0])
    del leaf_br
    gc.collect()

    # P1 #1b: Deleting by containing YEAR on a child branch restores parent's sparse fallback.
    sparse_child = sim_nested.get_branch("sparse_child_yr_del")
    del sim_nested
    gc.collect()
    sparse_child.set_input(
        "medicaid_ltss_gross_unearned_income", PERIOD, [2_000.0, 2_100.0]
    )
    assert list(
        sparse_child.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([2_000.0, 2_100.0])
    sparse_child.get_holder("medicaid_ltss_gross_unearned_income").delete_arrays(
        YEAR, branch_name=sparse_child.branch_name
    )
    assert list(
        sparse_child.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_000.0, 4_850.0])
    del sparse_child
    gc.collect()

    # P1 #2: Sparse QIT-adjusted unearned income for Applicant 0 does NOT zero Applicant 1's income.
    sim_qit_sparse = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert list(
        sim_qit_sparse.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [True, False]
    del sim_qit_sparse
    gc.collect()

    # P2 #1: Household with ONLY explicit age marker and NO LTSS calculation never evicts unrelated caches.
    sim_non_ltss = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 40},
                    "employment_income": {YEAR: 50_000.0},
                }
            },
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "CA"}}},
        }
    )
    agi_h = sim_non_ltss.get_holder("adjusted_gross_income")
    sim_non_ltss.calculate("adjusted_gross_income", YEAR)
    assert agi_h.get_array(YEAR) is not None
    # Mutating an unrelated input (e.g. state_code) must NOT evict adjusted_gross_income via LTSS hooks.
    sim_non_ltss.set_input("medicaid_ltss_home_market_value", PERIOD, [100_000.0])
    del sim_non_ltss
    gc.collect()
    assert agi_h.get_array(YEAR) is not None


def test_batch8_round12_regressions():
    """Verify Batch 8 Round-12 Core/mutation/dump-restore/precision fixes (P1 #1 branch-time
    sparse mask snapshot, P1 #2 annual-aggregate invalidation preserving monthly inputs,
    P1 #3 deleting source month undoes synthesized carry-forward, P1 #4 sparse QIT dump/restore
    row isolation, P1 #10 direct gross set_input residual update, and P2 #1 child-only LTSS
    not triggering root AGI eviction)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )
    from policyengine_us.model_api import MONTH, Person, Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Child deletion after a post-branch parent dense write restores the child's
    # branch-time snapshot of parent's original sparse mask [1000, 4850] -> [True, False].
    class _VaGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return np.full(person.count, 4_850.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_p1 = Simulation(
        reform=_VaGrossReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert list(
        sim_p1.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_000.0, 4_850.0])
    ch_p1 = sim_p1.get_branch("b8_r12_ch")
    ch_p1.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [2_000.0, 2_000.0])
    # Post-branch dense write on parent must NOT corrupt child's branch-time snapshot.
    sim_p1.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [2_500.0, 2_500.0])
    del sim_p1
    gc.collect()
    ch_p1.get_holder("medicaid_ltss_gross_unearned_income").delete_arrays(
        YEAR, branch_name="b8_r12_ch"
    )
    assert list(
        ch_p1.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_000.0, 4_850.0])
    assert list(
        ch_p1.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del ch_p1
    gc.collect()

    # P1 #2: Caching an annual aggregate over 12 monthly $4,000 reports and deleting an
    # unrelated July home-value input must NOT delete the supplied July monthly income report.
    sim_p2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 4_000.0 for m in range(1, 13)
                    },
                    "medicaid_ltss_home_market_value": {PERIOD: 100_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert not bool(sim_p2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    assert float(
        sim_p2.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)[0]
    ) == pytest.approx(48_000.0)
    sim_p2.get_holder("medicaid_ltss_home_market_value").delete_arrays(PERIOD)
    assert float(
        sim_p2.calculate("medicaid_ltss_reported_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(sim_p2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_p2
    gc.collect()

    # P1 #3: Deleting applicant A's July $4,000 source report clears A's synthesized August carry-forward.
    sim_p3 = Simulation(
        situation={
            "people": {
                "a": {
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
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                },
                "b": {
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
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert list(
        sim_p3.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [False, True]
    sim_p3.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-07"
    )
    assert list(
        sim_p3.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [True, True]
    del sim_p3
    gc.collect()

    # P1 #4: Sparse QIT-adjusted override retains row isolation across Core dump_simulation + restore_simulation.
    import tempfile

    sim_p4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert list(
        sim_p4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    with tempfile.TemporaryDirectory() as td:
        for pop in sim_p4.populations.values():
            for vn, hh in list(getattr(pop, "_holders", {}).items()):
                if getattr(hh.variable, "value_type", None) is str:
                    hh.delete_arrays()
        dump_simulation(sim_p4, td)
        rest_p4 = restore_simulation(td, sim_p4.tax_benefit_system)
        rest_p4.get_holder("is_medicaid_ltss_income_eligible").delete_arrays(PERIOD)
        assert list(
            rest_p4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
        ) == [True, False]
    del sim_p4
    gc.collect()

    # P1 #10: Direct set_input update on medicaid_ltss_gross_unearned_income updates override residual.
    sim_p10 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 200_000.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 199_558.07},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_p10.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_p10.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [200_000.02])
    assert not bool(sim_p10.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_p10
    gc.collect()

    # P2 #1: Child-only LTSS calculation does NOT cause a root write to evict root AGI cache.
    sim_root = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 50_000.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "CA"}}},
        }
    )
    root_agi_h = sim_root.get_holder("adjusted_gross_income")
    sim_root.calculate("adjusted_gross_income", YEAR)
    assert root_agi_h.get_array(YEAR) is not None
    ch_ltss = sim_root.get_branch("child_ltss_only")
    ch_ltss.calculate("medicaid_ltss_financial_pathway", PERIOD)
    del ch_ltss
    gc.collect()
    sim_root.set_input("medicaid_ltss_home_market_value", PERIOD, [100_000.0])
    del sim_root
    gc.collect()
    assert root_agi_h.get_array(YEAR) is not None


def test_batch8_round13_regressions():
    """Verify Batch 8 Round-13 disk-eviction, branch/restore carry-forward delete,
    sparse PA gross reform interest isolation, and ssi_unearned_income precedence."""
    import errno
    import tempfile

    from policyengine_core.reforms import Reform
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )
    from policyengine_us.model_api import MONTH, Person, Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Disk-backed ENOSPC during annual cache eviction must NOT delete July monthly input.
    with tempfile.TemporaryDirectory() as td_disk:
        sim_disk = Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                        "medicaid_ltss_reported_gross_unearned_income": {
                            f"2026-{m:02d}": 4_000.0 for m in range(1, 13)
                        },
                        "medicaid_ltss_home_market_value": {PERIOD: 100_000.0},
                    }
                },
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
            }
        )
        # Switch holder to genuine Core OnDiskStorage and cache annual aggregate.
        from policyengine_core import periods as pe_periods
        from policyengine_core.data_storage import OnDiskStorage

        inc_h = sim_disk.get_holder("medicaid_ltss_reported_gross_unearned_income")
        inc_h._disk_storage = OnDiskStorage(td_disk)
        assert float(
            sim_disk.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)[0]
        ) == pytest.approx(48_000.0)
        # Put BOTH annual cache AND July input onto disk storage (removing July
        # from memory storage) and inject ENOSPC on any disk put while evicting.
        july_p = pe_periods.period(PERIOD)
        july_arr = inc_h.get_array(july_p, branch_name="default").copy()
        inc_h._disk_storage.put(
            july_arr,
            july_p,
            branch_name="default",
            derived=False,
        )
        if getattr(inc_h, "_memory_storage", None) is not None:
            inc_h._memory_storage.delete(july_p, branch_name="default")
        inc_h._disk_storage.put(
            np.array([48_000.0], dtype=np.float32),
            pe_periods.period(YEAR),
            branch_name="default",
            derived=True,
        )
        orig_put = inc_h._disk_storage.put
        assert orig_put is not None

        def _fail_enospc(*args, **kwargs):
            raise OSError(errno.ENOSPC, "No space left on device")

        inc_h._disk_storage.put = _fail_enospc
        try:
            sim_disk.get_holder("medicaid_ltss_home_market_value").delete_arrays(PERIOD)
        finally:
            inc_h._disk_storage.put = orig_put
        assert float(
            sim_disk.calculate("medicaid_ltss_reported_gross_unearned_income", PERIOD)[
                0
            ]
        ) == pytest.approx(4_000.0)
        assert not bool(
            sim_disk.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )

    # P1 #2a & #2b: Branch-local delete restores inherited July $4,000 in August;
    # dump+restore delete of July clears stale $4,000 in August.
    sit_cf = {
        "people": {
            "a": {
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
                "va_medicaid_ltss_locality_group": {
                    "2026-07": "GROUP_I",
                    "2026-08": "GROUP_I",
                },
                "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 4_000.0},
            },
            "b": {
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
                "va_medicaid_ltss_locality_group": {
                    "2026-07": "GROUP_I",
                    "2026-08": "GROUP_I",
                },
                "medicaid_ltss_reported_gross_unearned_income": {"2026-08": 1_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
        },
    }
    sim_br = Simulation(situation=sit_cf)
    ch_br = sim_br.get_branch("b8_r13_cf")
    del sim_br
    gc.collect()
    ch_br.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [1_000.0, -1.0]
    )
    assert list(
        ch_br.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [True, True]
    ch_br.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-07", branch_name="b8_r13_cf"
    )
    # Inherited July $4,000 must carry into August so applicant A fails!
    assert list(
        ch_br.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [False, True]
    del ch_br
    gc.collect()

    sim_dr = Simulation(situation=sit_cf)
    assert list(
        sim_dr.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [False, True]
    with tempfile.TemporaryDirectory() as td_dr:
        for pop in sim_dr.populations.values():
            for vn, hh in list(getattr(pop, "_holders", {}).items()):
                if getattr(hh.variable, "value_type", None) is str:
                    hh.delete_arrays()
        dump_simulation(sim_dr, td_dr)
        rest_dr = restore_simulation(td_dr, sim_dr.tax_benefit_system)
        rest_dr.get_holder(
            "medicaid_ltss_reported_gross_unearned_income"
        ).delete_arrays("2026-07")
        assert list(
            rest_dr.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(
                bool
            )
        ) == [True, True]
    del sim_dr
    gc.collect()

    # P1 #3: Sparse PA gross override reform must NOT suppress applicant B's savings interest.
    class _PaGrossWrapReform(Reform):
        def apply(self):
            orig_cls = self.variables["medicaid_ltss_gross_unearned_income"]
            orig_fn = orig_cls.get_formula("2026-07")

            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return orig_fn(person, period, parameters)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_pa_sp = Simulation(
        reform=_PaGrossWrapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {
                        f"2026-{m:02d}": 3_003.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_556.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_556.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    assert float(
        sim_pa_sp.calculate("medicaid_ltss_interest_income", PERIOD)[1]
    ) == pytest.approx(3.0)
    assert list(
        sim_pa_sp.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]
    del sim_pa_sp
    gc.collect()

    # P1 #4: Annual ssi_unearned_income precedence + separate interest_income must NOT double-subtract interest.
    sim_ssi_prec = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_unearned_income": {YEAR: 36_036.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_556.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(
        sim_ssi_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_ssi_prec
    gc.collect()

    # R14 P1 #1: Child overrides synthesized Aug, deletes child Aug override, then updates
    # child July to $2,500 -> Aug & Sep MUST propagate to $2,500 (not stay stale $4,000).
    sim_ch_del = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-09": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-09": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-09": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-09": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 1_000.0,
                        "2026-08": 1_000.0,
                        "2026-09": 1_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    ch_del = sim_ch_del.get_branch("child_del")
    del sim_ch_del
    gc.collect()
    ch_del.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    ch_del.delete_arrays("medicaid_ltss_reported_gross_unearned_income", "2026-08")
    ch_del.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [2_500.0, 1_000.0]
    )
    assert float(
        ch_del.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(2_500.0)
    assert float(
        ch_del.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-09")[0]
    ) == pytest.approx(2_500.0)
    del ch_del
    gc.collect()

    # R14 P1 #2a & #2b: Direct Jul-Dec medicaid_ltss_interest_income=0 blocks annual shortcut;
    # pension-only ssi_unearned_income reform does not subtract uncounted separate interest.
    sim_dir_zero_int = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_interest_income": {
                        f"2026-{m:02d}": 0.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(
        sim_dir_zero_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_dir_zero_int
    gc.collect()

    class _PensionOnlySsiReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                def formula(person, period, parameters):
                    return person("taxable_pension_income", period)

            self.update_variable(ssi_unearned_income)

    sim_pen_only = Simulation(
        reform=_PensionOnlySsiReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_036.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_pen_only.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pen_only
    gc.collect()

    # R14 P1 #4: Adding applicant B's explicit August 0 for countable excluded-resource interest
    # must NOT erase applicant A's carried $3/month countable interest in PA 6-month balance.
    sim_cnt_cf = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_003.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 3.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 3.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_556.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        "2026-08": 0.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert not bool(sim_cnt_cf.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_cnt_cf
    gc.collect()

    # R14 P1 #6: VA va_medicaid_ltss_incurred_institutional_expenses preserves exact cents above $131,072.
    sim_va_inc_prec = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 131_513.96
                    },
                    "va_medicaid_ltss_incurred_institutional_expenses": {
                        PERIOD: 131_072.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(
        sim_va_inc_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_va_inc_prec
    gc.collect()

    # R15 P1 #1: Nested grandchild branch-local delete restores parent child-branch $4,500
    # (via parent_branch, not root $4,000), and holder-local annual delete restores
    # synth bit on Aug/Sep so a later July edit propagates.
    sim_nest = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 100.0,
                        "2026-09": 100.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    br_child = sim_nest.get_branch("b8_r15_child")
    br_child.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [4_500.0, 100.0]
    )
    br_grand = br_child.get_branch("b8_r15_grand")
    del br_child
    gc.collect()
    br_grand.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 100.0]
    )
    br_grand.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_grand.branch_name
    )
    assert float(
        br_grand.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_500.0)
    br_grand.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [2_500.0, -1.0]
    )
    # Child owned August ($4,500 explicit, not synth), so July edit must NOT overwrite Aug.
    assert float(
        br_grand.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_500.0)
    del br_grand
    gc.collect()
    # Annual holder-local delete on child restores root synth bit for Aug/Sep -> July edit propagates.
    br_ann = sim_nest.get_branch("b8_r15_ann_del")
    del sim_nest
    gc.collect()
    br_ann.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [4_500.0, 100.0]
    )
    br_ann.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        YEAR, branch_name=br_ann.branch_name
    )
    br_ann.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [2_500.0, -1.0]
    )
    assert float(
        br_ann.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(2_500.0)
    assert float(
        br_ann.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-09")[0]
    ) == pytest.approx(2_500.0)
    del br_ann
    gc.collect()

    # R15 P1 #2a & #2b: Explicit adds reform retaining pension + interest keeps PA True,
    # while parameter-only reform removing interest from SSI sources returns PA False.
    class _AddsWithInterestReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["taxable_private_pension_income", "interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_pa_adds = Simulation(
        reform=_AddsWithInterestReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_pa_adds.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_pa_adds
    gc.collect()

    no_int_param_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["taxable_private_pension_income"]
            }
        },
        country_id="us",
    )
    sim_pa_noint = Simulation(
        reform=no_int_param_reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 36_036.0},
                    "interest_income": {YEAR: 360.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    # Gross unearned is $3,003/mo (pension only, interest omitted from SSI list):
    # ($3,003 - $20 - $2,555) * 6 = $2,568 > $2,550 -> False.
    assert not bool(
        sim_pa_noint.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_noint
    gc.collect()

    # R15 P1 #3: Two-person PA simulation where B sets direct Jul-Dec interest=0
    # and A uses annual interest -> [True, False].
    sim_pa_2p = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_interest_income": {
                        f"2026-{m:02d}": 0.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert list(
        sim_pa_2p.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_pa_2p
    gc.collect()

    # R15 P1 #4: WY birth_year=2009 entrant with explicit July ssi=0 and annual
    # ssi_reported=180 from before admission remains UNMODELED / False per M901 § 14.
    sim_wy_ann_ssi = Simulation(
        situation={
            "people": {
                "m": {
                    "birth_year": {YEAR: 2009},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "ssi": {PERIOD: 0.0},
                    "ssi_reported": {YEAR: 180.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "wy_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m1": {"members": ["m"]}},
            "households": {"h1": {"members": ["m"], "state_code": {YEAR: "WY"}}},
        }
    )
    assert (
        sim_wy_ann_ssi.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        sim_wy_ann_ssi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_wy_ann_ssi
    gc.collect()

    # R15 P2 #2: Negative VA incurred institutional expense (-$131,072.02) floors to
    # $0.00 after applying signed precision residual -> exact $421.94 PASS.
    sim_va_neg = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_441.94},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                    "va_medicaid_ltss_incurred_institutional_expenses": {
                        PERIOD: -131_072.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_va_neg.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_va_neg
    gc.collect()

    # R16/R17 P1 #2: Deleting from default branch via child holder must NOT
    # overwrite child's explicit $5,000; sub-month delete 2026-08-15 must NOT alter
    # August's carry-forward marker; child delete of August override must rebuild
    # August input & precision residual from child July $4,000.02 (exact $421.94 VA pass);
    # grandchild deleting its parent's August override must restore parent synth marker
    # so editing July to $4,500.02 updates August and FAILS VA at $421.92.
    sim_cf = Simulation(
        situation={
            "people": {
                "a": {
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
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_558.08},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    br_cf2 = sim_cf.get_branch("child_r16_keep_default")
    br_cf2.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    br_cf2.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_000.02, 0.0]
    )
    # While default still holds 2026-08, deleting child override rebuilds August
    # input & exact nonzero precision residual from child July $4,000.02.
    br_cf2.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_cf2.branch_name
    )
    aug_rebuilt = br_cf2.get_holder(
        "medicaid_ltss_reported_gross_unearned_income"
    ).get_array("2026-08", branch_name=br_cf2.branch_name)
    assert aug_rebuilt is not None and float(aug_rebuilt[0]) == pytest.approx(4_000.02)
    aug_res_rebuilt = br_cf2.get_holder(
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ).get_array("2026-08", branch_name=br_cf2.branch_name)
    exp_res_4000_02 = np.float32(
        np.float64(4_000.02) - np.float64(np.float32(4_000.02))
    )
    assert (
        aug_res_rebuilt is not None
        and np.float32(aug_res_rebuilt[0]) == exp_res_4000_02
    )
    assert bool(br_cf2.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del br_cf2
    gc.collect()

    br_cf = sim_cf.get_branch("child_r16")
    del sim_cf
    gc.collect()
    br_cf.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    # Deleting default branch via child holder must preserve child's explicit $5,000.
    br_cf.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name="default"
    )
    assert float(
        br_cf.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(5_000.0)
    # Sub-month delete 2026-08-15 must NOT clear explicit August protection on later July edit.
    br_cf.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08-15", branch_name=br_cf.branch_name
    )
    br_cf.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_000.02, 0.0]
    )
    assert float(
        br_cf.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(5_000.0)
    # When default already deleted 2026-08 too, deleting child's 2026-08 must NOT
    # manufacture a dense August array; normal carry-forward yields July $4,000.02.
    br_cf.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_cf.branch_name
    )
    assert (
        br_cf.get_holder("medicaid_ltss_reported_gross_unearned_income").get_array(
            "2026-08", branch_name=br_cf.branch_name
        )
        is None
    )
    assert float(
        br_cf.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_000.02)
    assert bool(br_cf.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del br_cf
    gc.collect()

    # Grandchild deleting parent's August override restores parent synth marker so editing July
    # to $4,500.02 updates August to $4,500.02 and FAILS VA ($921.94 > $421.94).
    sim_gc = Simulation(
        situation={
            "people": {
                "a": {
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
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_558.08},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    br_p = sim_gc.get_branch("parent_r17")
    del sim_gc
    gc.collect()
    br_p.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    br_gc = br_p.get_branch("grandchild_r17")
    br_gc.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_p.branch_name
    )
    del br_p
    gc.collect()
    assert float(
        br_gc.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_000.0)
    br_gc.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_500.02, 0.0]
    )
    assert float(
        br_gc.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_500.02)
    assert not bool(br_gc.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del br_gc
    gc.collect()

    # R16 P1 #4 & R17 P1 #3 & #4: PA declarative SSI unearned reforms (adds-only, subtracts
    # canceling interest, gov.abolitions.interest_income, and exact float64 annual reconstruction).
    class _PaTaxableIntOnlyReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "taxable_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_pa_tint = Simulation(
        reform=_PaTaxableIntOnlyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 12.0},
                    "tax_exempt_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_pa_tint.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_tint
    gc.collect()

    # R17 P1 #4: Exact $2,550.00 six-month balance under declarative taxable-interest-only adds
    # ($36,000 pension + $0.02 taxable interest, $2,555 care) -> PASS in float64.
    sim_pa_exact_decl = Simulation(
        reform=_PaTaxableIntOnlyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 0.02},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_pa_exact_decl.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_exact_decl
    gc.collect()

    # R17 P1 #3a: Canceling interest_income via subtracts on ssi_unearned_income must NOT double-deduct interest -> FAIL.
    class _PaSubIntReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                subtracts = ["interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_pa_sub_int = Simulation(
        reform=_PaSubIntReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_pa_sub_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_sub_int
    gc.collect()

    # R17 P1 #3b: Abolishing interest_income via gov.abolitions must NOT deduct $30/mo interest -> FAIL.
    class _PaAbolIntReform(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            ab_p = self.parameters.gov.abolitions
            if "interest_income" in ab_p.children:
                ab_p.interest_income.update(period="year:2026:10", value=True)
            else:
                ab_p.add_child(
                    "interest_income",
                    Parameter("interest_income", {"values": {"2026-01-01": True}}),
                )

    sim_pa_abol_int = Simulation(
        reform=_PaAbolIntReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_pa_abol_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_abol_int
    gc.collect()

    # R18 P1 #4: Subtracting a component (tax_exempt_interest_income) of interest_income leaves only $12 excludable -> PA & VA FAIL.
    class _SubTaxExemptIntReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                subtracts = ["tax_exempt_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_r18_sub_comp = Simulation(
        reform=_SubTaxExemptIntReform,
        situation={
            "people": {
                "pa_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 12.0},
                    "tax_exempt_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "va_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 12.0},
                    "tax_exempt_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_559.0},
                },
            },
            "marital_units": {"m1": {"members": ["pa_p"]}, "m2": {"members": ["va_p"]}},
            "households": {
                "h1": {"members": ["pa_p"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["va_p"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert list(
        sim_r18_sub_comp.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [False, False]
    del sim_r18_sub_comp
    gc.collect()

    # R18 P1 #5: Declarative adds=["pension_income", "interest_income"] with $200,000 + $0.01 interest keeps exact $2,550 PA boundary PASS.
    class _AddsAggIntReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_r18_agg_int = Simulation(
        reform=_AddsAggIntReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 200_000.0},
                    "tax_exempt_interest_income": {YEAR: 0.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r18_agg_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r18_agg_int
    gc.collect()

    # R18 P1 #6: Cross-entity declarative adds=["pension_income", "tax_unit_rental_income"] does not raise ValueError.
    class _CrossEntityAddsReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "tax_unit_rental_income"]

            self.update_variable(ssi_unearned_income)

    sim_r18_cross = Simulation(
        reform=_CrossEntityAddsReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "rental_income": {YEAR: 12.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r18_cross.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r18_cross
    gc.collect()

    # R18 P1 #7 & #8: Deep ancestor delete (default -> a -> b -> c) & root delete preserve carry-forward cleanly.
    sim_r18_del = Simulation(
        situation={
            "people": {
                "a": {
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
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_558.08},
                },
                "b": {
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
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 5_000.0,
                        "2026-08": 1_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    br_a = sim_r18_del.get_branch("r18_a")
    br_b = br_a.get_branch("r18_b")
    del br_a
    gc.collect()
    br_b.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    br_c = br_b.get_branch("r18_c")
    br_c.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_b.branch_name
    )
    del br_b
    gc.collect()
    br_c.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_500.02, 0.0]
    )
    assert not bool(br_c.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del br_c
    gc.collect()

    # Root delete of August must NOT manufacture a dense [-1, -1] August input blocking carry-forward.
    sim_r18_del.delete_arrays("medicaid_ltss_reported_gross_unearned_income", "2026-08")
    assert list(
        sim_r18_del.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")
    ) == pytest.approx([4_000.0, 5_000.0])
    sim_r18_del.delete_arrays("medicaid_ltss_reported_gross_unearned_income")
    sim_r18_del.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_500.02, 0.0]
    )
    assert not bool(
        sim_r18_del.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )
    del sim_r18_del
    gc.collect()

    # R19 P1 #4: Signed component netting cancels matching add/subtract so interest_income
    # retains full $372 excludable interest ($2,550 <= $2,550 -> PASS).
    class _NetCancelTaxExemptIntReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = [
                    "pension_income",
                    "interest_income",
                    "tax_exempt_interest_income",
                ]
                subtracts = ["tax_exempt_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_r19_net = Simulation(
        reform=_NetCancelTaxExemptIntReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 12.0},
                    "tax_exempt_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r19_net.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r19_net
    gc.collect()

    # R19 P1 #5: Recursive float64 reconstruction of unmodified pension_income ->
    # taxable_pension_income -> public + private leaves preserves $0.01 above $300,000
    # ($2,550.005 > $2,550 -> FAIL).
    class _AddsPensionOnlyReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income"]

            self.update_variable(ssi_unearned_income)

    sim_r19_pen = Simulation(
        reform=_AddsPensionOnlyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_public_pension_income": {YEAR: 300_000.0},
                    "taxable_private_pension_income": {YEAR: 0.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 24_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r19_pen.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r19_pen
    gc.collect()

    # R20 P2 #1: MedicaidLTSSSetting preserves legacy numeric indices (INSTITUTIONAL=0,
    # HCBS=1, UNKNOWN=2) with NONE appended at index 3.
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_setting import (
        MedicaidLTSSSetting,
    )

    assert MedicaidLTSSSetting.INSTITUTIONAL.index == 0
    assert MedicaidLTSSSetting.HCBS.index == 1
    assert MedicaidLTSSSetting.UNKNOWN.index == 2
    assert MedicaidLTSSSetting.NONE.index == 3

    # R20 P2 #2 & R21 P2 #3: Cross-entity SSI reform (adds=["pension_income", "dividend_income"],
    # subtracts=["taxsim_dividends"]) cancels the $372 dividend when taxsim_dividends is computed
    # ($2,562 > $2,550 -> FAIL), while honoring explicit taxsim_dividends=0 so the $372 dividend
    # stays in gross SSI income and is excluded for spenddown ($2,520 <= $2,550 -> PASS).
    class _CrossEntDivCancelReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "dividend_income"]
                subtracts = ["taxsim_dividends"]

            self.update_variable(ssi_unearned_income)

    sim_r20_ce_div = Simulation(
        reform=_CrossEntDivCancelReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_024.0},
                    "qualified_dividend_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r20_ce_div.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r20_ce_div
    gc.collect()

    sim_r21_ce_exp_zero = Simulation(
        reform=_CrossEntDivCancelReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "qualified_dividend_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "tax_units": {
                "tu": {"members": ["a"], "taxsim_dividends": {YEAR: 0.0}},
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r21_ce_exp_zero.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r21_ce_exp_zero
    gc.collect()

    # R22 P1 #2: Inactive future (2027) setting formula must NOT treat Sep 2026
    # carried-forward acute setting as an explicit Oct 2026 non-acute readmission.
    class _Future2027SettingReformR22(Reform):
        def apply(self):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_setting import (
                MedicaidLTSSSetting,
            )

            class medicaid_ltss_setting(Variable):
                def formula_2027_01_01(person, period, parameters):
                    return np.full(person.count, MedicaidLTSSSetting.NONE)

            self.update_variable(medicaid_ltss_setting)

    sim_r22_pa = Simulation(
        reform=_Future2027SettingReformR22,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "NONE",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-09": True},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_cost_of_care": {"2026-07": 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r22_pa.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r22_pa
    gc.collect()

    # R22 P2 #3a: Abolishing subtractive taxsim_dividends keeps $372 dividends excluded -> PASS.
    sim_r22_abol = Simulation(
        reform=(
            _CrossEntDivCancelReform,
            Reform.from_dict(
                {"gov.abolitions.taxsim_dividends": {"2026-01-01.2026-12-31": True}},
                country_id="us",
            ),
        ),
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "qualified_dividend_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r22_abol.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r22_abol
    gc.collect()

    # R22 P2 #3b: Positive explicit taxsim_dividends added to SSI unearned retains dividend exclusion -> PASS.
    class _CrossEntDivAddReformR22(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                adds = ["pension_income", "taxsim_dividends"]
                formula = None

            self.update_variable(ssi_unearned_income)

    sim_r22_add = Simulation(
        reform=_CrossEntDivAddReformR22,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "tax_units": {
                "tu": {"members": ["a"], "taxsim_dividends": {YEAR: 372.0}},
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r22_add.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r22_add
    gc.collect()

    # R23 P2 #1 + R24 P2 #3: Nested household -> tax_unit dividend alias with two tax units ($0 and $372)
    # uses replace_variable (never mutating shared baseline) so PA excludes the full $372 ($2,520 <= $2,550 -> True)
    # and subsequent unreformed simulations stay clean.
    class _NestedHhDivReformR23(Reform):
        def apply(self):
            from policyengine_us.entities import Household, Person
            from policyengine_us.model_api import USD, YEAR as PE_YEAR

            class _hh_div_alias_r23(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "Household dividend alias"
                adds = ["taxsim_dividends"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "Reformed SSI unearned income"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "_hh_div_alias_r23"]

            if "_hh_div_alias_r23" not in self.variables:
                self.add_variable(_hh_div_alias_r23)
            self.replace_variable(ssi_unearned_income)

    sim_r23_hh = Simulation(
        reform=_NestedHhDivReformR23,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                },
                "b": {"age": {YEAR: 50}},
            },
            "tax_units": {
                "tu1": {"members": ["a"], "taxsim_dividends": {YEAR: 0.0}},
                "tu2": {"members": ["b"], "taxsim_dividends": {YEAR: 372.0}},
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r23_hh.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r23_hh
    gc.collect()

    # Baseline simulation after _NestedHhDivReformR23 remains unmutated.
    sim_r24_base_chk = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "pension_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert float(
        sim_r24_base_chk.calculate("ssi_unearned_income", YEAR)[0]
    ) == pytest.approx(12_000.0)
    del sim_r24_base_chk
    gc.collect()

    # R24 P2 #1: 3-hop tax_unit -> household -> tax_unit dividend alias preserves
    # intermediate household projection ($186 per tax unit -> $15.50/mo excluded).
    class _ThreeHopTuHhTuDivReformR24(Reform):
        def apply(self):
            from policyengine_us.entities import Household, Person, TaxUnit
            from policyengine_us.model_api import USD, YEAR as PE_YEAR

            class _hh_mid_div_r24(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "Mid household dividend alias"
                adds = ["taxsim_dividends"]

            class _tu_outer_div_r24(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "Outer tax-unit dividend alias"
                adds = ["_hh_mid_div_r24"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "Reformed SSI unearned income 3-hop"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "_tu_outer_div_r24"]

            if "_hh_mid_div_r24" not in self.variables:
                self.add_variable(_hh_mid_div_r24)
            if "_tu_outer_div_r24" not in self.variables:
                self.add_variable(_tu_outer_div_r24)
            self.replace_variable(ssi_unearned_income)

    sim_r24_3hop = Simulation(
        reform=_ThreeHopTuHhTuDivReformR24,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    # Gross $3,000 + $15.50 ($186/12) - $15.50 excl - $20 - $2,555 = $425/mo ($2,550/6mo) -> True
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    # $2,554.99 -> $2,550.06 > $2,550 -> False
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                },
            },
            "tax_units": {
                "tu1": {"members": ["a"], "taxsim_dividends": {YEAR: 0.0}},
                "tu2": {"members": ["b"], "taxsim_dividends": {YEAR: 372.0}},
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert list(
        sim_r24_3hop.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r24_3hop
    gc.collect()

    # R24 P2 #2: Explicitly supplied combined interest-and-dividend household alias ($372)
    # is recognized as excludable under 20 C.F.R. § 416.1124(c)(22) ($2,520 <= $2,550 -> True).
    class _CombinedIntDivAliasReformR24(Reform):
        def apply(self):
            from policyengine_us.entities import Household, Person
            from policyengine_us.model_api import USD, YEAR as PE_YEAR

            class _hh_int_div_r24(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "Combined interest and dividend alias"
                adds = ["interest_income", "dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "Reformed SSI unearned combined alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "_hh_int_div_r24"]

            if "_hh_int_div_r24" not in self.variables:
                self.add_variable(_hh_int_div_r24)
            self.replace_variable(ssi_unearned_income)

    sim_r24_comb = Simulation(
        reform=_CombinedIntDivAliasReformR24,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "_hh_int_div_r24": {YEAR: 372.0},
                }
            },
        },
    )
    assert bool(sim_r24_comb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r24_comb
    gc.collect()

    # R25 P2 #1: PA 3-hop tax_unit ($372.01) -> household -> tax_unit -> person keeps exact float64 cancellation ($2,550.00 exact pass).
    sim_r25_3hop = Simulation(
        reform=_ThreeHopTuHhTuDivReformR24,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                },
            },
            "tax_units": {
                "tu1": {"members": ["a"], "taxsim_dividends": {YEAR: 0.0}},
                "tu2": {"members": ["b"], "taxsim_dividends": {YEAR: 372.01}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert list(
        sim_r25_3hop.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r25_3hop
    gc.collect()

    # R25 P2 #2: PA combined alias ($372) minus subtracted dividends ($240) leaves only $132 excludable -> fails at $2,554.99 care cost.
    class _CombAliasMinusDivReformR25(Reform):
        def apply(self):
            from policyengine_us.model_api import USD, YEAR as PE_YEAR, Household

            class r25_hh_int_div_sub(Variable):
                value_type = float
                entity = Household
                label = "Household combined int+div alias for subtraction test"
                unit = USD
                definition_period = PE_YEAR
                adds = ["interest_income", "dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned income with combined alias minus dividends"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "r25_hh_int_div_sub"]
                subtracts = ["dividend_income"]

            if "r25_hh_int_div_sub" not in self.variables:
                self.add_variable(r25_hh_int_div_sub)
            self.replace_variable(ssi_unearned_income)

    sim_r25_sub = Simulation(
        reform=_CombAliasMinusDivReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "r25_hh_int_div_sub": {YEAR: 372.0},
                }
            },
        },
    )
    assert not bool(
        sim_r25_sub.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r25_sub
    gc.collect()

    # R25 P2 #3: Directly supplied Person-level combined int+div alias ($372) is excluded -> passes.
    class _PersonCombAliasReformR25(Reform):
        def apply(self):
            from policyengine_us.model_api import USD, YEAR as PE_YEAR

            class r25_person_int_div(Variable):
                value_type = float
                entity = Person
                label = "Person combined int+div alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["interest_income", "dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned income with person combined alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "r25_person_int_div"]

            if "r25_person_int_div" not in self.variables:
                self.add_variable(r25_person_int_div)
            self.replace_variable(ssi_unearned_income)

    sim_r25_pcomb = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r25_pcomb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r25_pcomb
    gc.collect()

    # R25 P2 #4: Reforming federal SSI student age limit to 19 must NOT disable VA's calendar under-19 SPA VA-24-0004 § C disregard for a July 2 birthday student.
    class _FedStuAgeLimit19R25(Reform):
        def apply(self):
            def _mod(parameters):
                parameters.gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student.age_limit.update(
                    period="year:2026:1", value=19
                )
                return parameters

            self.modify_parameters(_mod)

    sim_r25_va_fed19 = Simulation(
        reform=_FedStuAgeLimit19R25,
        situation={
            "people": {
                "jul2_pass": {
                    "birth_year": {YEAR: 2007},
                    "social_security_birth_month": {YEAR: 7},
                    "social_security_birth_day": {YEAR: 2},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 5_000.0},
                }
            },
            "marital_units": {"m": {"members": ["jul2_pass"]}},
            "households": {"h": {"members": ["jul2_pass"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert bool(
        sim_r25_va_fed19.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r25_va_fed19
    gc.collect()

    # R26 P2 #1: Annual reconstruction in _decl_src_val64 honors explicit monthly
    # inputs on a declarative household alias ($372 entered for July -> $36,372
    # annual SSI unearned income -> at $2,560 care, 6-mo balance is $2,706 > $2,550 -> False).
    class _HhMonthlyAlimonyAliasR26(Reform):
        def apply(self):
            from policyengine_us.model_api import (
                Household,
                MONTH,
                Person,
                USD,
                Variable,
                YEAR as PE_YEAR,
            )

            class r26_hh_alimony(Variable):
                value_type = float
                entity = Household
                label = "HH alimony alias"
                unit = USD
                definition_period = MONTH
                adds = ["alimony_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned with HH monthly alimony alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "r26_hh_alimony"]

            if "r26_hh_alimony" not in self.variables:
                self.add_variable(r26_hh_alimony)
            self.replace_variable(ssi_unearned_income)

    sim_r26_mo_hh = Simulation(
        reform=_HhMonthlyAlimonyAliasR26,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "r26_hh_alimony": {PERIOD: 372.0},
                }
            },
        },
    )
    assert not bool(
        sim_r26_mo_hh.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r26_mo_hh
    gc.collect()

    # R26 P2 #2: Computed Person alias adding $372 interest and subtracting $240
    # dividends contributes $132 net to gross; exclusion must be $132 (not $372),
    # so at $2,554.99 care 6-mo balance is $2,550.06 > $2,550 -> False.
    class _PersonIntMinusDivComputedR26(Reform):
        def apply(self):
            from policyengine_us.model_api import (
                Person,
                USD,
                Variable,
                YEAR as PE_YEAR,
            )

            class r26_int_minus_div(Variable):
                value_type = float
                entity = Person
                label = "Person interest minus dividend alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["interest_income"]
                subtracts = ["dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned with int minus div alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "r26_int_minus_div"]

            if "r26_int_minus_div" not in self.variables:
                self.add_variable(r26_int_minus_div)
            self.replace_variable(ssi_unearned_income)

    sim_r26_comp_sub = Simulation(
        reform=_PersonIntMinusDivComputedR26,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "qualified_dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r26_comp_sub.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r26_comp_sub
    gc.collect()

    # R26 P2 #3: Directly supplied $372 annual combined alias with $0 monthly
    # dividend report still excludes the $31/mo interest from the combined alias
    # -> at $2,560 care, 6-mo balance is $2,520 <= $2,550 -> True.
    sim_r26_zero_div = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r26_zero_div.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r26_zero_div
    gc.collect()

    # R27 P2 #1: Directly supplied monthly household interest alias ($372 in July)
    # is collected by _collect_ce_int_div and excluded -> $2,520 <= $2,550 -> True.
    class _HhMonthlyIntAliasR27(Reform):
        def apply(self):
            from policyengine_us.model_api import Household, MONTH, USD, Variable, YEAR

            class r27_hh_monthly_int_alias(Variable):
                value_type = float
                entity = Household
                label = "R27 household monthly interest alias"
                definition_period = MONTH
                unit = USD
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned income"
                definition_period = YEAR
                unit = USD
                adds = [
                    "taxable_private_pension_income",
                    "r27_hh_monthly_int_alias",
                ]

            if "r27_hh_monthly_int_alias" not in self.variables:
                self.add_variable(r27_hh_monthly_int_alias)
            else:
                self.replace_variable(r27_hh_monthly_int_alias)
            self.replace_variable(ssi_unearned_income)

    sim_r27_hh_int = Simulation(
        reform=_HhMonthlyIntAliasR27,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "r27_hh_monthly_int_alias": {PERIOD: 372.0},
                }
            },
        },
    )
    assert bool(sim_r27_hh_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r27_hh_int
    gc.collect()

    # R27 P2 #2: Directly supplied $372 annual combined alias ($31/mo) with $10/mo
    # reported dividends in all 6 months must NOT double-deduct ($31 once, not $41)
    # -> at $2,550 monthly care, 6-mo balance is $2,580 > $2,550 -> False.
    sim_r27_no_double = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_reported_dividend_income": {
                        f"2026-{m:02d}": 10.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r27_no_double.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r27_no_double
    gc.collect()

    # R28 P2 #1: July $0 override on a monthly household alias adding interest +
    # alimony preserves the remaining 11 months ($341) of traceable interest ->
    # at $2,560 monthly care, balance is $2,520 <= $2,550 -> eligible.
    from policyengine_us.model_api import YEAR as YEAR_P, Household, USD

    class _HhMonthlyMixedAliasR28(Reform):
        def apply(self):
            class r28_hh_monthly_mixed_alias(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                unit = USD
                label = "Monthly household interest+alimony alias R28"
                adds = ["interest_income", "alimony_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_P
                unit = USD
                label = "SSI unearned income with monthly household mixed alias R28"
                adds = [
                    "taxable_private_pension_income",
                    "r28_hh_monthly_mixed_alias",
                ]

            if "r28_hh_monthly_mixed_alias" not in self.variables:
                self.add_variable(r28_hh_monthly_mixed_alias)
            else:
                self.replace_variable(r28_hh_monthly_mixed_alias)
            self.replace_variable(ssi_unearned_income)

    sim_r28_1 = Simulation(
        reform=_HhMonthlyMixedAliasR28,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "r28_hh_monthly_mixed_alias": {PERIOD: 0.0},
                }
            },
        },
    )
    assert bool(sim_r28_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r28_1
    gc.collect()

    # R28 P2 #2: $372 annual combined alias ($31/mo) with $41/mo reported dividend
    # must NOT exclude more than the $31/mo actually in gross -> at $2,550 care,
    # balance is $2,580 > $2,550 -> False.
    sim_r28_2 = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_reported_dividend_income": {
                        f"2026-{m:02d}": 41.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r28_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r28_2
    gc.collect()

    # R28 P2 #3: $372 annual combined alias ($31/mo) with BOTH monthly interest &
    # dividend reports = $0 still preserves the $31/mo exclusion -> at $2,560 care,
    # balance is $2,520 <= $2,550 -> True.
    sim_r28_3 = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_reported_interest_income": {
                        f"2026-{m:02d}": 0.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_reported_dividend_income": {
                        f"2026-{m:02d}": 0.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r28_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r28_3
    gc.collect()

    # R28 P2 #4: VA disabled 18-year-old reporting attendance solely via monthly
    # medicaid_ltss_is_ssi_regularly_attending_student gets full under-19 student
    # earned-income disregard ($4,000 July wages -> $0 countable <= $421.94 -> True).
    sim_r28_4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 18},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: False},
                    "medicaid_ltss_is_ssi_regularly_attending_student": {PERIOD: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_r28_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r28_4
    gc.collect()

    # R28 P2 #5: PA Jan $4,000 NF cost, May discharge, June acute-only hospital stay
    # must NOT revive $24,000 NF projection in a new July budget without explicit
    # non-acute INSTITUTIONAL readmission -> balance $17,880 > $2,550 -> False.
    sim_r28_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-05": "NONE",
                        "2026-06": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-01": 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(sim_r28_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round29_regressions():
    """Verify all 5 Batch 8 Round-29 P2 fixes."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1: Parameter-backed monthly alias dropping interest in July must only
    # deduct Jan-Jun interest (not Aug-Dec) -> PA balance $2,590 > $2,550 -> False.
    class _ParamDropJulR29(Reform):
        def apply(self):
            def _add_p(parameters):
                if "r29_mo_alias_srcs" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "r29_mo_alias_srcs",
                        Parameter(
                            "gov.r29_mo_alias_srcs",
                            data={
                                "values": {
                                    "2026-01-01": ["taxable_interest_income"],
                                    "2026-07-01": [],
                                }
                            },
                        ),
                    )
                return parameters

            self.modify_parameters(_add_p)

            class r29_param_mo_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.r29_mo_alias_srcs"
                label = "R29 param monthly alias"

            if "r29_param_mo_alias" not in self.variables:
                self.add_variable(r29_param_mo_alias)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r29_param_mo_alias"]
                label = "SSI unearned R29 P2 #1"

            self.replace_variable(ssi_unearned_income)

    sim_r29_1 = Simulation(
        reform=_ParamDropJulR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 37_080.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "r29_param_mo_alias": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_640.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r29_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #2: $373 annual interest + July $0 monthly alias override + $2,555 care ->
    # exact float64 gross and exclusion match to $2,550.00 -> True.
    class _MoIntAliasR29(Reform):
        def apply(self):
            class r29_mo_int(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["taxable_interest_income"]
                label = "R29 monthly interest alias"

            if "r29_mo_int" not in self.variables:
                self.add_variable(r29_mo_int)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r29_mo_int"]
                label = "SSI unearned R29 P2 #2"

            self.replace_variable(ssi_unearned_income)

    sim_r29_2 = Simulation(
        reform=_MoIntAliasR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 373.0},
                    "r29_mo_int": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r29_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #3: $372 annual combined alias minus $240 annual dividend subtraction ->
    # net +$11/mo investment contribution with $0 monthly reports -> balance $2,580 -> False.
    class _SignedCombDivSubR29(Reform):
        def apply(self):
            class r29_comb_alias(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_interest_income", "ordinary_dividend_income"]
                label = "R29 combined alias"

            if "r29_comb_alias" not in self.variables:
                self.add_variable(r29_comb_alias)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r29_comb_alias"]
                subtracts = ["ordinary_dividend_income"]
                label = "SSI unearned R29 P2 #3"

            self.replace_variable(ssi_unearned_income)

    sim_r29_3 = Simulation(
        reform=_SignedCombDivSubR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r29_comb_alias": {YEAR: 372.0},
                    "ordinary_dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 0.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r29_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #4: Explicit $3,000/mo QIT-adjusted unearned replacement must NOT deduct $31/mo annual alias.
    class _QitFixed3000R29(Reform):
        def apply(self):
            class r29_comb_qit(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_interest_income", "ordinary_dividend_income"]
                label = "R29 combined qit alias"

            if "r29_comb_qit" not in self.variables:
                self.add_variable(r29_comb_qit)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r29_comb_qit"]
                label = "SSI unearned R29 P2 #4"

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $3,000 QIT unearned R29"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.replace_variable(ssi_unearned_income)
            self.replace_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_r29_4 = Simulation(
        reform=_QitFixed3000R29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "r29_comb_qit": {YEAR: 372.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 0.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r29_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #5: Multi-month setting span month:2026-06:2 must NOT raise ValueError in PA replay.
    sim_r29_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert bool(sim_r29_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round30_regressions():
    """Verify all 8 Batch 8 Round-30 P2 fixes."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1: Midyear monthly parameter-backed alias switching from interest -> unemployment in July
    # must NOT be classified as pure interest (balance $2,610 > $2,550 -> False).
    class _MidyearSwitchR30(Reform):
        def apply(self):
            class r30_mo_switch(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.ssa.ssi.income.sources.unearned"
                label = "R30 midyear switch alias"

            if "r30_mo_switch" not in self.variables:
                self.add_variable(r30_mo_switch)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r30_mo_switch"]
                label = "SSI unearned R30 P2 #1"

            self.replace_variable(ssi_unearned_income)
            self.modify_parameters(
                lambda params: (
                    params.gov.ssa.ssi.income.sources.unearned.update(
                        start="2026-01-01", value=["taxable_interest_income"]
                    ),
                    params.gov.ssa.ssi.income.sources.unearned.update(
                        start="2026-07-01", value=["unemployment_compensation"]
                    ),
                    params,
                )[-1]
            )

    sim_1 = Simulation(
        reform=_MidyearSwitchR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "unemployment_compensation": {YEAR: 240.0},
                    "r30_mo_switch": {"2026-06": 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_1
    gc.collect()

    # P2 #2: Nested monthly alias with $374 interest + July $0 override + $2,555 care -> exact $2,550 -> True.
    class _NestedMoAliasR30(Reform):
        def apply(self):
            class r30_inner(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["taxable_interest_income"]
                label = "R30 inner monthly alias"

            class r30_outer(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["r30_inner"]
                label = "R30 outer monthly alias"

            if "r30_inner" not in self.variables:
                self.add_variable(r30_inner)
            if "r30_outer" not in self.variables:
                self.add_variable(r30_outer)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r30_outer"]
                label = "SSI unearned R30 P2 #2"

            self.replace_variable(ssi_unearned_income)

    sim_2 = Simulation(
        reform=_NestedMoAliasR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 374.0},
                    "r30_outer": {"2026-07": 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2
    gc.collect()

    # P2 #3: Repeated taxable_interest_income in monthly alias excludes BOTH copies -> exact $2,550 -> True.
    class _RepeatedMoTermR30(Reform):
        def apply(self):
            class r30_dup(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["taxable_interest_income", "taxable_interest_income"]
                label = "R30 repeated monthly term"

            if "r30_dup" not in self.variables:
                self.add_variable(r30_dup)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r30_dup"]
                label = "SSI unearned R30 P2 #3"

            self.replace_variable(ssi_unearned_income)

    sim_3 = Simulation(
        reform=_RepeatedMoTermR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_3
    gc.collect()

    # P2 #4: Fixed $3,000/mo QIT replacement with ordinary annual $372 taxable interest & $2,550 care -> False.
    class _QitFixedOrdinaryIntR30(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $3,000 QIT unearned R30 P2 #4"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_4 = Simulation(
        reform=_QitFixedOrdinaryIntR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_4
    gc.collect()

    # P2 #5: Separate applicant's direct July QIT input must NOT deny another applicant's annual alias.
    class _CombAliasRowIsoR30(Reform):
        def apply(self):
            class r30_comb_iso(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_interest_income", "ordinary_dividend_income"]
                label = "R30 combined alias iso"

            if "r30_comb_iso" not in self.variables:
                self.add_variable(r30_comb_iso)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r30_comb_iso"]
                label = "SSI unearned R30 P2 #5"

            self.replace_variable(ssi_unearned_income)

    sim_5 = Simulation(
        reform=_CombAliasRowIsoR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r30_comb_iso": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    assert list(
        sim_5.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_5
    gc.collect()

    # P2 #6: Separate signed annual dividend subtraction (-$240) with monthly interest $31 / div $0
    # yields $11/mo net exclusion (balance $2,550.06 > $2,550 -> False).
    class _SeparateSignedSubR30(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "taxable_interest_income"]
                subtracts = ["ordinary_dividend_income"]
                label = "SSI unearned R30 P2 #6"

            self.replace_variable(ssi_unearned_income)

    sim_6 = Simulation(
        reform=_SeparateSignedSubR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "ordinary_dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 31.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_6.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_6
    gc.collect()

    # P2 #7 & #8: PA multi-month readmission span (month:2026-09:2) restores care projections,
    # while pre-window acute hospital span (month:2026-05:2) keeps discharged status -> False.
    sim_7 = Simulation(
        situation={
            "people": {
                "readmit_span": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "HCBS",
                        "month:2026-09:2": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                },
                "pre_hosp_span": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-04": "HCBS",
                        "month:2026-05:2": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-05:2": True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["readmit_span"]},
                "m2": {"members": ["pre_hosp_span"]},
            },
            "households": {
                "h1": {"members": ["readmit_span"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["pre_hosp_span"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert list(
        sim_7.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    del sim_7
    gc.collect()
    # Also test pre-window discharge + acute span with NO explicit July setting (carried from June) -> False!
    sim_8 = Simulation(
        situation={
            "people": {
                "pre_hosp_carried": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-04": "HCBS",
                        "month:2026-05:2": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-05:2": True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["pre_hosp_carried"]}},
            "households": {
                "h": {"members": ["pre_hosp_carried"], "state_code": {YEAR: "PA"}}
            },
        }
    )
    assert not bool(sim_8.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round31_regressions():
    """Verify all 7 Batch 8 Round-31 P2 findings (neutralized monthly alias,
    annual STOCK inside monthly alias, delegating QIT reform returning baseline,
    PA hospital span overridden by exact July False, PA readmission isolation
    across applicants, nested monthly->annual float64 alias precision, and
    signed offset with only one monthly report)."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1. Neutralized monthly child inside monthly alias must evaluate to $0, not +$60/mo.
    class _NeutralizedMonthlyChildR31(Reform):
        def apply(self):
            class r31_neut_child(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R31 neutralized monthly child"
                adds = ["pension_income"]

            class r31_mo_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R31 monthly alias with neutralized child"
                adds = ["interest_income", "r31_neut_child"]

            if "r31_neut_child" not in self.variables:
                self.add_variable(r31_neut_child)
            if "r31_mo_alias" not in self.variables:
                self.add_variable(r31_mo_alias)
            self.neutralize_variable("r31_neut_child")

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r31_mo_alias"]

            self.update_variable(ssi_unearned_income)

    sim_1 = Simulation(
        reform=_NeutralizedMonthlyChildR31,
        situation={
            "people": {
                "pa_neut": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "pension_income": {YEAR: 720.0},
                    "interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_neut"]}},
            "households": {"h": {"members": ["pa_neut"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_1
    gc.collect()

    # 2. Annual STOCK inside a monthly alias must NOT be divided by 12.
    class _AnnualStockInMonthlyAliasR31(Reform):
        def apply(self):
            class r31_ann_stock(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "R31 annual stock"

            class r31_mo_stock_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R31 monthly alias adding annual stock"
                adds = ["r31_ann_stock"]

            if "r31_ann_stock" not in self.variables:
                self.add_variable(r31_ann_stock)
            if "r31_mo_stock_alias" not in self.variables:
                self.add_variable(r31_mo_stock_alias)

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r31_mo_stock_alias"]

            self.update_variable(ssi_unearned_income)

    sim_2 = Simulation(
        reform=_AnnualStockInMonthlyAliasR31,
        situation={
            "people": {
                "pa_stock": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "r31_ann_stock": {YEAR: 60.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_stock"]}},
            "households": {"h": {"members": ["pa_stock"], "state_code": {YEAR: "PA"}}},
        },
    )
    # 3000 + 60 = 3060 - 20 - 2555 = 485 * 6 = 2910 > 2550 -> False.
    assert not bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2
    gc.collect()

    # 3. Delegating QIT unearned reform returning baseline $3,031 still excludes $31 interest.
    class _DelegatingQitUnearnedR31(Reform):
        def apply(self):
            base_q = self.variables["medicaid_ltss_qit_adjusted_unearned_income"]
            base_fn = base_q.get_formula("2026-07")

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                def formula(person, period, parameters):
                    return base_fn(person, period, parameters)

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_3 = Simulation(
        reform=_DelegatingQitUnearnedR31,
        situation={
            "people": {
                "pa_qit_del": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_qit_del"]}},
            "households": {
                "h": {"members": ["pa_qit_del"], "state_code": {YEAR: "PA"}}
            },
        },
    )
    assert bool(sim_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_3
    gc.collect()

    # 4. PA June-July hospital span overridden by exact July False keeps July NF care costs.
    sim_4 = Simulation(
        situation={
            "people": {
                "pa_hosp_ov": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {
                        "month:2026-06:2": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_hosp_ov"]}},
            "households": {
                "h": {"members": ["pa_hosp_ov"], "state_code": {YEAR: "PA"}}
            },
        }
    )
    # 3000 - 20 - 2600 = 380 * 6 = 2280 <= 2550 -> True.
    assert bool(sim_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_4
    gc.collect()

    # 5. PA readmission isolation across two applicants (A's Feb HCBS + Apr-May acute hospital
    # carries INSTITUTIONAL into July with pathway=INSTITUTIONAL_MEDICALLY_NEEDY and stays
    # discharged -> False, even when B has a Mar-Jun INSTITUTIONAL span -> True).
    sim_5 = Simulation(
        situation={
            "people": {
                "discharged_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-02": "HCBS",
                        "month:2026-04:2": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-04:2": True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                },
                "readmit_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"month:2026-03:4": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["discharged_a"]},
                "m2": {"members": ["readmit_b"]},
            },
            "households": {
                "h1": {"members": ["discharged_a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["readmit_b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert (
        sim_5.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert not bool(sim_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_5
    gc.collect()

    # 6. Nested monthly alias consuming annual declarative aggregate preserves float64 precision.
    class _NestedAnnualAggPrecisionR31(Reform):
        def apply(self):
            class r31_ann_agg(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "R31 annual aggregate"
                adds = ["interest_income"]

            class r31_mo_agg(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R31 monthly alias of annual aggregate"
                adds = ["r31_ann_agg"]

            if "r31_ann_agg" not in self.variables:
                self.add_variable(r31_ann_agg)
            if "r31_mo_agg" not in self.variables:
                self.add_variable(r31_mo_agg)

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r31_mo_agg"]

            self.update_variable(ssi_unearned_income)

    sim_6 = Simulation(
        reform=_NestedAnnualAggPrecisionR31,
        situation={
            "people": {
                "pa_prec": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 100_000.01},
                    "tax_exempt_interest_income": {YEAR: 100_000.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_prec"]}},
            "households": {"h": {"members": ["pa_prec"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_6.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_6
    gc.collect()

    # 7. Signed -$20 dividend offset preserved when ONLY July dividend report is $0 (no July interest report).
    class _SignedDivOffsetOneReportR31(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "interest_income"]
                subtracts = ["dividend_income"]

            self.update_variable(ssi_unearned_income)

    sim_7 = Simulation(
        reform=_SignedDivOffsetOneReportR31,
        situation={
            "people": {
                "pa_signed1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 360.0},
                    "dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["pa_signed1"]}},
            "households": {
                "h": {"members": ["pa_signed1"], "state_code": {YEAR: "PA"}}
            },
        },
    )
    # Gross = 3000 + 30 - 20 = 3010; signed exclusion = 30 - 20 = 10 -> net unearned = 3000;
    # 3000 - 20 - 2554.99 = 425.01 * 6 = 2550.06 > 2550 -> False.
    assert not bool(sim_7.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round32_regressions():
    """Verify all 11 Batch 8 Round-32 behavioral fixes (#1-#11)."""
    from policyengine_core.periods import MONTH, YEAR as PE_YEAR
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1: Expired child (end="2025-12-31") inside monthly alias does not raise TypeError.
    class _ExpiredChildAliasR32(Reform):
        def apply(self):
            class r32_expired_child(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R32 expired child"
                end = "2025-12-31"
                default_value = 0

            class r32_mo_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R32 monthly alias"
                adds = ["r32_expired_child"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income", "r32_mo_alias"]

            if "r32_expired_child" not in self.variables:
                self.add_variable(r32_expired_child)
            if "r32_mo_alias" not in self.variables:
                self.add_variable(r32_mo_alias)
            self.update_variable(ssi_unearned_income)

    sim_1 = Simulation(
        reform=_ExpiredChildAliasR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_1
    gc.collect()

    # P2 #2: Delegating QIT unearned reform preserves active SSI annual-source tracking.
    class _DelegateQitAndAlimonyOnlyR32(Reform):
        def apply(self):
            orig = self.variables[
                "medicaid_ltss_qit_adjusted_unearned_income"
            ].get_formula(PERIOD)

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return orig(person, period, parameters)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income"]

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)
            self.update_variable(ssi_unearned_income)

    sim_2 = Simulation(
        reform=_DelegateQitAndAlimonyOnlyR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2
    gc.collect()

    # P2 #3: Monthly STOCK alias inside annual SSI unearned uses final month ($36,060 not $36,720).
    class _MonthlyStockAliasR32(Reform):
        def apply(self):
            class r32_ann_stock(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "R32 annual stock"
                quantity_type = QuantityType.STOCK
                default_value = 0

            class r32_mo_stock(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R32 monthly stock"
                quantity_type = QuantityType.STOCK
                adds = ["r32_ann_stock"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income", "r32_mo_stock"]

            if "r32_ann_stock" not in self.variables:
                self.add_variable(r32_ann_stock)
            if "r32_mo_stock" not in self.variables:
                self.add_variable(r32_mo_stock)
            self.update_variable(ssi_unearned_income)

    sim_3 = Simulation(
        reform=_MonthlyStockAliasR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "r32_ann_stock": {YEAR: 60.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_3
    gc.collect()

    # P2 #4: Negative combined investment alias offset (-$120) preserved in signed cap.
    class _NegCombinedAliasR32(Reform):
        def apply(self):
            class r32_comb_inv(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "R32 combined investment alias"
                adds = ["interest_income", "dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income", "interest_income", "dividend_income"]
                subtracts = ["r32_comb_inv"]

            if "r32_comb_inv" not in self.variables:
                self.add_variable(r32_comb_inv)
            self.update_variable(ssi_unearned_income)

    sim_4 = Simulation(
        reform=_NegCombinedAliasR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 360.0},
                    "dividend_income": {YEAR: 240.0},
                    "r32_comb_inv": {YEAR: 120.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 30.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 20.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_4
    gc.collect()

    # P2 #5: Midyear dated formula on monthly alias ($720 pension Jan-Jun only -> $36,360).
    class _MidyearAliasFormulaR32(Reform):
        def apply(self):
            class r32_midyr_mo_base(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R32 midyear monthly alias"

                def formula_2026_07_01(person, period, parameters):
                    return np.zeros(person.count, dtype=np.float32)

            r32_midyr_mo_base.__name__ = "r32_midyr_mo"

            class r32_midyr_mo(Variable):
                adds = ["pension_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income", "r32_midyr_mo"]

            if "r32_midyr_mo" not in self.variables:
                self.add_variable(r32_midyr_mo_base)
            self.update_variable(r32_midyr_mo)
            self.update_variable(ssi_unearned_income)

    sim_5 = Simulation(
        reform=_MidyearAliasFormulaR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "pension_income": {YEAR: 720.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_585.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_5
    gc.collect()

    # P2 #7: Multi-month hospital span honored by current-month pathway gate (-> UNMODELED / False).
    sim_7 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert (
        sim_7.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(sim_7.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_7
    gc.collect()

    # P2 #8: Dense post-build set_input updates PA hospital explicit provenance for both rows.
    sim_8 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    sim_8.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    assert list(
        sim_8.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    del sim_8
    gc.collect()

    # P2 #9: Abolishing medicaid_ltss_is_hospital_inpatient suppresses stored hospital span.
    class _AbolishHospitalR32(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            abol = self.parameters.gov.abolitions
            if "medicaid_ltss_is_hospital_inpatient" not in abol.children:
                abol.add_child(
                    "medicaid_ltss_is_hospital_inpatient",
                    Parameter(
                        "medicaid_ltss_is_hospital_inpatient",
                        data={"values": {"2026-01-01": True}},
                    ),
                )
            else:
                abol.medicaid_ltss_is_hospital_inpatient.update(
                    start="2026-01-01", value=True
                )

    sim_9 = Simulation(
        reform=_AbolishHospitalR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_9.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_9
    gc.collect()

    # P2 #10: WY annual-source QIT deposit preserves float64 cent residual ($297,018.01 -> $2,981.99 -> True).
    sim_10 = Simulation(
        situation={
            "people": {
                "wy": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 3_600_000.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 297_018.01
                    },
                }
            },
            "marital_units": {"m": {"members": ["wy"]}},
            "households": {"h": {"members": ["wy"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert float(
        sim_10.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_981.99, abs=0.005)
    assert bool(sim_10.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_10
    gc.collect()

    # P2 #11: VA va_medicaid_ltss_locality_group carries forward per-person in mixed batch.
    sim_11 = Simulation(
        situation={
            "people": {
                "va_a": {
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
                    "va_medicaid_ltss_locality_group": {"2026-07": "GROUP_III"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_000.0},
                },
                "va_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "va_medicaid_ltss_locality_group": {"2026-08": "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["va_a"]},
                "m2": {"members": ["va_b"]},
            },
            "households": {
                "h1": {"members": ["va_a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["va_b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert (
        sim_11.calculate("va_medicaid_ltss_locality_group", "2026-08").decode_to_str()[
            0
        ]
        == "GROUP_III"
    )
    assert bool(sim_11.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del sim_11
    gc.collect()


def test_batch8_round33_regressions():
    """Verify all 9 code-level Batch 8 Round-33 P2 fixes."""
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.model_api import MONTH, USD, YEAR as PE_YEAR, Person

    # P2 #1: Monthly STOCK alias over an annual STOCK investment source keeps full $600 exclusion.
    class _R33MonthlyStockAnnualStock(Reform):
        def apply(self):
            class r33_ann_stock_int(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = USD
                label = "Annual stock interest R33"
                quantity_type = QuantityType.STOCK
                adds = ["taxable_interest_income"]

            class r33_mo_stock_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Monthly stock alias R33"
                quantity_type = QuantityType.STOCK
                adds = ["r33_ann_stock_int"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r33_mo_stock_alias"]

            if "r33_ann_stock_int" not in self.variables:
                self.add_variable(r33_ann_stock_int)
            if "r33_mo_stock_alias" not in self.variables:
                self.add_variable(r33_mo_stock_alias)
            self.update_variable(ssi_unearned_income)

    sim_1 = Simulation(
        reform=_R33MonthlyStockAnnualStock,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 600.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_1
    gc.collect()

    # P2 #2a: Ended declarative monthly alias with no formula keeps float64 gross/exclusion parity at exact $2,550.
    class _R33EndedDeclAlias(Reform):
        def apply(self):
            class r33_ended_mo_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Ended declarative monthly alias R33"
                end = "2026-06-30"
                adds = ["ordinary_dividend_income"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r33_ended_mo_alias"]

            if "r33_ended_mo_alias" not in self.variables:
                self.add_variable(r33_ended_mo_alias)
            self.update_variable(ssi_unearned_income)

    sim_2 = Simulation(
        reform=_R33EndedDeclAlias,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "ordinary_dividend_income": {YEAR: 1_200_000.63},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2
    gc.collect()

    # P2 #2b: Genuine July-only abolition (with 0000-01-01: False) skips July in both gross AND exclusion collector.
    class _R34JulyAbolishedAlias(Reform):
        def apply(self):
            class r34_jul_ab_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "July-abolished monthly alias R34"
                adds = ["ordinary_dividend_income"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r34_jul_ab_alias"]

            if "r34_jul_ab_alias" not in self.variables:
                self.add_variable(r34_jul_ab_alias)
            self.update_variable(ssi_unearned_income)
            from policyengine_core.parameters import Parameter

            if "r34_jul_ab_alias" not in self.parameters.gov.abolitions.children:
                ab_p = Parameter(
                    "gov.abolitions.r34_jul_ab_alias",
                    data={
                        "values": {
                            "0000-01-01": False,
                            "2026-07-01": True,
                            "2026-08-01": False,
                        }
                    },
                )
                self.parameters.gov.abolitions.add_child("r34_jul_ab_alias", ab_p)

    sim_2b = Simulation(
        reform=_R34JulyAbolishedAlias,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    # Genuine July-only abolition: gross = $36,000 + 11/12 * $1,440 = $37,320 ($3,110/mo),
                    # excluded = 11/12 * $1,440 = $1,320 ($110/mo) -> net $3,000/mo - $20 - $2,545 = $435/mo ($2,610 > $2,550 FAIL).
                    # If collector erroneously excluded all 12/12 ($120/mo), balance would drop by $60 to $2,550 PASS.
                    "alimony_income": {YEAR: 36_000.0},
                    "ordinary_dividend_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_545.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert float(sim_2b.calculate("ssi_unearned_income", YEAR)[0]) == pytest.approx(
        37_320.0, abs=0.01
    )
    assert not bool(sim_2b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2b
    gc.collect()

    # P2 #2c (R35 P2 #1 & #2): Nested July-abolished monthly alias wrapping annual flow summing monthly dividend alias
    # excludes full 11/12 of $3,600 ($3,300 -> $2,550 PASS), AND neutralized nested monthly source keeps nonzero default ($10/mo -> $2,610 FAIL).
    class _R35NestedAliasAndDefault(Reform):
        def apply(self):
            from policyengine_core.periods import YEAR as YEAR_UNIT

            class r35_inner_mo_div(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Inner monthly dividend alias R35"
                adds = ["ordinary_dividend_income"]

            class r35_mid_ann_flow(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "Middle annual flow summing inner monthly dividend R35"
                adds = ["r35_inner_mo_div"]

            class r35_outer_jul_ab_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Outer July-abolished monthly alias wrapping annual flow R35"
                adds = ["r35_mid_ann_flow"]

            class r35_neut_default_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                default_value = 10.0
                label = "Neutralized monthly source with $10 default R35"

            class r35_neut_passthrough_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Monthly passthrough for neutralized default R36"
                adds = ["r35_neut_default_mo"]

            class ssi_unearned_income(Variable):
                adds = [
                    "alimony_income",
                    "r35_outer_jul_ab_mo",
                    "r35_neut_passthrough_mo",
                ]

            for cls in (
                r35_inner_mo_div,
                r35_mid_ann_flow,
                r35_outer_jul_ab_mo,
                r35_neut_default_mo,
                r35_neut_passthrough_mo,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(ssi_unearned_income)
            self.neutralize_variable("r35_neut_default_mo")
            from policyengine_core.parameters import Parameter

            if "r35_outer_jul_ab_mo" not in self.parameters.gov.abolitions.children:
                ab_p = Parameter(
                    "gov.abolitions.r35_outer_jul_ab_mo",
                    data={
                        "values": {
                            "0000-01-01": False,
                            "2026-07-01": True,
                            "2026-08-01": False,
                        }
                    },
                )
                self.parameters.gov.abolitions.add_child("r35_outer_jul_ab_mo", ab_p)

    sim_2c = Simulation(
        reform=_R35NestedAliasAndDefault,
        situation={
            "people": {
                "p_pass": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    # Alimony $36,000 + $120 neutralized default ($10/mo) + 11/12 * $3,600 ($3,300) = $39,420 gross;
                    # $3,300 excluded -> net $36,120/12 = $3,010/mo; $3,010 - $20 - $2,565 = $425/mo ($2,550 <= $2,550 PASS).
                    "alimony_income": {YEAR: 36_000.0},
                    "r35_inner_mo_div": {
                        f"2026-{m:02d}": (2_500.0 if m == 7 else 100.0)
                        for m in range(1, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_565.0},
                },
                "p_def_fail": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    # Same with $2,555 care: $3,010 - $20 - $2,555 = $435/mo ($2,610 > $2,550 FAIL; dropping $10 default would wrongly pass at $2,550).
                    "alimony_income": {YEAR: 36_000.0},
                    "r35_inner_mo_div": {
                        f"2026-{m:02d}": (2_500.0 if m == 7 else 100.0)
                        for m in range(1, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_pass"]},
                "m2": {"members": ["p_def_fail"]},
            },
            "households": {
                "h1": {"members": ["p_pass"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["p_def_fail"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    assert list(
        sim_2c.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_2c
    gc.collect()

    # P2 #5: Tuple-valued explicit July hospital axis overrides A's June-July True span on the 0 cell.
    sim_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
            "axes": (
                (
                    {
                        "name": "medicaid_ltss_is_hospital_inpatient",
                        "period": PERIOD,
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "index": 0,
                    },
                ),
            ),
        },
    )
    pw_5 = sim_5.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    assert pw_5[0] == "SPECIAL_INCOME"
    assert pw_5[2] == "UNMODELED"
    del sim_5
    gc.collect()

    # P2 #6: Fork isolation, child Holder.delete_arrays provenance restoration, and real dump/restore.
    import tempfile
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )

    sim_6 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {
                        "month:2026-06:2": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    br_6 = sim_6.get_branch("child")
    br_6_del = sim_6.get_branch("child_del")
    sim_6.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    assert list(
        sim_6.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        br_6.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    # Nested parent + grandchild override then delete grandchild, then delete parent on grandchild holder:
    # must restore root [True (span), False (explicit override of span)] -> ["UNMODELED", "SPECIAL_INCOME"].
    br_6_del.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    br_6_grand = br_6_del.get_branch("grandchild_del")
    br_6_grand.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    assert list(
        br_6_grand.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    br_6_grand.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        PERIOD, branch_name="grandchild_del"
    )
    assert list(
        br_6_grand.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    br_6_grand.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        PERIOD, branch_name="child_del"
    )
    assert list(
        br_6_grand.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    # br_6_del has its own cloned holder and stays isolated until deleted on br_6_del itself.
    assert list(
        br_6_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    br_6_del.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        PERIOD, branch_name="child_del"
    )
    assert list(
        br_6_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    with tempfile.TemporaryDirectory() as td_6:
        br_6_del.drop_computed_arrays()
        dump_simulation(br_6_del, td_6)
        rest_6 = restore_simulation(td_6, br_6_del.tax_benefit_system)
        assert list(
            rest_6.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
        ) == ["UNMODELED", "SPECIAL_INCOME"]
        del rest_6
    del br_6_grand, br_6_del, br_6, sim_6
    gc.collect()

    # P2 #7: Expired hospital flag (end="2026-06-30") returns False even with True June-July span.
    class _R33ExpiredHosp(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                end = "2026-06-30"

            self.update_variable(medicaid_ltss_is_hospital_inpatient)

    sim_7 = Simulation(
        reform=_R33ExpiredHosp,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert (
        sim_7.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_7.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_7
    gc.collect()

    # P2 #9: Deleting VA locality carry source resets carried row to default GROUP_I without TypeError.
    sim_9 = Simulation(
        situation={
            "people": {
                "va_a": {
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
                    "va_medicaid_ltss_locality_group": {"2026-07": "GROUP_III"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_600.0,
                        "2026-08": 3_600.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                    },
                },
                "va_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "va_medicaid_ltss_locality_group": {"2026-08": "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["va_a"]},
                "m2": {"members": ["va_b"]},
            },
            "households": {
                "h1": {"members": ["va_a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["va_b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert (
        sim_9.calculate("va_medicaid_ltss_locality_group", "2026-08").decode_to_str()[0]
        == "GROUP_III"
    )
    sim_9.delete_arrays("va_medicaid_ltss_locality_group", "2026-07")
    assert (
        sim_9.calculate("va_medicaid_ltss_locality_group", "2026-08").decode_to_str()[0]
        == "GROUP_I"
    )
    del sim_9
    gc.collect()

    # R36 P1 #1: PA spenddown on standard singular person/household input (no NameError on h_obj).
    sim_r36_sing = Simulation(
        situation={
            "person": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
            },
            "household": {"state_code": {YEAR: "PA"}},
        },
    )
    assert bool(sim_r36_sing.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_sing
    gc.collect()

    # R36 P2 #1: January-only abolition on inner monthly dividend flow still excludes Feb-Dec ($1,320).
    class _R36JanAbolishDiv(Reform):
        def apply(self):
            class r36_inner_jan_ab_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Inner monthly flow abolished only in Jan"
                adds = ["dividend_income"]

            class r36_outer_active_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Outer active monthly flow"
                adds = ["r36_inner_jan_ab_mo"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r36_outer_active_mo"]

            for cls in (r36_inner_jan_ab_mo, r36_outer_active_mo):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(ssi_unearned_income)
            from policyengine_core.parameters import Parameter

            if "r36_inner_jan_ab_mo" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "r36_inner_jan_ab_mo",
                    Parameter(
                        "gov.abolitions.r36_inner_jan_ab_mo",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-01-01": True,
                                "2026-02-01": False,
                            }
                        },
                    ),
                )

    sim_r36_p2_1 = Simulation(
        reform=_R36JanAbolishDiv,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "dividend_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r36_p2_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_p2_1
    gc.collect()

    # R36 P2 #2: Monthly flow consuming monthly stock alias excludes all 11 non-abolished months ($1,100).
    class _R36MonthlyFlowOverStock(Reform):
        def apply(self):
            from policyengine_core.variables import QuantityType

            class r36_inner_mo_stock(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "Inner monthly stock dividend alias"
                adds = ["dividend_income"]

            class r36_outer_jul_ab_flow(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Outer monthly flow abolished in July"
                adds = ["r36_inner_mo_stock"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r36_outer_jul_ab_flow"]

            for cls in (r36_inner_mo_stock, r36_outer_jul_ab_flow):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(ssi_unearned_income)
            from policyengine_core.parameters import Parameter

            if "r36_outer_jul_ab_flow" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "r36_outer_jul_ab_flow",
                    Parameter(
                        "gov.abolitions.r36_outer_jul_ab_flow",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-07-01": True,
                                "2026-08-01": False,
                            }
                        },
                    ),
                )

    sim_r36_p2_2 = Simulation(
        reform=_R36MonthlyFlowOverStock,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "r36_inner_mo_stock": {
                        f"2026-{m:02d}": (2_500.0 if m == 7 else 100.0)
                        for m in range(1, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r36_p2_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_p2_2
    gc.collect()

    # R36 P2 #4: Deleting parent hospital override through grandchild of read-only branch
    # reconciles HOSP_EXPLICIT_BIT on grandchild -> ["UNMODELED", "SPECIAL_INCOME"].
    sim_r36_ro = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 2_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {
                        "month:2026-06:2": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    p_ro = sim_r36_ro.get_branch("parent")
    p_ro.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    p_ro.make_read_only()
    gc_ro = p_ro.get_branch("grandchild")
    gc_ro.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [2_000.0, 2_000.0]
    )
    gc_ro.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        PERIOD, branch_name="parent"
    )
    assert list(
        gc_ro.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    del gc_ro, p_ro, sim_r36_ro
    gc.collect()

    # R36 P2 #5: Direct SimulationBuilder.build_from_dict preserves default_period for scalar settings.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as _pe_us_sys

    sb_r36 = SimulationBuilder()
    sb_r36.set_default_period("2026-06")
    sim_r36_sb = sb_r36.build_from_dict(
        _pe_us_sys,
        {
            "people": {
                "pa_inwin_readm_pass": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-05": "HCBS",
                        "month:2026-06:2": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {PERIOD: 1},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 2_600.0,
                        PERIOD: 2_600.0,
                    },
                },
                "pa_inwin_peer": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": "HCBS",
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["pa_inwin_readm_pass"]},
                "m2": {"members": ["pa_inwin_peer"]},
            },
            "households": {
                "h1": {
                    "members": ["pa_inwin_readm_pass", "pa_inwin_peer"],
                    "state_code": {YEAR: "PA"},
                }
            },
        },
    )
    assert bool(sim_r36_sb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_sb
    gc.collect()

    # R38 P2 #1: Annual ssi_unearned_income directly consuming a Jan-only abolished
    # monthly dividend alias receives $0 from Core and must NOT deduct $1,320 -> FAIL.
    class _R38DirectJanAb(Reform):
        def apply(self):
            class r38_jan_ab_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Monthly flow abolished in Jan consumed directly by annual ssi_unearned_income"
                adds = ["dividend_income"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r38_jan_ab_mo"]

            if "r38_jan_ab_mo" not in self.variables:
                self.add_variable(r38_jan_ab_mo)
            self.update_variable(ssi_unearned_income)
            from policyengine_core.parameters import Parameter

            if "r38_jan_ab_mo" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "r38_jan_ab_mo",
                    Parameter(
                        "gov.abolitions.r38_jan_ab_mo",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-01-01": True,
                                "2026-02-01": False,
                            }
                        },
                    ),
                )

    sim_r38_1 = Simulation(
        reform=_R38DirectJanAb,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "dividend_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r38_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r38_1
    gc.collect()

    # R38 P2 #2: Deleting hospital override on read-only-forked target and with two
    # unregistered descendants reconciles ancestors before descendants -> [True, False].
    sim_r38_2 = Simulation(
        situation={
            "people": {
                "pa_hosp": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "pa_nf": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["pa_hosp"]},
                "m2": {"members": ["pa_nf"]},
            },
            "households": {
                "h1": {"members": ["pa_hosp"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["pa_nf"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    sim_r38_2.make_read_only()
    mid_r38 = sim_r38_2.get_branch("mid_r38")
    mid_r38.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    mid_r38.make_read_only()
    leaf_r38 = mid_r38.get_branch("leaf_r38")
    leaf_r38.set_input("medicaid_ltss_is_hospital_inpatient", "2026-08", [False, False])
    mid_r38_h = leaf_r38.get_holder("medicaid_ltss_is_hospital_inpatient")
    mid_r38_h.delete_arrays(PERIOD, branch_name="mid_r38")
    assert list(
        leaf_r38.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    del leaf_r38, mid_r38, mid_r38_h, sim_r38_2
    gc.collect()

    # R38 P2 #4 + R39 P2 #3/#4/#5/#6:
    # (1) PA dump/restore preserves single-month UNKNOWN AND multi-month UNKNOWN
    #     span inside broader INSTITUTIONAL span, plus legacy HOSP_EXPLICIT_BIT + HCBS;
    # (2) Branch delete_arrays on exact June UNKNOWN restores inherited Jun-Jul span;
    # (3) Abolished medicaid_ltss_setting returns UNKNOWN despite covering span;
    # (4) Nested annual alias inside monthly wrapper honors Jan abolition ($36,000).
    import tempfile

    sim_r38_4 = Simulation(
        situation={
            "people": {
                "pa_unk": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-05": "HCBS",
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "UNKNOWN",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {PERIOD: 1},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 2_600.0,
                        PERIOD: 2_600.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["pa_unk"]}},
            "households": {"h": {"members": ["pa_unk"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(sim_r38_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    with tempfile.TemporaryDirectory() as _td_r38:
        dump_simulation(sim_r38_4, _td_r38)
        sim_r38_4_rest = restore_simulation(_td_r38, sim_r38_4.tax_benefit_system)
        assert not bool(
            sim_r38_4_rest.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )
        del sim_r38_4_rest
    del sim_r38_4
    gc.collect()

    # R39 P2 #3: Branch setting delete_arrays clears _ltss_set_inputs & SETTING_EXPLICIT_BIT
    sim_r39_del = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        PERIOD: 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 2_600.0,
                        PERIOD: 2_600.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    br_r39 = sim_r39_del.get_branch("r39_del_setting")
    br_r39.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN"])
    assert (
        br_r39.calculate("medicaid_ltss_financial_pathway", "2026-06").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    br_r39.delete_arrays("medicaid_ltss_setting", "2026-06")
    assert (
        br_r39.calculate("medicaid_ltss_financial_pathway", "2026-06").decode_to_str()[
            0
        ]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    del br_r39, sim_r39_del
    gc.collect()

    # R39 P2 #4: Dump/restore multi-month UNKNOWN span & legacy HOSP_EXPLICIT_BIT + HCBS
    sim_r39_span = Simulation(
        situation={
            "people": {
                "p_unk_span": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "month:2026-05:4": "INSTITUTIONAL",
                        "month:2026-06:2": "UNKNOWN",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
                "p_leg_hcbs": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "month:2026-05:4": "INSTITUTIONAL",
                        "2026-06": "HCBS",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": False},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_unk_span"]},
                "m2": {"members": ["p_leg_hcbs"]},
            },
            "households": {
                "h1": {"members": ["p_unk_span"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["p_leg_hcbs"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    from policyengine_core import periods
    from policyengine_us.tools.ltss_mn_inputs import (
        CARRY_SYNTH_BITMASK_VAR,
        HOSP_EXPLICIT_BIT,
        ltss_setting_at,
    )

    # Simulate legacy snapshot where 2026-06 bitmask only had HOSP_EXPLICIT_BIT (no SETTING_EXPLICIT_BIT)
    sim_r39_span.set_input(CARRY_SYNTH_BITMASK_VAR, "2026-06", [0, HOSP_EXPLICIT_BIT])
    with tempfile.TemporaryDirectory() as _td_r39:
        dump_simulation(sim_r39_span, _td_r39)
        sim_r39_rest = restore_simulation(_td_r39, sim_r39_span.tax_benefit_system)
        rest_s = ltss_setting_at(
            sim_r39_rest.populations["person"], periods.period("2026-06")
        ).decode_to_str()
        assert list(rest_s) == ["UNKNOWN", "HCBS"]
        del sim_r39_rest
    del sim_r39_span
    gc.collect()

    # R39 P2 #5: Abolished medicaid_ltss_setting returns UNKNOWN even with covering span
    class _R39AbolishSetting(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            if "medicaid_ltss_setting" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_setting",
                    Parameter(
                        "gov.abolitions.medicaid_ltss_setting",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-07-01": True,
                            }
                        },
                    ),
                )

    sim_r39_ab_s = Simulation(
        reform=_R39AbolishSetting,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert (
        ltss_setting_at(
            sim_r39_ab_s.populations["person"], periods.period(PERIOD)
        ).decode_to_str()[0]
        == "UNKNOWN"
    )
    del sim_r39_ab_s
    gc.collect()

    # R39 P2 #6: Nested annual proxy inside monthly wrapper honors Jan abolition ($36,000)
    class _R39NestedJanAb(Reform):
        def apply(self):
            from policyengine_core.periods import YEAR as PE_YEAR
            from policyengine_core.parameters import Parameter

            class r39_jan_ab_inner_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Monthly alias abolished in Jan"
                adds = ["dividend_income"]

            class r39_ann_proxy(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = "currency-USD"
                label = "Annual proxy wrapping Jan-abolished monthly alias"
                adds = ["r39_jan_ab_inner_mo"]

            class r39_outer_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Monthly wrapper around annual proxy"
                adds = ["r39_ann_proxy"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r39_outer_mo"]

            for vc in (r39_jan_ab_inner_mo, r39_ann_proxy, r39_outer_mo):
                if vc.__name__ not in self.variables:
                    self.add_variable(vc)
            self.update_variable(ssi_unearned_income)
            if "r39_jan_ab_inner_mo" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "r39_jan_ab_inner_mo",
                    Parameter(
                        "gov.abolitions.r39_jan_ab_inner_mo",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-01-01": True,
                                "2026-02-01": False,
                            }
                        },
                    ),
                )

    sim_r39_nest = Simulation(
        reform=_R39NestedJanAb,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "dividend_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert float(
        sim_r39_nest.calculate("ssi_unearned_income", YEAR)[0]
    ) == pytest.approx(36_000.0, abs=0.01)
    # 6 * ($3,000 - $20 - $2,555) = 6 * $425 = $2,550 exact <= $2,550 PASS
    assert bool(sim_r39_nest.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r39_nest
    gc.collect()

    # R40 P2 #3, #5, #6: Leaf delete on ancestor branch_name="mid", clone isolation, and latest-start span precedence
    sim_r40_span = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-02:2": "INSTITUTIONAL",
                        "month:2026-03:2": "UNKNOWN",
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert (
        ltss_setting_at(
            sim_r40_span.populations["person"], periods.period("2026-03")
        ).decode_to_str()[0]
        == "UNKNOWN"
    )
    sim_r40_cl = sim_r40_span.clone()
    sim_r40_cl.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "HCBS"])
    assert (
        ltss_setting_at(
            sim_r40_span.populations["person"], periods.period("2026-06")
        ).decode_to_str()[1]
        == "INSTITUTIONAL"
    )

    # R40 P2 #7: Ended declarative monthly alias inside nested annual wrapper still contributes $1,440 -> $37,440 -> FAIL
    class _R40EndedDeclAlias(Reform):
        def apply(self):
            from policyengine_core.periods import YEAR as PE_YEAR

            class r40_ended_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Ended declarative monthly alias"
                end = "2025-12-31"
                adds = ["pension_income"]

            class r40_ann_w(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = "currency-USD"
                label = "Annual wrapper"
                adds = ["r40_ended_mo"]

            class r40_outer_m(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Outer monthly wrapper"
                adds = ["r40_ann_w"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r40_outer_m"]

            for vc in (r40_ended_mo, r40_ann_w, r40_outer_m):
                if vc.__name__ not in self.variables:
                    self.add_variable(vc)
            self.update_variable(ssi_unearned_income)

    sim_r40_end = Simulation(
        reform=_R40EndedDeclAlias,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "pension_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert float(
        sim_r40_end.calculate("ssi_unearned_income", YEAR)[0]
    ) == pytest.approx(37_440.0, abs=0.01)
    assert not bool(
        sim_r40_end.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R42 P2 #3 (Python API / axes / SimulationBuilder / post-build set_input):
    # PA per-person ABD input provenance across unrelated axis expansion,
    # direct SimulationBuilder default-period scalar False, and later set_input.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as _pe_us_sys

    sim_r42_ax = Simulation(
        situation={
            "people": {
                "p0": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p1": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {"2025": False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 0,
                        "max": 100,
                        "count": 2,
                        "period": YEAR,
                    }
                ]
            ],
        }
    )
    assert [
        bool(x)
        for x in sim_r42_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ] == [False, True, False, True]
    sb_r42 = SimulationBuilder()
    sb_r42.set_default_period(YEAR)
    sim_r42_db = sb_r42.build_from_entities(
        _pe_us_sys,
        {
            "people": {
                "p": {
                    "birth_year": 1960,
                    "is_ssi_aged_blind_disabled": False,
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": "PA"}},
        },
    )
    assert not bool(sim_r42_db.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_r42_si = Simulation(
        situation={
            "people": {
                "p0": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p1": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {"2025": False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    sim_r42_si.set_input("is_ssi_aged_blind_disabled", YEAR, [False, False])
    assert [
        bool(x)
        for x in sim_r42_si.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ] == [False, False]

    # R41/R42 P2 #4 (Python API branch dump/restore):
    # (a) Parent edits June setting after fork; child deletes its June override ->
    #     must preserve child's pre-fork [UNKNOWN, INSTITUTIONAL] snapshot on live & restore.
    # (b) Writing ancestor-tagged setting directly through child's holder after hospital input ->
    #     must round-trip [UNKNOWN, UNKNOWN] on dump/restore.
    import tempfile
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )

    sim_r41_br = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "UNKNOWN",
                    },
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    child_r41 = sim_r41_br.get_branch("child_r41")
    child_r41.set_input("medicaid_ltss_setting", "2026-06", ["HCBS", "HCBS"])
    child_r41.set_input("medicaid_ltss_is_hospital_inpatient", "2026-06", [True, False])
    sim_r41_br.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "UNKNOWN"])
    child_r41.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="child_r41"
    )
    assert list(
        ltss_setting_at(
            child_r41.populations["person"], periods.period("2026-06")
        ).decode_to_str()
    ) == ["UNKNOWN", "INSTITUTIONAL"]
    with tempfile.TemporaryDirectory() as td_r41:
        dump_simulation(child_r41, td_r41)
        rest_r41 = restore_simulation(td_r41, sim_r41_br.tax_benefit_system)
        assert list(
            ltss_setting_at(
                rest_r41.populations["person"], periods.period("2026-06")
            ).decode_to_str()
        ) == ["UNKNOWN", "INSTITUTIONAL"]
    sim_r42_br2 = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    child_r42_b = sim_r42_br2.get_branch("child_r42_b")
    child_r42_b.set_input(
        "medicaid_ltss_is_hospital_inpatient", "2026-06", [True, False]
    )
    child_r42_b.get_holder("medicaid_ltss_setting").set_input(
        "2026-06", ["UNKNOWN", "UNKNOWN"], branch_name="default"
    )
    with tempfile.TemporaryDirectory() as td_r42:
        dump_simulation(child_r42_b, td_r42)
        rest_r42 = restore_simulation(td_r42, sim_r42_br2.tax_benefit_system)
        assert list(
            ltss_setting_at(
                rest_r42.populations["person"], periods.period("2026-06")
            ).decode_to_str()
        ) == ["UNKNOWN", "UNKNOWN"]

    # R42 P2 #7: Colliding axis IDs `p` and `p0` must preserve per-row ABD explicitness
    sim_r43_col = Simulation(
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p0": {
                    "birth_year": {YEAR: 1960},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p"]},
                "m1": {"members": ["p0"]},
            },
            "households": {
                "h0": {"members": ["p"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p0"], "state_code": {YEAR: "PA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "period": PERIOD,
                        "min": 1_800,
                        "max": 2_000,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r43_col.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True, False, True]

    # R42 P2 #8: Dump/restore preserves mixed-year ABD provenance (`[False, True]` live & restored)
    # and delete_arrays on `is_ssi_aged_blind_disabled` cleans up the explicit marker.
    sim_r43_abd_dr = Simulation(
        situation={
            "people": {
                "p26": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p25": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {"2025": False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p26"]},
                "m1": {"members": ["p25"]},
            },
            "households": {
                "h0": {"members": ["p26"], "state_code": {"2025": "PA", YEAR: "PA"}},
                "h1": {"members": ["p25"], "state_code": {"2025": "PA", YEAR: "PA"}},
            },
        }
    )
    assert list(
        sim_r43_abd_dr.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [False, True]
    with tempfile.TemporaryDirectory() as td_r43_abd:
        dump_simulation(sim_r43_abd_dr, td_r43_abd)
        rest_r43_abd = restore_simulation(td_r43_abd, sim_r43_abd_dr.tax_benefit_system)
        assert list(
            rest_r43_abd.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
                bool
            )
        ) == [False, True]
    sim_r43_abd_dr.get_holder("is_ssi_aged_blind_disabled").delete_arrays(YEAR)
    assert list(
        sim_r43_abd_dr.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]

    # R42 P2 #9: Nested grandchild branch (`root -> mid -> leaf`) preserves leaf's
    # pre-fork `default` snapshot after `mid` is edited and `leaf`'s override is deleted.
    sim_r43_nest = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "UNKNOWN",
                    },
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    mid_r43 = sim_r43_nest.get_branch("mid_r43")
    leaf_r43 = mid_r43.get_branch("leaf_r43")
    leaf_r43.set_input("medicaid_ltss_setting", "2026-06", ["HCBS", "HCBS"])
    leaf_r43.set_input("medicaid_ltss_is_hospital_inpatient", "2026-06", [True, False])
    mid_r43.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "UNKNOWN"])
    leaf_r43.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="leaf_r43"
    )
    assert list(
        ltss_setting_at(
            leaf_r43.populations["person"], periods.period("2026-06")
        ).decode_to_str()
    ) == ["UNKNOWN", "INSTITUTIONAL"]
    with tempfile.TemporaryDirectory() as td_r43_nest:
        dump_simulation(leaf_r43, td_r43_nest)
        rest_r43_nest = restore_simulation(td_r43_nest, sim_r43_nest.tax_benefit_system)
        assert list(
            ltss_setting_at(
                rest_r43_nest.populations["person"], periods.period("2026-06")
            ).decode_to_str()
        ) == ["UNKNOWN", "INSTITUTIONAL"]

    # R42 P2 #1b: Formula-only `medicaid_ltss_setting` still triggers PA prior-budget replay.
    from policyengine_core.enums import Enum as PeEnum
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_setting import (
        MedicaidLTSSSetting,
    )

    class _PaFormulaInstSetting(Reform):
        def apply(self):
            class medicaid_ltss_setting(Variable):
                value_type = PeEnum
                possible_values = MedicaidLTSSSetting
                default_value = MedicaidLTSSSetting.UNKNOWN
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        MedicaidLTSSSetting.INSTITUTIONAL.index,
                        dtype=np.int16,
                    )

            self.update_variable(medicaid_ltss_setting)

    sim_r43_fset = Simulation(
        reform=_PaFormulaInstSetting,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 2_180.0,
                        "2026-08": 2_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {
                        "2026-04": 400.0,
                        "2026-05": 400.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r43_fset.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_r43_fset.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )

    # R43 P2 #5: Formula-only pre-budget $400 May health insurance premium reduces
    # July balance to $2,360 <= $2,550 -> PASS even with no direct expense inputs.
    class _PaFormulaPremR44(Reform):
        def apply(self):
            class pa_medicaid_ltss_mno_health_insurance_premiums(Variable):
                def formula(person, period, parameters):
                    val = 400.0 if str(period) == "2026-05" else 0.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(pa_medicaid_ltss_mno_health_insurance_premiums)

    sim_r44_fprem = Simulation(
        reform=_PaFormulaPremR44,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-07": 2_520.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r44_fprem.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )

    # R43 P2 #12: Neutralized is_ssi_aged_blind_disabled input must not suppress
    # birth_year=1960 PA SPECIAL_INCOME eligibility.
    class _NeutAbdR44(Reform):
        def apply(self):
            self.neutralize_variable("is_ssi_aged_blind_disabled")

    sim_r44_neut = Simulation(
        reform=_NeutAbdR44,
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert (
        sim_r44_neut.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # R43 P2 #13: One-cell axis (count=1) with colliding p/p0 IDs and unavailable
    # marker still resolves per-row ABD accurately ([False, True]).
    class _NeutAbdMkR44(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_abd_explicit_marker")

    sim_r44_ax1 = Simulation(
        reform=_NeutAbdMkR44,
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "p0": {
                    "birth_year": {YEAR: 1960},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p_u65_exp_abd": {
                    # R44 P2 #7: explicit ABD=True on under-65 row with birth_year=1976
                    # and birth_month=6 must remain SPECIAL_INCOME even when
                    # medicaid_ltss_abd_explicit_marker is neutralized.
                    "birth_year": {YEAR: 1976},
                    "social_security_birth_month": {YEAR: 6},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p"]},
                "m1": {"members": ["p0"]},
                "m2": {"members": ["p_u65_exp_abd"]},
            },
            "households": {
                "h0": {"members": ["p"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["p_u65_exp_abd"], "state_code": {YEAR: "PA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "period": PERIOD,
                        "min": 2_000,
                        "max": 2_000,
                        "count": 1,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r44_ax1.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True, True]
    assert list(
        sim_r44_ax1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R44 P2 #4: Formula-backed March $400 premium allowed by a June-filed
    # July budget (ao=1 at July) must be discovered during August replay so
    # July qualifies and consumes June's $400 covered bill -> August fails.
    class _PaFormulaMarPremR45(Reform):
        def apply(self):
            from policyengine_us.model_api import Variable

            class pa_medicaid_ltss_mno_health_insurance_premiums(Variable):
                def formula(person, period, parameters):
                    if str(period) == "2026-03":
                        return np.full(person.count, 400.0, dtype=np.float32)
                    return np.zeros(person.count, dtype=np.float32)

            self.update_variable(pa_medicaid_ltss_mno_health_insurance_premiums)

    sim_r45_mar_prem = Simulation(
        reform=_PaFormulaMarPremR45,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-07": 1,
                        "2026-08": 0,
                    },
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 2_446.67,
                        "2026-08": 2_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-06": 400.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r45_mar_prem.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_r45_mar_prem.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )

    # R43 P2 #14: Deleting ancestor tag `mid` through `leaf`'s private setting holder
    # restores `["UNKNOWN", "INSTITUTIONAL"]` via ltss_setting_at (and pathway
    # `["UNMODELED", "SPECIAL_INCOME"]`) both live and after dump/restore while
    # leaving `mid`'s untouched holder at `["UNKNOWN", "UNKNOWN"]`.
    from policyengine_core import periods as _pe_p_r44
    from policyengine_us.tools.ltss_mn_inputs import ltss_setting_at as _ltss_set_r44

    sim_r44_leaf_del = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "UNKNOWN",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    mid_r44 = sim_r44_leaf_del.get_branch("mid_r44")
    mid_r44.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "UNKNOWN"])
    leaf_r44 = mid_r44.get_branch("leaf_r44")
    leaf_r44.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="mid_r44"
    )
    _p6_r44 = _pe_p_r44.period("2026-06")
    assert list(
        _ltss_set_r44(leaf_r44.populations["person"], _p6_r44).decode_to_str()
    ) == ["UNKNOWN", "INSTITUTIONAL"]
    assert list(
        _ltss_set_r44(mid_r44.populations["person"], _p6_r44).decode_to_str()
    ) == ["UNKNOWN", "UNKNOWN"]
    with tempfile.TemporaryDirectory() as td_r44_leaf:
        dump_simulation(leaf_r44, td_r44_leaf)
        rest_r44_leaf = restore_simulation(td_r44_leaf, leaf_r44.tax_benefit_system)
        assert list(
            _ltss_set_r44(rest_r44_leaf.populations["person"], _p6_r44).decode_to_str()
        ) == ["UNKNOWN", "INSTITUTIONAL"]
        assert list(
            rest_r44_leaf.calculate(
                "medicaid_ltss_financial_pathway", "2026-06"
            ).decode_to_str()
        ) == ["UNMODELED", "SPECIAL_INCOME"]
    assert list(
        leaf_r44.calculate("medicaid_ltss_financial_pathway", "2026-06").decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]

    # R44 P2 #8: Deleting `mid`'s June-July setting span through `leaf`'s holder
    # must NOT wipe `mid`'s untouched exact June hospital override `[False, False]`.
    from policyengine_us.tools.ltss_mn_inputs import (
        ltss_is_hospital_inpatient_at as _ltss_hosp_r45,
    )

    sim_r45_span_hosp = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": False},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    mid_r45 = sim_r45_span_hosp.get_branch("mid_r45")
    mid_r45.set_input(
        "medicaid_ltss_setting", "month:2026-06:2", ["INSTITUTIONAL", "INSTITUTIONAL"]
    )
    mid_r45.set_input("medicaid_ltss_is_hospital_inpatient", "2026-06", [False, False])
    leaf_r45 = mid_r45.get_branch("leaf_r45")
    leaf_r45.get_holder("medicaid_ltss_setting").delete_arrays(
        "month:2026-06:2", branch_name="mid_r45"
    )
    assert list(
        _ltss_hosp_r45(
            leaf_r45.populations["person"],
            _p6_r44,
            leaf_r45.tax_benefit_system.parameters,
        ).astype(bool)
    ) == [False, False]
    with tempfile.TemporaryDirectory() as td_r45_h:
        dump_simulation(leaf_r45, td_r45_h)
        rest_r45_h = restore_simulation(td_r45_h, leaf_r45.tax_benefit_system)
        assert list(
            _ltss_hosp_r45(
                rest_r45_h.populations["person"],
                _p6_r44,
                rest_r45_h.tax_benefit_system.parameters,
            ).astype(bool)
        ) == [False, False]
        assert list(
            rest_r45_h.calculate(
                "medicaid_ltss_financial_pathway", "2026-06"
            ).decode_to_str()
        ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        leaf_r45.calculate("medicaid_ltss_financial_pathway", "2026-06").decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R44 P2 #9: Deleting default-tagged June hospital and setting inputs through
    # child's private holders must keep child's own explicit `["UNKNOWN", "HCBS"]`
    # June setting both live AND after dump/restore.
    sim_r45_ch_unk = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": False},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": False},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    ch_r45 = sim_r45_ch_unk.get_branch("ch_r45")
    ch_r45.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "HCBS"])
    ch_r45.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        "2026-06", branch_name="default"
    )
    ch_r45.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="default"
    )
    assert list(
        _ltss_set_r44(ch_r45.populations["person"], _p6_r44).decode_to_str()
    ) == ["UNKNOWN", "HCBS"]
    with tempfile.TemporaryDirectory() as td_r45_u:
        dump_simulation(ch_r45, td_r45_u)
        rest_r45_u = restore_simulation(td_r45_u, ch_r45.tax_benefit_system)
        assert list(
            _ltss_set_r44(rest_r45_u.populations["person"], _p6_r44).decode_to_str()
        ) == ["UNKNOWN", "HCBS"]

    # Round-46/47 P2 #3: Dated March-only premium formula reusing the EXACT
    # baseline formula from April (at $3,180 July balance with $2,200 July care,
    # requiring BOTH March $400 premium & June $400 bill -> Jul True, Aug False).
    class _PaDatedMarOnlyPremR46(Reform):
        def apply(self):
            _base_prem_fn = self.variables[
                "pa_medicaid_ltss_mno_health_insurance_premiums"
            ].get_formula("2026-01")

            class pa_medicaid_ltss_mno_health_insurance_premiums(Variable):
                def formula_2026_03_01(person, period, parameters):
                    return person.empty_array() + 400.0

                formula_2026_04_01 = _base_prem_fn

            self.update_variable(pa_medicaid_ltss_mno_health_insurance_premiums)

    sim_r46_dated_prem = Simulation(
        reform=_PaDatedMarOnlyPremR46,
        situation={
            "people": {
                "p": {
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
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-07": 1,
                        "2026-08": 0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 2_200.0,
                        "2026-08": 2_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-06": 400.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r46_dated_prem.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_r46_dated_prem.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )

    # Round-46/47 P2 #6: Deleting June setting or hospital flag on mutable parent
    # must NOT fail with ReadOnlySimulationError when a child branch is read-only
    # (including when the child owns a local setting/bitmask).
    sim_r46_ro_par = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    ch_r46_ro = sim_r46_ro_par.get_branch("ch_r46_ro")
    ch_r46_ro.set_input("medicaid_ltss_setting", "2026-06", ["INSTITUTIONAL"])
    ch_r46_ro.make_read_only()
    sim_r46_ro_par.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="default"
    )
    sim_r46_ro_par.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        "2026-06", branch_name="default"
    )
    assert list(
        _ltss_set_r44(ch_r46_ro.populations["person"], _p6_r44).decode_to_str()
    ) == ["INSTITUTIONAL"]

    # Round-48 regressions (all 4 runtime P2s from Round 47):
    # P2 #1: PA dated August 1 medicaid_ltss_setting formula blocks October reuse of July $400 bill.
    class _DatedAugSettingR48(Reform):
        def apply(self):
            class medicaid_ltss_setting(Variable):
                def formula_2026_08_01(person, period, parameters):
                    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_setting import (
                        MedicaidLTSSSetting,
                    )

                    return np.full(
                        person.count, MedicaidLTSSSetting.INSTITUTIONAL.index
                    )

            self.update_variable(medicaid_ltss_setting)

    sim_r48_pa = Simulation(
        reform=_DatedAugSettingR48,
        situation={
            "people": {
                "pa1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-10": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-10": 1,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 5_000.0,
                        "2026-08": 2_000.0,
                        "2026-10": 2_000.0,
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {
                        "2026-08": 0,
                        "2026-10": 3,
                    },
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-08": 0,
                        "2026-10": 0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                        "2026-10": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 2_500.0,
                        "2026-08": 2_500.0,
                        "2026-10": 2_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 400.0},
                }
            },
            "marital_units": {"m0": {"members": ["pa1"]}},
            "households": {"h0": {"members": ["pa1"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r48_pa.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    assert not bool(
        sim_r48_pa.calculate("is_medicaid_ltss_income_eligible", "2026-10")[0]
    )

    # Round-50 P2 #1: Consistent dated-formula expense handling between August
    # budget calculation and October replay (direct July $400 bill + dated Jan
    # 2027 $440 formula -> August qualifies at $2,460 -> True, consuming July's
    # $400 bill so October fails at $2,880 > $2,550 -> False).
    class _PaDatedJanBillR50(Reform):
        def apply(self):
            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "PA dated Jan 2027 medical expense R50"

                def formula_2027_01_01(person, period, parameters):
                    return np.full(person.count, 440.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_medically_needy_expenses)

    sim_r50_pa = Simulation(
        reform=_PaDatedJanBillR50,
        situation={
            "people": {
                "p": {
                    "age": {"2026": 75, "2027": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-10": "NONE",
                        "2027-01": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-10": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 5_000.0,
                        "2026-08": 2_000.0,
                        "2026-10": 2_000.0,
                    },
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-08": 0,
                        "2026-10": 0,
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {
                        "2026-08": 0,
                        "2026-10": 3,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                        "2026-10": 3_500.0,
                        "2027-01": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                        "2026-09": 3_000.0,
                        "2026-10": 3_000.0,
                        "2026-11": 3_000.0,
                        "2026-12": 3_000.0,
                        "2027-01": 2_580.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 400.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {"2026": "PA", "2027": "PA"}}
            },
        },
    )
    assert bool(sim_r50_pa.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    assert not bool(
        sim_r50_pa.calculate("is_medicaid_ltss_income_eligible", "2026-10")[0]
    )
    del sim_r50_pa
    # Release earlier Round 40-48 simulations before constructing Round 51-52 reform cases.
    del (
        sim_r48_pa,
        sim_r46_dated_prem,
        sim_r46_ro_par,
        ch_r46_ro,
        sim_r40_span,
        sim_r40_cl,
        sim_r40_end,
        sim_r42_ax,
        sim_r42_db,
        sim_r42_si,
        sim_r41_br,
        child_r41,
        rest_r41,
        sim_r42_br2,
        child_r42_b,
        rest_r42,
        sim_r43_col,
        sim_r43_abd_dr,
        rest_r43_abd,
        sim_r43_nest,
        mid_r43,
        leaf_r43,
        rest_r43_nest,
        sim_r43_fset,
        sim_r44_fprem,
        sim_r44_neut,
        sim_r44_ax1,
        sim_r45_mar_prem,
        sim_r44_leaf_del,
        mid_r44,
        leaf_r44,
        rest_r44_leaf,
        sim_r45_span_hosp,
        mid_r45,
        leaf_r45,
        rest_r45_h,
        sim_r45_ch_unk,
        ch_r45,
        rest_r45_u,
    )
    system.simulation = None
    gc.collect()

    # Round-51 P2 #1: Unrelated household's January $40 bill must not override
    # first applicant's dated Jan $440 formula (both $2,580 and $2,520 Jan care).
    sim_r51_pa1 = Simulation(
        reform=_PaDatedJanBillR50,
        situation={
            "people": {
                "p_2580": {
                    "age": {"2026": 75, "2027": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-10": "NONE",
                        "2027-01": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-10": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 5_000.0,
                        "2026-08": 2_000.0,
                        "2026-10": 2_000.0,
                    },
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-08": 0,
                        "2026-10": 0,
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {
                        "2026-08": 0,
                        "2026-10": 3,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                        "2026-10": 3_500.0,
                        "2027-01": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                        "2026-09": 3_000.0,
                        "2026-10": 3_000.0,
                        "2026-11": 3_000.0,
                        "2026-12": 3_000.0,
                        "2027-01": 2_580.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 400.0},
                },
                "p_2520": {
                    "age": {"2026": 75, "2027": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-10": "NONE",
                        "2027-01": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-10": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 5_000.0,
                        "2026-08": 2_000.0,
                        "2026-10": 2_000.0,
                    },
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-08": 0,
                        "2026-10": 0,
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {
                        "2026-08": 0,
                        "2026-10": 3,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                        "2026-10": 3_500.0,
                        "2027-01": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                        "2026-09": 3_000.0,
                        "2026-10": 3_000.0,
                        "2026-11": 3_000.0,
                        "2026-12": 3_000.0,
                        "2027-01": 2_520.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 400.0},
                },
                "p_other": {
                    "age": {"2026": 75, "2027": 75},
                    "medicaid_ltss_medically_needy_expenses": {"2027-01": 40.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_2580"]},
                "m2": {"members": ["p_2520"]},
                "m3": {"members": ["p_other"]},
            },
            "households": {
                "h1": {
                    "members": ["p_2580"],
                    "state_code": {"2026": "PA", "2027": "PA"},
                },
                "h2": {
                    "members": ["p_2520"],
                    "state_code": {"2026": "PA", "2027": "PA"},
                },
                "h3": {
                    "members": ["p_other"],
                    "state_code": {"2026": "PA", "2027": "PA"},
                },
            },
        },
    )
    assert list(
        sim_r51_pa1.calculate("is_medicaid_ltss_income_eligible", "2026-08")[:2]
    ) == [
        True,
        True,
    ]
    assert list(
        sim_r51_pa1.calculate("is_medicaid_ltss_income_eligible", "2026-10")[:2]
    ) == [
        False,
        False,
    ]
    del sim_r51_pa1
    # (Static PA filing-order Sep/Oct/Mar replay cases moved to is_medicaid_ltss_income_eligible.yaml.)

    # Round-51/52 P2: VA student-cap lookback honors dated receives_ssi formulas
    # even alongside another applicant's Jan False, isolates annual receives_ssi=True,
    # and respects January receives_ssi simulation axes.
    class _VaDatedSsiR51(Reform):
        def apply(self):
            class receives_ssi(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Dated VA receives_ssi R51"

                def formula(person, period, parameters):
                    return np.full(
                        person.count, period.start.month in (1, 2, 3, 4, 5), dtype=bool
                    )

            self.update_variable(receives_ssi)

    sim_r51_va3 = Simulation(
        reform=_VaDatedSsiR51,
        situation={
            "people": {
                "p1": {
                    "birth_year": {"2026": 2004},
                    "social_security_birth_month": {"2026": 7},
                    "social_security_birth_day": {"2026": 15},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "is_full_time_student": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 100.0,
                        "2026-07": 3_000.0,
                    },
                },
                "p2": {
                    "age": {"2026": 70},
                    "receives_ssi": {"2026-01": False},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert not bool(
        sim_r51_va3.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    del sim_r51_va3

    sim_r52_va_ax = Simulation(
        situation={
            "people": {
                "p1": {
                    "birth_year": {"2026": 2004},
                    "social_security_birth_month": {"2026": 7},
                    "social_security_birth_day": {"2026": 15},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "is_full_time_student": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "receives_ssi": {"2026": True, "2026-07": False},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 100.0,
                        "2026-07": 3_000.0,
                    },
                },
                "p2": {
                    "age": {"2026": 70},
                    "receives_ssi": {"2026-01": False},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "receives_ssi",
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "period": "2026-01",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r52_va_ax.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, False, False, False]
    del sim_r52_va_ax

    sim_r51_va4 = Simulation(
        situation={
            "people": {
                "p1": {
                    "birth_year": {"2026": 2004},
                    "social_security_birth_month": {"2026": 7},
                    "social_security_birth_day": {"2026": 15},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "is_full_time_student": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "receives_ssi": {"2026": True, "2026-07": False},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 100.0,
                        "2026-07": 3_000.0,
                    },
                },
                "p2": {
                    "age": {"2026": 70},
                    "receives_ssi": {"2026-01": False},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert not bool(
        sim_r51_va4.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    del sim_r51_va4

    # Round-51 P2 #5: VA June direct $10 prior unpaid bill must not suppress
    # July $100 dated formula bill ($480 -> $380 <= $421.94 -> True).
    class _VaDatedPriorBillR51(Reform):
        def apply(self):
            class va_medicaid_ltss_prior_period_unpaid_medical_bills(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Dated VA prior unpaid bills R51"

                def formula_2026_07_01(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            self.update_variable(va_medicaid_ltss_prior_period_unpaid_medical_bills)

    sim_r51_va5 = Simulation(
        reform=_VaDatedPriorBillR51,
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "va_medicaid_ltss_incurred_institutional_expenses": {
                        "2026-07": 2_500.0
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0
                    },
                    "va_medicaid_ltss_prior_period_unpaid_medical_bills": {
                        "2026-06": 10.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {"2026": "VA"}}},
        },
    )
    assert bool(sim_r51_va5.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del sim_r51_va5

    # Round-52 P2 #4: PA/VA expense formula helper honors defined_for gate.
    class _VaDefinedForBillR52(Reform):
        def apply(self):
            class va_medicaid_ltss_prior_period_unpaid_medical_bills(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "is_disabled"
                label = "Gated VA prior unpaid bills R52"

                def formula_2026_07_01(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            self.update_variable(va_medicaid_ltss_prior_period_unpaid_medical_bills)

    sim_r52_va_df = Simulation(
        reform=_VaDefinedForBillR52,
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70},
                    "is_disabled": {"2026": False},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "va_medicaid_ltss_incurred_institutional_expenses": {
                        "2026-07": 2_500.0
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0
                    },
                },
                "p2": {
                    "age": {"2026": 70},
                    "va_medicaid_ltss_prior_period_unpaid_medical_bills": {
                        "2026-07": 10.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert not bool(
        sim_r52_va_df.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    del sim_r52_va_df

    # Round-52 P2 #5 & #6: WY axis tiling (np.tile) and post-build set_input False.
    sit_wy_r52 = {
        "people": {
            "cont": {
                "birth_year": {"2026": 2005},
                "social_security_birth_month": {"2026": 7},
                "social_security_birth_day": {"2026": 15},
                "is_ssi_aged_blind_disabled": {"2026": True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "wy_medicaid_ltss_is_state_hospital_inpatient": {
                    "2026-06": True,
                    "2026-07": True,
                },
            },
            "readm": {
                "birth_year": {"2026": 2005},
                "social_security_birth_month": {"2026": 7},
                "social_security_birth_day": {"2026": 15},
                "is_ssi_aged_blind_disabled": {"2026": True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "wy_medicaid_ltss_is_state_hospital_inpatient": {
                    "2026-06": True,
                    "2026-07": True,
                },
                "wy_medicaid_ltss_imd_has_pre_age_21_service_days": {"2026-07": False},
            },
        },
        "marital_units": {"m1": {"members": ["cont"]}, "m2": {"members": ["readm"]}},
        "households": {
            "h1": {"members": ["cont"], "state_code": {"2026": "WY"}},
            "h2": {"members": ["readm"], "state_code": {"2026": "WY"}},
        },
    }
    sim_wy_pb = Simulation(situation=sit_wy_r52)
    assert list(
        sim_wy_pb.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED"]
    sim_wy_pb.set_input(
        "wy_medicaid_ltss_imd_has_pre_age_21_service_days", "2026-07", [False, False]
    )
    assert list(
        sim_wy_pb.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    del sim_wy_pb

    sim_wy_ax = Simulation(
        situation={
            **sit_wy_r52,
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "count": 2,
                        "min": 1_000,
                        "max": 2_000,
                        "period": "2026-07",
                        "target": "cont",
                    }
                ]
            ],
        }
    )
    assert list(
        sim_wy_ax.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    del sim_wy_ax

    # Round-53 P2 #1 declarative PA replay case moved to is_medicaid_ltss_income_eligible.yaml per R53 P2 #6.

    # Round-53 P2 #2: VA receives_ssi axis with index=1 preserves p1's annual SSI input.
    sim_va_r53 = Simulation(
        situation={
            "people": {
                "p1": {
                    "birth_year": {"2026": 2004},
                    "social_security_birth_month": {"2026": 7},
                    "social_security_birth_day": {"2026": 15},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "is_full_time_student": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "receives_ssi": {"2026": True, "2026-07": False},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 100.0,
                        "2026-07": 3_000.0,
                    },
                },
                "p2": {"age": {"2026": 70}, "receives_ssi": {"2026-01": False}},
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "receives_ssi",
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "period": "2026-01",
                        "index": 1,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_va_r53.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(bool)
    ) == [False, False, False, False]
    del sim_va_r53

    # Round-53 P2 #3: Active July expense formula with string end="2026-07-31" does not raise TypeError.
    class _VaEndStrExpR53(Reform):
        def apply(self):
            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                end = "2026-07-31"
                label = "VA ended MN expenses R53"

                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_medically_needy_expenses)

    sim_end_r53 = Simulation(
        reform=_VaEndStrExpR53,
        situation={
            "people": {
                "p_form": {
                    "age": {"2026": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_345.0
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 1_000.0
                    },
                },
                "p_dir": {
                    "age": {"2026": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_345.0
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 0.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 1_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_form"]},
                "m2": {"members": ["p_dir"]},
            },
            "households": {
                "h1": {"members": ["p_form"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p_dir"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert list(
        sim_end_r53.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, False]
    del sim_end_r53

    # Round-53 P2 #4 & #5: WY branch/clone False provenance isolation, canonical period key, and direct flag axis.
    sim_wy_r53_p = Simulation(
        situation={
            "people": {
                k: {
                    kk: vv
                    for kk, vv in v.items()
                    if kk != "wy_medicaid_ltss_imd_has_pre_age_21_service_days"
                }
                for k, v in sit_wy_r52["people"].items()
            },
            "marital_units": sit_wy_r52["marital_units"],
            "households": sit_wy_r52["households"],
        }
    )
    sim_wy_r53_p.set_input(
        "wy_medicaid_ltss_imd_has_pre_age_21_service_days", "2026-07", [False, False]
    )
    br_wy_r53 = sim_wy_r53_p.get_branch("child_wy_r53")
    cl_wy_r53 = sim_wy_r53_p.clone(clone_tax_benefit_system=False)
    assert list(
        br_wy_r53.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    assert list(
        cl_wy_r53.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    cl_wy_r53.get_holder(
        "wy_medicaid_ltss_imd_has_pre_age_21_service_days"
    ).delete_arrays("2026-07")
    assert list(
        sim_wy_r53_p.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    del br_wy_r53, cl_wy_r53, sim_wy_r53_p

    sim_wy_r53_dax = Simulation(
        situation={
            "people": {
                "cont": sit_wy_r52["people"]["cont"],
                "readm": {
                    **sit_wy_r52["people"]["readm"],
                    "wy_medicaid_ltss_imd_has_pre_age_21_service_days": {
                        "month:2026-07": False
                    },
                },
            },
            "marital_units": sit_wy_r52["marital_units"],
            "households": sit_wy_r52["households"],
            "axes": [
                [
                    {
                        "name": "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "period": "2026-07",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_wy_r53_dax.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == [
        "UNMODELED",
        "UNMODELED",
        "SPECIAL_INCOME",
        "UNMODELED",
    ]
    del sim_wy_r53_dax

    # Round-54 P2 #1-#4: PA mixed reformed+direct June pre-budget bill, VA
    # receives_ssi axis with period alias month:2026-01:1 & all-False reform,
    # and WY tuple axis ((axis,),).
    class _PaJuneRefR54(Reform):
        def apply(self):
            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                end = "2026-06-30"

                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        440.0 if str(period) == "2026-06" else 0.0,
                        dtype=np.float32,
                    )

            self.update_variable(medicaid_ltss_medically_needy_expenses)

    _pa_r54_m = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
    _pa_r54_p = {
        "age": {"2026": 75},
        "is_ssi_aged_blind_disabled": {"2026": True},
        "medicaid_ltss_setting": {m: "INSTITUTIONAL" for m in _pa_r54_m},
        "medicaid_ltss_waiver": {m: "NONE" for m in _pa_r54_m},
        "medicaid_ltss_non_delaware_assistance_unit_size": {m: 1 for m in _pa_r54_m},
        "medicaid_ltss_countable_resources": {"2026-07": 2_000},
        "medicaid_ltss_reported_gross_unearned_income": {m: 3_500 for m in _pa_r54_m},
        "medicaid_ltss_cost_of_care": {m: 3_000 for m in _pa_r54_m},
        "pa_medicaid_ltss_mno_application_month_offset": {"2026-07": 0},
    }
    sim_pa_r54 = Simulation(
        reform=_PaJuneRefR54,
        situation={
            "people": {
                "ref_only": dict(_pa_r54_p),
                "dir_june": {
                    **_pa_r54_p,
                    "medicaid_ltss_medically_needy_expenses": {"2026-06": 440.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ref_only"]},
                "m2": {"members": ["dir_june"]},
            },
            "households": {
                "h1": {"members": ["ref_only"], "state_code": {"2026": "PA"}},
                "h2": {"members": ["dir_june"], "state_code": {"2026": "PA"}},
            },
        },
    )
    assert list(
        sim_pa_r54.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(bool)
    ) == [True, True]
    del sim_pa_r54

    _va_r54_sit = {
        "people": {
            "p1": {
                "birth_year": {"2026": 2004},
                "social_security_birth_month": {"2026": 7},
                "social_security_birth_day": {"2026": 15},
                "is_ssi_aged_blind_disabled": {"2026": True},
                "is_full_time_student": {"2026": True},
                "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "receives_ssi": {
                    "2026-02": True,
                    "2026-03": True,
                    "2026-04": True,
                    "2026-05": True,
                    "2026-07": False,
                },
                "medicaid_ltss_reported_gross_earned_income": {
                    "2026-01": 2_410.0,
                    "2026-02": 2_410.0,
                    "2026-03": 2_410.0,
                    "2026-04": 2_410.0,
                    "2026-05": 100.0,
                    "2026-07": 3_000.0,
                },
            },
            "p2": {"age": {"2026": 70}},
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
            "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
        },
        "axes": (
            (
                {
                    "name": "receives_ssi",
                    "count": 2,
                    "min": 0,
                    "max": 1,
                    "period": "month:2026-01:1",
                    "index": np.int64(0),
                },
            ),
        ),
    }
    sim_va_r54_al = SimulationBuilder().build_from_entities(system, _va_r54_sit)
    assert list(
        sim_va_r54_al.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, False, False, False]
    del sim_va_r54_al

    class _VaSsiFalseRefR54(Reform):
        def apply(self):
            class receives_ssi(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            self.update_variable(receives_ssi)

    _va_r54_ref_sit = {
        **_va_r54_sit,
        "people": {
            **_va_r54_sit["people"],
            "p2": {"age": {"2026": 70}, "receives_ssi": {"2026-01": False}},
        },
        "axes": [
            [
                {
                    "name": "receives_ssi",
                    "count": 2,
                    "min": 0,
                    "max": 1,
                    "period": "2026-01",
                    "index": 0,
                }
            ]
        ],
    }
    sim_va_r54_rf = Simulation(reform=_VaSsiFalseRefR54, situation=_va_r54_ref_sit)
    assert list(
        sim_va_r54_rf.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, False, False, False]
    del sim_va_r54_rf

    # Round-55 P2 #3 & #4: Post-build set_input("receives_ssi", "2026-01", [True, False])
    # and direct person-input period alias "month:2026-01:1" under all-False reform.
    _va_r55_no_ax = {k: v for k, v in _va_r54_ref_sit.items() if k != "axes"}
    sim_va_r55_si = Simulation(reform=_VaSsiFalseRefR54, situation=_va_r55_no_ax)
    sim_va_r55_si.set_input("receives_ssi", "2026-01", [True, False])
    assert list(
        sim_va_r55_si.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False]
    del sim_va_r55_si

    # Round-55 P2 #1 & #2: PA abolished June expense must NOT be restored by formula
    # fallback, and PA negative expense axis index (-4) must preserve explicit $0.
    class _PaJuneAbolRefR55(Reform):
        def apply(self):
            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        440.0 if str(period) == "2026-06" else 0.0,
                        dtype=np.float32,
                    )

            self.update_variable(medicaid_ltss_medically_needy_expenses)
            from policyengine_core.parameters import Parameter as _PePar55

            abol_e = _PePar55(
                "gov.abolitions.medicaid_ltss_medically_needy_expenses",
                data={"values": {"2026-06-01": True, "2026-07-01": False}},
            )
            if (
                "medicaid_ltss_medically_needy_expenses"
                not in self.parameters.gov.abolitions.children
            ):
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_medically_needy_expenses", abol_e
                )

    _pa_r55_sit = {
        "people": {
            "a": {
                "age": {"2026": 75},
                "is_ssi_aged_blind_disabled": {"2026": True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                },
                "medicaid_ltss_reported_gross_unearned_income": {
                    "2026-06": 3_500.0,
                    "2026-07": 3_500.0,
                },
                "medicaid_ltss_cost_of_care": {"2026-07": 3_000.0},
            },
            "b": {
                "age": {"2026": 75},
                "is_ssi_aged_blind_disabled": {"2026": True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    "2026-07": 1,
                },
                "medicaid_ltss_reported_gross_unearned_income": {
                    "2026-06": 3_500.0,
                    "2026-07": 3_500.0,
                },
                "medicaid_ltss_cost_of_care": {"2026-07": 3_000.0},
                "medicaid_ltss_medically_needy_expenses": {"2026-06": 440.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {"2026": "PA"}},
            "h2": {"members": ["b"], "state_code": {"2026": "PA"}},
        },
    }
    sim_pa_r55_ab = Simulation(reform=_PaJuneAbolRefR55, situation=_pa_r55_sit)
    assert list(
        sim_pa_r55_ab.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False]
    del sim_pa_r55_ab

    _pa_r55_ax = {
        **_pa_r55_sit,
        "axes": [
            [
                {
                    "name": "medicaid_ltss_medically_needy_expenses",
                    "period": "2026-06",
                    "index": -4,
                    "min": 0,
                    "max": 440,
                    "count": 2,
                }
            ]
        ],
    }
    sim_pa_r55_neg = Simulation(reform=_PaJuneRefR54, situation=_pa_r55_ax)
    assert list(
        sim_pa_r55_neg.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, True, True, True]
    del sim_pa_r55_neg

    sim_wy_r54_tup = Simulation(
        situation={
            "people": sit_wy_r52["people"],
            "marital_units": sit_wy_r52["marital_units"],
            "households": sit_wy_r52["households"],
            "axes": (
                (
                    {
                        "name": "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "period": "2026-07",
                        "index": 0,
                    },
                ),
            ),
        }
    )
    assert list(
        sim_wy_r54_tup.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    del sim_wy_r54_tup

    # Round-56 regressions (all 4 Round-55 model P2s):
    # (1) VA mixed "2026-01" vs "month:2026-01:1" receives_ssi under monthly all-False reform -> [False, False].
    class _VaRecSsiMonthlyFalseR56(Reform):
        def apply(self):
            class receives_ssi(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            self.update_variable(receives_ssi)

    def _va_stu_person_r56(ssi_map):
        return {
            "birth_year": {"2026": 2004},
            "social_security_birth_month": {"2026": 7},
            "social_security_birth_day": {"2026": 15},
            "is_ssi_aged_blind_disabled": {"2026": True},
            "is_full_time_student": {"2026": True},
            "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-07": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
            "medicaid_ltss_reported_gross_earned_income": {
                "2026-01": 2_410.0,
                "2026-02": 2_410.0,
                "2026-03": 2_410.0,
                "2026-04": 2_410.0,
                "2026-05": 100.0,
                "2026-07": 3_000.0,
            },
            "receives_ssi": {
                "2026-02": True,
                "2026-03": True,
                "2026-04": True,
                "2026-05": True,
                "2026-07": False,
                **ssi_map,
            },
        }

    sim_va_r56_mix = Simulation(
        reform=_VaRecSsiMonthlyFalseR56,
        situation={
            "people": {
                "a": _va_stu_person_r56({"2026-01": True}),
                "b": _va_stu_person_r56({"month:2026-01:1": True}),
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["b"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert list(
        sim_va_r56_mix.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False]
    del sim_va_r56_mix

    # (2) VA annual 2026: True fallback alongside peer 2026-01: False under monthly reform -> [False, True].
    sim_va_r56_ann = Simulation(
        reform=_VaRecSsiMonthlyFalseR56,
        situation={
            "people": {
                "a": _va_stu_person_r56({"2026": True}),
                "b": _va_stu_person_r56({"2026-01": False}),
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["b"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert list(
        sim_va_r56_ann.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, True]
    del sim_va_r56_ann

    # (3) PA Boolean index=False expense axis preserves explicit $0 under June reform -> [False, True, True, True].
    _pa_r56_bool_ax = {
        **_pa_r55_sit,
        "axes": [
            [
                {
                    "name": "medicaid_ltss_medically_needy_expenses",
                    "period": "2026-06",
                    "index": False,
                    "min": 0,
                    "max": 440,
                    "count": 2,
                }
            ]
        ],
    }
    sim_pa_r56_bool = Simulation(reform=_PaJuneRefR54, situation=_pa_r56_bool_ax)
    assert list(
        sim_pa_r56_bool.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, True, True, True]
    del sim_pa_r56_bool

    # (4) PA 1-point multidimensional expense axis (count=1, index=-2, min=max=0) + 2nd axis count=2 constructs cleanly.
    _pa_r56_1pt_ax = {
        **_pa_r55_sit,
        "axes": [
            [
                {
                    "name": "medicaid_ltss_medically_needy_expenses",
                    "period": "2026-06",
                    "index": -2,
                    "min": 0,
                    "max": 0,
                    "count": 1,
                }
            ],
            [
                {
                    "name": "medicaid_ltss_cost_of_care",
                    "period": "2026-07",
                    "index": 0,
                    "min": 3_000,
                    "max": 3_100,
                    "count": 2,
                }
            ],
        ],
    }
    sim_pa_r56_1pt = Simulation(situation=_pa_r56_1pt_ax)
    assert (
        sim_pa_r56_1pt.calculate("is_medicaid_ltss_income_eligible", "2026-07").size
        == 4
    )
    del sim_pa_r56_1pt

    # Batch 8 Round-57 regressions covering both Round-56 code P2s:
    # (1) VA dated abolition of receives_ssi in January returns [True, True] in July
    #     instead of restoring raw January receives_ssi=True inputs.
    class _VaJanSsiAbolAndRefR57(Reform):
        def apply(self):
            class receives_ssi(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            self.update_variable(receives_ssi)
            from policyengine_core.parameters import Parameter

            if "receives_ssi" not in self.parameters.gov.abolitions.children:
                ab_p = Parameter(
                    "gov.abolitions.receives_ssi",
                    data={
                        "values": {
                            "0000-01-01": False,
                            "2026-01-01": True,
                            "2026-02-01": False,
                        }
                    },
                )
                self.parameters.gov.abolitions.add_child("receives_ssi", ab_p)
            else:
                self.parameters.gov.abolitions.receives_ssi.update(
                    period="2026-01", value=True
                )

    _va_r57_abol_sit = {
        "people": {
            "a": {
                "age": {YEAR: 20},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "is_ssi_disabled": {YEAR: True},
                "is_full_time_student": {YEAR: True},
                "receives_ssi": {
                    "2026-01": True,
                    "2026-02": True,
                    "2026-03": True,
                    "2026-04": True,
                    "2026-05": True,
                },
                "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "medicaid_ltss_reported_gross_earned_income": {
                    "2026-01": 2_410.0,
                    "2026-02": 2_410.0,
                    "2026-03": 2_410.0,
                    "2026-04": 2_410.0,
                    "2026-05": 100.0,
                    "2026-07": 3_000.0,
                },
                "medicaid_ltss_cost_of_care": {"2026-07": 1_000.0},
            },
            "b": {
                "age": {YEAR: 20},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "is_ssi_disabled": {YEAR: True},
                "is_full_time_student": {YEAR: True},
                "receives_ssi": {
                    "month:2026-01:1": True,
                    "2026-02": True,
                    "2026-03": True,
                    "2026-04": True,
                    "2026-05": True,
                },
                "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "medicaid_ltss_reported_gross_earned_income": {
                    "2026-01": 2_410.0,
                    "2026-02": 2_410.0,
                    "2026-03": 2_410.0,
                    "2026-04": 2_410.0,
                    "2026-05": 100.0,
                    "2026-07": 3_000.0,
                },
                "medicaid_ltss_cost_of_care": {"2026-07": 1_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
        },
    }
    sim_va_r57_abol = Simulation(
        reform=_VaJanSsiAbolAndRefR57, situation=_va_r57_abol_sit
    )
    assert list(
        sim_va_r57_abol.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, True]
    del sim_va_r57_abol

    # (2) PA 1-point multidimensional index=-2 expense axis under June expense reform
    #     stamps explicit marker ONLY on row 2 (leaving unswept copy row 0 at reform $440)
    #     -> July [True, True, False, True].
    _pa_r57_1pt_ax = {
        **_pa_r55_sit,
        "axes": [
            [
                {
                    "name": "medicaid_ltss_medically_needy_expenses",
                    "period": "2026-06",
                    "index": -2,
                    "min": 0,
                    "max": 0,
                    "count": 1,
                }
            ],
            [
                {
                    "name": "age",
                    "period": "2026",
                    "index": 0,
                    "min": 75,
                    "max": 76,
                    "count": 2,
                }
            ],
        ],
    }
    sim_pa_r57_1pt = Simulation(reform=_PaJuneRefR54, situation=_pa_r57_1pt_ax)
    assert list(
        sim_pa_r57_1pt.calculate(
            "medicaid_ltss_medically_needy_expenses_explicit_marker", "2026-06"
        ).astype(bool)
    ) == [False, True, True, True]
    assert list(
        sim_pa_r57_1pt.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, True, False, True]
    del sim_pa_r57_1pt
    system.simulation = None
    gc.collect()
