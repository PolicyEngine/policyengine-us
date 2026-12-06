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

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r35_outer_jul_ab_mo", "r35_neut_default_mo"]

            for cls in (
                r35_inner_mo_div,
                r35_mid_ann_flow,
                r35_outer_jul_ab_mo,
                r35_neut_default_mo,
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


def test_batch9_round2_regressions():
    """Verify Batch 9 Round-2 P1 #7 (WI post-build countable_income set_input) and P1 #9 (null care cost non-carryover)."""
    import numpy as np

    # 1 (P1 #7): Post-build set_input of $4,000 countable_income in WI with $100 care must FAIL (not become $0).
    sim_wi = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 100},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WI"}}},
        }
    )
    sim_wi.set_input("medicaid_ltss_countable_income", PERIOD, np.array([9_000.0]))
    assert not bool(sim_wi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #9): Explicit null for July cost_of_care in MI must NOT reactivate June's $3,639 care cost.
    sim_mi_null = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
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
                    "mi_medicaid_ltss_shelter_area": {
                        "2026-06": "AREA_I",
                        "2026-07": "AREA_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000,
                        "2026-07": 4_000,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-06": 3_639, "2026-07": None},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert bool(sim_mi_null.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])
    assert not bool(
        sim_mi_null.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )


def test_batch9_round3_regressions():
    """Verify Batch 9 Round-3 WI explicit countable_income overrides gross and delete_arrays clears override."""
    import numpy as np

    # 1 (P1 #8): Start with $3,500 pension and $3,500 care, then set July
    # medicaid_ltss_countable_income = $4,000 -> must FAIL against $3,555 need.
    sim_wi_ov = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 3_500,
                        "2026-08": 0,
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert bool(sim_wi_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_wi_ov.set_input("medicaid_ltss_countable_income", PERIOD, np.array([9_000.0]))
    assert (
        float(sim_wi_ov.calculate("medicaid_ltss_countable_income", PERIOD)[0])
        == 9_000.0
    )
    assert not bool(sim_wi_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #9): Deleting a post-build countable_income input clears the
    # override and restores derived $0 income and eligibility.
    sim_wi_del = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 100},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WI"}}},
        }
    )
    sim_wi_del.set_input("medicaid_ltss_countable_income", PERIOD, np.array([9_000.0]))
    assert not bool(sim_wi_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_wi_del.delete_arrays("medicaid_ltss_countable_income", PERIOD)
    assert (
        float(sim_wi_del.calculate("medicaid_ltss_countable_income", PERIOD)[0]) == 0.0
    )
    assert bool(sim_wi_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch9_round4_regressions():
    """Guard Batch 9 Round-4 post-build hook regressions (care-cost set_input invalidation & delete_arrays preserving downstream inputs)."""
    # P1 #8: Post-build care-cost set_input invalidates cached MI eligibility.
    sim_coc = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "mi_medicaid_ltss_shelter_area": {"2026-07": "AREA_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 4_000},
                    "medicaid_ltss_cost_of_care": {"2026-07": 3_639},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert bool(sim_coc.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    sim_coc.set_input("medicaid_ltss_cost_of_care", "2026-07", np.array([0.0]))
    assert float(sim_coc.calculate("medicaid_ltss_cost_of_care", "2026-07")[0]) == 0.0
    assert not bool(sim_coc.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # P1 #9: Deleting a precision input preserves unrelated explicit inputs on downstream vars.
    sim_pres = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 2_000},
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 100},
                    "is_medicaid_ltss_income_eligible": {"2026-07": False},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert not bool(
        sim_pres.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    sim_pres.delete_arrays("medicaid_ltss_medically_needy_expenses", "2026-07")
    assert not bool(
        sim_pres.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )


def test_batch9_round5_regressions():
    """Verify Batch 9 Round-5 post-build reported-income invalidation and mixed-sim RI monthly_age isolation."""
    # 1 (P1 #1): Updating medicaid_ltss_reported_gross_unearned_income invalidates
    # cached QIT-adjusted income and eligibility in MI Area I.
    sim_mi_mut = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "mi_medicaid_ltss_shelter_area": {PERIOD: "AREA_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_639.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert bool(sim_mi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_mi_mut.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [8_000.0]
    )
    assert float(
        sim_mi_mut.calculate("medicaid_ltss_qit_adjusted_unearned_income", PERIOD)[0]
    ) == pytest.approx(8_000.0)
    assert not bool(sim_mi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #9): Mixed RI simulation where one person supplies monthly_age does NOT
    # cause an unrelated 75-year-old with annual age supplied to fail the minor gate.
    sim_ri_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "monthly_age": {PERIOD: 25},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "ri_medicaid_ltss_has_medicare_eligibility_or_enrollment": {
                        PERIOD: True
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        }
    )
    assert list(
        sim_ri_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]


def test_batch9_round6_regressions():
    """Verify all 11 Batch 9 Round-6 P1 fixes across MI, WI, and RI."""
    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: Mutating WI individual resources invalidates aggregate resources & pathway/eligibility.
    sim_wi_mut = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_900.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert bool(
        sim_wi_mut.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_wi_mut.set_input(
        "medicaid_ltss_individual_countable_resources", PERIOD, [2_100.0]
    )
    assert (
        float(sim_wi_mut.calculate("medicaid_ltss_countable_resources", PERIOD)[0])
        == 2_100.0
    )
    assert not bool(
        sim_wi_mut.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # P1 #1b: Deleting MI FIP/RCA exclusion invalidates cached income eligibility.
    sim_mi_del = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "mi_medicaid_ltss_excluded_fip_and_rca": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_017.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert bool(sim_mi_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_mi_del.get_holder("mi_medicaid_ltss_excluded_fip_and_rca").delete_arrays(PERIOD)
    assert not bool(sim_mi_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #3: Explicit False on a student-attendance simulation axis overrides annual full-time student fallback.
    sim_stu_ax = Simulation(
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
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 20.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "MI"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_ssi_regularly_attending_student",
                        "period": PERIOD,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_stu_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]

    # P1 #4: Omitted-age WI adult fails asset test even when an unrelated person provides monthly_age=25.
    sim_age_iso = Simulation(
        situation={
            "people": {
                "wi_omitted": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_001.0},
                },
                "other_row": {
                    "monthly_age": {PERIOD: 25},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["wi_omitted"]},
                "m2": {"members": ["other_row"]},
            },
            "households": {
                "h1": {"members": ["wi_omitted"], "state_code": {YEAR: "WI"}},
                "h2": {"members": ["other_row"], "state_code": {YEAR: "WI"}},
            },
        }
    )
    assert not bool(
        sim_age_iso.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch9_round7_regressions():
    """Verify Batch 9 Round-7 integration fixes (SSI mutation/deletion, axis person isolation, cross-year DOB carry-forward)."""
    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Mutating and deleting annual `ssi_unearned_income` refreshes cached WI gross income & eligibility.
    sim_ssi_mut = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_unearned_income": {YEAR: 24_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert float(
        sim_ssi_mut.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(2_000.0)
    assert bool(sim_ssi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_ssi_mut.set_input("ssi_unearned_income", YEAR, [48_000.0])
    assert float(
        sim_ssi_mut.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(
        sim_ssi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_ssi_mut.get_holder("ssi_unearned_income").delete_arrays(YEAR)
    assert float(
        sim_ssi_mut.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(sim_ssi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: Simulation axes mark ONLY the targeted person, never unrelated people.
    sim_ax_stu = Simulation(
        situation={
            "people": {
                "first_ft_student": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 20.0},
                },
                "swept_student": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 20.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["first_ft_student"]},
                "m2": {"members": ["swept_student"]},
            },
            "households": {
                "h1": {"members": ["first_ft_student"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["swept_student"], "state_code": {YEAR: "MI"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_ssi_regularly_attending_student",
                        "period": PERIOD,
                        "index": 1,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    # first_ft_student stays True across both axis cells; swept_student flips [False, True].
    res_ax_stu = list(
        sim_ax_stu.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    )
    assert res_ax_stu == [True, False, True, True]

    # P1 #3: Cross-year 2025 DOB carry-forward for Person A is preserved even when Person B has a 2026 DOB.
    sim_dob_cf = Simulation(
        situation={
            "people": {
                "ri_2025_dob": {
                    "birth_year": {"2025": 1961},
                    "social_security_birth_month": {"2025": 6},
                    "social_security_birth_day": {"2025": 15},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "other_2026_dob": {
                    "birth_year": {YEAR: 1990},
                    "social_security_birth_month": {YEAR: 3},
                    "social_security_birth_day": {YEAR: 10},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "ri_medicaid_ltss_has_medicare_eligibility_or_enrollment": {
                        PERIOD: True
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ri_2025_dob"]},
                "m2": {"members": ["other_2026_dob"]},
            },
            "households": {
                "h1": {"members": ["ri_2025_dob"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["other_2026_dob"], "state_code": {YEAR: "RI"}},
            },
        }
    )
    assert list(
        sim_dob_cf.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        sim_dob_cf.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        ).astype(bool)
    ) == [True, True]


def test_batch9_round8_regressions():
    """Verify Batch 9 Round-8 integration/hook/reform fixes (unemployment_compensation invalidation, multi-person ABD isolation, and mid-quarter cap reform consistency)."""
    from policyengine_core.reforms import Reform

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Mutating and deleting upstream annual `unemployment_compensation` invalidates cached LTSS results on root and branch.
    sim_uc = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "unemployment_compensation": {YEAR: 24_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(2_000.0)
    assert bool(sim_uc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    # Branch mutation must NOT corrupt parent cache.
    br = sim_uc.get_branch("uc_branch")
    br.set_input("unemployment_compensation", YEAR, [48_000.0])
    assert float(
        br.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(br.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    assert bool(sim_uc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    # Root mutation and deletion must invalidate root cache.
    sim_uc.set_input("unemployment_compensation", YEAR, [48_000.0])
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(sim_uc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_uc.get_holder("unemployment_compensation").delete_arrays(YEAR)
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(sim_uc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #3: Another person supplying an annual `is_ssi_aged_blind_disabled` override does NOT turn an unrelated RI disabled row into UNMODELED.
    sim_abd_iso = Simulation(
        situation={
            "people": {
                "override_person": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "ri_disabled_row": {
                    "age": {YEAR: 45},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "ri_medicaid_ltss_has_medicare_eligibility_or_enrollment": {
                        PERIOD: True
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["override_person"]},
                "m2": {"members": ["ri_disabled_row"]},
            },
            "households": {
                "h1": {"members": ["override_person"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["ri_disabled_row"], "state_code": {YEAR: "RI"}},
            },
        }
    )
    assert list(
        sim_abd_iso.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # P2 #3: Mid-quarter quarterly-cap reform (July $30 -> August $80) stays consistent between pathway and income eligibility at the $2,982 floor.
    reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.exclusions.infrequent_or_irregular.unearned_quarterly_cap": {
                "2026-07-01.2026-07-31": 30,
                "2026-08-01.2026-12-31": 80,
            }
        },
        country_id="us",
    )
    sim_cap = Simulation(
        reform=reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    # July had $50 irregular unearned (capped at July's $30 cap -> $30 used);
                    # August has $50 irregular unearned (remaining $80 - $30 = $50 excluded -> $3,050 - $50 - $20 = $2,980 <= $2,982 -> UNMODELED).
                    # If pathway mistakenly used August's $80 cap for July ($50 used -> only $30 left in Aug),
                    # pathway would see $3,000 > $2,982 (INSTITUTIONAL_MEDICALLY_NEEDY) while income_eligible saw $2,980 <= $2,982 (False)!
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-07": 50.0,
                        "2026-08": 50.0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_050.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 5_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_cap.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(sim_cap.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])


def test_batch9_round9_regressions():
    """Verify Batch 9 Round-9 Core-integration fixes (cold-start upstream cache invalidation before first LTSS query, WI start-month reformed CSRA, mixed-row Medicare isolation for RI 24-month SSDI, June-only receives_ssi non-carryover across pathway/income/resource/student, and temporary quarterly irregular-cap decrease preserving prior usage)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: First LTSS calculation after caching upstream ssi_unearned_income + mutating unemployment_compensation must recompute cleanly.
    sim_cold = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "unemployment_compensation": {YEAR: 24_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert float(sim_cold.calculate("ssi_unearned_income", YEAR)[0]) == 24_000.0
    sim_cold.set_input("unemployment_compensation", YEAR, np.array([48_000.0]))
    assert float(
        sim_cold.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(sim_cold.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #8: WI elected start-month resource test honors reformed $120,000 CSRA rather than $100,000 snapshot.
    class _WiCsra120kReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_01_01(person, period, parameters):
                    return np.full(person.count, 120_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_csra)

    sim_wi_csra = Simulation(
        reform=_WiCsra120kReform,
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 200_000.0,
                        PERIOD: 200_000.0,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 2_000.0,
                        PERIOD: 2_000.0,
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-06": 110_000.0,
                        PERIOD: 110_000.0,
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_020.0,
                        "2026-07": 4_020.0,
                        "2026-08": 4_020.0,
                        "2026-09": 4_020.0,
                        "2026-10": 4_020.0,
                        "2026-11": 4_020.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-06": 16_020.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        },
    )
    assert bool(
        sim_wi_csra.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    assert bool(sim_wi_csra.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # (Static mixed-Medicare & June-only SSI checks moved to baseline YAML Case 91.)

    # P2 #3: Temporary August quarterly irregular cap drop ($60/$20/$60) must NOT erase $60 already used in July.
    class _TempCapDropReform(Reform):
        def apply(self):
            p_node = self.parameters.gov.ssa.ssi.income.exclusions.infrequent_or_irregular.unearned_quarterly_cap
            p_node.update(period="2026-08", value=20)
            p_node.update(start="2026-09-01", value=60)

    sim_drop = Simulation(
        reform=_TempCapDropReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_100.0,
                        "2026-08": 3_000.0,
                        "2026-09": 3_040.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-07": 60.0,
                        "2026-09": 40.0,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-09": 5_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    # $60 used in July -> $0 remaining in September -> $3,040 - $20 = $3,020 > $2,982 -> INSTITUTIONAL_MEDICALLY_NEEDY (not UNMODELED).
    assert (
        sim_drop.calculate(
            "medicaid_ltss_financial_pathway", "2026-09"
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )


def test_batch9_round10_regressions():
    """Verify Batch 9 Round-10 Core/branch/reform regressions (P1 #1 parent write preserves
    child branch cache snapshot, P1 #10 future CSRA end date does not suppress Dec 2025 WI
    $50,000 floor, P1 #11 RI honors neutralized Medicare reforms, and P2 #1 parameter-backed
    earned income source list does not crash MI SGA)."""
    from policyengine_core.reforms import Reform

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Parent input write must NOT clear an existing child branch's cached arrays.
    sim_par = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_pension_income": {YEAR: 24_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert float(sim_par.calculate("ssi_unearned_income", YEAR)[0]) == pytest.approx(
        24_000.0
    )
    assert bool(sim_par.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    br = sim_par.get_branch("b9_r10_snap")
    assert br.get_holder("ssi_unearned_income").get_array(YEAR) is not None
    # Mutating parent must NOT clear child branch's cached array!
    sim_par.set_input("taxable_pension_income", YEAR, [48_000.0])
    br_arr = br.get_holder("ssi_unearned_income").get_array(YEAR)
    assert br_arr is not None
    assert float(br_arr[0]) == pytest.approx(24_000.0)

    # P1 #10: Future end="2026-12-31" on medicaid_ltss_csra must NOT suppress WI Dec 2025 $50,000 floor.
    class _FutureCsraEndReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_csra(Variable):
                end = "2026-12-31"

            self.update_variable(medicaid_ltss_csra)

    sim_wi_end = Simulation(
        reform=_FutureCsraEndReform,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2025-12": 2_000.0,
                        "2026-01": 2_000.0,
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2025-12": 50_000.0,
                        "2026-01": 50_000.0,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 52_000.0,
                        "2026-01": 52_000.0,
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2025-12": 3_500.0,
                        "2026-01": 3_500.0,
                        "2026-02": 3_500.0,
                        "2026-03": 3_500.0,
                        "2026-04": 3_500.0,
                        "2026-05": 3_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-01": 20_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "WI", YEAR: "WI"}}
            },
        },
    )
    assert bool(sim_wi_end.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])

    # P1 #11: Neutralizing is_medicare_eligible and medicare_enrolled blocks under-65 RI SPECIAL_INCOME.
    class _NeutralizeMedicareReform(Reform):
        def apply(self):
            self.neutralize_variable("is_medicare_eligible")
            self.neutralize_variable("medicare_enrolled")

    sim_mc_neut = Simulation(
        reform=_NeutralizeMedicareReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 64},
                    "social_security_disability": {YEAR: 12_000.0},
                    "months_receiving_social_security_disability": {YEAR: 24},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_mc_neut.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )

    # P2 #1: Parameter path in gov.ssa.ssi.income.sources.earned does not crash MI SGA
    # or is_medicaid_ltss_income_eligible even without a reported wages override.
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
    sim_mi_ep = Simulation(
        reform=earned_param_reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "employment_income": {YEAR: 12_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert (
        sim_mi_ep.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_mi_ep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #7: 3-point sweep of wi_medicaid_ltss_notified_deductible_amount from
    # $132,000.00 to $132,000.02 captures exact float64 residual at midpoint $132,000.01.
    sim_wi_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 30_000.0,
                        "2026-08": 30_000.0,
                        "2026-09": 30_000.0,
                        "2026-10": 30_000.0,
                        "2026-11": 30_000.0,
                        "2026-12": 30_000.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 132_000.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
            "axes": [
                [
                    {
                        "name": "wi_medicaid_ltss_notified_deductible_amount",
                        "min": 132_000.00,
                        "max": 132_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    wi_ax_el = sim_wi_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    assert list(wi_ax_el) == [True, True, False]

    # R11 P1 #10: Lowering Medicare min_age to 60 makes an otherwise qualifying 62yo
    # RI applicant Medicare-eligible and routes them to SPECIAL_INCOME / True.
    mc_age60_reform = Reform.from_dict(
        {"gov.hhs.medicare.eligibility.min_age": {"2026-01-01.2100-12-31": 60}},
        country_id="us",
    )
    sim_ri_mc60 = Simulation(
        reform=mc_age60_reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 62},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert bool(sim_ri_mc60.calculate("is_medicare_eligible", YEAR)[0])
    assert (
        sim_ri_mc60.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_ri_mc60.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P2 #2: Same-value write inside a child branch preserves unrelated cached arrays
    # even when the simulation has never calculated LTSS.
    from policyengine_core import periods as pe_periods

    sim_noop = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 40},
                    "employment_income": {YEAR: 50_000.0},
                    "taxable_pension_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    br_noop = sim_noop.get_branch("child_noop")
    br_noop.set_input("employment_income", YEAR, [50_000.0])
    _ = br_noop.calculate("is_adult", YEAR)
    adult_h = br_noop.get_holder("is_adult")
    assert pe_periods.period(YEAR) in adult_h.get_known_periods(
        branch_name=br_noop.branch_name
    )
    br_noop.set_input("employment_income", YEAR, [50_000.0])
    assert pe_periods.period(YEAR) in adult_h.get_known_periods(
        branch_name=br_noop.branch_name
    )
    # R12 P2 #1 & R13 P2 #3: Direct Holder.set_input("2026", ...) array & scalar no-ops preserve unrelated cache.
    emp_h = br_noop.get_holder("employment_income")
    emp_h.set_input(
        YEAR, np.array([50_000.0], dtype=np.float32), branch_name=br_noop.branch_name
    )
    assert pe_periods.period(YEAR) in adult_h.get_known_periods(
        branch_name=br_noop.branch_name
    )
    emp_h.set_input(YEAR, 50_000.0, branch_name=br_noop.branch_name)
    assert pe_periods.period(YEAR) in adult_h.get_known_periods(
        branch_name=br_noop.branch_name
    )

    # R12 P1 #2: Direct gross earned override ($2,090.25) isolated from reported gross earned ($2,090.13) residual.

    sim_r12_ge_ov = Simulation(
        situation={
            "people": {
                "direct_override": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_090.13},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 2_090.25},
                    "medicaid_ltss_impairment_related_work_expenses": {PERIOD: 400.25},
                }
            },
            "marital_units": {"m2": {"members": ["direct_override"]}},
            "households": {
                "h2": {"members": ["direct_override"], "state_code": {YEAR: "MI"}}
            },
        }
    )
    assert (
        sim_r12_ge_ov.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_r12_ge_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R12 P1 #3: Sweeping one RI claimant's direct gross unearned income preserves second claimant's annual pension.
    sim_r12_ax_gu = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 48_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_gross_unearned_income",
                        "index": 0,
                        "min": 3_200.0,
                        "max": 3_201.0,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    pw_gu = sim_r12_ax_gu.calculate(
        "medicaid_ltss_financial_pathway", PERIOD
    ).decode_to_str()
    el_gu = sim_r12_ax_gu.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    assert list(pw_gu[1::2]) == [
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]
    assert list(el_gu[1::2]) == [False, False]

    # R12 P1 #4: Direct gross unearned input in situation keeps override precedence under a formula reform.
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class _Gu4200Reform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 4_200.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r12_gu_ref = Simulation(
        reform=_Gu4200Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "mi_medicaid_ltss_shelter_area": {PERIOD: "AREA_I"},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert bool(sim_r12_gu_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R12 P1 #5: WI revised Oct notice ($21,020 after July $22,020) does not double-subtract Oct's -$1,000 drop.
    sim_r12_rev = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2026-11": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-10": "NONE",
                        "2026-11": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-10": 1,
                        "2026-11": 1,
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {
                        "2026-07": 0,
                        "2026-10": 3,
                        "2026-11": 4,
                    },
                    "wi_medicaid_ltss_notified_deductible_amount": {
                        "2026-07": 22_020.0,
                        "2026-10": 21_020.0,
                    },
                    "wi_medicaid_ltss_notified_monthly_countable_income": {
                        "2026-07": 5_000.0,
                        "2026-08": 5_000.0,
                        "2026-09": 5_000.0,
                        "2026-10": 5_000.0,
                        "2026-11": 5_000.0,
                        "2026-12": 5_000.0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 5_020.0,
                        "2026-08": 5_020.0,
                        "2026-09": 5_020.0,
                        "2026-10": 4_020.0,
                        "2026-11": 4_020.0,
                        "2026-12": 4_020.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-11": 18_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert not bool(
        sim_r12_rev.calculate("is_medicaid_ltss_income_eligible", "2026-11")[0]
    )
    sim_r12_rev.set_input(
        "medicaid_ltss_medically_needy_expenses", "2026-11", [19_020.0]
    )
    assert bool(sim_r12_rev.calculate("is_medicaid_ltss_income_eligible", "2026-11")[0])

    # R12 P1 #6 & #7: Crossed 3x2 WI deductible x age axes use xy order & tile existing direct residuals.
    sim_r12_xy = Simulation(
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 30_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 132_000.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
            "axes": [
                [
                    {
                        "name": "wi_medicaid_ltss_notified_deductible_amount",
                        "min": 132_000.00,
                        "max": 132_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ],
                [
                    {
                        "name": "age",
                        "min": 70,
                        "max": 80,
                        "count": 2,
                        "period": YEAR,
                    }
                ],
            ],
        }
    )
    assert list(
        sim_r12_xy.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, False, True, True, False]

    sim_r12_tile = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 30_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 132_000.01},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "wi_medicaid_ltss_notified_deductible_amount": {PERIOD: 132_000.01},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 30_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 132_000.01},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WI"}},
            },
            "axes": [
                [
                    {
                        "name": "wi_medicaid_ltss_notified_deductible_amount",
                        "index": 0,
                        "min": 132_000.00,
                        "max": 132_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    el_tile = sim_r12_tile.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    assert list(el_tile[0::2]) == [True, True, False]
    assert list(el_tile[1::2]) == [True, True, True]

    # R12 P1 #11: Unrelated Idaho row does not trigger AttributeError on parameter-backed SSI earned sources.
    sim_r12_id = Simulation(
        reform=earned_param_reform,
        situation={
            "people": {
                "mi_p": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 1_000.0},
                },
                "id_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["mi_p"]}, "m2": {"members": ["id_p"]}},
            "households": {
                "h1": {"members": ["mi_p"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["id_p"], "state_code": {YEAR: "ID"}},
            },
        },
    )
    assert bool(sim_r12_id.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R13 P1 #5: Midyear July 2026 Medicare min_age=60 reform grants SPECIAL_INCOME in RI for July monthly_age=60.
    mc_age60_midyear_reform = Reform.from_dict(
        {"gov.hhs.medicare.eligibility.min_age": {"2026-07-01.2100-12-31": 60}},
        country_id="us",
    )
    sim_r13_mid = Simulation(
        reform=mc_age60_midyear_reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 59},
                    "monthly_age": {PERIOD: 60},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "immigration_status": {YEAR: "CITIZEN"},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_r13_mid.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_r13_mid.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R13 P1 #11: Countable-income reform returning $6,000 still honors direct override $3,200 in MI spenddown.
    class _Ci6000Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_r13_ci_ov = Simulation(
        reform=_Ci6000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "mi_medicaid_ltss_shelter_area": {PERIOD: "AREA_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert float(
        sim_r13_ci_ov.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(3_200.0)
    assert bool(sim_r13_ci_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R13 P1 #12: Countable-income axis on A preserves B's $4,000 pension and routes A to SPECIAL_INCOME pass.
    sim_r13_ci_ax = Simulation(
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
                    "taxable_private_pension_income": {YEAR: 48_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_countable_income",
                        "index": 0,
                        "min": 2_500.0,
                        "max": 2_501.0,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    ci_ax_v = sim_r13_ci_ax.calculate("medicaid_ltss_countable_income", PERIOD)
    pw_ci_ax = sim_r13_ci_ax.calculate(
        "medicaid_ltss_financial_pathway", PERIOD
    ).decode_to_str()
    el_ci_ax = sim_r13_ci_ax.calculate(
        "is_medicaid_ltss_income_eligible", PERIOD
    ).astype(bool)
    assert list(ci_ax_v) == pytest.approx([2_500.0, 4_000.0, 2_501.0, 4_000.0])
    assert list(pw_ci_ax) == [
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]
    assert list(el_ci_ax) == [True, False, True, False]

    # R13 P1 #13: Future-only 2027 gross-unearned reform must NOT erase B's 2026 annual pension when A gives direct 2026 gross.
    class _Future2027GuReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula_2027_01_01(person, period, parameters):
                    return np.full(person.count, 4_200.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r13_fut = Simulation(
        reform=_Future2027GuReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_200.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 48_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert float(
        sim_r13_fut.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[1]
    ) == pytest.approx(4_000.0)
    assert not bool(
        sim_r13_fut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1]
    )

    # R13 P1 #14: SGA gate honors reformed medicaid_ltss_gross_earned_income returning $2,500 -> UNMODELED / False.
    class _Ge2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r13_sga = Simulation(
        reform=_Ge2500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert (
        sim_r13_sga.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        sim_r13_sga.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R14 P1 #1: WI revised October notice with $0.90 drop ($22,019.10) does NOT
    # accept stale $5,000 schedule under 0.5-cent tolerance, and non-flat revised
    # October notice ($20,920 for $4,900 Oct + $4,500 Nov-Dec) does NOT subtract
    # another $800 via flat fallback.
    sim_wi_rev = Simulation(
        situation={
            "people": {
                "tiny_drop": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        f"2026-{m:02d}": "INSTITUTIONAL" for m in range(7, 13)
                    },
                    "medicaid_ltss_waiver": {
                        f"2026-{m:02d}": "NONE" for m in range(7, 13)
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        f"2026-{m:02d}": 1 for m in range(7, 13)
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {
                        "2026-07": 0,
                        "2026-10": 3,
                        "2026-11": 4,
                    },
                    "wi_medicaid_ltss_notified_deductible_amount": {
                        "2026-07": 22_020.0,
                        "2026-10": 22_019.10,
                    },
                    "wi_medicaid_ltss_notified_monthly_countable_income": {
                        f"2026-{m:02d}": 5_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 5_020.0,
                        "2026-08": 5_020.0,
                        "2026-09": 5_020.0,
                        "2026-10": 5_019.70,
                        "2026-11": 5_019.70,
                        "2026-12": 5_019.70,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-11": 22_019.0},
                },
                "nonflat_rev": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        f"2026-{m:02d}": "INSTITUTIONAL" for m in range(7, 13)
                    },
                    "medicaid_ltss_waiver": {
                        f"2026-{m:02d}": "NONE" for m in range(7, 13)
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        f"2026-{m:02d}": 1 for m in range(7, 13)
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {
                        "2026-07": 0,
                        "2026-10": 3,
                        "2026-11": 4,
                    },
                    "wi_medicaid_ltss_notified_deductible_amount": {
                        "2026-07": 22_020.0,
                        "2026-10": 20_920.0,
                    },
                    "wi_medicaid_ltss_notified_monthly_countable_income": {
                        f"2026-{m:02d}": 5_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 5_020.0,
                        "2026-08": 5_020.0,
                        "2026-09": 5_020.0,
                        "2026-10": 4_920.0,
                        "2026-11": 4_520.0,
                        "2026-12": 4_520.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-11": 20_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["tiny_drop"]},
                "m2": {"members": ["nonflat_rev"]},
            },
            "households": {
                "h1": {"members": ["tiny_drop"], "state_code": {YEAR: "WI"}},
                "h2": {"members": ["nonflat_rev"], "state_code": {YEAR: "WI"}},
            },
        }
    )
    assert list(
        sim_wi_rev.calculate("is_medicaid_ltss_income_eligible", "2026-11").astype(bool)
    ) == [False, False]

    # R14 P1 #5: Midyear Medicare quarters threshold reform (40 -> 41 on July 1)
    # disables derived medicare_enrolled in July for a 40-quarter 2-year LPR.
    sim_ri_midmc = Simulation(
        reform=Reform.from_dict(
            {
                "gov.hhs.medicare.part_a.premium_free_quarters_threshold": {
                    "2026-07-01.2026-12-31": 41
                }
            },
            country_id="us",
        ),
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 65},
                    "social_security_birth_month": {YEAR: 7},
                    "social_security_birth_day": {YEAR: 15},
                    "is_blind": {YEAR: True},
                    "immigration_status": {YEAR: "LEGAL_PERMANENT_RESIDENT"},
                    "years_since_us_entry": {YEAR: 2},
                    "medicare_quarters_of_coverage": {YEAR: 40},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_ri_midmc.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        sim_ri_midmc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R14 P1 #8: Exact float64 derived IRWE ($133,162.13 wages - $131,472.13 IRWE = $1,690.00)
    # ties SGA exactly without float32 rounding to $1,690.005 -> SPECIAL_INCOME & PASS.
    sim_irwe_hi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 133_162.13},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_nonrecurring_payment": {PERIOD: 131_472.13},
                    "medicaid_ltss_cost_of_care": {PERIOD: 100_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert (
        sim_irwe_hi.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_irwe_hi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R14 P1 #10: Pre-2026 explicit medicaid_ltss_csra ($50,000 in Dec 2025) is
    # preserved directly instead of redirected to override where no pre-2026 formula runs.
    sim_pre26_csra = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {
                        "2025-12": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2025-12": "NONE", "2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2025-12": 1,
                        "2026-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2025-12": True,
                        "2026-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 60_000.0
                    },
                    "medicaid_ltss_csra": {"2025-12": 50_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2025-12": 2_000.0,
                        "2026-01": 2_000.0,
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2025-12": 50_000.0,
                        "2026-01": 50_000.0,
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2025-12": 4_000.0,
                        "2026-01": 4_000.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-01": 30_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "WI", YEAR: "WI"}}
            },
        }
    )
    assert float(
        sim_pre26_csra.calculate("medicaid_ltss_csra", "2025-12")[0]
    ) == pytest.approx(50_000.0)
    assert bool(
        sim_pre26_csra.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0]
    )

    # R14 P1 #11: Direct medicaid_ltss_countable_income=$4,000 with $5,000 gross
    # earned under a $6,000 countable-income reform routes RI to MEDICALLY_NEEDY & PASSES.
    class _Ci6000Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_ri_ci_ref = Simulation(
        reform=_Ci6000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 5_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_705.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_ri_ci_ref.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_ri_ci_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R14 P1 #14: Mixed direct ($1,500) + unsupplied row under $2,500 gross earned
    # income reform evaluates reformed $2,500 for unsupplied row B -> [SPECIAL_INCOME, UNMODELED].
    sim_sga_mix = Simulation(
        reform=_Ge2500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_500.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    assert list(
        sim_sga_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED"]

    # R14 P2 #3: Same-value scalar write (400.0) on child branch preserves cached dependent.
    sim_sc_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 400.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    br_sc = sim_sc_br.get_branch("r14_scalar_noop")
    br_sc.calculate("medicaid_ltss_impairment_related_work_expenses", PERIOD)
    irwe_dep_h = br_sc.get_holder("medicaid_ltss_impairment_related_work_expenses")
    assert irwe_dep_h.get_array(PERIOD, branch_name="r14_scalar_noop") is not None
    br_sc.get_holder("medicaid_ltss_irwe_monthly_payments").set_input(
        PERIOD, 400.0, branch_name="r14_scalar_noop"
    )
    assert irwe_dep_h.get_array(PERIOD, branch_name="r14_scalar_noop") is not None

    # (Pure-policy WI 2-person exempt interest, shared couple gift cap, RI $90
    # reduced VA pension / restitution / floor, and RI 2025 DOB Medicare cases
    # live in YAML Case 94 per CLAUDE.md test-design guidance.)

    # R15 P1 #4 + R16 P1 #3: Mixed batch where Row A uses direct
    # medicaid_ltss_countable_income=$4,000 and Row B uses companion
    # medicaid_ltss_countable_income_override=$4,000 under a $6,000 reform —
    # BOTH pass medically needy at $2,705 care + $75 PNA ($1,200 MNIL).
    sim_ri_ci_low_e = Simulation(
        reform=_Ci6000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_705.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_countable_income_override": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_705.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert list(
        sim_ri_ci_low_e.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_ri_ci_low_e.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]

    # R16 P1 #4: Under Medicare min_age=60 reform, monthly_age=60 + birth_month=7
    # (without explicit annual age or birth_year) still passes (no age=40 fallback).
    sim_ri_mc60_bm = Simulation(
        reform=Reform.from_dict(
            {"gov.hhs.medicare.eligibility.min_age": {"2026-01-01.2100-12-31": 60}},
            country_id="us",
        ),
        situation={
            "people": {
                "a": {
                    "monthly_age": {PERIOD: 60},
                    "social_security_birth_month": {YEAR: 7},
                    "is_blind": {YEAR: True},
                    "immigration_status": {YEAR: "CITIZEN"},
                    "medicare_quarters_of_coverage": {YEAR: 40},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_ri_mc60_bm.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_ri_mc60_bm.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R16 P1 #5 + R17 P1 #5 / P2 #2: Formula-free parameter-backed string `adds`
    # list (including Core bracket path) in mixed batch preserves $2,500 earnings
    # & $400.12 IRWE -> UNMODELED ($2,099.88 > $1,690 SGA).
    class _ParamAddsGeReformR16(Reform):
        def apply(self):
            from policyengine_core.parameters import (
                Parameter,
                ParameterNode,
                ParameterScale,
            )
            from policyengine_us.model_api import MONTH, USD, Person

            class medicaid_ltss_gross_earned_income(Variable):
                value_type = float
                entity = Person
                label = "Reformed gross earned income"
                unit = USD
                definition_period = MONTH
                adds = "gov.test_r17_earned_sources.main"
                subtracts = ["gov.test_r17_scale[0].amount"]

            def _add_param(parameters):
                if "test_r17_earned_sources" not in parameters.gov.children:
                    node = ParameterNode("test_r17_earned_sources", data={})
                    node.add_child(
                        "main",
                        Parameter(
                            "main",
                            {
                                "values": {
                                    "2026-01-01": [
                                        "medicaid_ltss_reported_gross_earned_income"
                                    ]
                                }
                            },
                        ),
                    )
                    parameters.gov.add_child("test_r17_earned_sources", node)
                if "test_r17_scale" not in parameters.gov.children:
                    scale = ParameterScale(
                        "test_r17_scale",
                        file_path=None,
                        data={
                            "brackets": [
                                {
                                    "threshold": {"2026-01-01": 0},
                                    "amount": {"2026-01-01": 409.88},
                                }
                            ]
                        },
                    )
                    parameters.gov.add_child("test_r17_scale", scale)
                return parameters

            self.modify_parameters(_add_param)
            self.replace_variable(medicaid_ltss_gross_earned_income)

    sim_r16_adds = Simulation(
        reform=_ParamAddsGeReformR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 400.12},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    # $2,500 - $409.88 (bracketed subtraction) - $400.12 (IRWE) = $1,690.00 exact <= $1,690 SGA -> SPECIAL_INCOME
    # (if bracketed subtraction were skipped, $2,500 - $400.12 = $2,099.88 > $1,690 SGA -> UNMODELED).
    assert (
        sim_r16_adds.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[1]
        == "SPECIAL_INCOME"
    )

    # R16 P1 #6: Mixed-batch reformed formula returning $2,090.12 with $400.12
    # IRWE preserves exact cents at the $1,690 SGA tie -> SPECIAL_INCOME.
    class _Ge2090_12ReformR16(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 2_090.12, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r16_cents = Simulation(
        reform=_Ge2090_12ReformR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 400.12},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    assert (
        sim_r16_cents.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[1]
        == "SPECIAL_INCOME"
    )

    # R16 P1 #7: Income budget uses effective gross earned helper in mixed batches
    # (75yo RI applicant with $6,000 reformed wages & no care fails even with direct peer).
    class _Ge6000ReformR16(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r16_ri_bud = Simulation(
        reform=_Ge6000ReformR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_000.0},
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
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert not bool(
        sim_r16_ri_bud.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1]
    )

    # R15 P1 #5: Mixed reformed $2,500 earnings reach IRWE ($900 -> $1,600 <= $1,690 SGA
    # -> SPECIAL_INCOME), AND defined_for=is_blind masks nonblind row B to $0.
    sim_sga_irwe_mix = Simulation(
        reform=_Ge2500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_500.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 900.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    assert float(
        sim_sga_irwe_mix.calculate(
            "medicaid_ltss_impairment_related_work_expenses", PERIOD
        )[1]
    ) == pytest.approx(900.0)
    assert list(
        sim_sga_irwe_mix.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    class _Ge2500BlindOnlyReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                defined_for = "is_blind"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_sga_def_for = Simulation(
        reform=_Ge2500BlindOnlyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_500.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    assert list(
        sim_sga_def_for.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R15 P2 #2 + R16 P2 #1: Same-value scalar write to medicaid_ltss_cost_of_care
    # on child branch (both period-keyed AND inline scalar via default_input_period)
    # preserves cached eligibility result.
    sim_coc_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 8_740.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 7_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        }
    )
    br_coc = sim_coc_br.get_branch("r15_coc_scalar_noop")
    assert bool(br_coc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    coc_dep_h = br_coc.get_holder("is_medicaid_ltss_income_eligible")
    assert coc_dep_h.get_array(PERIOD, branch_name="r15_coc_scalar_noop") is not None
    br_coc.get_holder("medicaid_ltss_cost_of_care").set_input(
        PERIOD, 7_500.0, branch_name="r15_coc_scalar_noop"
    )
    assert coc_dep_h.get_array(PERIOD, branch_name="r15_coc_scalar_noop") is not None

    sim_coc_inline = Simulation(
        default_input_period=PERIOD,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": "INSTITUTIONAL",
                    "medicaid_ltss_waiver": "NONE",
                    "medicaid_ltss_non_delaware_assistance_unit_size": 1,
                    "medicaid_ltss_reported_gross_unearned_income": 8_740.0,
                    "medicaid_ltss_cost_of_care": 7_500.0,
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    br_coc2 = sim_coc_inline.get_branch("r16_inline_coc_noop")
    assert bool(br_coc2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    coc_dep_h2 = br_coc2.get_holder("is_medicaid_ltss_income_eligible")
    assert coc_dep_h2.get_array(PERIOD, branch_name="r16_inline_coc_noop") is not None
    br_coc2.get_holder("medicaid_ltss_cost_of_care").set_input(
        PERIOD, 7_500.0, branch_name="r16_inline_coc_noop"
    )
    assert coc_dep_h2.get_array(PERIOD, branch_name="r16_inline_coc_noop") is not None

    # R17 P1 #3: RI unrelated companion override preserves no-gross $6,000 reformed
    # individual countable income -> INSTITUTIONAL_MEDICALLY_NEEDY; same-row direct
    # $4,000.01 + companion $4,000.02 preserves companion cents for exact $1,200 tie.
    class _IndCi6000ReformR17(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_individual_countable_income)

    sim_r17_ri_ov = Simulation(
        reform=_IndCi6000ReformR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 131_072.01},
                    "medicaid_ltss_countable_income_override": {PERIOD: 131_072.02},
                    "ri_medicaid_ltss_private_pay_rate": {PERIOD: 140_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 129_777.02},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert list(
        sim_r17_ri_ov.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    # b: $131,072.02 - $20 - $75 PNA - $129,777.02 = $1,200.00 exact <= $1,200 -> True.
    assert bool(sim_r17_ri_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R17 P1 #5b: Single-row $131,072.01 reformed gross-earned formula less
    # $129,382.01 IRWE preserves exact float64 cents at the $1,690 SGA tie.
    class _Ge131072_01ReformR17(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 131_072.01, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r17_solo_ge = Simulation(
        reform=_Ge131072_01ReformR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 129_382.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert (
        sim_r17_solo_ge.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )

    # R17 P1 #6b: RI reformed wages ($7,085) ignores lower-priority reported-wage
    # precision residual ($131,072.03) -> countable = ($7,085 - $85)/2 = $3,500;
    # $3,500 - $75 PNA - $2,225 care = $1,200.00 exact -> True.
    class _Ge7085ReformR17(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 7_085.0, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r17_ri_ref_e = Simulation(
        reform=_Ge7085ReformR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 131_072.03},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_225.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert bool(
        sim_r17_ri_ref_e.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R17 P2 #1: Inline medicaid_ltss_cost_of_care: null with year-wide default_input_period
    # must NOT create explicit residual inputs.
    sim_r17_null_coc = Simulation(
        default_input_period=YEAR,
        situation={
            "people": {
                "a": {
                    "age": 75,
                    "medicaid_ltss_cost_of_care": None,
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": "RI"}},
        },
    )
    assert not list(
        sim_r17_null_coc.get_holder(
            "medicaid_ltss_cost_of_care_precision_residual"
        ).get_input_periods()
    )

    # R18 P1 #4: Period-keyed direct override ($131,072.01) must NOT overwrite
    # an inline companion override ($131,072.02) for the same month, and a
    # subsequent direct set_input must also preserve the companion cents.
    sim_r18_ov_inline = Simulation(
        default_input_period=PERIOD,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 131_072.01},
                    "medicaid_ltss_countable_income_override": 131_072.02,
                    "ri_medicaid_ltss_private_pay_rate": {PERIOD: 200_000.0},
                    # $131,072.02 - $20 - $75 - $129,777.01 = $1,200.01 > $1,200 -> False
                    # (if overwritten by $131,072.01 -> $1,200.00 -> True!)
                    "medicaid_ltss_cost_of_care": {PERIOD: 129_777.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert not bool(
        sim_r18_ov_inline.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_r18_ov_inline.set_input("medicaid_ltss_countable_income", PERIOD, [131_072.01])
    assert not bool(
        sim_r18_ov_inline.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R18 P1 #5: Reformed medicaid_ltss_individual_countable_income ($6,000, no gross)
    # reaches INSTITUTIONAL_MEDICALLY_NEEDY and passes RI spenddown with $5,000 care.
    class _IndCi6000ReformR18(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_individual_countable_income)

    sim_r18_ind_ref = Simulation(
        reform=_IndCi6000ReformR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_r18_ind_ref.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(
        sim_r18_ind_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R18 P1 #6: RI reformed wages ($6,049 -> exact $2,982 countable) must NOT
    # pick up lower-priority reported-wage residual ($131,072.02) in pathway.
    class _Ge6049ReformR18(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_049.0, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r18_ri_pw = Simulation(
        reform=_Ge6049ReformR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 131_072.02},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_r18_ri_pw.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )

    # R18 P1 #7: With reformed gross wages ($7,085), an explicit $8,000
    # medicaid_ltss_qit_adjusted_earned_income input takes precedence in RI
    # eligibility: ($8,000 - $85)/2 = $3,957.50 -> $3,957.50 - $75 - $2,225 = $1,657.50 > $1,200 -> False.
    sim_r18_adj_ov = Simulation(
        reform=_Ge7085ReformR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_earned_income": {PERIOD: 8_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_225.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert not bool(
        sim_r18_adj_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_batch9_round20_companion_precedence_and_dense_set_input():
    """Batch 9 Round-20 regressions: inline companion preserves other-month source,
    equivalent period keys clear source residual, and dense set_input updates
    non-explicit persons' synthesized overrides while preserving explicit ones.
    """
    from policyengine_us import Simulation

    # 1. Inline July companion preserves separate June $6,000 source input.
    sim_inline = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-06": "NONE",
                        "2026-07": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_countable_income": {"2026-06": 6_000.0},
                    "medicaid_ltss_countable_income_override": 2_000.0,
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2026: "RI"}}},
        },
        default_input_period="2026-07",
    )
    assert (
        sim_inline.calculate(
            "medicaid_ltss_financial_pathway", "2026-06"
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert float(
        sim_inline.calculate("medicaid_ltss_countable_income", "2026-06")[0]
    ) == pytest.approx(6_000.0, abs=0.01)
    assert (
        sim_inline.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 2. Equivalent July period keys ("month:2026-07" companion vs "2026-07" source)
    # discard the superseded source residual.
    sim_equiv = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_countable_income": {"2026-07": 131_072.02},
                    "medicaid_ltss_countable_income_override": {
                        "month:2026-07": 2_982.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2026: "RI"}}},
        }
    )
    assert float(
        sim_equiv.calculate(
            "medicaid_ltss_countable_income_override_precision_residual", "2026-07"
        )[0]
    ) == pytest.approx(0.0, abs=1e-9)
    assert (
        sim_equiv.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 3. Dense set_input updates non-explicit person's synthesized override
    # while keeping explicit companion person intact.
    sim_dense = Simulation(
        situation={
            "people": {
                "p_exp": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_countable_income_override": {"2026-07": 6_000.0},
                },
                "p_src": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_countable_income": {"2026-07": 6_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_exp"]},
                "m2": {"members": ["p_src"]},
            },
            "households": {
                "h1": {"members": ["p_exp"], "state_code": {2026: "RI"}},
                "h2": {"members": ["p_src"], "state_code": {2026: "RI"}},
            },
        }
    )
    assert list(
        sim_dense.calculate("medicaid_ltss_countable_income_override", "2026-07")
    ) == pytest.approx([6_000.0, 6_000.0], abs=0.01)
    sim_dense.set_input("medicaid_ltss_countable_income", "2026-07", [500.0, 2_000.0])
    assert list(
        sim_dense.calculate("medicaid_ltss_countable_income_override", "2026-07")
    ) == pytest.approx([6_000.0, 2_000.0], abs=0.01)
    assert list(
        sim_dense.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]


def test_batch10_round2_and_3_python_regressions():
    """Verify Batch 10 Round-2/Round-3 Python regressions."""
    import numpy as np
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1 (P1 #4): June-only direct gross $132,000.02 residual must NOT leak into July annual pension fallback ($3,220 -> $200 exact pass).
    sim_res = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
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
                    "taxable_private_pension_income": {YEAR: 38_640},
                    "medicaid_ltss_gross_unearned_income": {"2026-06": 132_000.02},
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 131_800,
                        "2026-07": 3_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert bool(sim_res.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # 2 (P1 #5): Reforms computing state/local aid and cost_of_care bypass explicit-input month markers.
    class WvAidAndCareReform(Reform):
        def apply(self):
            class medicaid_ltss_state_local_needs_based_assistance(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 500.0)

            class medicaid_ltss_cost_of_care(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0)

            self.update_variable(medicaid_ltss_state_local_needs_based_assistance)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_ref = Simulation(
        reform=WvAidAndCareReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_720},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    assert bool(sim_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 3 (P1 #6): MD direct $132,000.08 CSRA agrees between pathway and resource gate; snapshot_share=0.499 reform honored.
    sim_md_csra = Simulation(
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
                    "medicaid_ltss_csra": {PERIOD: 132_000.08},
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 200_000},
                    "medicaid_ltss_community_spouse_countable_resources_cents": {
                        PERIOD: 13_200_008
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        sim_md_csra.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        sim_md_csra.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    sim_md_share = Simulation(
        reform=Reform.from_dict(
            {
                "gov.hhs.medicaid.eligibility.long_term_care.financial.federal.csra.snapshot_share": {
                    "2026-01-01.2026-12-31": 0.499
                }
            },
            country_id="us",
        ),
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
                    "medicaid_ltss_countable_resources": {PERIOD: 1_950},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_share.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(
        sim_md_share.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # 4 (P1 #9): Mixed simulation with direct individual_countable_income on A preserves B's derived income & routing.
    sim_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {
                        f"2026-{m:02d}": 3_000 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_800 for m in range(7, 13)
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_400 for m in range(7, 13)
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert list(
        sim_mix.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == [
        3_000.0,
        2_500.0,
    ]
    assert list(
        sim_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]
    assert list(sim_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        False,
        True,
    ]

    # 5 (P1 #10): MD respects direct medicaid_ltss_mmmna override in CSMA calculation.
    sim_mmmna = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_mmmna": {PERIOD: 4_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 3_500},
                    "md_medicaid_ltss_income_made_available_to_spouse": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_609},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert bool(sim_mmmna.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch10_round3_regressions():
    """Guard all 10 Batch 10 Round-3 P1 fixes."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # P1 #1: LA birth_year=2008 + birth_month=11 without explicit age -> July applicant is 17 -> UNMODELED.
    sim_la = Simulation(
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 2008},
                    "social_security_birth_month": {YEAR: 11},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "la_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "LA"}}},
        }
    )
    assert (
        sim_la.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )

    # P1 #2: WV exact direct gross $132,000.00 wins over unused reported $132,000.02 -> $200 pass.
    sim_wv_dir = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 132_000.02
                    },
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 132_000.00},
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.00},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert bool(sim_wv_dir.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #3: Prior month's care-cost residual does not leak into July reform-calculated cost of care.
    class _WvCocReform(Reform):
        def apply(self):
            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed cost of care"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_cost_of_care)

    sim_wv_ref = Simulation(
        reform=_WvCocReform,
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 132_000.01,
                        PERIOD: 3_220.0,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-06": 132_000.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    assert bool(sim_wv_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #4: MD routing honors medicaid_ltss_csra abolition -> $2,300 routes to MN & passes $2,500.
    class _MdAbolCsraReform(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_csra")
            abol_p = Parameter(
                "gov.abolitions.medicaid_ltss_csra",
                data={"values": {"2026-01-01": True}},
            )
            if "medicaid_ltss_csra" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child("medicaid_ltss_csra", abol_p)

    sim_md_abol = Simulation(
        reform=_MdAbolCsraReform,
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 200_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 1_950},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 350},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_abol.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(
        sim_md_abol.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # P1 #6: MD does not double-deduct bank interest from direct aggregate countable_income override.
    sim_md_agg = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {
                        f"2026-{m:02d}": 3_209 for m in range(7, 13)
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {
                        f"2026-{m:02d}": 50 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 3_050 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert not bool(sim_md_agg.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #7: MD honors medicaid_ltss_individual_countable_income overrides supplied via simulation axes.
    sim_md_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_income",
                        "min": 4_000,
                        "max": 5_000,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_md_ax.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_md_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]

    # P1 #8: Sparse medicaid_ltss_mmmna override on applicant 1 preserves modeled MMMNA on applicant 2.
    sim_md_m2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_mmmna": {PERIOD: 4_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 3_500},
                    "md_medicaid_ltss_income_made_available_to_spouse": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_609},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_000},
                    "md_medicaid_ltss_income_made_available_to_spouse": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert list(
        sim_md_m2.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # P1 #9: Deleting medicaid_ltss_cost_of_care preserves caller-supplied explicit pathway.
    sim_del_p = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000},
                    "medicaid_ltss_cost_of_care": {PERIOD: 4_000},
                    "medicaid_ltss_financial_pathway": {PERIOD: "SPECIAL_INCOME"},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    sim_del_p.delete_arrays("medicaid_ltss_cost_of_care", PERIOD)
    assert (
        sim_del_p.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )


def test_batch10_round4_regressions():
    """Guard all 8 P1 and P2 #1/#3 Batch 10 Round-4 fixes."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # P1 #3a: MD routing and CSRA resource gate agree at exact float64 equality ($2,000 + $132,000.06 vs $132,000.06 CSRA).
    sim_md_eq = Simulation(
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
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 132_000.06
                    },
                    "medicaid_ltss_csra": {PERIOD: 132_000.06},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        sim_md_eq.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_md_eq.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # P1 #3b + P2 #1: Parameter-only CSRA abolition (no neutralize_variable) with direct $132,000.01 CSRA & exact snapshot cents.
    param_only_csra_abol = Reform.from_dict(
        {"gov.abolitions.medicaid_ltss_csra": {"2026-01-01.2026-12-31": True}},
        country_id="us",
    )

    sim_md_abol_dir = Simulation(
        reform=param_only_csra_abol,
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
                    "medicaid_ltss_csra": {PERIOD: 132_000.01},
                    "medicaid_ltss_countable_resources": {PERIOD: 1_500},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_abol_dir.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        sim_md_abol_dir.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    sim_md_abol_snap = Simulation(
        reform=param_only_csra_abol,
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
                    "medicaid_ltss_countable_resources": {PERIOD: 1_950},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 350},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_abol_snap.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(
        sim_md_abol_snap.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # P1 #4: Parameter-only abolition of medicaid_ltss_mmmna zeroes MD ordinary CSMA deduction ($3,609 - $109 = $3,500 > $3,000 -> fail).
    param_only_mmmna_abol = Reform.from_dict(
        {"gov.abolitions.medicaid_ltss_mmmna": {"2026-01-01.2026-12-31": True}},
        country_id="us",
    )

    sim_md_mmmna_abol = Simulation(
        reform=param_only_mmmna_abol,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_205},
                    "md_medicaid_ltss_income_made_available_to_spouse": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_609},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert float(sim_md_mmmna_abol.calculate("medicaid_ltss_mmmna", PERIOD)[0]) == 0.0
    assert not bool(
        sim_md_mmmna_abol.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # P1 #5: Direct WV gross-income input on A preserves B's reported $3,500 -> MN & ineligible without care cost.
    sim_wv_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 1_500},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert list(
        sim_wv_mix.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == [1_500.0, 3_500.0]
    assert list(
        sim_wv_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_wv_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]

    # P1 #6: WV reform returning $3,220 gross unearned ignores unused $132,000.02 reported residual -> $200 pass.
    class _WvGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed gross unearned income"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_220.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_wv_gref = Simulation(
        reform=_WvGrossReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 132_000.02
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    assert bool(sim_wv_gref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #7: WV countable-income axis preserves exact cents above $131,072 ($132,000.01 vs $132,000.02 -> [True, False]).
    sim_wv_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_800.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_income",
                        "min": 132_000.01,
                        "max": 132_000.02,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_wv_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]

    # P1 #8: Post-calculation set_input on reported gross invalidates derived gross, QIT-adjusted, and eligibility.
    sim_wv_edit = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_250},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert not bool(
        sim_wv_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_wv_edit.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [3_220.0]
    )
    assert float(
        sim_wv_edit.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_220.0)
    assert bool(sim_wv_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch10_round5_regressions():
    """Verify all 9 Batch 10 Round-5 P1 fixes and P2 #1 guardianship start date."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person
    from policyengine_us.system import system as _us_sys

    # 1 (P1 #1): Livingston Parish county_fips "22063" auto-derives URBAN ($100 MNIES) under SPA LA-23-0002 & OMB 23-01.
    la_liv = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_985.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22063"},
                }
            },
        }
    )
    assert (
        la_liv.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    assert bool(la_liv.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    assert (
        bool(
            la_liv.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
        )
        is True
    )

    # 2 (P1 #2): MD continuing-transfer gate preserves cents ($134,500.07 - $132,000.06 = $2,500.01 > $2,500 FAIL).
    md_cont = Simulation(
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
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 134_500.07},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 132_001.0
                    },
                    "medicaid_ltss_csra": {PERIOD: 132_000.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        bool(md_cont.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is False
    )
    assert (
        bool(
            md_cont.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
                0
            ]
        )
        is False
    )

    # 3 (P1 #3): Shadowed upstream MD spouse-resource input ($132,000.07) cannot overwrite direct override residual ($132,000.06).
    md_shadow = Simulation(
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
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 132_000.06
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 132_000.07
                    },
                    "medicaid_ltss_csra": {PERIOD: 132_000.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        md_shadow.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )

    # 4 (P1 #4): Reformed MD MMMNA formula ($2,705.00) does not inherit unused override's residual ($2,705.01).
    class _MdMmmna2705Reform(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $2,705 MMMNA"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_705.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_mmmna)

    md_ref_mmmna = Simulation(
        reform=_MdMmmna2705Reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_814.0},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0.0},
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        PERIOD: 2_705.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                    "medicaid_ltss_mmmna_override": {PERIOD: 2_705.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        bool(md_ref_mmmna.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # 5 (P1 #5): WV gross-income input precedence matches between construction and set_input under reform.
    class _WvGross3220Reform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $3,220 gross"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_220.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    wv_ref_construct = Simulation(
        reform=_WvGross3220Reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_250.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    assert (
        bool(wv_ref_construct.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )

    # 6 (P1 #6): WV does NOT attach reported-income residual ($132,000.02) to explicitly supplied QIT ($132,000.015625).
    wv_qit_direct = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 132_000.02
                    },
                    "medicaid_ltss_qit_adjusted_unearned_income": {
                        PERIOD: 132_000.015625
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.015625},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert (
        bool(wv_qit_direct.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # 7 (P1 #7): 23-point float32-endpoint axis computes residual against Core's ACTUAL stored float32 array.
    wv_ax_23 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 132_187.48},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "min": float(np.float32(132_007.15625)),
                        "max": float(np.float32(132_807.796875)),
                        "count": 23,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # Midpoint index 11 is exact 132407.4765625; - $20 - $132,187.48 = $199.9965625 <= $200 -> True.
    assert (
        bool(wv_ax_23.calculate("is_medicaid_ltss_income_eligible", PERIOD)[11]) is True
    )

    # 8 (P1 #8): WV annual pension edit and direct QIT edit both invalidate cached eligibility.
    wv_pen = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 39_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert (
        bool(wv_pen.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )
    wv_pen.set_input("taxable_private_pension_income", YEAR, [38_640.0])
    assert bool(wv_pen.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True

    wv_qit_edit = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 3_250.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert (
        bool(wv_qit_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    wv_qit_edit.set_input(
        "medicaid_ltss_qit_adjusted_unearned_income", PERIOD, [3_220.0]
    )
    assert (
        bool(wv_qit_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # 9 (P1 #9): MD therapeutic-work PNA cap tracks p.md.medically_needy.income_level under reform.
    md_mnil_300 = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.income_level": {
                "2026-01-01.2026-12-31": 300.0
            }
        },
        country_id="us",
    )
    md_work_ref = Simulation(
        reform=md_mnil_300,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_450.0},
                    "md_medicaid_ltss_icf_iid_therapeutic_work_pna": {PERIOD: 500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_100.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        bool(md_work_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )

    # P2 #1: MD guardianship fee PNA parameter is $0 before statutory Oct. 1, 2016 effective date.
    assert (
        float(
            _us_sys.parameters(
                "2016-09-30"
            ).gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.guardianship_fee_cap
        )
        == 0.0
    )
    assert (
        float(
            _us_sys.parameters(
                "2016-10-01"
            ).gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.guardianship_fee_cap
        )
        == 50.0
    )


def test_batch10_round6_regressions():
    """Verify all 10 Batch 10 Round-6 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: MD does NOT deduct bank interest before the federal 300% gross cap ($3,000 -> MN, not SPECIAL_INCOME).
    sim_md_gross = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 50.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        sim_md_gross.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )

    # P1 #2: MD does NOT double-deduct bank interest from direct countable_income under reform.
    class _CiNoopReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed CI"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_individual_countable_income", period)

            self.replace_variable(medicaid_ltss_countable_income)

    sim_md_ref = Simulation(
        reform=_CiNoopReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {
                        f"2026-{m:02d}": 3_109.0 for m in range(7, 13)
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {
                        f"2026-{m:02d}": 50.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_960.0 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    # COMAR 10.09.24.07K(1) + .10D(6): $3,109 - $20 general - $109 PNA = $2,980 > $2,960 -> False (must NOT double-deduct $50 bank interest to $2,930!).
    assert (
        bool(sim_md_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )

    # P1 #3: MD pathway honors awaiting-transfer precision residual ($134,000.02 - $132,000.02 = $2,000 -> SPECIAL_INCOME).
    sim_md_await = Simulation(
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
                    "medicaid_ltss_csra": {PERIOD: 140_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 134_000.02
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 132_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        sim_md_await.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # P1 #4: LA and WV continuing transfers preserve cents ($134,000.07 - $132,000.06 = $2,000.01 -> False).
    for st_c in ("LA", "WV"):
        sim_cont = Simulation(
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
                        "medicaid_ltss_csra": {PERIOD: 140_000.0},
                        "medicaid_ltss_individual_countable_resources": {
                            PERIOD: 134_000.07
                        },
                        "medicaid_ltss_csra_resources_awaiting_transfer": {
                            PERIOD: 132_000.06
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st_c}}},
            }
        )
        assert (
            bool(sim_cont.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
            is False
        ), f"Expected False for {st_c} $2,000.01 continuing balance"

    # P1 #5: Shared couple resource gate sums BOTH spouses' residuals (TX $1,000.01 + $1,999.99 = $3,000 -> [True, True]).
    sim_tx_cpl = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.01},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_999.99},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert list(
        sim_tx_cpl.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]

    # P1 #6: Unused sparse MMMNA override does NOT corrupt direct MMMNA residual under reform.
    class _MmmnaReform(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed MMMNA"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_700.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_mmmna)

    sim_mmmna_sep = Simulation(
        reform=_MmmnaReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {
                        PERIOD: 1_000.0
                    },
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        PERIOD: 5_000.0
                    },
                    "medicaid_ltss_mmmna": {PERIOD: 2_705.01},
                    "medicaid_ltss_mmmna_override": {PERIOD: 2_705.02},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_185.99},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    # CSMA = 2705.01 - 1000 = 1705.01; avail = 4000 - 109 - 1705.01 = 2185.99 <= 2185.99 -> True!
    assert (
        bool(sim_mmmna_sep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # P1 #7: WV direct QIT unearned inputs preserve exact cents ($132,000.01 passes, $132,000.02 fails).
    sim_wv_qit_c = Simulation(
        situation={
            "people": {
                "pass_01": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 132_000.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.01},
                },
                "fail_02": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 132_000.02},
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.01},
                },
            },
            "marital_units": {
                "m1": {"members": ["pass_01"]},
                "m2": {"members": ["fail_02"]},
            },
            "households": {
                "h1": {"members": ["pass_01"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["fail_02"], "state_code": {YEAR: "WV"}},
            },
        }
    )
    assert list(
        sim_wv_qit_c.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]

    # P1 #8: 23-point WV axis preserves index 17 float64 correction ($199.9990909 <= $200 -> True).
    sim_wv_ax23 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 93_446.41},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "period": PERIOD,
                        "index": 0,
                        "min": 3_000.0,
                        "max": 120_333.0,
                        "count": 23,
                    }
                ]
            ],
        }
    )
    assert (
        bool(sim_wv_ax23.calculate("is_medicaid_ltss_income_eligible", PERIOD)[17])
        is True
    )

    # P1 #9: Editing LA county_fips invalidates cached la_medicaid_ltss_parish_region & eligibility.
    sim_la_edit = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_115.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    # 3115 - 20 - 3000 = $95 > $92 RURAL -> False.
    assert (
        bool(sim_la_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    sim_la_edit.set_input("county_fips", YEAR, ["22063"])
    assert (
        sim_la_edit.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "URBAN"
    )
    assert (
        bool(sim_la_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # P1 #10: Deleting WV direct QIT input invalidates cached eligibility ($3,220 -> $3,250 pension -> False).
    sim_wv_del = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 39_000.0},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 3_220.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert (
        bool(sim_wv_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )
    sim_wv_del.delete_arrays("medicaid_ltss_qit_adjusted_unearned_income", PERIOD)
    assert (
        bool(sim_wv_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )


def test_batch10_round7_regressions():
    """Verify all 7 Batch 10 Round-7 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: In a mixed reform simulation, one person's direct countable income does NOT suppress
    # MD bank-interest deduction for a second person who did not supply direct countable income.
    class _CiNoopReform2(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed CI"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_individual_countable_income", period)

            self.replace_variable(medicaid_ltss_countable_income)

    sim_md_mix = Simulation(
        reform=_CiNoopReform2,
        situation={
            "people": {
                "direct_ci": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {
                        f"2026-{m:02d}": 3_109.0 for m in range(7, 13)
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {
                        f"2026-{m:02d}": 50.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_960.0 for m in range(7, 13)
                    },
                },
                "gross_with_interest": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_159.0},
                    "md_medicaid_ltss_excluded_bank_interest": {
                        f"2026-{m:02d}": 50.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 3_000.0 for m in range(7, 13)
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["direct_ci"]},
                "m2": {"members": ["gross_with_interest"]},
            },
            "households": {
                "h1": {"members": ["direct_ci"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["gross_with_interest"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    # Person 0 (direct countable_income): 3109 - 109 PNA = 3000 > 2960 -> False (no double-deduction of $50 interest or $20).
    # Person 1 (reformed countable_income): 3159 - 50 interest - 109 PNA = 3000 <= 3000 -> True!
    assert [
        bool(x)
        for x in sim_md_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ] == [False, True]

    # P1 #2: Resource axis corrections (> 0.51 ULP & > 4 ULP) preserved on awaiting-transfer & MD pathway.
    sim_ax_res = Simulation(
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
                    "medicaid_ltss_csra": {PERIOD: 150_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 95_666.41},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra_resources_awaiting_transfer",
                        "period": PERIOD,
                        "index": 0,
                        "min": 3_000.0,
                        "max": 120_333.0,
                        "count": 23,
                    }
                ]
            ],
        }
    )
    # At index 17: exact float64 awaiting = 3000 + 17*(117333/22) = 93666.4090909...
    # Balance = 95666.41 - 93666.4090909 = 2000.000909 > 2000 -> False!
    assert (
        bool(sim_ax_res.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[17])
        is False
    )

    # P1 #3: LA court-ordered prior CSRA award preserves exact cents ($164,660.07 - $162,660.07 = $2,000 -> True).
    sim_la_award = Simulation(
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
                    "la_medicaid_ltss_prior_csra_award": {PERIOD: 162_660.07},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 164_660.07
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 162_660.07
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "LA"}}},
        }
    )
    assert (
        bool(sim_la_award.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )

    # P1 #4: Inactive WV gross-income sparse override does NOT overwrite direct gross input's residual.
    class _GrossUReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed gross unearned"

                def formula(person, period, parameters):
                    return np.full(person.count, 500.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    sim_wv_sep_g = Simulation(
        reform=_GrossUReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 134_000.01},
                    "medicaid_ltss_gross_unearned_income_override": {
                        PERIOD: 134_000.02
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 133_780.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    # 134000.01 - 20 - 133780.01 = $200.00 <= $200 -> True!
    assert (
        bool(sim_wv_sep_g.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # P1 #5: WV special-income cap honors direct QIT-adjusted residuals ($300,000.00 -> SPECIAL_INCOME; $300,000.01 -> MN).
    sim_wv_cap = Simulation(
        situation={
            "people": {
                "at_cap": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 300_000.00},
                    "medicaid_ltss_excluded_non_income": {PERIOD: 297_018.00},
                },
                "over_cap": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 300_000.01},
                    "medicaid_ltss_excluded_non_income": {PERIOD: 297_018.00},
                },
            },
            "marital_units": {
                "m1": {"members": ["at_cap"]},
                "m2": {"members": ["over_cap"]},
            },
            "households": {
                "h1": {"members": ["at_cap"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["over_cap"], "state_code": {YEAR: "WV"}},
            },
        }
    )
    assert list(
        sim_wv_cap.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert [
        bool(x)
        for x in sim_wv_cap.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ] == [True, False]

    # P1 #6: Standalone LA parish cache refreshes on county_fips set_input and named-branch delete_arrays.
    sim_parish = Simulation(
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    assert (
        sim_parish.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "RURAL"
    )
    sim_parish.set_input("county_fips", YEAR, ["22063"])
    assert (
        sim_parish.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "URBAN"
    )
    br_p = sim_parish.get_branch("la_parish_del")
    assert (
        br_p.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    br_p.get_holder("county_fips").delete_arrays(YEAR, branch_name="la_parish_del")
    assert (
        br_p.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    # Deleting on root refreshes to RURAL (unknown parish).
    sim_parish.get_holder("county_fips").delete_arrays(YEAR)
    assert (
        sim_parish.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "RURAL"
    )

    # P1 #7: Deleting annual unemployment_compensation clears total_unemployment_compensation & LTSS gross on root & branch.
    sim_uc = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "unemployment_compensation": {YEAR: 39_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_250.0)
    br_uc = sim_uc.get_branch("uc_del_br")
    br_uc.set_input("unemployment_compensation", YEAR, [48_000.0])
    assert float(
        br_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    br_uc.get_holder("unemployment_compensation").delete_arrays(
        YEAR, branch_name="uc_del_br"
    )
    assert float(
        br_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_250.0)
    sim_uc.get_holder("unemployment_compensation").delete_arrays(YEAR)
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(0.0)


def test_batch10_round8_regressions():
    """Verify Batch 10 Round-8 fixes: per-person MD countable-income axis markers (P1-A), O(1) epoch invalidation preserving parent caches (P1-B & P2-A), and income-gate multi-point float32 axis residual precision."""
    YEAR = "2026"
    PERIOD = "2026-07"

    # P1-A: Axis on index 0 targeting medicaid_ltss_countable_income must NOT suppress person 1's MD bank-interest deduction.
    sim_md_ax = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_050.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_850.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p0"]},
                "m1": {"members": ["p1"]},
            },
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "MD"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "MD"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_countable_income",
                        "index": 0,
                        "count": 2,
                        "min": 2_000.0,
                        "max": 3_000.0,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # COMAR 10.09.24.10D(6) (July PNA = $109): person 1 (indices 1, 3) has gross $3,050 minus $100 MD bank interest = $2,950 countable;
    # available income $2,950 - $109 PNA = $2,841 <= $2,850 care cost -> ELIGIBLE! Without per-person axis marker, bank interest would be suppressed -> $3,050 - $109 = $2,941 > $2,850 (False).
    elig_md = sim_md_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    assert bool(elig_md[1]) and bool(elig_md[3])
    # Verify person 1's explicit marker stayed False while person 0's is True.
    mk_md = sim_md_ax.calculate(
        "medicaid_ltss_countable_income_explicit_marker", PERIOD
    )
    assert list(mk_md.astype(bool)) == [True, False, True, False]

    # P1-B & P2-A: Child-branch mutation invalidates child branch WITHOUT wiping parent branch's cached values.
    sim_parent = Simulation(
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
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22071"},
                }
            },
        }
    )
    assert (
        sim_parent.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "URBAN"
    )
    br_child = sim_parent.get_branch("child_only_inv")
    br_child.set_input("county_fips", YEAR, ["22003"])
    # Parent's cached array on "default" must still be present (not wiped by child mutation).
    par_h = sim_parent.get_holder("la_medicaid_ltss_parish_region")
    assert par_h.get_array(PERIOD, branch_name="default") is not None
    assert (
        br_child.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )
    # Deleting child override restores inherited URBAN on child while parent remains intact.
    br_child.get_holder("county_fips").delete_arrays(YEAR, branch_name="child_only_inv")
    assert (
        br_child.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    assert par_h.get_array(PERIOD, branch_name="default") is not None

    # P1-B: Full-system branch delete_arrays sweep (as in marginal_tax_rate) stays O(1) per hook call on plain & LTSS households.
    sim_plain_mtr = Simulation(
        situation={
            "people": {"a": {"age": {YEAR: 35}, "employment_income": {YEAR: 50_000}}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "LA"}}},
        }
    )
    br_plain = sim_plain_mtr.get_branch("mtr_sweep_plain")
    in_vars_p = set(getattr(br_plain, "input_variables", []))
    for vn in list(br_plain.tax_benefit_system.variables)[:200]:
        if vn not in in_vars_p:
            br_plain.delete_arrays(vn)
    assert getattr(sim_plain_mtr, "_ltss_derived_cache_epoch", 0) == 0

    # P2-A: Multi-point float32 axis on income-gate gross income preserves exact cents above $131,072.
    sim_inc_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 149_871.02 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "count": 3,
                        "min": 150_000.01,
                        "max": 150_000.03,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # COMAR 10.09.24.07K(1) + .10D(6): July $20 general + $109 PNA; care cost = $149,871.02 -> break-even gross = $149,871.02 + $20 + $109 = $150,000.02.
    # Axis points: [$150,000.01 (True), $150,000.02 (True), $150,000.03 (False)].
    assert list(
        sim_inc_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, False]


def test_batch10_round9_regressions():
    """Batch 10 Round-9 regressions: child.delete_arrays preserves parent caches/epoch,
    clone() does not share invalidation state, MD mixed sparse+direct & $0 direct countable
    income under reform, MD reformed $2,000 aggregate ignores unused individual residual,
    WV acute hospital inpatient excludes projected care, VA reported gross + sparse override
    precedence, Holder._set(..., derived=True) epoch tracking, and descending 50-point axis."""
    # P1 #1: Public child.delete_arrays() does NOT evict live parent LTSS cache or bump parent epoch.
    sim_par = Simulation(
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
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    assert (
        sim_par.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )
    par_h = sim_par.get_holder("la_medicaid_ltss_parish_region")
    par_epoch_before = getattr(sim_par, "_input_epoch", 0)
    ch_del = sim_par.get_branch("public_delete_child")
    ch_del.set_input("county_fips", YEAR, ["22071"])
    assert (
        ch_del.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    ch_del.delete_arrays("county_fips")
    assert par_h.get_array(PERIOD, branch_name="default") is not None
    assert getattr(sim_par, "_input_epoch", 0) == par_epoch_before
    assert (
        ch_del.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )

    # P1 #2: clone() edit must NOT suppress original simulation's subsequent upstream edit.
    sim_orig = Simulation(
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
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    assert (
        sim_orig.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )
    sim_clone = sim_orig.clone()
    sim_clone.set_input("county_fips", YEAR, ["22071"])
    assert (
        sim_clone.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    sim_orig.set_input("county_fips", YEAR, ["22071"])
    assert (
        sim_orig.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )

    # P2 #1: Holder._set(..., derived=True) (used by simulation dump restore) tracks epoch so upstream edit invalidates.
    sim_rest = Simulation(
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
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    from policyengine_core import periods as _pe_p

    rest_h = sim_rest.get_holder("la_medicaid_ltss_parish_region")
    enum_cls = rest_h.variable.possible_values
    rest_h._set(
        _pe_p.period(PERIOD),
        enum_cls.encode(np.array(["RURAL"])),
        branch_name="default",
        derived=True,
    )
    assert getattr(sim_rest, "_ltss_derived_cache_epoch", 0) > 0
    sim_rest.set_input("county_fips", YEAR, ["22071"])
    assert (
        sim_rest.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )

    # P1 #3 & P1 #5: MD mixed sparse + direct countable income (including explicit $0) under reform,
    # and VA reported gross + sparse override precedence matching Batch 9.
    from policyengine_us.model_api import MONTH, Person, Reform, Variable

    class _MdVarReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_reported_gross_unearned_income", period)
                        + 600.0
                    )

            self.update_variable(medicaid_ltss_countable_income)

    sim_md_mix = Simulation(
        reform=_MdVarReform,
        situation={
            "people": {
                "p_reformed": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_200.0},
                },
                "p_direct_high": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                },
                "p_direct_zero": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p_reformed"]},
                "m1": {"members": ["p_direct_high"]},
                "m2": {"members": ["p_direct_zero"]},
            },
            "households": {
                "h0": {
                    "members": ["p_reformed", "p_direct_high", "p_direct_zero"],
                    "state_code": {YEAR: "MD"},
                }
            },
        },
    )
    # p_reformed uses reformed countable income $2,600 (differs from $2,000 gross; $2,600 - $109 = $2,491 > $2,200 -> False);
    # p_direct_high uses explicit $4,000 (> $2,500 -> False, NOT gross $2,000);
    # p_direct_zero uses explicit $0 (<= $2,500 -> True, NOT gross $4,000).
    assert list(
        sim_md_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, True]

    sim_va_ov = Simulation(
        situation={
            "people": {
                "p_other": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p_va": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p_other"]},
                "m1": {"members": ["p_va"]},
            },
            "households": {
                "h0": {
                    "members": ["p_other", "p_va"],
                    "state_code": {YEAR: "VA"},
                    "county_fips": {YEAR: "51001"},
                }
            },
        }
    )
    # VA July 2026 Group I MNIL = $421.94; reported gross $4,000 - $20 - $2,600 = $1,380 > $421.94 -> False
    # (sparse countable_income override does not replace reported gross when gross is supplied).
    assert not bool(sim_va_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # P1 #4: MD reformed aggregate countable_resources ($2,000) ignores unused individual resource residual ($2,000.00003)
    # in BOTH pathway AND csra_resource_eligible.
    class _MdAggResReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return np.full(person.count, 2_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_resources)

    sim_md_res = Simulation(
        reform=_MdAggResReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 2_000.00003
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_res.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_md_res.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # P2 #2: Descending 50-point float32 axis on MD $2,952.22 care boundary preserves float64 cent precision.
    sim_desc_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_932.22 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "count": 50,
                        "min": 3_061.47,
                        "max": 3_060.98,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # Descending grid from 3061.47 down to 3060.98 in -0.01 steps; break-even is 2932.22 + 20 + 109 = 3061.22 (index 25).
    # Indices 0..24 (> 3061.22) must be False; indices 25..49 (<= 3061.22) must be True.
    desc_elig = list(
        sim_desc_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    )
    assert desc_elig == [False] * 25 + [True] * 25


def test_batch10_round10_regressions():
    """Verify Batch 10 Round-10 Core-integration fixes (unchanged perturbation branch keeping sparse countable income & post-build cost_of_care markers, deleting MD countable income clearing explicit marker, MD represented community spouse float64 residual alignment, Core branch snapshot & no-op write cache preservation, 501-point descending float32 axis residual, and non-LA zero parish CSV lookup)."""
    from unittest.mock import patch

    from policyengine_us.variables.household.marginal_tax_rate_helpers import (
        create_perturbed_branch,
    )

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: Unchanged perturbation branch keeps sparse medicaid_ltss_countable_income override.
    sim_p1a = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert bool(sim_p1a.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    br_p1a = create_perturbed_branch(sim_p1a, YEAR, "unchanged_ci", {})
    assert bool(br_p1a.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #1b: Post-construction set_input on cost_of_care registers its explicit marker so unchanged branch passes.
    sim_p1b = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    sim_p1b.set_input("medicaid_ltss_cost_of_care", PERIOD, [4_000.0])
    assert bool(sim_p1b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    br_p1b = create_perturbed_branch(sim_p1b, YEAR, "unchanged_coc", {})
    assert bool(br_p1b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: Deleting MD countable_income clears its explicit marker so bank-interest exclusion applies.
    sim_p2 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 50.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_850.0},
                    "medicaid_ltss_countable_income": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert not bool(sim_p2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_p2.delete_arrays("medicaid_ltss_countable_income", PERIOD)
    assert bool(sim_p2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #1: Parent mutation preserves child branch snapshot; parent epoch increments once;
    # no-op write preserves computed cache.
    sim_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 1_000.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22071"},
                }
            },
        }
    )
    assert (
        sim_br.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    ch_snap = sim_br.get_branch("snap")
    ch_snap.set_input("county_fips", YEAR, ["22071"])
    ch_snap.set_input("employment_income", YEAR, [1_000.0])
    assert (
        ch_snap.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    ch_ep_before = getattr(ch_snap, "_ltss_derived_cache_epoch", 0)
    par_ep_before = getattr(sim_br, "_ltss_derived_cache_epoch", 0)
    sim_br.set_input("county_fips", YEAR, ["22003"])
    assert getattr(ch_snap, "_ltss_derived_cache_epoch", 0) == ch_ep_before
    # Recomputing a single derived variable on parent increments parent's epoch by exactly 1.
    assert (
        sim_br.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )
    assert getattr(sim_br, "_ltss_derived_cache_epoch", 0) == par_ep_before + 1
    # Parent mutation does not wipe ch_snap's own cached la_medicaid_ltss_parish_region array,
    # and a no-op numeric write on ch_snap (same employment_income) preserves its cache.
    ch_h = ch_snap.get_holder("la_medicaid_ltss_parish_region")
    assert PERIOD in [str(p) for p in ch_h.get_known_periods(branch_name="snap")]
    ch_snap.set_input("employment_income", YEAR, [1_000.0])
    assert PERIOD in [str(p) for p in ch_h.get_known_periods(branch_name="snap")]

    # R11 P1 #7: 501-point descending np.float32 axes (both income & resource) preserve exact float64 boundaries.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as _us_sys_r11

    sim_501 = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_952.22 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "count": 501,
                        "min": np.float32(1_051_649.875),
                        "max": np.float32(959.8399),
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    elig_501 = sim_501.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    assert bool(elig_501[-2]) and bool(elig_501[-1])

    sim_501_res = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_resources",
                        "count": 501,
                        "min": np.float32(1_238_037.0),
                        "max": np.float32(23.963928),
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    res_elig_501 = sim_501_res.calculate(
        "medicaid_ltss_csra_resource_eligible", PERIOD
    ).astype(bool)
    assert bool(res_elig_501[-2]) and bool(res_elig_501[-1])

    # P2 #3: Non-LA (MD/WV) populations never invoke Louisiana county FIPS CSV lookup.
    with patch(
        "policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.la_medicaid_ltss_parish_region.load_county_fips_dataset",
        side_effect=AssertionError("Non-LA screen must not load LA parish FIPS CSV"),
    ):
        sim_non_la = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_reported_gross_unearned_income": {
                            PERIOD: 3_500.0
                        },
                        "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {
                    "h": {
                        "members": ["p"],
                        "state_code": {YEAR: "MD"},
                        "county_fips": {YEAR: "24005"},
                    }
                },
            }
        )
        assert bool(sim_non_la.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #1: Public delete_arrays("medicaid_ltss_countable_income") without period clears override & marker.
    sim_del_all = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_countable_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_850.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert not bool(
        sim_del_all.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_del_all.delete_arrays("medicaid_ltss_countable_income")
    assert bool(sim_del_all.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #2 + Batch 9 R20 precedence: Explicit companion override ($2,500)
    # takes precedence over a repeated source write ($3,000); once cleared via
    # -1 or delete_arrays, repeating the identical source write ($3,000) still
    # bypasses is_noop_write and invalidates cache.
    sim_ov_rew = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_450.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    sim_ov_rew.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    sim_ov_rew.set_input("medicaid_ltss_countable_income_override", PERIOD, [2_500.0])
    assert bool(sim_ov_rew.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_ov_rew.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    assert bool(sim_ov_rew.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_ov_rew.set_input("medicaid_ltss_countable_income_override", PERIOD, [-1.0])
    sim_ov_rew.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    assert not bool(sim_ov_rew.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #3, #4, #5: 2-arg countable_income reform with mixed direct/formula rows,
    # consistent pathway + cap routing in LA/WV/MD, and WI gross-income isolation.
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class _TwoArgCiReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 3_200.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    for st_r in ("LA", "WV", "MD"):
        sim_r4 = Simulation(
            reform=_TwoArgCiReform,
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_reported_gross_unearned_income": {
                            PERIOD: 2_000.0
                        },
                        "medicaid_ltss_cost_of_care": {PERIOD: 4_000.0},
                    },
                    "b": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                        "medicaid_ltss_cost_of_care": {PERIOD: 4_000.0},
                    },
                },
                "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
                "households": {
                    "h1": {"members": ["a"], "state_code": {YEAR: st_r}},
                    "h2": {"members": ["b"], "state_code": {YEAR: st_r}},
                },
            },
        )
        assert (
            sim_r4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
                0
            ]
            == "INSTITUTIONAL_MEDICALLY_NEEDY"
        )
        assert bool(sim_r4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    class _WiIsoCiReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 1_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_wi_iso = Simulation(
        reform=_WiIsoCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        },
    )
    assert not bool(sim_wi_iso.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #6: Reformed MD community spouse resource formula does not inherit stale residual.
    class _MdSpResReform(Reform):
        def apply(self):
            class medicaid_ltss_community_spouse_countable_resources(Variable):
                def formula(person, period):
                    return np.full(person.count, 150_001.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_community_spouse_countable_resources)

    sim_sp_ref = Simulation(
        reform=_MdSpResReform,
        situation={
            "people": {
                "app": {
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
                        PERIOD: 300_002.0
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                },
                "sp": {
                    "age": {YEAR: 73},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 150_000.07
                    },
                },
            },
            "marital_units": {"m": {"members": ["app", "sp"]}},
            "households": {"h": {"members": ["app", "sp"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert bool(sim_sp_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    # Exact $2,000.00 CN boundary: reformed spouse $150,001 - CSRA $150,001 leaves $2,000.00
    # -> SPECIAL_INCOME (restoring stale +$0.07 spouse residual would push to $2,000.07 MN).
    assert (
        sim_sp_ref.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )

    # R11 P1 #8: WV reported_gross_unearned_income $300,000.00 vs $300,000.01 less $297,018 excluded.
    sim_wv_rep = Simulation(
        situation={
            "people": {
                "pass_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 300_000.00
                    },
                    "medicaid_ltss_excluded_non_income": {PERIOD: 297_018.0},
                },
                "fail_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 300_000.01
                    },
                    "medicaid_ltss_excluded_non_income": {PERIOD: 297_018.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["pass_row"]},
                "m2": {"members": ["fail_row"]},
            },
            "households": {
                "h1": {"members": ["pass_row"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["fail_row"], "state_code": {YEAR: "WV"}},
            },
        }
    )
    assert list(
        sim_wv_rep.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_wv_rep.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]

    # R11 P1 #9 & #10: LA mixed-age monthly_age=0 infant + age=75 adult isolation & non-LA UTF-8 county_str bytes.
    sim_la_mix = Simulation(
        situation={
            "people": {
                "infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                },
                "adult": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["infant"]},
                "m2": {"members": ["adult"]},
            },
            "households": {
                "h1": {"members": ["infant"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["adult"], "state_code": {YEAR: "LA"}},
            },
        }
    )
    sim_la_mix.set_input(
        "county_str",
        YEAR,
        np.array(
            ["LIVINGSTON_PARISH_LA", "DOÑA_ANA_COUNTY_NM".encode("utf-8")],
            dtype=object,
        ),
    )
    assert list(
        sim_la_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    assert (
        sim_la_mix.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "URBAN"
    )

    # R11 P1 #12 & #13: MD 6-month application window irregular-income cap (June+July) & 6-month spenddown excess.
    sim_md_win = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_500.0,
                        "2026-07": 3_500.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 150.0,
                        "2026-07": 150.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_300.0,
                        "2026-07": 3_300.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert not bool(sim_md_win.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # (MD L99 D(8) non-LTSS spenddown exclusion is verified in YAML Case 95.)

    # R11 P2 #1: Core SimulationBuilder branch does not leak companion input_variables to parent or sibling.
    cb_root = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    cb_b1 = cb_root.get_branch("b1")
    cb_b2 = cb_root.get_branch("b2")
    cb_b1.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    assert "medicaid_ltss_countable_income_override" in cb_b1.input_variables
    assert "medicaid_ltss_countable_income_override" not in cb_root.input_variables
    assert "medicaid_ltss_countable_income_override" not in cb_b2.input_variables

    # R12 P1-A, P1-B, P2 #1, P2 #2: Shared Core-parity evaluator for mixed direct +
    # reformed rows across pathway, 300% cap, and MD available income.
    class _DefinedFor3ArgCiReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _is_above_70(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Age over 70 helper"

                def formula(person, period, parameters):
                    return person("age", period.this_year) > 70

            class medicaid_ltss_countable_income(Variable):
                defined_for = "_is_above_70"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_200.0, dtype=np.float32)

            if "_is_above_70" not in self.variables:
                self.add_variable(_is_above_70)
            self.update_variable(medicaid_ltss_countable_income)

    sim_df3 = Simulation(
        reform=_DefinedFor3ArgCiReform,
        situation={
            "people": {
                "a_under70": {
                    "age": {YEAR: 66},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "b_direct": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_000.0},
                },
                "c_over70_computed": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a_under70"]},
                "m2": {"members": ["b_direct"]},
                "m3": {"members": ["c_over70_computed"]},
            },
            "households": {
                "h1": {"members": ["a_under70"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b_direct"], "state_code": {YEAR: "MD"}},
                "h3": {"members": ["c_over70_computed"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_df3.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_df3.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, False]

    class _AbolishCiReform(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            ab_p = self.parameters.gov.abolitions
            if "medicaid_ltss_countable_income" in ab_p.children:
                ab_p.medicaid_ltss_countable_income.update(
                    period="year:2026:10", value=True
                )
            else:
                ab_p.add_child(
                    "medicaid_ltss_countable_income",
                    Parameter(
                        "medicaid_ltss_countable_income",
                        {"values": {"2026-01-01": True}},
                    ),
                )

    sim_ab_ci = Simulation(
        reform=_AbolishCiReform,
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
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_ab_ci.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        sim_ab_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    class _AddsCiReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_countable_income(Variable):
                adds = ["medicaid_ltss_reported_gross_unearned_income"]
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_adds_ci = Simulation(
        reform=_AddsCiReform,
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
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_adds_ci.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]
    assert list(
        sim_adds_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]

    class _IndCiMixedReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_individual_countable_income)

    for st_ind in ("LA", "WV"):
        sim_ind_mx = Simulation(
            reform=_IndCiMixedReform,
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_reported_gross_unearned_income": {
                            PERIOD: 1_000.0
                        },
                    },
                    "b": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_individual_countable_income": {PERIOD: 1_500.0},
                    },
                },
                "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
                "households": {
                    "h1": {"members": ["a"], "state_code": {YEAR: st_ind}},
                    "h2": {"members": ["b"], "state_code": {YEAR: st_ind}},
                },
            },
        )
        assert list(
            sim_ind_mx.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()
        ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]
        assert list(
            sim_ind_mx.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
                bool
            )
        ) == [False, True]

    # Tight exact $2,500.00 / $2,500.01 MD resource-axis boundary on 501-point descending float32 axis.
    sim_501_exact = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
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
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_resources",
                        "min": np.float32(1_250_000.0),
                        "max": np.float32(0.0),
                        "count": 501,
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    res_ex_arr = sim_501_exact.calculate(
        "medicaid_ltss_csra_resource_eligible", PERIOD
    ).astype(bool)
    # Index 498 == $5,000.00 (False), index 499 == exact $2,500.00 (True).
    assert (not bool(res_ex_arr[498])) and bool(res_ex_arr[499])

    # 501-point descending float32 axis landing on BOTH exact $2,500.01 (False) and $2,500.00 (True).
    sim_501_cent = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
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
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_resources",
                        "min": np.float32(2_505.00),
                        "max": np.float32(2_500.00),
                        "count": 501,
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    res_cent_arr = sim_501_cent.calculate(
        "medicaid_ltss_csra_resource_eligible", PERIOD
    ).astype(bool)
    assert (not bool(res_cent_arr[499])) and bool(res_cent_arr[500])

    # R13 P1 #1a: Mixed-row adds with household-level term evaluates cleanly via map_to.
    class _HhAddsCiReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Household

            class _hh_ltss_ci_bonus(Variable):
                value_type = float
                entity = Household
                definition_period = PE_MONTH
                label = "Household LTSS countable income bonus"

                def formula(household, period, parameters):
                    return np.full(household.count, 3_500.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                adds = ["_hh_ltss_ci_bonus"]
                formula = None

            if "_hh_ltss_ci_bonus" not in self.variables:
                self.add_variable(_hh_ltss_ci_bonus)
            self.update_variable(medicaid_ltss_countable_income)

    sim_hh_adds = Simulation(
        reform=_HhAddsCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_hh_adds.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R13 P1 #1b: All-False defined_for short-circuits before invoking formula.
    class _AllFalseDfRaisesReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _never_true_ltss(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Never true mask"

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            class medicaid_ltss_countable_income(Variable):
                defined_for = "_never_true_ltss"

                def formula(person, period, parameters):
                    raise RuntimeError("Should not run when defined_for is all False")

            if "_never_true_ltss" not in self.variables:
                self.add_variable(_never_true_ltss)
            self.update_variable(medicaid_ltss_countable_income)

    sim_af_df = Simulation(
        reform=_AllFalseDfRaisesReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_af_df.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]

    # R13 P1 #1c: Declarative adds still run after variable.end on mixed-row reform.
    class _EndAddsCiReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_countable_income(Variable):
                end = "2025-12-31"
                adds = ["medicaid_ltss_reported_gross_unearned_income"]
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_end_adds = Simulation(
        reform=_EndAddsCiReform,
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
                    "medicaid_ltss_countable_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_end_adds.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R13 P1 #2: Combined reform (individual=$3,500 + aggregate=individual+$100) with unrelated direct individual row.
    class _CombinedIndAggReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period):
                    return (
                        person("medicaid_ltss_individual_countable_income", period)
                        + 100.0
                    )

            self.update_variable(medicaid_ltss_individual_countable_income)
            self.update_variable(medicaid_ltss_countable_income)

    sim_comb_ref = Simulation(
        reform=_CombinedIndAggReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_comb_ref.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R13 P1 #3: MD reformed aggregate countable_income ($3,500) keeps consistent precedence over direct individual input ($4,000).
    class _MdAgg3500Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_md_prec = Simulation(
        reform=_MdAgg3500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_prec.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_md_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # (Static R13 MD initial-anchor and 13-month stay policy vectors live in YAML Cases 95-96.)

    # R14 P1 #2-#6: eval_reformed_sparse_var_core parity (str(period)/options=[]/add/last_month/defined_for sibling,
    # defined_for computed-only gate, native float32 adds/subtracts, input-only carryover, direct precision residual).
    class _R14SibStrOptsLastMonthReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return (
                        person(
                            "medicaid_ltss_individual_countable_income",
                            str(period),
                            options=[],
                        )
                        + 100.0
                    )

            self.update_variable(medicaid_ltss_individual_countable_income)
            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_2 = Simulation(
        reform=_R14SibStrOptsLastMonthReform,
        situation={
            "people": {
                "comp": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "dirp": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["comp"]},
                "m2": {"members": ["dirp"]},
            },
            "households": {
                "h1": {"members": ["comp"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["dirp"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_r14_2.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
    ]

    # R14 P1 #3: Direct row inside defined_for never invokes formula when all computed rows are outside defined_for.
    class _R14CompOutsideDfRaisesReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                defined_for = "is_blind"
                default_value = 0.0

                def formula(person, period, parameters):
                    raise RuntimeError(
                        "Should not run when computed rows are outside defined_for"
                    )

            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_3 = Simulation(
        reform=_R14CompOutsideDfRaisesReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_r14_3.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]

    # R14 P1 #4: adds/subtracts matches native Core float32 arithmetic regardless of unrelated direct row.
    class _R14AddsSubsF32Reform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_us.entities import Person as PE_Person

            class _r14_add_v(Variable):
                value_type = float
                entity = PE_Person
                definition_period = PE_MONTH
                label = "R14 add"

                def formula(person, period, parameters):
                    return np.full(person.count, 4_096.20, dtype=np.float32)

            class _r14_sub_v(Variable):
                value_type = float
                entity = PE_Person
                definition_period = PE_MONTH
                label = "R14 sub"

                def formula(person, period, parameters):
                    return np.full(person.count, 1_114.20, dtype=np.float32)

            for _cls in (_r14_add_v, _r14_sub_v):
                if self.get_variable(_cls.__name__) is None:
                    self.add_variable(_cls)
                else:
                    self.update_variable(_cls)

            class medicaid_ltss_countable_income(Variable):
                adds = ["_r14_add_v"]
                subtracts = ["_r14_sub_v"]
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_4 = Simulation(
        reform=_R14AddsSubsF32Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_r14_4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
    ]

    # R14 P1 #5: Mixed input-only reform preserves Core carryover from Jan into Feb.
    class _R14InputOnlyCarryReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                default_value = 100.0
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_5 = Simulation(
        reform=_R14InputOnlyCarryReform,
        situation={
            "people": {
                "a": {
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
                    "medicaid_ltss_countable_income": {"2026-01": 3_500.0},
                },
                "b": {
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
                    "medicaid_ltss_countable_income": {
                        "2026-01": 1_000.0,
                        "2026-02": 1_500.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_r14_5.calculate(
            "medicaid_ltss_financial_pathway", "2026-02"
        ).decode_to_str()
    ) == [
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
    ]

    # R14 P1 #6: Reformed aggregate path preserves direct-input precision residual above $131,072.
    class _R14AggFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_6 = Simulation(
        reform=_R14AggFormulaReform,
        situation={
            "people": {
                "md_hi": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 131_072.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 130_963.01},
                },
                "md_other": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_391.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 4_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["md_hi"]},
                "m2": {"members": ["md_other"]},
            },
            "households": {
                "h1": {"members": ["md_hi"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["md_other"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    # Row 0 tests P1 #6 ($131,072.01 - $109 = $130,963.01 <= $130,963.01 -> True);
    # Row 1 tests P1 #9 (reformed $3,500 wins over shadowed $4,000 individual without double-deducting $100 bank interest: $3,500 - $109 = $3,391 <= $3,391 -> True).
    assert list(
        sim_r14_6.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # R14 P1 #7: sim.apply_reform abolition overrides preprocessed medicaid_ltss_countable_income_override.
    sim_r14_7 = Simulation(
        situation={
            "people": {
                "la_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["la_p"]}},
            "households": {"h": {"members": ["la_p"], "state_code": {YEAR: "LA"}}},
        }
    )
    sim_r14_7.apply_reform(
        Reform.from_dict(
            {
                "gov.abolitions.medicaid_ltss_countable_income": {
                    "2026-01-01.2026-12-31": True
                }
            },
            country_id="us",
        )
    )
    assert list(
        sim_r14_7.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME"]
    assert bool(sim_r14_7.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R14 P1 #8: Identical-value set_input that flips companion explicit marker invalidates cached MD eligibility.
    sim_r14_8 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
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
                        "2026-07": True
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_500.0,
                        "2026-07": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_300.0,
                        "2026-07": 3_300.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 150.0,
                        "2026-07": 150.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_500.0,
                        "2026-07": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_300.0,
                        "2026-07": 3_300.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 150.0,
                        "2026-07": 150.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        }
    )
    assert list(
        sim_r14_8.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    sim_r14_8.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", PERIOD, [True, True]
    )
    assert list(
        sim_r14_8.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # (Static MD/LA/WV policy vectors migrated to YAML Cases 95-97.)

    # R15 P1 #12 & R14 P1 #13: Direct August care/MMMNA input on row 0 must NOT suppress
    # reformed August medicaid_ltss_cost_of_care ($3,491) or medicaid_ltss_mmmna ($3,000) on row 1.
    class _R15AugCocMmmnaReform(Reform):
        def apply(self):
            class medicaid_ltss_cost_of_care(Variable):
                def formula_2026_08_01(person, period, parameters):
                    return np.full(person.count, 3_491.0, dtype=np.float32)

            class medicaid_ltss_mmmna(Variable):
                def formula_2026_08_01(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_cost_of_care)
            self.update_variable(medicaid_ltss_mmmna)

    sim_r15_12 = Simulation(
        reform=_R15AugCocMmmnaReform,
        situation={
            "people": {
                "direct_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_400.0},
                    "medicaid_ltss_has_community_spouse": {"2026-08": True},
                    "medicaid_ltss_community_spouse_countable_income": {"2026-08": 0.0},
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        "2026-08": 3_000.0
                    },
                    "medicaid_ltss_mmmna": {"2026-08": 0.0},
                },
                "reformed_coc_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                },
                "reformed_mmmna_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 6_600.0
                    },
                    "medicaid_ltss_has_community_spouse": {"2026-08": True},
                    "medicaid_ltss_community_spouse_countable_income": {"2026-08": 0.0},
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        "2026-08": 3_000.0
                    },
                },
            },
            "marital_units": {
                "m0": {"members": ["direct_row"]},
                "m1": {"members": ["reformed_coc_row"]},
                "m2": {"members": ["reformed_mmmna_row"]},
            },
            "households": {
                "h0": {"members": ["direct_row"], "state_code": {YEAR: "MD"}},
                "h1": {"members": ["reformed_coc_row"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["reformed_mmmna_row"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r15_12.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [False, True, True]

    # R15 P1 #3: Positional [] and keyword variable_name=/period= on sparse sibling dispatch.
    class _R15SibDispatchReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_600.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    v1 = person("medicaid_ltss_individual_countable_income", period, [])
                    v2 = person(
                        variable_name="medicaid_ltss_individual_countable_income",
                        period=period,
                    )
                    return np.maximum(v1, v2)

            self.update_variable(medicaid_ltss_individual_countable_income)
            self.update_variable(medicaid_ltss_countable_income)

    sim_r15_3 = Simulation(
        reform=_R15SibDispatchReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r15_3.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R15 P1 #4: Mixed declarative scalar parameter arithmetic ($4,096.20 - $1,114.20 = $2,982.00 exact).
    class _R15ScalarParamArithReform(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            def _add_p(parameters):
                for nm, val in [
                    ("test_r15_add_p", 4_096.20),
                    ("test_r15_sub_p", 1_114.20),
                ]:
                    if nm not in parameters.gov.children:
                        parameters.gov.add_child(
                            nm, Parameter(nm, {"values": {"2026-01-01": val}})
                        )
                return parameters

            class medicaid_ltss_countable_income(Variable):
                adds = ["gov.test_r15_add_p"]
                subtracts = ["gov.test_r15_sub_p"]
                formula = None

            self.modify_parameters(_add_p)
            self.update_variable(medicaid_ltss_countable_income)

    sim_r15_4 = Simulation(
        reform=_R15ScalarParamArithReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r15_4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R15 P1 #5: Input-only carryover preserves B's Dec $3,500 into Feb when Jan has A's input and Feb has none.
    class _R15InputOnlyCarryReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                default_value = 100.0
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_r15_5 = Simulation(
        reform=_R15InputOnlyCarryReform,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2026-01": 1_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2025-12": 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "LA", YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {"2025": "LA", YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r15_5.calculate(
            "medicaid_ltss_financial_pathway", "2026-02"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]

    # R15 P1 #6: Structural neutralize_variable clears stored companion override.
    class _R15NeutralizeCiReform(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_countable_income")

    sim_r15_6 = Simulation(
        reform=_R15NeutralizeCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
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
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r15_6.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R15 P2 #1 + R16 P2 #1: Scalar set_input on a 2-person sim consistently raises
    # Core's length error both before and after calculation (independent of call order).
    sim_r15_p21 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_300.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        }
    )
    with pytest.raises(ValueError):
        sim_r15_p21.set_input("medicaid_ltss_cost_of_care", PERIOD, 3_300.0)
    assert list(
        sim_r15_p21.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    with pytest.raises(ValueError):
        sim_r15_p21.set_input("medicaid_ltss_cost_of_care", PERIOD, 3_300.0)

    # R16 P1 #2: Input-only carryover applies Core uprating ($2,000 Dec -> $4,000 Feb when index doubles -> MN, not SPECIAL_INCOME).
    class _InputOnlyUprateCiR16(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter, ParameterNode
            from policyengine_us.model_api import MONTH, USD, Person

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                label = "Uprated input-only countable income"
                unit = USD
                definition_period = MONTH
                uprating = "gov.test_r16_double_idx"

            def _add_p(parameters):
                if "test_r16_double_idx" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "test_r16_double_idx",
                        Parameter(
                            "test_r16_double_idx",
                            {"values": {"2025-01-01": 1.0, "2026-01-01": 2.0}},
                        ),
                    )
                return parameters

            self.modify_parameters(_add_p)
            self.replace_variable(medicaid_ltss_countable_income)

    sim_r16_2 = Simulation(
        reform=_InputOnlyUprateCiR16,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2026-01": 1_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2025-12": 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "LA", YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {"2025": "LA", YEAR: "LA"}},
            },
        },
    )
    assert (
        sim_r16_2.calculate(
            "medicaid_ltss_financial_pathway", "2026-02"
        ).decode_to_str()[1]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )

    # R16 P1 #3 & P2 #2: Reformed MD cost_of_care calling person("medicaid_ltss_mmmna", period, options=np.array([])) + 491
    # in a mixed batch preserves row 1's reformed $3,000 MMMNA -> $3,491 care -> True.
    class _MdCocFromMmmnaR16(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class medicaid_ltss_cost_of_care(Variable):
                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_mmmna", period, options=np.array([]))
                        + 491.0
                    )

            self.update_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r16_3 = Simulation(
        reform=_MdCocFromMmmnaR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_mmmna": {PERIOD: 2_900.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert bool(sim_r16_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R16 P1 #4: Structurally neutralizing md_medicaid_ltss_d2f_medical_expenses zeros
    # its precision residual too ($262,144.01 -> $0, leaving $3,139.01 - $20 - $109 = $3,010.01 > $3,010.00 -> False).
    class _NeutMdD2fR16(Reform):
        def apply(self):
            self.neutralize_variable("md_medicaid_ltss_d2f_medical_expenses")

    sim_r16_4 = Simulation(
        reform=_NeutMdD2fR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_139.01},
                    "md_medicaid_ltss_d2f_medical_expenses": {PERIOD: 262_144.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_010.00},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(sim_r16_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R16 P1 #5: Structurally neutralizing medicaid_ltss_countable_income ignores stored
    # companion override in RI too (both rows with $3,500 gross & $3,000 care pass MN).
    sim_r16_5 = Simulation(
        reform=_R15NeutralizeCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_countable_income_override": {PERIOD: 2_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert list(
        sim_r16_5.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_r16_5.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # R17 P1 #1: Input-only uprating reform carries over & uprates even when
    # auto_carry_over_input_variables=False and source period precedes the index's
    # earliest instant (Dec $2,000 -> Jan idx 1 / Feb idx 2 -> $4,000 -> LA MN).
    class _InputOnlyUprateR17(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter
            from policyengine_us.model_api import MONTH, USD, Person, Variable

            self.auto_carry_over_input_variables = False
            if "r17_test_idx" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r17_test_idx",
                    Parameter(
                        name="gov.r17_test_idx",
                        data={"values": {"2026-01-01": 1.0, "2026-02-01": 2.0}},
                    ),
                )

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                label = "Medicaid LTSS countable income"
                definition_period = MONTH
                unit = USD
                uprating = "gov.r17_test_idx"

            self.replace_variable(medicaid_ltss_countable_income)

    sim_r17_1 = Simulation(
        reform=_InputOnlyUprateR17,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2025-12": 2_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2026-02": 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "LA", YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {"2025": "LA", YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r17_1.calculate(
            "medicaid_ltss_financial_pathway", "2026-02"
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R17 P1 #2 & #3: Mixed MD MMMNA via options=[ADD], membership-only options
    # container, intermediate custom variable, and bracketed parameter in adds.
    class _MemOnlyOptsR17:
        def __contains__(self, item):
            return False

    class _MdMixedIntermediateR17(Reform):
        def apply(self):
            from policyengine_core.parameters import (
                ParameterScaleBracket,
                ParameterScale,
            )
            from policyengine_us.model_api import ADD, MONTH, Person, USD, Variable

            if "r17_cost_scale" not in self.parameters.gov.children:
                scale = ParameterScale(
                    name="gov.r17_cost_scale",
                    file_path=None,
                    data={
                        "brackets": [
                            {
                                "threshold": {"2026-01-01": 0},
                                "amount": {"2026-01-01": 491.0},
                            }
                        ]
                    },
                )
                self.parameters.gov.add_child("r17_cost_scale", scale)

            class medicaid_ltss_mmmna(Variable):
                def formula(person, period, parameters):
                    return 3_000.0

            class r17_mid_mmmna(Variable):
                value_type = float
                entity = Person
                label = "R17 intermediate MMMNA"
                definition_period = MONTH
                unit = USD

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period, options=[ADD]) + (
                        0.0
                        * person(
                            "medicaid_ltss_mmmna", period, options=_MemOnlyOptsR17()
                        )
                    )

            class medicaid_ltss_cost_of_care(Variable):
                adds = ["r17_mid_mmmna", "gov.r17_cost_scale[0].amount"]
                formula = None

            self.update_variable(medicaid_ltss_mmmna)
            if "r17_mid_mmmna" not in self.variables:
                self.add_variable(r17_mid_mmmna)
            else:
                self.replace_variable(r17_mid_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r17_2 = Simulation(
        reform=_MdMixedIntermediateR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_mmmna": {PERIOD: 2_500.0},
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
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert bool(sim_r17_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R17 P1 #4: Live RI neutralization via sim.apply_reform ignores retained direct marker.
    sim_r17_4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    sim_r17_4.set_input("medicaid_ltss_countable_income", PERIOD, [3_500.0, 3_500.0])
    sim_r17_4.apply_reform(_R15NeutralizeCiReform)
    assert list(
        sim_r17_4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_r17_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # R17 P1 #5: Live MD cost-of-care neutralization drops precision residual ($0.01).
    class _NeutCocR17(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_cost_of_care")

    sim_r17_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 129.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 262_144.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    sim_r17_5.apply_reform(_NeutCocR17)
    assert not bool(sim_r17_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R18 P1 #1: Uprating-only reform on medicaid_ltss_cost_of_care with automatic
    # carryover disabled must still uprate July $2,000 -> August $4,000 in MD
    # ($3,600 gross - $109 PNA = $3,491 <= $4,000 -> True).
    from policyengine_us.model_api import MONTH, Person, Variable

    class _UpratingOnlyCocR18(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            if "r18_coc_idx" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r18_coc_idx",
                    Parameter(
                        "gov.r18_coc_idx",
                        data={
                            "values": {
                                "2026-07-01": 1.0,
                                "2026-08-01": 2.0,
                            }
                        },
                    ),
                )

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0
                uprating = "gov.r18_coc_idx"

            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_1 = Simulation(
        reform=_UpratingOnlyCocR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-07": 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    sim_r18_1.tax_benefit_system.auto_carry_over_input_variables = False
    assert bool(sim_r18_1.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])

    # R18 P1 #2a & #2b: Multi-month ADD spanning reform start on MMMNA and on a
    # custom monthly intermediate preserves computed rows ([3500, 4000] / [5500, 6000]).
    from policyengine_core import periods as pe_p18
    from policyengine_core.model_api import ADD as ADD_R18

    class _MultiMonthAddR18(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula_2026_02(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class r18_inter_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R18 intermediate MMMNA"
                default_value = 0

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period) + 1_000.0

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    p2m = pe_p18.Period(("month", pe_p18.instant("2026-01-01"), 2))
                    return person("medicaid_ltss_mmmna", p2m, options=[ADD_R18])

            self.update_variable(medicaid_ltss_mmmna)
            if "r18_inter_mmmna" not in self.variables:
                self.add_variable(r18_inter_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_2a = Simulation(
        reform=_MultiMonthAddR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 1_000.0, "2026-02": 2_500.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-02": 3_600.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 1_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-02": 4_106.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r18_2a.calculate("is_medicaid_ltss_income_eligible", "2026-02").astype(bool)
    ) == [True, True]

    class _MultiMonthInterAddR18(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula_2026_02(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class r18_inter_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R18 intermediate MMMNA"
                default_value = 0

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period) + 1_000.0

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    p2m = pe_p18.Period(("month", pe_p18.instant("2026-01-01"), 2))
                    return person("r18_inter_mmmna", p2m, options=[ADD_R18])

            self.update_variable(medicaid_ltss_mmmna)
            if "r18_inter_mmmna" not in self.variables:
                self.add_variable(r18_inter_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_2b = Simulation(
        reform=_MultiMonthInterAddR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 1_000.0, "2026-02": 2_500.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-02": 5_606.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 1_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-02": 6_106.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r18_2b.calculate("is_medicaid_ltss_income_eligible", "2026-02").astype(bool)
    ) == [True, True]

    # R18 P1 #3a & #3b: Recursive intermediate respects defined_for mask (all-false
    # mask -> $0 intermediate -> $491 care -> False for $3,491 available income) AND
    # preserves bool dtype so ~person("r18_flag", period) never raises TypeError.
    class _InterDefinedForAndBoolR18(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class r18_all_false_flag(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R18 all-false flag"
                default_value = False

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            class r18_masked_inter(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R18 masked intermediate"
                defined_for = "r18_all_false_flag"
                default_value = 0

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    flag_ok = ~person("r18_all_false_flag", period)
                    return np.where(flag_ok, 491.0, 0.0) + person(
                        "r18_masked_inter", period
                    )

            self.update_variable(medicaid_ltss_mmmna)
            if "r18_all_false_flag" not in self.variables:
                self.add_variable(r18_all_false_flag)
            if "r18_masked_inter" not in self.variables:
                self.add_variable(r18_masked_inter)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_3 = Simulation(
        reform=_InterDefinedForAndBoolR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_mmmna": {PERIOD: 2_900.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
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
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r18_3.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]

    # R18 P2 #4: Daily ADD request (2026-01-15) for monthly MMMNA raises ValueError
    # through the sparse proxy, matching native Core.
    class _DailyAddR18(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return person(
                        "medicaid_ltss_mmmna", "2026-01-15", options=[ADD_R18]
                    )

            self.update_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_4 = Simulation(
        reform=_DailyAddR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 2_900.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_600.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_600.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    with pytest.raises(ValueError):
        sim_r18_4.calculate("is_medicaid_ltss_income_eligible", "2026-01")


def test_batch10_round19_regressions():
    """Verify all 3 Batch 10 Round-19 ADD proxy fixes (2 P1 + 1 P2)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import ADD, USD, Person

    YEAR = "2026"

    class _AddEdgeCasesR19(Reform):
        def apply(self):
            class r19_flag(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R19 bool flag"

                def formula(person, period, parameters):
                    return np.full(person.count, True, dtype=bool)

            class r19_step(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R19 monthly step"

                def formula(person, period, parameters):
                    return np.full(
                        person.count, float(period.start.month * 100), dtype=np.float32
                    )

            class r19_const(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R19 const 100"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            if "r19_flag" not in self.variables:
                self.add_variable(r19_flag)
            if "r19_step" not in self.variables:
                self.add_variable(r19_step)
            if "r19_const" not in self.variables:
                self.add_variable(r19_const)

            class medicaid_ltss_cost_of_care(Variable):
                def formula(person, period, parameters):
                    # bool ADD over Jan-Feb -> 2; mid-month start month:2026-01-15:2 -> 100+200 = 300;
                    # integer year 2026 -> 12 * 100 = 1200; single-month mid-month bool ADD
                    # month:2026-01-15:1 -> int64(1) normalized to 2026-01; plain annual read of
                    # monthly flow without options -> 12 * 100 = 1200.
                    # Total = 2*1000 + 300 + 1200 + 1*100 + 1200 = 4800.
                    b_sum = person("r19_flag", "month:2026-01:2", options=[ADD])
                    b_one = person("r19_flag", "month:2026-01-15:1", options=[ADD])
                    assert b_one.dtype != bool
                    mid_sum = person("r19_step", "month:2026-01-15:2", options=[ADD])
                    yr_sum = person("r19_const", 2026, options=[ADD])
                    plain_yr = person("r19_const", 2026)
                    return (
                        b_sum * 1_000.0 + mid_sum + yr_sum + b_one * 100.0 + plain_yr
                    ).astype(np.float32)

            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r19 = Simulation(
        reform=_AddEdgeCasesR19,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_cost_of_care": {"2026-01": 100.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 4_800.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 4_800.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    # Row b gets cost_of_care = 2*1000 + 300 + 1200 + 100 + 1200 = 4800 (>= 4800 - 101 PNA = 4699 -> True),
    # whereas plain annual undercount (100) gives 3700 (False).
    assert list(
        sim_r19.calculate("is_medicaid_ltss_income_eligible", "2026-01").astype(bool)
    ) == [False, True]
    from policyengine_core import periods
    from policyengine_us.tools.ltss_mn_inputs import eval_reformed_sparse_var_core

    coc_res = eval_reformed_sparse_var_core(
        sim_r19.populations["person"],
        periods.period("2026-01"),
        sim_r19.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r19.branch_name,
    )
    assert float(coc_res[1]) == pytest.approx(4_800.0, abs=0.01)

    # Round-21 regressions: plain annual read of a monthly STOCK returns the final month ($100, not $1,200),
    # and single-period YEAR/DAY ADD on custom helpers preserves computed rows ([100, 100]).
    from policyengine_core.periods import DAY, YEAR as YEAR_UNIT
    from policyengine_core.variables import QuantityType

    class _R21StockAndSingleAddReform(Reform):
        def apply(self):
            class r21_monthly_stock(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "R21 monthly stock"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            class r21_yearly_helper(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "R21 yearly helper"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", f"{period.start.year}-01")

            class r21_daily_helper(Variable):
                value_type = float
                entity = Person
                definition_period = DAY
                unit = USD
                label = "R21 daily helper"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", f"{period.start.year}-01")

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R21 MMMNA 100"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R21 cost of care"

                def formula(person, period, parameters):
                    stock_ann = person("r21_monthly_stock", period.this_year)
                    yr_add = person(
                        "r21_yearly_helper", period.this_year, options=[ADD]
                    )
                    day_add = person("r21_daily_helper", "2026-01-01", options=[ADD])
                    return stock_ann + yr_add + day_add

            if "r21_monthly_stock" not in self.variables:
                self.add_variable(r21_monthly_stock)
            if "r21_yearly_helper" not in self.variables:
                self.add_variable(r21_yearly_helper)
            if "r21_daily_helper" not in self.variables:
                self.add_variable(r21_daily_helper)
            self.update_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r21 = Simulation(
        reform=_R21StockAndSingleAddReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 100.0},
                    "medicaid_ltss_cost_of_care": {"2026-01": 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    coc_r21 = eval_reformed_sparse_var_core(
        sim_r21.populations["person"],
        periods.period("2026-01"),
        sim_r21.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r21.branch_name,
    )
    # Row b gets stock_ann (100, NOT 1200) + yr_add (100) + day_add (100) = 300!
    assert float(coc_r21[1]) == pytest.approx(300.0, abs=0.01)

    # R22 P1 #2 & #3: Rolling single-year ADD ("year:2026-07:1") must evaluate the
    # canonical January-start year ($100, not $700), AND plain annual reads of a
    # monthly stock/flow abolished in Jan and restored in Feb must return $0.
    class _R22RollingAndAbolReform(Reform):
        def apply(self):
            class r22_date_sensitive_year(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "R22 date-sensitive year helper"

                def formula(person, period, parameters):
                    return np.full(
                        person.count, float(period.start.month * 100), dtype=np.float32
                    )

            class r22_abol_stock(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "R22 abolished-in-Jan monthly stock"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            class r22_abol_flow(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.FLOW
                unit = USD
                label = "R22 abolished-in-Jan monthly flow"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R22 cost of care"

                def formula(person, period, parameters):
                    roll_yr = person(
                        "r22_date_sensitive_year", "year:2026-07:1", options=[ADD]
                    )
                    abol_s = person("r22_abol_stock", "2026")
                    abol_f = person("r22_abol_flow", "2026")
                    return roll_yr + abol_s + abol_f

            if "r22_date_sensitive_year" not in self.variables:
                self.add_variable(r22_date_sensitive_year)
            if "r22_abol_stock" not in self.variables:
                self.add_variable(r22_abol_stock)
            if "r22_abol_flow" not in self.variables:
                self.add_variable(r22_abol_flow)
            self.update_variable(medicaid_ltss_cost_of_care)

            def _add_r22_abol(params):
                from policyengine_core.parameters import Parameter

                for nm in ("r22_abol_stock", "r22_abol_flow"):
                    if nm not in params.gov.abolitions.children:
                        params.gov.abolitions.add_child(
                            nm,
                            Parameter(
                                nm,
                                data={
                                    "values": {
                                        "0000-01-01": False,
                                        "2026-01-01": True,
                                        "2026-02-01": False,
                                    }
                                },
                            ),
                        )
                return params

            self.modify_parameters(_add_r22_abol)

    sim_r22 = Simulation(
        reform=_R22RollingAndAbolReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_cost_of_care": {"2026-01": 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    coc_r22 = eval_reformed_sparse_var_core(
        sim_r22.populations["person"],
        periods.period("2026-01"),
        sim_r22.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r22.branch_name,
    )
    # Row b gets roll_yr (100 from canonical Jan start, NOT 700) + abol_s (0) + abol_f (0) = 100!
    assert float(coc_r22[1]) == pytest.approx(100.0, abs=0.01)


def test_batch10_round24_regressions():
    """Verify all 5 Batch 10 Round-23 P1 fixes:
    1. MD overlapping excluded bank interest is never deducted twice (current + prior 6-month cap usage).
    2. MD medically needy eligibility applies COMAR 10.09.24.07K ABD disregards ($20 general, $65 + IRWE + 1/2 earned, BWE).
    3. Plain rolling-year reads keep their start date ($700) while ADD canonicalizes ($100).
    4. Multi-year and multi-day ADD preserve computed rows in mixed sparse inputs.
    5. Enum-valued reform helpers preserve Core EnumArray encoding and equality comparisons.
    """
    from policyengine_core import periods
    from policyengine_core.enums import Enum
    from policyengine_core.periods import DAY, MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import ADD, USD, Person
    from policyengine_us.tools.ltss_mn_inputs import eval_reformed_sparse_var_core

    YEAR, PERIOD = "2026", "2026-07"

    # P1 #3, #4, #5: Plain rolling-year ($700), multi-year ADD ($200), multi-day ADD ($20), Enum helpers.
    class _R24YN(Enum):
        NO = "No"
        YES = "Yes"

    class _R24ProxyReform(Reform):
        def apply(self):
            class r24_date_yr(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "R24 date-sensitive year helper"

                def formula(person, period, parameters):
                    return np.full(
                        person.count, float(period.start.month * 100), dtype=np.float32
                    )

            class r24_day_helper(Variable):
                value_type = float
                entity = Person
                definition_period = DAY
                unit = USD
                label = "R24 daily helper reading sparse sibling"

                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_mmmna", period.first_month) * 0.0
                    ) + 10.0

            class r24_enum_str(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                label = "R24 enum string helper"

                def formula(person, period, parameters):
                    return "YES"

            class r24_enum_arr(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                label = "R24 enum array helper"

                def formula(person, period, parameters):
                    return _R24YN.encode(np.full(person.count, "YES"))

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R24 cost of care"

                def formula(person, period, parameters):
                    plain_roll = person("r24_date_yr", "year:2026-07:1")  # 700
                    add_roll = person(
                        "r24_date_yr", "year:2026-07:1", options=[ADD]
                    )  # 100
                    multi_yr = person(
                        "r24_date_yr", "year:2026-01:2", options=[ADD]
                    )  # 200
                    multi_day = person(
                        "r24_day_helper", "day:2026-07-01:2", options=[ADD]
                    )  # 20
                    e1 = (person("r24_enum_str", period) == _R24YN.YES).astype(
                        np.float32
                    ) * 5.0
                    e2 = (person("r24_enum_arr", period) == _R24YN.YES).astype(
                        np.float32
                    ) * 3.0
                    return plain_roll + add_roll + multi_yr + multi_day + e1 + e2

            for cls in (r24_date_yr, r24_day_helper, r24_enum_str, r24_enum_arr):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r24 = Simulation(
        reform=_R24ProxyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                    "medicaid_ltss_mmmna": {PERIOD: 3_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    coc_r24 = eval_reformed_sparse_var_core(
        sim_r24.populations["person"],
        periods.period(PERIOD),
        sim_r24.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r24.branch_name,
    )
    assert [float(x) for x in coc_r24] == pytest.approx([50.0, 1_028.0], abs=0.01)

    # R25 P1 #9: Enum defined_for masking happens BEFORE encoding so unenabled None rows
    # mask to default NO instead of raising ValueError.
    class _R25DefForEnumReform(Reform):
        def apply(self):
            class r25_enabled(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R25 enabled"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 80

            class r25_enum_none(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                defined_for = "r25_enabled"
                label = "R25 enum returning None on disabled rows"

                def formula(person, period, parameters):
                    en = person("r25_enabled", period)
                    return np.where(en, _R24YN.YES, None)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R25 cost of care"

                def formula(person, period, parameters):
                    return (person("r25_enum_none", period) == _R24YN.YES).astype(
                        np.float32
                    ) * 3_000.0

            for cls in (r25_enabled, r25_enum_none):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r25_df = Simulation(
        reform=_R25DefForEnumReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                },
                "b": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r25_df.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]

    # R25 P2 #1 & #2: Plain multi-year stock/flow reads ("year:2026-07:2") without ADD
    # AND one-month enum ADD (options=[ADD]) preserve sparse carried values.
    from policyengine_core.variables import QuantityType

    class _R25MultiYearAndEnumAdd(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "Input-only stock MMMNA R25"

            class r25_enum_mo(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                label = "R25 monthly enum helper"

                def formula(person, period, parameters):
                    return np.where(
                        person("medicaid_ltss_mmmna", period) > 0,
                        _R24YN.YES,
                        _R24YN.NO,
                    )

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R25 multi-year stock + 1-mo enum ADD"

                def formula(person, period, parameters):
                    st_2yr = person("medicaid_ltss_mmmna", "year:2026-07:2")
                    e_add = (
                        person("r25_enum_mo", period, options=[ADD]) == _R24YN.YES
                    ).astype(np.float32) * 100.0
                    return st_2yr + e_add

            self.replace_variable(medicaid_ltss_mmmna)
            if "r25_enum_mo" not in self.variables:
                self.add_variable(r25_enum_mo)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r25_my = Simulation(
        reform=_R25MultiYearAndEnumAdd,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2028-06": 400.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {PERIOD: 123.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    sim_r25_my.tax_benefit_system.auto_carry_over_input_variables = True
    coc_r25_my = eval_reformed_sparse_var_core(
        sim_r25_my.populations["person"],
        periods.period(PERIOD),
        sim_r25_my.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r25_my.branch_name,
    )
    assert [float(x) for x in coc_r25_my] == pytest.approx([50.0, 223.0], abs=0.01)

    # R26 P1 #3 (MD reform equal to gross does NOT double-subtract $20),
    # P1 #11 (enum defined_for with numeric indices [-99, YES.index] -> [NO, YES]),
    # P2 #2 (plain 2-year start-date abolition -> 0),
    # P2 #3 (unchanged helper & annual flow plain/DIVIDE preserve $123 sparse carry),
    # P2 #4 (numeric reform returning None yields default 432, not NaN).
    class _R26MdCiReform3000(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_r26_md_ci = Simulation(
        reform=_R26MdCiReform3000,
        situation={
            "people": {
                "eq_gross": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                },
                "diff_gross": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["eq_gross"]},
                "m2": {"members": ["diff_gross"]},
            },
            "households": {
                "h1": {"members": ["eq_gross"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["diff_gross"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r26_md_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]

    from policyengine_core.periods import YEAR as PE_YEAR
    from policyengine_us.model_api import DIVIDE

    class _R26ProxySuite(Reform):
        def apply(self):
            class r26_enum_num_idx(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                defined_for = "is_ssi_aged_blind_disabled"
                label = "R26 enum returning numeric indices"

                def formula(person, period, parameters):
                    return np.array([-99, _R24YN.YES.index], dtype=np.int64)

            class r26_none_helper(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 432.0
                label = "R26 helper returning None"

                def formula(person, period, parameters):
                    return None

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "Input-only stock MMMNA R26"

            class r26_annual_flow_helper(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                quantity_type = QuantityType.FLOW
                unit = USD
                label = "R26 annual flow helper"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period) * 12.0

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R26 proxy comprehensive probe"

                def formula(person, period, parameters):
                    e_ok = (person("r26_enum_num_idx", period) == _R24YN.YES).astype(
                        np.float32
                    ) * 100.0
                    n_def = person("r26_none_helper", period)
                    af_plain = person("r26_annual_flow_helper", period)
                    af_div = person("r26_annual_flow_helper", period, options=[DIVIDE])
                    return e_ok + n_def + af_plain + af_div

            self.replace_variable(medicaid_ltss_mmmna)
            for v_cls in (r26_enum_num_idx, r26_none_helper, r26_annual_flow_helper):
                if v_cls.__name__ not in self.variables:
                    self.add_variable(v_cls)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r26_px = Simulation(
        reform=_R26ProxySuite,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_mmmna": {"2026-12": 400.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_mmmna": {PERIOD: 123.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    sim_r26_px.tax_benefit_system.auto_carry_over_input_variables = True
    coc_r26_px = eval_reformed_sparse_var_core(
        sim_r26_px.populations["person"],
        periods.period(PERIOD),
        sim_r26_px.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r26_px.branch_name,
    )
    # Row 0 direct 50; Row 1 = 100 (enum YES) + 432 (None default) + 123 (plain) + 123 (DIVIDE) = 778
    assert [float(x) for x in coc_r26_px] == pytest.approx([50.0, 778.0], abs=0.01)

    # P2 #2 + P2 #3 (unchanged helper & 2-year start-date abolition)
    class _R26Abolish2Yr(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "Input-only stock MMMNA R26 abol"

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R26 2yr abolition"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", "year:2026-07:2")

            self.replace_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)
            self.modify_parameters(
                lambda p: (
                    p.gov.abolitions.medicaid_ltss_mmmna.update(
                        period="2026-07", value=True
                    )
                    or p
                )
            )

    sim_r26_ab = Simulation(
        reform=_R26Abolish2Yr,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2028-06": 400.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {PERIOD: 123.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    sim_r26_ab.tax_benefit_system.auto_carry_over_input_variables = True
    coc_r26_ab = eval_reformed_sparse_var_core(
        sim_r26_ab.populations["person"],
        periods.period(PERIOD),
        sim_r26_ab.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r26_ab.branch_name,
    )
    assert [float(x) for x in coc_r26_ab] == pytest.approx([50.0, 0.0], abs=0.01)

    # R27 P1 #1, #2, #3, #5, #6, #7 & P2 #1: Targeted regressions for Batch 10 R26 findings.
    # P1 #1: Countable-income reform $3,000 alongside $3,200 gross pension governs LA/WV spenddown & avoids MD double-deduction.
    class _R27Ci3000(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Fixed $3,000 CI R27"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_countable_income)

    sim_r27_ci = Simulation(
        reform=_R27Ci3000,
        situation={
            "people": {
                "la_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "la_medicaid_ltss_parish_region": {PERIOD: "URBAN"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
                },
                "wv_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                },
                "md_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_850.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["la_p"]},
                "m2": {"members": ["wv_p"]},
                "m3": {"members": ["md_p"]},
            },
            "households": {
                "h1": {"members": ["la_p"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["wv_p"], "state_code": {YEAR: "WV"}},
                "h3": {"members": ["md_p"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r27_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, False]

    # P1 #2, #3, #5, #6, #7: Prior June aid does not suppress July MD gift; MD countable bank interest excluded;
    # explicit monthly_age=22 retains July 2 attainment SEIE; LA/WV/MD monthly_age & peer ABD isolation; WV Census no double irregular.
    sim_r27_mix = Simulation(
        situation={
            "people": {
                "md_jun_aid": {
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
                    "medicaid_ltss_state_local_needs_based_assistance": {
                        "2026-06": 100.0
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        PERIOD: 100.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
                },
                "md_bank_cnt": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 100.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 100.0
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
                },
                "la_age64_m65": {
                    "age": {YEAR: 64},
                    "monthly_age": {PERIOD: 65},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "la_age65_m64": {
                    "age": {YEAR: 65},
                    "monthly_age": {PERIOD: 64},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "wv_75_unset_abd": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["md_jun_aid"]},
                "m2": {"members": ["md_bank_cnt"]},
                "m3": {"members": ["la_age64_m65"]},
                "m4": {"members": ["la_age65_m64"]},
                "m5": {"members": ["wv_75_unset_abd"]},
            },
            "households": {
                "h1": {
                    "members": ["md_jun_aid", "md_bank_cnt"],
                    "state_code": {YEAR: "MD"},
                },
                "h2": {
                    "members": ["la_age64_m65", "la_age65_m64"],
                    "state_code": {YEAR: "LA"},
                },
                "h3": {"members": ["wv_75_unset_abd"], "state_code": {YEAR: "WV"}},
            },
        }
    )
    assert list(
        sim_r27_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, True, False, True]
    del sim_r27_ci, sim_r27_mix

    # Round-28/29 P1 #1a, #1b & #2:
    # (a) MD countable-income reform adding non-zero reported dividends ($300)
    #     must NOT be classified as a passthrough ($3,300 - $109 = $3,191 > $2,850 -> FAIL).
    # (b) MD aggregate identity wrapping a reformed individual_countable_income ($3,300)
    #     must NOT be classified as a passthrough ($3,191 > $2,880 -> FAIL).
    # (c) MD countable-income reform adding $0.01 to $3,000 must NOT be swallowed by
    #     default np.allclose rtol ($3,000.01 - $109 = $2,891.01 > $2,891.00 -> FAIL).
    # (d) MD pure countable-income identity reform must STILL apply COMAR .07F(4)
    #     seasonal projection ($72k * 0.5 / 6 + $3k -> $5,838.50 available > $4,000 -> FAIL).
    class _MdAddDivReformR28(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD CI adding reported dividends"

                def formula(person, period, parameters):
                    return person(
                        "medicaid_ltss_individual_countable_income", period
                    ) + np.maximum(
                        person("medicaid_ltss_reported_dividend_income", period), 0.0
                    )

            self.replace_variable(medicaid_ltss_countable_income)

    class _MdWrapIndReformR29(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD reformed individual CI $3,300"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_300.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD aggregate identity wrapping reformed individual CI"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_individual_countable_income", period)

            self.replace_variable(medicaid_ltss_individual_countable_income)
            self.replace_variable(medicaid_ltss_countable_income)

    _ONE_CENT_R30 = np.float32(0.01)

    class _MdAddOneCentReformR29(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD CI + $0.01 (no numeric co_consts)"

                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_individual_countable_income", period)
                        + _ONE_CENT_R30
                    )

            self.replace_variable(medicaid_ltss_countable_income)

    class _MdPureIdentityReformR29(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD pure CI identity passthrough"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_individual_countable_income", period)

            self.replace_variable(medicaid_ltss_countable_income)

    _r29_md_base_sit = {
        "people": {
            "p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                "medicaid_ltss_reported_dividend_income": {PERIOD: 300.0},
                # $2,900 care cleanly distinguishes baseline PASS ($2,571 <= $2,900)
                # from reformed FAIL ($3,300 - $109 = $3,191 > $2,900).
                "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
    }
    sim_r30_md_div_base = Simulation(situation=_r29_md_base_sit)
    assert bool(
        sim_r30_md_div_base.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_r28_md_div = Simulation(reform=_MdAddDivReformR28, situation=_r29_md_base_sit)
    assert not bool(
        sim_r28_md_div.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_r29_md_wrap = Simulation(
        reform=_MdWrapIndReformR29,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(
        sim_r29_md_wrap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_r29_md_cent = Simulation(
        reform=_MdAddOneCentReformR29,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_891.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(
        sim_r29_md_cent.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    # Round-30 P1 #1: MD pure identity reform on ordinary cent amount ($3,000.11)
    # must match cent-recovered individual income and preserve BOTH seasonal
    # projection (FAIL at $4,000 care) AND ABD disregards (PASS at $2,880 care).
    sim_r29_md_seas = Simulation(
        reform=_MdPureIdentityReformR29,
        situation={
            "people": {
                "p_seas": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income": {
                        YEAR: 72_000.0
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.11},
                    "medicaid_ltss_cost_of_care": {PERIOD: 4_000.0},
                },
                "p_abd": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.11},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_seas"]},
                "m2": {"members": ["p_abd"]},
            },
            "households": {
                "h1": {"members": ["p_seas"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_abd"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r29_md_seas.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [False, True]
    del (
        sim_r30_md_div_base,
        sim_r28_md_div,
        sim_r29_md_wrap,
        sim_r29_md_cent,
        sim_r29_md_seas,
    )

    # Round-29/30 P2 #1, #2 & #4:
    # (a) Computed cross-entity household defined_for masks via .members(...),
    #     direct household("person_var", period) aggregation, declarative adds,
    #     and YEAR-scoped Household formula checking period.start.month == 1
    #     all preserve sparse inputs ([42.0, 42.0]).
    # (b) Nested Dec -> unchanged baseline Nov helper -> unchanged baseline Oct
    #     dated parameter-backed adds exercises raw tbs.parameters values_list scan.
    from policyengine_core.parameters import Parameter
    from policyengine_us.model_api import Household
    from policyengine_us.system import system as _base_sys_r30

    class _CrossEntComputedAndNestedAddsR29(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Formula-free MMMNA R29"
                default_value = 0

            class hh_flag_computed_r29(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH computed mask from carried MMMNA R29"
                default_value = False

                def formula(household, period, parameters):
                    return household.any(
                        household.members("medicaid_ltss_mmmna", period) > 0
                    )

            class hh_flag_direct_r30(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH direct aggregation mask R30"
                default_value = False

                def formula(household, period, parameters):
                    return household("medicaid_ltss_mmmna", period) > 0

            class hh_adds_r30(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                unit = USD
                adds = ["medicaid_ltss_mmmna"]
                label = "HH declarative adds R30"

            class hh_year_jan_mask_r30(Variable):
                value_type = bool
                entity = Household
                definition_period = PE_YEAR
                label = "HH annual mask checking January start R30"
                default_value = False

                def formula(household, period, parameters):
                    return np.full(household.count, period.start.month == 1, dtype=bool)

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "hh_flag_computed_r29"
                label = "Computed cross-entity defined_for CI R29"

                def formula(person, period, parameters):
                    return np.full(person.count, 42.0, dtype=np.float32)

            class medicaid_ltss_individual_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "hh_flag_direct_r30"
                label = "Direct HH agg defined_for R30"

                def formula(person, period, parameters):
                    return np.full(person.count, 42.0, dtype=np.float32)

            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "hh_adds_r30"
                label = "Declarative HH adds defined_for R30"

                def formula(person, period, parameters):
                    return np.full(person.count, 42.0, dtype=np.float32)

            class medicaid_ltss_gross_earned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "hh_year_jan_mask_r30"
                label = "Annual HH mask defined_for R30"

                def formula(person, period, parameters):
                    return np.full(person.count, 42.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_mmmna)
            for _nv in (
                hh_flag_computed_r29,
                hh_flag_direct_r30,
                hh_adds_r30,
                hh_year_jan_mask_r30,
            ):
                if _nv.__name__ not in self.variables:
                    self.add_variable(_nv)
            self.replace_variable(medicaid_ltss_countable_income)
            self.replace_variable(medicaid_ltss_individual_countable_income)
            self.replace_variable(medicaid_ltss_gross_unearned_income)
            self.replace_variable(medicaid_ltss_gross_earned_income)

    sim_r29_ce = Simulation(
        reform=_CrossEntComputedAndNestedAddsR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2026-06": 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2026-07": 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    p_ent_r29 = sim_r29_ce.populations["person"]
    for _v_ce, _p_ce in (
        ("medicaid_ltss_countable_income", PERIOD),
        ("medicaid_ltss_individual_countable_income", PERIOD),
        ("medicaid_ltss_gross_unearned_income", PERIOD),
        ("medicaid_ltss_gross_earned_income", "2026-08"),
    ):
        ce_out = eval_reformed_sparse_var_core(
            p_ent_r29,
            periods.period(_p_ce),
            sim_r29_ce.tax_benefit_system.parameters,
            _v_ce,
            nonnegative=False,
        )
        assert list(ce_out) == pytest.approx([42.0, 42.0], abs=0.01)

    class _NestedDatedAddsR29(Reform):
        def apply(self):
            if "r29_dated_adds" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r29_dated_adds",
                    Parameter(
                        "gov.r29_dated_adds",
                        data={
                            "values": {
                                "2026-10-01": ["medicaid_ltss_mmmna"],
                                "2026-11-01": [],
                            }
                        },
                    ),
                )

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Formula-free MMMNA nested R29"
                default_value = 0

            class oct_dated_adds_r29(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.r29_dated_adds"
                label = "Oct dated adds R29"

            class nov_helper_r29(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Nov helper reading Oct dated adds R29"

                def formula(person, period, parameters):
                    return person("oct_dated_adds_r29", period.offset(-1, "month"))

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Dec CI reading Nov helper R29"

                def formula(person, period, parameters):
                    return person("nov_helper_r29", period.offset(-1, "month"))

            self.replace_variable(medicaid_ltss_mmmna)
            if "oct_dated_adds_r29" not in self.variables:
                self.add_variable(oct_dated_adds_r29)
            if "nov_helper_r29" not in self.variables:
                self.add_variable(nov_helper_r29)
            self.replace_variable(medicaid_ltss_countable_income)

    sim_r29_nested = Simulation(
        reform=_NestedDatedAddsR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2026-10": 77.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2026-09": 42.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    # Register unchanged baseline helpers so _is_reformed_in_tbs returns False
    # on oct_dated_adds_r29 & nov_helper_r29 and exercises raw values_list scan.
    _base_sys_r30.variables["oct_dated_adds_r29"] = (
        sim_r29_nested.tax_benefit_system.variables["oct_dated_adds_r29"]
    )
    _base_sys_r30.variables["nov_helper_r29"] = (
        sim_r29_nested.tax_benefit_system.variables["nov_helper_r29"]
    )
    try:
        nested_out = eval_reformed_sparse_var_core(
            sim_r29_nested.populations["person"],
            periods.period("2026-12"),
            sim_r29_nested.tax_benefit_system.parameters,
            "medicaid_ltss_countable_income",
            nonnegative=False,
        )
    finally:
        _base_sys_r30.variables.pop("oct_dated_adds_r29", None)
        _base_sys_r30.variables.pop("nov_helper_r29", None)
    assert list(nested_out) == pytest.approx([77.0, 42.0], abs=0.01)
    del sim_r29_ce, sim_r29_nested

    # --- Round-31 regressions (5 P1 + 5 code P2) ---
    # P1 #1: OK trust validity with $3,500 dated gross earnings + $4,000 explicit companion override + $3,500 QIT deposit -> invalid (True).
    sim_r31_ok = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_gross_earned_income_override": {PERIOD: 4_000.0},
                    "medicaid_ltss_earned_income_deposited_to_qit": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(
        sim_r31_ok.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
    )
    del sim_r31_ok

    # P1 #2: MD identity reform with explicit individual input ($3,300) OR companion override ($3,300) still fails at $3,000 care.
    sim_r31_md_id = Simulation(
        reform=_MdPureIdentityReformR29,
        situation={
            "people": {
                "p_dir": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 3_300.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
                "p_ov": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income_override": {
                        PERIOD: 3_300.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_dir"]},
                "m2": {"members": ["p_ov"]},
            },
            "households": {
                "h1": {"members": ["p_dir"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_ov"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r31_md_id.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    del sim_r31_md_id

    # P1 #3: Per-row MD passthrough keeps unchanged applicant PASS at $2,880 care even when a peer is increased by 1 cent.
    class _MdPeerCentReformR31(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD peer one-cent reform R31"

                def formula(person, period, parameters):
                    base = person("medicaid_ltss_individual_countable_income", period)
                    return np.where(base > 3_100.0, base + 0.01, base)

            self.replace_variable(medicaid_ltss_countable_income)

    sim_r31_peer = Simulation(
        reform=_MdPeerCentReformR31,
        situation={
            "people": {
                "p_unch": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                },
                "p_chg": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_091.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_unch"]},
                "m2": {"members": ["p_chg"]},
            },
            "households": {
                "h1": {"members": ["p_unch"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_chg"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r31_peer.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r31_peer

    # P1 #4: MD bank interest ($100) + federally countable dividends ($100) -> $100 exclusion (not $200) -> $2,771 > $2,750 FAIL.
    # P1 #5: Equivalent July keys ("2026-07" source $3k vs "month:2026-07" companion $2.5k) preserve companion $2,500 -> FAIL at $2,100 care.
    # P2 #5: Pre-2026 direct MMMNA and individual countable income ($2,500 in 2025-07) stay $2,500 (not $0).
    sim_r31_md_misc = Simulation(
        situation={
            "people": {
                "p_bank": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 100.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 100.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 100.0
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_750.0},
                },
                "p_key": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0.0},
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        PERIOD: 3_000.0
                    },
                    "medicaid_ltss_mmmna": {"2026-07": 3_000.0},
                    "medicaid_ltss_mmmna_override": {"month:2026-07": 2_500.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_800.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_100.0},
                },
                "p_pre26": {
                    "age": {"2025": 75, YEAR: 75},
                    "medicaid_ltss_mmmna": {"2025-07": 2_500.0},
                    "medicaid_ltss_individual_countable_income": {"2025-07": 2_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_bank"]},
                "m2": {"members": ["p_key"]},
                "m3": {"members": ["p_pre26"]},
            },
            "households": {
                "h1": {"members": ["p_bank"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_key"], "state_code": {YEAR: "MD"}},
                "h3": {
                    "members": ["p_pre26"],
                    "state_code": {"2025": "MD", YEAR: "MD"},
                },
            },
        }
    )
    assert not bool(
        sim_r31_md_misc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    assert not bool(
        sim_r31_md_misc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1]
    )
    assert float(
        sim_r31_md_misc.calculate("medicaid_ltss_mmmna", "2025-07")[2]
    ) == pytest.approx(2_500.0, abs=0.01)
    assert float(
        sim_r31_md_misc.calculate(
            "medicaid_ltss_individual_countable_income", "2025-07"
        )[2]
    ) == pytest.approx(2_500.0, abs=0.01)
    del sim_r31_md_misc

    # P2 #1-#4: Household proxy fixes (bool count >= 2 -> [17, 42]; scalar param in adds;
    # annual FLOW / 12 + July abolition + monthly STOCK Dec read; all-false defined_for skips formula).
    class _HhProxyFixesR31(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter
            from policyengine_core.periods import YEAR as PE_YEAR
            from policyengine_core.variables import QuantityType
            from policyengine_us.entities import Household

            class hh_flag_r31(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False
                label = "Member bool flag R31"

            class hh_bool_cnt_r31(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH bool count check R31"

                def formula(household, period, parameters):
                    return np.where(household("hh_flag_r31", period) >= 2, 42.0, 0.0)

            class hh_flow_ann_r31(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                quantity_type = QuantityType.FLOW
                label = "HH annual flow R31"

                def formula(household, period, parameters):
                    return np.full(household.count, 24.0, dtype=np.float32)

            class hh_stock_mo_r31(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                default_value = 0.0
                label = "HH monthly stock R31"

            class hh_adds_stock_param_r31(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                adds = [
                    "hh_stock_mo_r31",
                    "gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.personal_needs_allowance",
                ]
                label = "HH adds monthly stock and scalar param R31"

            class hh_never_r31(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                default_value = False
                label = "All false mask R31"

            class hh_guarded_r31(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                defined_for = "hh_never_r31"
                default_value = 5.0
                label = "All false defined_for R31"

                def formula(household, period, parameters):
                    return parameters(period).nonexistent_param_should_not_run

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "CI calling HH proxy cases R31"

                def formula(person, period, parameters):
                    return (
                        person.household("hh_bool_cnt_r31", period)
                        + person.household("hh_flow_ann_r31", period)
                        + person.household("hh_adds_stock_param_r31", period.this_year)
                        + person.household("hh_guarded_r31", period)
                    )

            for cls in (
                hh_flag_r31,
                hh_bool_cnt_r31,
                hh_flow_ann_r31,
                hh_stock_mo_r31,
                hh_adds_stock_param_r31,
                hh_never_r31,
                hh_guarded_r31,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.replace_variable(medicaid_ltss_countable_income)
            if "hh_flow_ann_r31" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "hh_flow_ann_r31",
                    Parameter(
                        "gov.abolitions.hh_flow_ann_r31",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-07-01": True,
                            }
                        },
                    ),
                )

    sim_r31_hh = Simulation(
        reform=_HhProxyFixesR31,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "hh_flag_r31": {"2026-06": True, "2026-08": True},
                },
                "b": {
                    "age": {YEAR: 75},
                    "hh_flag_r31": {"2026-06": True, "2026-08": True},
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {
                "h1": {
                    "members": ["a", "b"],
                    "state_code": {YEAR: "MD"},
                    "hh_stock_mo_r31": {"2026-01": 10.0, "2026-12": 30.0},
                }
            },
        },
    )
    # June: 42 (2 true flags) + 2 ($24/12 flow) + (30 Dec stock + 106 Jan-1 MD PNA) + 5 default = 185.
    # August: 42 + 0 (abolished Jul 1) + 136 + 5 = 183.
    out_jun = eval_reformed_sparse_var_core(
        sim_r31_hh.populations["person"],
        periods.period("2026-06"),
        sim_r31_hh.tax_benefit_system.parameters,
        "medicaid_ltss_countable_income",
        nonnegative=False,
    )
    out_aug = eval_reformed_sparse_var_core(
        sim_r31_hh.populations["person"],
        periods.period("2026-08"),
        sim_r31_hh.tax_benefit_system.parameters,
        "medicaid_ltss_countable_income",
        nonnegative=False,
    )
    assert list(out_jun) == pytest.approx([185.0, 185.0], abs=0.01)
    assert list(out_aug) == pytest.approx([183.0, 183.0], abs=0.01)
    del sim_r31_hh

    # === Batch 10 Round-32 Regressions (all 4 P1 + 3 P2 from R31) ===
    # 1. P1 #1: Null companion entries never discard valid dated direct inputs
    # (OK earnings + QIT, MMMNA, CSRA, individual countable income).
    sim_r32_null = Simulation(
        situation={
            "people": {
                "ok_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_gross_earned_income_override": {PERIOD: None},
                    "medicaid_ltss_earned_income_deposited_to_qit": {PERIOD: 3_500.0},
                    "medicaid_ltss_mmmna": {PERIOD: 3_100.0},
                    "medicaid_ltss_mmmna_override": {PERIOD: None},
                    "medicaid_ltss_csra": {PERIOD: 75_000.0},
                    "medicaid_ltss_csra_override": {PERIOD: None},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_individual_countable_income_override": {
                        PERIOD: None
                    },
                }
            },
            "marital_units": {"m": {"members": ["ok_p"]}},
            "households": {"h": {"members": ["ok_p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert float(
        sim_r32_null.calculate("medicaid_ltss_gross_earned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert bool(
        sim_r32_null.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
    )
    assert float(
        sim_r32_null.calculate("medicaid_ltss_mmmna", PERIOD)[0]
    ) == pytest.approx(3_100.0)
    assert float(
        sim_r32_null.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(75_000.0)
    assert float(
        sim_r32_null.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_500.0)
    del sim_r32_null

    # 2. P1 #2: Pure aggregate identity reform honors both forms of June individual
    # override when tracking MD's 6-month $200 irregular-income cap
    # (COMAR 10.09.24.07J(15)(a) and CMS-approved MD-09-03 item 8; .07J(26)
    # governs interest from specified accounts).
    sim_r32_md_jun = Simulation(
        reform=_MdPureIdentityReformR29,
        situation={
            "people": {
                "p_dir": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 200.0,
                        PERIOD: 200.0,
                    },
                    "medicaid_ltss_individual_countable_income": {"2026-06": 3_000.0},
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_000.0,
                        PERIOD: 2_800.0,
                    },
                },
                "p_ov": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 200.0,
                        PERIOD: 200.0,
                    },
                    "medicaid_ltss_individual_countable_income_override": {
                        "2026-06": 3_000.0
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_000.0,
                        PERIOD: 2_800.0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_dir"]},
                "m2": {"members": ["p_ov"]},
            },
            "households": {
                "h": {"members": ["p_dir", "p_ov"], "state_code": {YEAR: "MD"}}
            },
        },
    )
    assert list(
        sim_r32_md_jun.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]
    del sim_r32_md_jun

    # 3. P1 #3: MD per-row passthrough is spelling-independent (variable name via constant).
    _IND_CI_CONST_R32 = "medicaid_ltss_individual_countable_income"

    class _MdConstMixedReformR32(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    base = person(_IND_CI_CONST_R32, period)
                    age = person("age", period.this_year)
                    return np.where(age >= 80, base + 0.01, base)

            self.update_variable(medicaid_ltss_countable_income)

    sim_r32_pt = Simulation(
        reform=_MdConstMixedReformR32,
        situation={
            "people": {
                "p_keep": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        PERIOD: 200.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_840.0},
                },
                "p_mod": {
                    "age": {YEAR: 82},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        PERIOD: 200.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_840.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_keep"]},
                "m2": {"members": ["p_mod"]},
            },
            "households": {
                "h": {"members": ["p_keep", "p_mod"], "state_code": {YEAR: "MD"}}
            },
        },
    )
    assert list(
        sim_r32_pt.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r32_pt

    # 4. P1 #4: MD federally countable bank interest ($100) and federally excluded
    # dividends ($100) apply independently ($2,671 <= $2,750 PASS), while overlapping
    # federally excluded bank interest still applies once ($2,771 > $2,750 FAIL).
    sim_r32_bank = Simulation(
        situation={
            "people": {
                "p_indep": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 100.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 100.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 100.0
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "md_medicaid_ltss_excluded_bank_interest_overlapping_federal_exclusion": {
                        PERIOD: 0.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_750.0},
                },
                "p_ovl": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 100.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 0.0
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_750.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_indep"]},
                "m2": {"members": ["p_ovl"]},
            },
            "households": {
                "h": {"members": ["p_indep", "p_ovl"], "state_code": {YEAR: "MD"}}
            },
        }
    )
    assert list(
        sim_r32_bank.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r32_bank

    # 5. P2 #7: July 2025 axes preserve direct MMMNA and individual countable income.
    for v_ax25 in ("medicaid_ltss_mmmna", "medicaid_ltss_individual_countable_income"):
        sim_ax25 = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {"2025": 75},
                        "is_ssi_aged_blind_disabled": {"2025": True},
                        "medicaid_ltss_setting": {"2025-07": "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {"2025-07": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2025-07": 1
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {"2025": "MD"}}},
                "axes": [
                    [
                        {
                            "name": v_ax25,
                            "count": 2,
                            "min": 2_500.0,
                            "max": 2_600.0,
                            "period": "2025-07",
                        }
                    ]
                ],
            }
        )
        assert list(sim_ax25.calculate(v_ax25, "2025-07")) == pytest.approx(
            [2_500.0, 2_600.0]
        )
        del sim_ax25

    # 6. P2 #5 & #6: Household sparse proxy converts annual FLOW defaults ($24 -> $2)
    # on all-false defined_for masks, reads rolling-year STOCK at last contained month
    # (June $70, not Dec $30), and honors requested-year abolition ($0).
    class _HhProxyFixesR32(Reform):
        def apply(self):
            class hh_false_r32(Variable):
                label = "HH false flag R32"
                value_type = bool
                entity = Household
                definition_period = YEAR_UNIT
                default_value = False

                def formula(household, period, parameters):
                    return np.zeros(household.count, dtype=bool)

            class hh_flow_df_r32(Variable):
                label = "HH annual flow with all-false defined_for R32"
                value_type = float
                entity = Household
                definition_period = YEAR_UNIT
                quantity_type = QuantityType.FLOW
                default_value = 24.0
                defined_for = "hh_false_r32"

                def formula(household, period, parameters):
                    return np.full(household.count, 120.0, dtype=np.float32)

            class hh_stock_mo_r32(Variable):
                label = "HH monthly stock R32"
                value_type = float
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                default_value = 0.0

            class hh_stock_roll_r32(Variable):
                label = "HH rolling year stock adds R32"
                value_type = float
                entity = Household
                definition_period = YEAR_UNIT
                adds = ["hh_stock_mo_r32"]

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return person.household(
                        "hh_flow_df_r32", period
                    ) + person.household("hh_stock_roll_r32", "year:2026-07")

            for cls in (
                hh_false_r32,
                hh_flow_df_r32,
                hh_stock_mo_r32,
                hh_stock_roll_r32,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_countable_income)

    sim_r32_hh = Simulation(
        reform=_HhProxyFixesR32,
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "MD"},
                    "hh_stock_mo_r32": {"2026-12": 30.0, "2027-06": 70.0},
                }
            },
        },
    )
    out_r32_hh = eval_reformed_sparse_var_core(
        sim_r32_hh.populations["person"],
        periods.period(PERIOD),
        sim_r32_hh.tax_benefit_system.parameters,
        "medicaid_ltss_countable_income",
        nonnegative=False,
        called_vars=set(),
    )
    assert list(out_r32_hh) == pytest.approx([72.0], abs=0.01)

    # Round-33 P1 #1, P1 #2, P2 #3, P2 #4 regressions:
    # (a) Declarative MD identity reform adds=["medicaid_ltss_individual_countable_income"]
    # preserves exact cent-boundary seasonal & ABD results and June lookback at $3,000.11.
    class _MdDeclIdentityR33(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                adds = ["medicaid_ltss_individual_countable_income"]

            self.update_variable(medicaid_ltss_countable_income)

    sim_r33_decl = Simulation(
        reform=_MdDeclIdentityR33,
        situation={
            "people": {
                "p_seas": {
                    "age": {YEAR: 70},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.11},
                    "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income": {
                        YEAR: 12_000.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                },
                "p_abd": {
                    "age": {YEAR: 70},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.11},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_seas"]},
                "m2": {"members": ["p_abd"]},
            },
            "households": {
                "h1": {"members": ["p_seas"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_abd"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(sim_r33_decl.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        False,
        True,
    ]
    del sim_r33_decl

    # (b) Round-34 P1 #1, P1 #2, & P2 #1-#3 regressions:
    # (b1) LA 17.5yo admission-month parental deeming stays UNMODELED / False when an
    # unrelated person supplies a historical birth_year ({2025: 1950}).
    sim_r34_la = Simulation(
        situation={
            "people": {
                "minor": {
                    "monthly_age": {PERIOD: 17.5},
                    "is_ssi_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "la_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                },
                "other": {"birth_year": {"2025": 1950}, "age": {YEAR: 76}},
            },
            "marital_units": {
                "m1": {"members": ["minor"]},
                "m2": {"members": ["other"]},
            },
            "households": {
                "h1": {"members": ["minor"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["other"], "state_code": {YEAR: "LA"}},
            },
        }
    )
    assert (
        sim_r34_la.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        sim_r34_la.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del sim_r34_la

    # (b2) MD reformed gross unearned income returning $2,800 + medicaid_ltss_interest_income
    # retains the $100 federal interest exclusion ($2,671 <= $2,750 -> True), while a
    # $3,000 control omitting interest still fails (False).
    class _MdRefIncIntR34(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD reformed gross unearned including interest R34"

                def formula(person, period, parameters):
                    return 2_800.0 + person("medicaid_ltss_interest_income", period)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    class _MdRefNoIntR34(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD reformed gross unearned omitting interest R34"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    _md_ref_sit_r34 = {
        "people": {
            "p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_interest_income": {YEAR: 1_200.0},
                "tax_exempt_interest_income": {YEAR: 1_200.0},
                "medicaid_ltss_countable_interest_and_dividend_income": {PERIOD: 100.0},
                "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                "md_medicaid_ltss_excluded_bank_interest_overlapping_federal_exclusion": {
                    PERIOD: 0.0
                },
                "medicaid_ltss_cost_of_care": {PERIOD: 2_750.0},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
    }
    _s34_inc = Simulation(reform=_MdRefIncIntR34, situation=_md_ref_sit_r34)
    _s34_no = Simulation(reform=_MdRefNoIntR34, situation=_md_ref_sit_r34)
    assert (
        bool(_s34_inc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    )
    assert (
        bool(_s34_no.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )
    del _s34_inc, _s34_no

    # Round-35 P1 #1: LA admission-month parental deeming enforces birth_year
    # via set_input AND simulation axes identically to situation input.
    _la_r35_base = {
        "is_ssi_disabled": {YEAR: True},
        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
        "medicaid_ltss_waiver": {PERIOD: "NONE"},
        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
        "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
    }
    _s35_la_set = Simulation(
        situation={
            "people": {"p": dict(_la_r35_base)},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "LA"}}},
        }
    )
    _s35_la_set.set_input("birth_year", YEAR, [2009])
    _pw35_set = _s35_la_set.calculate("medicaid_ltss_financial_pathway", PERIOD)
    assert bool((_pw35_set == _pw35_set.possible_values.UNMODELED)[0])
    assert (
        bool(
            _s35_la_set.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[0]
        )
        is False
    )
    _s35_la_ax = Simulation(
        situation={
            "people": {"p": dict(_la_r35_base)},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "LA"}}},
            "axes": [
                [
                    {
                        "name": "birth_year",
                        "period": YEAR,
                        "min": 2009,
                        "max": 2009,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    _pw35_ax = _s35_la_ax.calculate("medicaid_ltss_financial_pathway", PERIOD)
    assert bool(np.all(_pw35_ax == _pw35_ax.possible_values.UNMODELED))
    assert list(
        _s35_la_ax.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        ).astype(bool)
    ) == [False, False]
    del _s35_la_set, _s35_la_ax

    # Round-35 P1 #2: MD federal interest exclusion is spelling-independent
    # (module-level constant) AND per-row vectorized.
    _R35_INT_VAR = "medicaid_ltss_interest_income"

    class _MdRefConstIntR35(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "MD reformed gross unearned via constant var name R35"

                def formula(person, period, parameters):
                    return 2_800.0 + person(_R35_INT_VAR, period)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    class _MdRefVecIntR35(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "MD vectorized per-row interest reform R35"

                def formula(person, period, parameters):
                    return np.where(
                        person("age", period.this_year) >= 75,
                        2_800.0 + person("medicaid_ltss_interest_income", period),
                        3_000.0,
                    )

            self.update_variable(medicaid_ltss_gross_unearned_income)

    _s35_ci = Simulation(reform=_MdRefConstIntR35, situation=_md_ref_sit_r34)
    assert (
        bool(_s35_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    )
    _s35_vi = Simulation(
        reform=_MdRefVecIntR35,
        situation={
            "people": {
                "p1": dict(_md_ref_sit_r34["people"]["p"]),
                "p2": {**_md_ref_sit_r34["people"]["p"], "age": {YEAR: 70}},
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        _s35_vi.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del _s35_ci, _s35_vi

    # Round-35 P2 #1: Sparse Household reads preserve neutralized integer FLOW
    # defaults (5, not 5/12) AND neutralized Household enums (EnumArray).
    from policyengine_core.enums import Enum as _PeEnum35

    _StateCode35 = (
        Simulation(
            situation={
                "people": {"p": {"age": {YEAR: 75}}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            }
        )
        .tax_benefit_system.variables["state_code"]
        .possible_values
    )

    class _MdNeutHhR35(Reform):
        def apply(self):
            class test_r35_hh_int_flow(Variable):
                value_type = int
                entity = Household
                definition_period = PE_YEAR
                quantity_type = QuantityType.FLOW
                default_value = 5
                label = "Test R35 HH int flow"

                def formula(household, period, parameters):
                    return 99

            class test_r35_hh_enum(Variable):
                value_type = _PeEnum35
                possible_values = _StateCode35
                entity = Household
                definition_period = PE_YEAR
                default_value = _StateCode35.CA
                label = "Test R35 HH enum"

                def formula(household, period, parameters):
                    return _StateCode35.MD

            class test_r35_hh_gate(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "Test R35 HH gate"

                def formula(household, period, parameters):
                    return (household("test_r35_hh_int_flow", period) >= 1) & (
                        household("test_r35_hh_enum", period) == _StateCode35.CA
                    )

            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                defined_for = "test_r35_hh_gate"
                label = "Test R35 MD MN expenses"

                def formula(person, period, parameters):
                    return 500.0

            for _vc in (test_r35_hh_int_flow, test_r35_hh_enum, test_r35_hh_gate):
                if _vc.__name__ not in self.variables:
                    self.add_variable(_vc)
            self.update_variable(medicaid_ltss_medically_needy_expenses)
            self.neutralize_variable("test_r35_hh_int_flow")
            self.neutralize_variable("test_r35_hh_enum")

    _s35_nh = Simulation(
        reform=_MdNeutHhR35,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_400.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                },
                "p_dir": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 100.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_400.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p"]},
                "m2": {"members": ["p_dir"]},
            },
            "households": {
                "h1": {"members": ["p"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_dir"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(_s35_nh.calculate("test_r35_hh_gate", PERIOD).astype(bool)) == [
        True,
        True,
    ]
    _r35_sp_exp = eval_reformed_sparse_var_core(
        _s35_nh.populations["person"],
        PERIOD,
        _s35_nh.tax_benefit_system.parameters,
        "medicaid_ltss_medically_needy_expenses",
        branch_name="default",
    )
    assert list(_r35_sp_exp) == pytest.approx([500.0, 100.0], abs=0.01)
    del _s35_nh

    # (b3) Declarative adds-based MD identity reform at $3,000.11 preserves June lookback.
    sim_r34_dec_jun = Simulation(
        reform=_MdDeclIdentityR33,
        situation={
            "people": {
                "p_dir": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.11,
                        PERIOD: 3_000.11,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 200.0,
                        PERIOD: 200.0,
                    },
                    "medicaid_ltss_individual_countable_income": {"2026-06": 3_000.11},
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_000.0,
                        PERIOD: 2_800.0,
                    },
                },
                "p_ov": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.11,
                        PERIOD: 3_000.11,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 200.0,
                        PERIOD: 200.0,
                    },
                    "medicaid_ltss_individual_countable_income_override": {
                        "2026-06": 3_000.11
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_000.0,
                        PERIOD: 2_800.0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_dir"]},
                "m2": {"members": ["p_ov"]},
            },
            "households": {
                "h": {"members": ["p_dir", "p_ov"], "state_code": {YEAR: "MD"}}
            },
        },
    )
    assert list(
        sim_r34_dec_jun.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ) == [True, True]
    del sim_r34_dec_jun

    # (c) Sparse Household proxy via computed Household defined_for gate preserves
    # exact float64 5/12 conversion, skips neutralized Household gate formulas, and
    # aggregates neutralized Person Boolean True defaults across members (2.0).
    from policyengine_us.model_api import TaxUnit

    class _HhCrossEntityR33(Reform):
        def apply(self):
            class _r33_hh_gate(Variable):
                label = "R33 HH gate"
                value_type = bool
                entity = Household
                definition_period = YEAR_UNIT
                default_value = False

            class _r33_hh_gate_true(Variable):
                label = "R33 HH gate true"
                value_type = bool
                entity = Household
                definition_period = YEAR_UNIT
                default_value = True

            class _r33_int_flow(Variable):
                label = "R33 annual int flow"
                value_type = int
                entity = Household
                definition_period = YEAR_UNIT
                quantity_type = QuantityType.FLOW
                defined_for = "_r33_hh_gate"
                default_value = 5

                def formula(household, period, parameters):
                    return household.filled_array(99)

            class _r33_tu_stock(Variable):
                label = "R33 TU stock"
                value_type = float
                entity = TaxUnit
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                default_value = 42.0

                def formula(tax_unit, period, parameters):
                    return tax_unit.filled_array(42.0)

            class _r33_hh_tu_adds(Variable):
                label = "R33 HH TU adds"
                value_type = float
                entity = Household
                definition_period = YEAR_UNIT
                adds = ["_r33_tu_stock"]
                defined_for = "_r33_hh_gate_true"

            class _r33_p_abol(Variable):
                label = "R33 P abolished"
                value_type = bool
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                default_value = True

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            class _r33_hh_p_adds(Variable):
                label = "R33 HH P adds"
                value_type = float
                entity = Household
                definition_period = YEAR_UNIT
                adds = ["_r33_p_abol"]
                defined_for = "_r33_hh_gate_true"

            class _r34_hh_neut_gate(Variable):
                label = "R34 neutralized HH gate"
                value_type = bool
                entity = Household
                definition_period = MONTH
                default_value = False

                def formula(household, period, parameters):
                    return np.ones(household.count, dtype=bool)

            class _r34_hh_computed_df(Variable):
                label = "R34 computed HH defined_for gate"
                value_type = bool
                entity = Household
                definition_period = MONTH

                def formula(household, period, parameters):
                    return (
                        (household("_r33_int_flow", period) >= np.float64(5 / 12))
                        & (~household("_r34_hh_neut_gate", period))
                        & (household("_r33_hh_tu_adds", period.this_year) == 42.0)
                        & (household("_r33_hh_p_adds", period.this_year) == 2.0)
                    )

            class medicaid_ltss_individual_countable_income(Variable):
                label = "R33 reformed ind CI"
                value_type = float
                entity = Person
                definition_period = MONTH
                defined_for = "_r34_hh_computed_df"

                def formula(person, period, parameters):
                    return np.full(person.count, 1_052.0, dtype=np.float32)

            for cls in (
                _r33_hh_gate,
                _r33_hh_gate_true,
                _r33_int_flow,
                _r33_tu_stock,
                _r33_hh_tu_adds,
                _r33_p_abol,
                _r33_hh_p_adds,
                _r34_hh_neut_gate,
                _r34_hh_computed_df,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.neutralize_variable("_r33_p_abol")
            self.neutralize_variable("_r34_hh_neut_gate")
            self.update_variable(medicaid_ltss_individual_countable_income)

    sim_r33_hh = Simulation(
        reform=_HhCrossEntityR33,
        situation={
            "people": {"p1": {"age": {YEAR: 70}}, "p2": {"age": {YEAR: 70}}},
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "households": {"h1": {"members": ["p1", "p2"], "state_code": {YEAR: "MD"}}},
        },
    )
    out_r33_hh = eval_reformed_sparse_var_core(
        sim_r33_hh.populations["person"],
        periods.period(PERIOD),
        sim_r33_hh.tax_benefit_system.parameters,
        "medicaid_ltss_individual_countable_income",
        nonnegative=False,
        called_vars=set(),
    )
    assert list(out_r33_hh) == pytest.approx([1_052.0, 1_052.0], abs=0.01)
    del sim_r33_hh
    del sim_r32_hh

    class _HhProxyAbolR32(Reform):
        def apply(self):
            if "hh_stock_mo_r32" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "hh_stock_mo_r32",
                    Parameter(
                        "gov.abolitions.hh_stock_mo_r32",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-01-01": True,
                                "2027-01-01": False,
                            }
                        },
                    ),
                )

    sim_r32_ab = Simulation(
        reform=(_HhProxyFixesR32, _HhProxyAbolR32),
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "MD"},
                    "hh_stock_mo_r32": {"2026-12": 30.0, "2027-06": 90.0},
                }
            },
        },
    )
    out_r32_ab = eval_reformed_sparse_var_core(
        sim_r32_ab.populations["person"],
        periods.period(PERIOD),
        sim_r32_ab.tax_benefit_system.parameters,
        "medicaid_ltss_countable_income",
        nonnegative=False,
        called_vars=set(),
    )
    assert list(out_r32_ab) == pytest.approx([2.0], abs=0.01)
    del sim_r32_ab

    # Round-36 regressions (7 P1 / 3 P2): mixed direct+reformed CSRA, LA
    # historical 2025 birth_year/bm/bd + explicit CSRA vs prior_award residual,
    # MD ordinary dividends / exact cents / missing -1 / upstream ssi_unearned
    # reform, and sparse HH computed Enum, Dec STOCK, and negative bool adds.
    class _MdCsraRefR36(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.full(person.count, 50_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_csra)

    sim_r36_csra = Simulation(
        reform=_MdCsraRefR36,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra": {PERIOD: 20_000.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 20_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 50_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r36_csra.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]
    # Round-37 P1 #2: Maryland pathway must also see the mixed reformed CSRA
    # ($50,000 -> $2,000 countable resources -> SPECIAL_INCOME).
    assert list(
        sim_r36_csra.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r36_csra

    # Round-37 P1 #1: Mixed direct + reformed CSRA must enforce defined_for.
    class _MdCsraDefinedForRefR37(Reform):
        def apply(self):
            class md_csra_gate_r37(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "MD CSRA gate R37"
                default_value = False

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                defined_for = "md_csra_gate_r37"

                def formula(person, period, parameters):
                    return np.full(person.count, 50_000.0, dtype=np.float32)

            if "md_csra_gate_r37" not in self.variables:
                self.add_variable(md_csra_gate_r37)
            self.update_variable(medicaid_ltss_csra)

    sim_r37_df_csra = Simulation(
        reform=_MdCsraDefinedForRefR37,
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
                    "medicaid_ltss_csra": {PERIOD: 20_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 20_000.0
                    },
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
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
                    "md_csra_gate_r37": {PERIOD: False},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 50_000.0
                    },
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r37_df_csra.calculate(
            "medicaid_ltss_csra_resource_eligible", PERIOD
        ).astype(bool)
    ) == [True, False]
    assert list(
        sim_r37_df_csra.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    del sim_r37_df_csra

    class _MdDivRefR36(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return (
                        2_900.0
                        + person("ordinary_dividend_income", period.this_year) / 12.0
                    )

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r36_div = Simulation(
        reform=_MdDivRefR36,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ordinary_dividend_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert bool(sim_r36_div.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_div

    class _MdCentsRefR36(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return 2_900.10 + person("medicaid_ltss_interest_income", period)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r36_cts = Simulation(
        reform=_MdCentsRefR36,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 1_201.56},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_771.10},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert bool(sim_r36_cts.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_cts

    class _MdMissRepRefR36(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    r = person("medicaid_ltss_reported_interest_income", period)
                    return np.where(r >= 0, 2_800.0 + r, 3_000.0)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r36_mr = Simulation(
        reform=_MdMissRepRefR36,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(sim_r36_mr.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_mr

    class _MdUpRefR36(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR

                def formula(person, period, parameters):
                    return np.full(person.count, 36_000.0, dtype=np.float32)

            self.update_variable(ssi_unearned_income)

    sim_r36_up = Simulation(
        reform=_MdUpRefR36,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(sim_r36_up.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_up

    # Round-37 P1 #4: Parameter-only reform to gov.ssa.ssi.income.sources.unearned
    # must activate MD interest/dividend probe so omitted interest is not deducted.
    _md_param_ref_r37 = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.unearned": {
                "2026-01-01.2026-12-31": ["pension_income"]
            }
        },
        country_id="us",
    )
    sim_r37_param = Simulation(
        reform=_md_param_ref_r37,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(
        sim_r37_param.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r37_param

    from policyengine_core.enums import Enum as _EnumR36

    class _TierEnumR36(_EnumR36):
        NONE = "None"
        HIGH = "High"

    class _SparseHhRefR36(Reform):
        def apply(self):
            class hh_enum_r36(Variable):
                value_type = _EnumR36
                possible_values = _TierEnumR36
                default_value = _TierEnumR36.NONE
                entity = Household
                definition_period = MONTH
                label = "HH enum R36"

                def formula(hh, period, parameters):
                    return np.full(hh.count, _TierEnumR36.HIGH)

            class hh_dec_stock_r36(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                label = "HH Dec stock R36"

                def formula(hh, period, parameters):
                    return np.full(hh.count, period.start.month == 12, dtype=bool)

            class hh_neg_src_r36(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH neg src R36"

                def formula(hh, period, parameters):
                    return np.full(hh.count, -1.0, dtype=np.float32)

            class hh_neg_bool_r36(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH neg bool R36"
                adds = ["hh_neg_src_r36"]

            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    ok = (
                        (person.household("hh_enum_r36", period) == _TierEnumR36.HIGH)
                        & person.household("hh_dec_stock_r36", period.this_year)
                        & person.household("hh_neg_bool_r36", period)
                    )
                    return np.where(ok, 500.0, 0.0).astype(np.float32)

            for cls in (
                hh_enum_r36,
                hh_dec_stock_r36,
                hh_neg_src_r36,
                hh_neg_bool_r36,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_medically_needy_expenses)

    sim_r36_hh = Simulation(
        reform=_SparseHhRefR36,
        situation={
            "people": {
                "p1": {"age": {YEAR: 75}},
                "p2": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 100.0},
                },
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    out_r36_hh = eval_reformed_sparse_var_core(
        sim_r36_hh.populations["person"],
        periods.period(PERIOD),
        sim_r36_hh.tax_benefit_system.parameters,
        "medicaid_ltss_medically_needy_expenses",
    )
    assert list(out_r36_hh) == pytest.approx([500.0, 100.0], abs=0.01)
    del sim_r36_hh

    # Round-37 P2 #1-#4: Sparse Household proxy (masked EnumArray, annual input
    # with set_input=None on monthly STOCK, annual read of monthly $1 FLOW == $12,
    # defined_for > 0 gate, float32 Boolean adds 0.1+0.2-0.3==False, and direct
    # person.household("medicaid_ltss_mmmna", period) projection).
    class _SparseHhRefR37(Reform):
        def apply(self):
            class hh_gate_r37(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH gate R37"
                default_value = False

            class hh_neg_gate_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH neg gate R37"
                default_value = -1.0

                def formula(hh, period, parameters):
                    return np.full(hh.count, -1.0, dtype=np.float32)

            class hh_enum_masked_r37(Variable):
                value_type = _EnumR36
                possible_values = _TierEnumR36
                default_value = _TierEnumR36.NONE
                entity = Household
                definition_period = MONTH
                defined_for = "hh_gate_r37"
                label = "HH enum masked R37"

                def formula(hh, period, parameters):
                    return np.full(hh.count, _TierEnumR36.HIGH)

            class hh_neg_df_var_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                defined_for = "hh_neg_gate_r37"
                label = "HH neg defined_for R37"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 50.0, dtype=np.float32)

            class hh_stock_no_si_r37(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                set_input = None
                label = "HH stock set_input=None R37"

                def formula(hh, period, parameters):
                    return np.full(hh.count, period.start.month == 12, dtype=bool)

            class hh_flow_mo_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.FLOW
                label = "HH monthly flow R37"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 1.0, dtype=np.float32)

            class hh_f32_a_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH f32 a"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 0.1, dtype=np.float32)

            class hh_f32_b_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH f32 b"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 0.2, dtype=np.float32)

            class hh_f32_c_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH f32 c"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 0.3, dtype=np.float32)

            class hh_f32_zero_bool_r37(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH f32 zero bool R37"
                adds = ["hh_f32_a_r37", "hh_f32_b_r37"]
                subtracts = ["hh_f32_c_r37"]

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.full(person.count, 500.0, dtype=np.float32)

            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    ok = (
                        (
                            person.household("hh_enum_masked_r37", period)
                            == _TierEnumR36.HIGH
                        )
                        & (~person.household("hh_stock_no_si_r37", period.this_year))
                        & (
                            np.abs(
                                person.household("hh_flow_mo_r37", period.this_year)
                                - 12.0
                            )
                            < 1e-4
                        )
                        & (person.household("hh_neg_df_var_r37", period) == 0.0)
                        & (~person.household("hh_f32_zero_bool_r37", period))
                    )
                    mmm = person.household("medicaid_ltss_mmmna", period)
                    return np.where(ok, mmm, 0.0).astype(np.float32)

            for cls in (
                hh_gate_r37,
                hh_neg_gate_r37,
                hh_enum_masked_r37,
                hh_neg_df_var_r37,
                hh_stock_no_si_r37,
                hh_flow_mo_r37,
                hh_f32_a_r37,
                hh_f32_b_r37,
                hh_f32_c_r37,
                hh_f32_zero_bool_r37,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_medically_needy_expenses)

    sim_r37_hh = Simulation(
        reform=_SparseHhRefR37,
        situation={
            "people": {
                "p1": {"age": {YEAR: 75}},
                "p2": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {PERIOD: 100.0},
                },
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "state_code": {YEAR: "MD"},
                    "hh_gate_r37": {PERIOD: True},
                    "hh_stock_no_si_r37": {YEAR: False},
                },
                "h2": {
                    "members": ["p2"],
                    "state_code": {YEAR: "MD"},
                    "hh_gate_r37": {PERIOD: False},
                    "hh_stock_no_si_r37": {YEAR: False},
                },
            },
        },
    )
    out_r37_hh = eval_reformed_sparse_var_core(
        sim_r37_hh.populations["person"],
        periods.period(PERIOD),
        sim_r37_hh.tax_benefit_system.parameters,
        "medicaid_ltss_medically_needy_expenses",
    )
    assert list(out_r37_hh) == pytest.approx([500.0, 0.0], abs=0.01)
    # Also verify direct person.household("medicaid_ltss_mmmna") returns [500, 100] when both gates True.
    sim_r37_hh.set_input("hh_gate_r37", PERIOD, np.array([True, True]))
    out_r37_hh2 = eval_reformed_sparse_var_core(
        sim_r37_hh.populations["person"],
        periods.period(PERIOD),
        sim_r37_hh.tax_benefit_system.parameters,
        "medicaid_ltss_medically_needy_expenses",
    )
    assert list(out_r37_hh2) == pytest.approx([500.0, 100.0], abs=0.01)
    del sim_r37_hh
