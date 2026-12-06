"""Property checks for the opt-in Medicaid LTSS financial-threshold screen.

The screen's YAML tests pin boundaries for hand-built households. These tests
check properties that must hold for every input, over a seeded random
population evaluated in one vectorized simulation, and check that the derived
limits agree with the parameters they are derived from.
"""

import numpy as np
import pytest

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
    mb.set_input(
        "medicaid_ltss_special_income_limit", PERIOD, [3_050.0, 2_982.0, 2_485.0]
    )
    assert float(
        mb.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert bool(mb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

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
                                    "amount": {"2026-01-01": 0},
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
    assert (
        sim_r16_adds.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[1]
        == "UNMODELED"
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
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.01},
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
                        f"2026-{m:02d}": 2_980.0 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    # 6 * ($3,109 - $109 PNA - $2,980 care) = $120 > $0 -> False (must NOT double-deduct $50 to -$180!).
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
                        f"2026-{m:02d}": 2_980.0 for m in range(7, 13)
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
    # Person 0: 3109 - 109 = 3000 > 2980 -> False.
    # Person 1: 3159 - 50 interest - 109 PNA = 3000 <= 3000 -> True!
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
                        f"2026-{m:02d}": 149_891.02 for m in range(7, 13)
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
    # COMAR 10.09.24.10D(6): July PNA = $109; care cost = $149,891.02 -> break-even gross = $149,891.02 + $109 = $150,000.02.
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
                        "count": 50,
                        "min": 3_061.47,
                        "max": 3_060.98,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # Descending grid from 3061.47 down to 3060.98 in -0.01 steps; break-even is 2952.22 + 109 = 3061.22 (index 25).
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

    # R11 P1 #2: Repeating source write ($3,000) after companion override was set to $2,500 invalidates cache.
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
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_300.0},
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
    # Row 1 tests P1 #9 (reformed $3,500 wins over shadowed $4,000 individual and keeps $100 bank interest -> True).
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
    # its precision residual too ($262,144.01 -> $0, leaving $3,030.01 > $3,030 -> False).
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
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_030.00},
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


def test_batch11_nc_ks_ne_invariants():
    """Verify Batch 11 (NC, KS, NE) reform hooks, parameter overrides, and float64 cent precision."""
    from policyengine_core.reforms import Reform

    YEAR = "2026"

    # 1. NE blind earned-income disregard & $4,000 resource limit respond to parameter reforms.
    ne_reform = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.financial.ne.medically_needy.blind_earned_income_disregard": {
                "2026-01-01.2100-12-31": 125.0
            },
            "gov.hhs.medicaid.eligibility.long_term_care.financial.ne.resources.individual": {
                "2026-01-01.2100-12-31": 5_000.0
            },
        },
        country_id="us",
    )
    sim_ne = Simulation(
        reform=ne_reform,
        situation={
            "people": {
                "ne_blind_ref": {
                    "age": {YEAR: 50},
                    "is_blind": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    # ($2,805 - $20 - $125) / 2 = $1,330.00 <= $1,330 ABD CN
                    "medicaid_ltss_reported_gross_earned_income": {"2026-07": 2_805.0},
                    "medicaid_ltss_countable_resources": {"2026-07": 5_000.0},
                    "medicaid_ltss_home_market_value": {"2026-07": 200_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                }
            },
            "marital_units": {"m1": {"members": ["ne_blind_ref"]}},
            "households": {
                "h1": {"members": ["ne_blind_ref"], "state_code": {YEAR: "NE"}}
            },
        },
    )
    assert bool(sim_ne.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    assert bool(sim_ne.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0])
    assert bool(
        sim_ne.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-07")[0]
    )

    # 2. KS reformed medicaid_ltss_countable_income drives both 300% SPECIAL_INCOME routing & eligibility.
    class _KsCountableReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_reported_gross_unearned_income", period)
                        - 100.0
                    )

            self.update_variable(medicaid_ltss_countable_income)

    sim_ks_ref = Simulation(
        reform=_KsCountableReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    # $3,082 - $100 reform = $2,982 -> SPECIAL_INCOME pass
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_082.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "KS"}}},
        },
    )
    assert (
        str(
            sim_ks_ref.calculate(
                "medicaid_ltss_financial_pathway", "2026-07"
            ).decode_to_str()[0]
        )
        == "SPECIAL_INCOME"
    )
    assert bool(sim_ks_ref.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # 3 (R1 P1 #8): Reformed medicaid_ltss_countable_income ($3,500) governs NC, KS, NE MN tests.
    # (Static precision, sparse room, minor, and age-64 policy vectors live in YAML Cases 91-94.)
    class _Ci3500Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_b11_ref = Simulation(
        reform=_Ci3500Reform,
        situation={
            "people": {
                k: {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                }
                for k in ("nc_p", "ks_p", "ne_p")
            },
            "marital_units": {
                "m1": {"members": ["nc_p"]},
                "m2": {"members": ["ks_p"]},
                "m3": {"members": ["ne_p"]},
            },
            "households": {
                "h1": {"members": ["nc_p"], "state_code": {YEAR: "NC"}},
                "h2": {"members": ["ks_p"], "state_code": {YEAR: "KS"}},
                "h3": {"members": ["ne_p"], "state_code": {YEAR: "NE"}},
            },
        },
    )
    assert list(
        sim_b11_ref.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False, False]

    # R4 P1 #10: Title II explicit-zero tracking across *_reported inputs and delete_arrays
    # (1) social_security_retirement_reported=0 in 2025 blocks invented COLA in NE Feb;
    # (2) deleting visible social_security_retirement cache preserves reported zero marker;
    # (3) in a mixed household, deleting row 0's social_security_retirement clears row 0's
    #     marker while keeping row 1's social_security_disability=0 marker intact.
    sim_rep_del = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "social_security_retirement_reported": {
                        "2025": 0.0,
                        YEAR: 16_440.0,
                    },
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "NE", YEAR: "NE"}}
            },
        }
    )
    assert not bool(
        sim_rep_del.calculate("is_medicaid_ltss_income_eligible", "2026-02")[0]
    )
    sim_rep_del.delete_arrays("social_security_retirement", "2025")
    assert not bool(
        sim_rep_del.calculate("is_medicaid_ltss_income_eligible", "2026-02")[0]
    )

    sim_mix_del = Simulation(
        situation={
            "people": {
                "ret_row": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "social_security_retirement_reported": {
                        "2025": 0.0,
                        YEAR: 16_440.0,
                    },
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                },
                "dis_row": {
                    "age": {"2025": 54, YEAR: 55},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "social_security_disability_reported": {
                        "2025": 0.0,
                        YEAR: 16_440.0,
                    },
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["ret_row"]},
                "m2": {"members": ["dis_row"]},
            },
            "households": {
                "h1": {
                    "members": ["ret_row"],
                    "state_code": {"2025": "NE", YEAR: "NE"},
                },
                "h2": {
                    "members": ["dis_row"],
                    "state_code": {"2025": "NE", YEAR: "NE"},
                },
            },
        }
    )
    assert list(
        sim_mix_del.calculate("is_medicaid_ltss_income_eligible", "2026-02").astype(
            bool
        )
    ) == [False, False]
    sim_mix_del.delete_arrays("social_security_retirement_reported", "2025")
    assert list(
        sim_mix_del.calculate("is_medicaid_ltss_income_eligible", "2026-02").astype(
            bool
        )
    ) == [True, False]


def test_batch12_ut_mt_nd_invariants():
    """Verify Batch 12 (UT, MT, ND) Reform parameter sensitivity and aggregate-only countable-income reform."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, USD, Person, Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1. Reform changing ND PNA parameter ($118 -> $200) and UT PNA ($45 -> $100)
    # immediately flows through institutional income eligibility without hardcoded constants.
    pna_reform = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.financial.ut.medically_needy.personal_needs_allowance": {
                "2026-01-01.2100-12-31": 100.0
            },
            "gov.hhs.medicaid.eligibility.long_term_care.financial.nd.medically_needy.personal_needs_allowance": {
                "2026-01-01.2100-12-31": 200.0
            },
        },
        country_id="us",
    )
    sit_pna = {
        "people": {
            "ut_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 7_080.0},
                "ut_medicaid_ltss_private_pay_rate": {PERIOD: 7_000.0},
            },
            "nd_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_180.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["ut_p"]}, "m2": {"members": ["nd_p"]}},
        "households": {
            "h1": {"members": ["ut_p"], "state_code": {YEAR: "UT"}},
            "h2": {"members": ["nd_p"], "state_code": {YEAR: "ND"}},
        },
    }
    sim_base = Simulation(situation=sit_pna)
    assert list(
        sim_base.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    sim_ref = Simulation(reform=pna_reform, situation=sit_pna)
    assert list(
        sim_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # 2. Aggregate-only medicaid_ltss_countable_income reform flips failing baseline MT screen.
    class _CiFixed6900B12(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $6,900 CI B12"

                def formula(person, period, parameters):
                    return np.full(person.count, 6_900.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_countable_income)

    sit_ci_mt = {
        "people": {
            "mt_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 7_500.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 6_850.0},
            }
        },
        "marital_units": {"m": {"members": ["mt_p"]}},
        "households": {"h": {"members": ["mt_p"], "state_code": {YEAR: "MT"}}},
    }
    sim_ci_base = Simulation(situation=sit_ci_mt)
    assert not bool(
        sim_ci_base.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_ci = Simulation(reform=_CiFixed6900B12, situation=sit_ci_mt)
    assert bool(sim_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 3. Cross-household ABD isolation (P1 #1): UT 75yo without explicit is_ssi_aged_blind_disabled
    # passes both alone and alongside an ND applicant with explicit annual is_ssi_aged_blind_disabled.
    sit_abd_mixed = {
        "people": {
            "ut_75": {
                "age": {YEAR: 75},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 7_045.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 7_000.0},
            },
            "nd_75": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_118.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 5_001.0},
            },
        },
        "marital_units": {"m1": {"members": ["ut_75"]}, "m2": {"members": ["nd_75"]}},
        "households": {
            "h1": {"members": ["ut_75"], "state_code": {YEAR: "UT"}},
            "h2": {"members": ["nd_75"], "state_code": {YEAR: "ND"}},
        },
    }
    sim_abd = Simulation(situation=sit_abd_mixed)
    assert list(
        sim_abd.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]


def test_batch13_ma_mn_mo_invariants():
    """Verify Batch 13 (MA, MN, MO) parameter reforms, ABD isolation, and non-carryover short-term HMA flags."""
    from policyengine_core.reforms import Reform

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1. Parameter reform on MA PNA & MO resource limit flips baseline fail -> pass.
    ref_b13 = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.financial.ma.medically_needy.personal_needs_allowance": {
                "2026-01-01.2100-12-31": 100.0
            },
            "gov.hhs.medicaid.eligibility.long_term_care.financial.mo.resources.individual": {
                "2026-07-01.2100-12-31": 7_000.0
            },
        },
        country_id="us",
    )
    sit_b13 = {
        "people": {
            "ma_p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 6_100.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 6_000.0},
            },
            "mo_p": {
                "age": {YEAR: 75},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 6_000.0},
                "medicaid_ltss_countable_resources": {PERIOD: 6_500.0},
            },
        },
        "marital_units": {"m1": {"members": ["ma_p"]}, "m2": {"members": ["mo_p"]}},
        "households": {
            "h1": {"members": ["ma_p"], "state_code": {YEAR: "MA"}},
            "h2": {"members": ["mo_p"], "state_code": {YEAR: "MO"}},
        },
    }
    sim_base = Simulation(situation=sit_b13)
    assert list(
        sim_base.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        ).astype(bool)
    ) == [False, False]
    sim_ref = Simulation(reform=ref_b13, situation=sit_b13)
    assert list(
        sim_ref.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        ).astype(bool)
    ) == [True, True]

    # 2. Countable-income variable reform governs MA, MN, and MO screens (flips $6,150 fail -> $6,000 pass).
    # (Static July->August monthly reset coverage lives in variable-named YAML `is_medicaid_ltss_income_eligible.yaml`.)
    from policyengine_core.periods import MONTH
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    class _CiFixed6000B13(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $6,000 CI B13"

                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_countable_income)

    sit_ci_b13 = {
        "people": {
            "ma_r": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 6_150.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 6_000.0},
            },
            "mn_r": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 6_150.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 6_000.0},
            },
            "mo_r": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 6_150.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 6_000.0},
            },
        },
        "marital_units": {
            "m1": {"members": ["ma_r"]},
            "m2": {"members": ["mn_r"]},
            "m3": {"members": ["mo_r"]},
        },
        "households": {
            "h1": {"members": ["ma_r"], "state_code": {YEAR: "MA"}},
            "h2": {"members": ["mn_r"], "state_code": {YEAR: "MN"}},
            "h3": {"members": ["mo_r"], "state_code": {YEAR: "MO"}},
        },
    }
    assert list(
        Simulation(situation=sit_ci_b13)
        .calculate("is_medicaid_ltss_income_eligible", PERIOD)
        .astype(bool)
    ) == [False, False, False]
    assert list(
        Simulation(reform=_CiFixed6000B13, situation=sit_ci_b13)
        .calculate("is_medicaid_ltss_income_eligible", PERIOD)
        .astype(bool)
    ) == [True, True, True]

    # 3. Runtime Simulation.set_input on sub-year SSDI must NOT displace an unrelated applicant's annual SSDI.
    sim_ssdi_set = Simulation(
        situation={
            "people": {
                "ann_ssdi": {
                    "age": {YEAR: 55},
                    "social_security_disability": {YEAR: 12_000.0},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                },
                "aug_ssdi": {
                    "age": {YEAR: 55},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ann_ssdi"]},
                "m2": {"members": ["aug_ssdi"]},
            },
            "households": {
                "h1": {"members": ["ann_ssdi", "aug_ssdi"], "state_code": {YEAR: "MO"}}
            },
        }
    )
    sim_ssdi_set.set_input("social_security_disability", "2026-08", [1_000.0, 1_000.0])
    assert list(
        sim_ssdi_set.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "UNMODELED"]
    assert list(
        sim_ssdi_set.calculate(
            "medicaid_ltss_financial_pathway", "2026-08"
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_ssdi_set.calculate("medicaid_ltss_gross_unearned_income", "2026-07")
    ) == pytest.approx([1_000.0, 0.0], abs=0.01)
    assert list(
        sim_ssdi_set.calculate("medicaid_ltss_gross_unearned_income", "2026-08")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)
    # Round-7/8 runtime check: August-only set_input does NOT leak into September,
    # and explicit single-person July $0 override zeroes July without zeroing August.
    assert list(
        sim_ssdi_set.calculate("medicaid_ltss_gross_unearned_income", "2026-09")
    ) == pytest.approx([1_000.0, 0.0], abs=0.01)
    sim_ssdi_zero = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "social_security_disability": {YEAR: 12_000.0},
                    "pension_income": {YEAR: 72_000.0},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 6_000.0,
                        "2026-08": 6_000.0,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "MO"}}},
        }
    )
    sim_ssdi_zero.set_input("social_security_disability", "2026-07", [0.0])
    assert float(
        sim_ssdi_zero.calculate("medicaid_ltss_gross_unearned_income", "2026-07")[0]
    ) == pytest.approx(6_000.0, abs=0.01)
    assert float(
        sim_ssdi_zero.calculate("medicaid_ltss_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(7_000.0, abs=0.01)
    assert (
        bool(sim_ssdi_zero.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
        is True
    )
    assert (
        bool(sim_ssdi_zero.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
        is False
    )

    # Round-8 P1 #1: Mixed set_input([0, 2000]) preserves person 0's explicit zero
    # in October while resuming $1,000 annual fallback in November.
    sim_r8_mix = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "social_security_disability": {YEAR: 12_000.0},
                    "medicaid_ltss_setting": {
                        "2026-10": "INSTITUTIONAL",
                        "2026-11": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-10": "NONE", "2026-11": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-10": 1,
                        "2026-11": 1,
                    },
                },
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "social_security_disability": {YEAR: 12_000.0},
                    "medicaid_ltss_setting": {
                        "2026-10": "INSTITUTIONAL",
                        "2026-11": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-10": "NONE", "2026-11": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-10": 1,
                        "2026-11": 1,
                    },
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "MO"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "MO"}},
            },
        }
    )
    sim_r8_mix.set_input("social_security_disability", "2026-10", [0.0, 2_000.0])
    assert list(
        sim_r8_mix.calculate("medicaid_ltss_gross_unearned_income", "2026-10")
    ) == pytest.approx([0.0, 2_000.0], abs=0.01)
    assert list(
        sim_r8_mix.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)

    # Round-8 P1 #2: Deleting October SSDI input on a clone does NOT mutate original.
    sim_r8_clone = sim_r8_mix.clone()
    sim_r8_clone.delete_arrays("social_security_disability", "2026-10")
    assert list(
        sim_r8_mix.calculate("medicaid_ltss_gross_unearned_income", "2026-10")
    ) == pytest.approx([0.0, 2_000.0], abs=0.01)
    assert list(
        sim_r8_mix.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)

    # Round-8 P1 #3: Annual SSDI resolver honors Social Security benefit reforms (+25%).
    from policyengine_core.periods import YEAR as PE_YEAR

    class _SsdiBoost25Reform(Reform):
        def apply(self):
            class social_security_disability(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = USD
                label = "Reformed SSDI +25%"
                default_value = 0

                def formula(person, period, parameters):
                    return person("social_security_disability_reported", period) * 1.25

            self.replace_variable(social_security_disability)

    sim_r8_ref = Simulation(
        reform=_SsdiBoost25Reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "social_security_disability_reported": {YEAR: 12_000.0},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MO"}}},
        },
    )
    assert float(
        sim_r8_ref.calculate("medicaid_ltss_gross_unearned_income", "2026-07")[0]
    ) == pytest.approx(1_250.0, abs=0.01)

    # Round-9 regressions (all 10 P1s + P2 #2 distinguishing MN IRWE):
    # P1 #1: January mixed SSDI override with existing $12,000 annual SSDI succeeds without Inconsistent input.
    sim_r9_jan = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "social_security_disability": {YEAR: 12_000.0},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "social_security_disability": {YEAR: 12_000.0},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MO"}},
            },
        }
    )
    sim_r9_jan.set_input("social_security_disability", "2026-01", [0.0, 2_000.0])
    assert list(
        sim_r9_jan.calculate("medicaid_ltss_gross_unearned_income", "2026-01")
    ) == pytest.approx([0.0, 2_000.0], abs=0.01)
    assert list(
        sim_r9_jan.calculate("medicaid_ltss_gross_unearned_income", "2026-02")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)

    # P1 #2: Deleting October SSDI on a clone reverts both Oct & Nov to [1000, 1000].
    sim_r9_del_clone = sim_r8_mix.clone()
    sim_r9_del_clone.delete_arrays("social_security_disability", "2026-10")
    assert list(
        sim_r9_del_clone.calculate("medicaid_ltss_gross_unearned_income", "2026-10")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)
    assert list(
        sim_r9_del_clone.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)

    # R10 P1-01: Warm root simulation January SSDI write invalidates cached January result
    # while leaving February at [1000, 1000].
    sim_r10_warm_root = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "social_security_disability": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "social_security_disability": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MN"}}},
        }
    )
    assert list(
        sim_r10_warm_root.calculate("medicaid_ltss_gross_unearned_income", "2026-01")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)
    sim_r10_warm_root.set_input("social_security_disability", "2026-01", [0.0, 2_000.0])
    assert list(
        sim_r10_warm_root.calculate("medicaid_ltss_gross_unearned_income", "2026-01")
    ) == pytest.approx([0.0, 2_000.0], abs=0.01)
    assert list(
        sim_r10_warm_root.calculate("medicaid_ltss_gross_unearned_income", "2026-02")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)

    # R10 P1-02: January-only SSDI write with no annual SSDI does not leak into February
    # and clears cleanly on January deletion; reported annual SSDI also stays isolated.
    sim_r10_jan_only = Simulation(
        situation={
            "people": {"a": {"age": {YEAR: 75}}, "b": {"age": {YEAR: 75}}},
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MN"}}},
        }
    )
    sim_r10_jan_only.set_input("social_security_disability", "2026-01", [0.0, 2_000.0])
    assert list(
        sim_r10_jan_only.calculate("medicaid_ltss_gross_unearned_income", "2026-01")
    ) == pytest.approx([0.0, 2_000.0], abs=0.01)
    assert list(
        sim_r10_jan_only.calculate("medicaid_ltss_gross_unearned_income", "2026-02")
    ) == pytest.approx([0.0, 0.0], abs=0.01)
    sim_r10_jan_only.get_holder("social_security_disability").delete_arrays("2026-01")
    assert list(
        sim_r10_jan_only.calculate("medicaid_ltss_gross_unearned_income", "2026-01")
    ) == pytest.approx([0.0, 0.0], abs=0.01)
    assert list(
        sim_r10_jan_only.calculate("medicaid_ltss_gross_unearned_income", "2026-02")
    ) == pytest.approx([0.0, 0.0], abs=0.01)

    sim_r10_rep = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "social_security_disability_reported": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "social_security_disability_reported": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MN"}}},
        }
    )
    sim_r10_rep.set_input("social_security_disability", "2026-01", [0.0, 2_000.0])
    assert list(
        sim_r10_rep.calculate("medicaid_ltss_gross_unearned_income", "2026-01")
    ) == pytest.approx([0.0, 2_000.0], abs=0.01)
    assert list(
        sim_r10_rep.calculate("medicaid_ltss_gross_unearned_income", "2026-02")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)

    # R10 P1-03: Constructor October SSDI deletes cleanly on a clone (original stays [0, 2000]),
    # while a genuine runtime year:2026-10:1 input survives deleting just "2026-10" on a clone.
    sim_r10_ctor_oct = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "social_security_disability": {YEAR: 12_000.0, "2026-10": 0.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "social_security_disability": {YEAR: 12_000.0, "2026-10": 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MN"}}},
        }
    )
    cl_ctor_oct = sim_r10_ctor_oct.clone()
    cl_ctor_oct.get_holder("social_security_disability").delete_arrays("2026-10")
    assert list(
        cl_ctor_oct.calculate("medicaid_ltss_gross_unearned_income", "2026-10")
    ) == pytest.approx([1_000.0, 1_000.0], abs=0.01)
    assert list(
        sim_r10_ctor_oct.calculate("medicaid_ltss_gross_unearned_income", "2026-10")
    ) == pytest.approx([0.0, 2_000.0], abs=0.01)

    sim_r10_gen_roll = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "social_security_disability": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "social_security_disability": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MN"}}},
        }
    )
    sim_r10_gen_roll.set_input(
        "social_security_disability", "year:2026-10:1", [24_000.0, 24_000.0]
    )
    cl_gen_roll = sim_r10_gen_roll.clone()
    cl_gen_roll.get_holder("social_security_disability").delete_arrays("2026-10")
    assert list(
        cl_gen_roll.calculate("medicaid_ltss_gross_unearned_income", "2026-10")
    ) == pytest.approx([2_000.0, 2_000.0], abs=0.01)
    assert list(
        cl_gen_roll.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([2_000.0, 2_000.0], abs=0.01)

    # R10 P1-11: MO runtime set_input verified zero individual resources passes Spouse B.
    sim_r10_mo_rt = Simulation(
        situation={
            "people": {
                "sp_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 12_600.0},
                },
                "sp_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 12_600.0},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["sp_a", "sp_b"],
                    "mo_medicaid_ltss_spouses_share_same_room": {"2026-07": True},
                }
            },
            "households": {
                "h": {"members": ["sp_a", "sp_b"], "state_code": {YEAR: "MO"}}
            },
        }
    )
    sim_r10_mo_rt.set_input(
        "medicaid_ltss_individual_countable_resources", "2026-07", [12_600.0, 0.0]
    )
    assert list(
        sim_r10_mo_rt.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-07"
        ).astype(bool)
    ) == [False, True]

    # R10 P1-16: MO historical CSMA honors a replacement medicaid_ltss_mmmna formula returning $0 -> [False, False].
    class _R10ReplaceMmmnaZero(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable as PE_Variable
            from policyengine_us.model_api import USD as PE_USD, Person as PE_Person

            class medicaid_ltss_mmmna(PE_Variable):
                value_type = float
                entity = PE_Person
                definition_period = PE_MONTH
                unit = PE_USD
                label = "Zeroed MMMNA reform"

                def formula(person, period, parameters):
                    return person.empty_array()

            self.replace_variable(medicaid_ltss_mmmna)

    sim_r10_mmmna_ref = Simulation(
        reform=_R10ReplaceMmmnaZero,
        situation={
            "people": {
                "c18": {
                    "age": {YEAR: 18},
                    "is_ssi_disabled": {YEAR: True},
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
                    "medicaid_ltss_community_spouse_countable_income": {
                        "2026-07": 0.0,
                        "2026-08": 0.0,
                    },
                    "medicaid_ltss_income_made_available_to_spouse": {
                        "2026-07": 1_000.0,
                        "2026-08": 0.0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 6_500.0,
                        "2026-08": 7_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 6_000.0,
                        "2026-08": 6_000.0,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 1_000.0,
                        "2026-08": 1_000.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["c18"]}},
            "households": {"h": {"members": ["c18"], "state_code": {YEAR: "MO"}}},
        },
    )
    assert not bool(
        sim_r10_mmmna_ref.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_r10_mmmna_ref.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )

    # P1 #10: MO historical CSMA honors medicaid_ltss_mmmna abolition in July -> Aug fails.
    class _R9AbolishMmmnaJul(Reform):
        def apply(self):
            self.modify_parameters(
                lambda p: (
                    p.gov.abolitions.medicaid_ltss_mmmna.update(
                        period="2026-07", value=True
                    )
                    or p
                )
            )

    sim_r9_mo_ab = Simulation(
        reform=_R9AbolishMmmnaJul,
        situation={
            "people": {
                "c18": {
                    "age": {YEAR: 18},
                    "is_ssi_disabled": {YEAR: True},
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
                    "medicaid_ltss_community_spouse_countable_income": {
                        "2026-07": 0.0,
                        "2026-08": 0.0,
                    },
                    "medicaid_ltss_income_made_available_to_spouse": {
                        "2026-07": 1_000.0,
                        "2026-08": 0.0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 6_500.0,
                        "2026-08": 7_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 6_000.0,
                        "2026-08": 6_000.0,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 1_000.0,
                        "2026-08": 1_000.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["c18"]}},
            "households": {"h": {"members": ["c18"], "state_code": {YEAR: "MO"}}},
        },
    )
    assert not bool(
        sim_r9_mo_ab.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_r9_mo_ab.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )
    # Round-11 Python-API regressions (P1 #2-#7 SSDI branch/constructor/reported/read-only/NaN/export/neutralization/compound-rolling & P1 #13 MO deleted resource verification):
    from policyengine_us.tools.social_security_inputs import export_source_inputs

    # P1 #2: Branch fork snapshot isolation & child deletion never reloads parent's $2,000.
    sim_r11_br = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 55},
                    "medicaid_ltss_setting": {"2026-10": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-10": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-10": 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MO"}}},
        }
    )
    sim_r11_br.set_input("social_security_disability", "2026-10", [1_000.0])
    ch_r11 = sim_r11_br.get_branch("ch_r11")
    sim_r11_br.set_input("social_security_disability", "2026-10", [2_000.0])
    assert float(
        ch_r11.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    ch_r11.get_holder("social_security_disability").delete_arrays(
        "2026-10", branch_name="ch_r11"
    )
    assert float(
        ch_r11.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(0.0, abs=0.01)

    # P1 #3: Constructor Jan-only $2,000 -> $0 in Feb, clone deletion -> $0 Jan & Feb; Oct-only -> $0 in Jan 2027 & calendar-year delete clears it.
    sim_r11_jan = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 55, "2027": 56},
                    "social_security_disability": {"2026-01": 2_000.0},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {YEAR: "MO", "2027": "MO"}}
            },
        }
    )
    assert float(
        sim_r11_jan.calculate("medicaid_ltss_gross_unearned_income", "2026-01")[0]
    ) == pytest.approx(2_000.0, abs=0.01)
    assert float(
        sim_r11_jan.calculate("medicaid_ltss_gross_unearned_income", "2026-02")[0]
    ) == pytest.approx(0.0, abs=0.01)
    cl_r11_jan = sim_r11_jan.clone()
    cl_r11_jan.get_holder("social_security_disability").delete_arrays("2026-01")
    assert float(
        cl_r11_jan.calculate("medicaid_ltss_gross_unearned_income", "2026-01")[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert float(
        cl_r11_jan.calculate("medicaid_ltss_gross_unearned_income", "2026-02")[0]
    ) == pytest.approx(0.0, abs=0.01)

    sim_r11_oct = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 55, "2027": 56},
                    "social_security_disability": {"2026-10": 2_000.0},
                    "medicaid_ltss_setting": {
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-10": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-10": 1,
                        "2027-01": 1,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {YEAR: "MO", "2027": "MO"}}
            },
        }
    )
    assert float(
        sim_r11_oct.calculate("medicaid_ltss_gross_unearned_income", "2027-01")[0]
    ) == pytest.approx(0.0, abs=0.01)
    sim_r11_oct.get_holder("social_security_disability").delete_arrays("2026")
    assert float(
        sim_r11_oct.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(0.0, abs=0.01)

    # P1 #4: Deleting public monthly SSDI leaves independent social_security_disability_reported intact.
    sim_r11_rep = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 55},
                    "social_security_disability_reported": {"year:2026-10:1": 12_000.0},
                    "medicaid_ltss_setting": {"2026-10": "INSTITUTIONAL"},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MO"}}},
        }
    )
    sim_r11_rep.get_holder("social_security_disability").delete_arrays("2026-10")
    assert float(
        sim_r11_rep.get_holder("social_security_disability_reported").get_array(
            "year:2026-10:1"
        )[0]
    ) == pytest.approx(12_000.0, abs=0.01)

    # P1 #5: Monthly SSDI write enforces NaN and make_read_only safeguards.
    with pytest.raises(ValueError):
        sim_r11_br.get_holder("social_security_disability").set_input(
            "2026-10", [float("nan")]
        )
    if hasattr(sim_r11_br, "make_read_only"):
        sim_r11_ro = sim_r11_br.clone()
        sim_r11_ro.make_read_only()
        with pytest.raises(Exception):
            sim_r11_ro.get_holder("social_security_disability").set_input(
                "2026-10", [3_000.0]
            )
        del sim_r11_ro

    # P1 #6: export_source_inputs includes runtime monthly SSDI & neutralized SSDI suppresses override.
    exp_r11 = export_source_inputs(sim_r11_br)
    assert "2026-10" in exp_r11["overrides"].get("social_security_disability", {})

    class _NeutSsdiR11(Reform):
        def apply(self):
            self.neutralize_variable("social_security_disability")

    sim_r11_neut = Simulation(
        reform=_NeutSsdiR11,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 55},
                    "is_ssi_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-10": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-10": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-10": 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MO"}}},
        },
    )
    sim_r11_neut.set_input("social_security_disability", "2026-10", [2_000.0])
    assert float(
        sim_r11_neut.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(0.0, abs=0.01)

    # P1 #13: Deleting a June individual-resource write in MO never leaves July treated as verified.
    sim_r11_mo_del = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 12_600.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 12_600.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 12_600.0},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["a", "b"],
                    "mo_medicaid_ltss_spouses_share_same_room": {"2026-07": True},
                }
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MO"}}},
        }
    )
    assert list(
        sim_r11_mo_del.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-07"
        ).astype(bool)
    ) == [False, False]
    sim_r11_mo_del.set_input(
        "medicaid_ltss_individual_countable_resources", "2026-06", [12_600.0, 0.0]
    )
    sim_r11_mo_del.get_holder(
        "medicaid_ltss_individual_countable_resources"
    ).delete_arrays("2026-06")
    assert list(
        sim_r11_mo_del.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-07"
        ).astype(bool)
    ) == [False, False]

    # Round-12 P1 #1b: Deleting a runtime Oct 2026 SSDI override restores
    # independent annual social_security_disability_reported ($12k -> $1k) in Oct & Nov.
    sim_r12_ssdi_in = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "social_security_disability_reported": {2026: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "MN"}}},
        }
    )
    sim_r12_ssdi_in.set_input("social_security_disability", "2026-10", [2_000.0])
    sim_r12_ssdi_in.get_holder("social_security_disability").delete_arrays("2026-10")
    assert float(
        sim_r12_ssdi_in.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    assert float(
        sim_r12_ssdi_in.calculate("medicaid_ltss_gross_unearned_income", "2026-11")[0]
    ) == pytest.approx(1_000.0, abs=0.01)

    # Round-12 P1 #2: Deleting year 2026 must not mask a later Oct 2026 SSDI write ($3,000).
    sim_r12_ydel = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "MN"}}},
        }
    )
    sim_r12_ydel.set_input("social_security_disability", "2026-10", [2_000.0])
    sim_r12_ydel.get_holder("social_security_disability").delete_arrays("2026")
    sim_r12_ydel.set_input("social_security_disability", "2026-10", [3_000.0])
    assert float(
        sim_r12_ydel.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(3_000.0, abs=0.01)

    # Round-12 P1 #4: Monthly SSDI replacement evaluates at monthly period ($333 / $0)
    # and does not export ignored monthly sidecar overrides.
    class _MonthlySsdiReplR12(Reform):
        def apply(self):
            class social_security_disability(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "Monthly SSDI replacement R12"

                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        333.0 if period.start.month == 10 else 0.0,
                        dtype=np.float32,
                    )

            self.update_variable(social_security_disability)

    sim_r12_mrep = Simulation(
        reform=_MonthlySsdiReplR12,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "MN"}}},
        },
    )
    sim_r12_mrep.set_input("social_security_disability", "2026-10", [2_000.0])
    assert float(
        sim_r12_mrep.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(333.0, abs=0.01)
    assert float(
        sim_r12_mrep.calculate("medicaid_ltss_gross_unearned_income", "2026-11")[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert "_ltss_ssdi_exact_inputs" not in sim_r12_mrep.to_input_dict()

    # Round-12 P1 #11: Deleted constructor individual resources & rejected NaN write never qualify.
    sim_r12_ctor_del = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 12_600.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 12_600.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 0.0},
                    "medicaid_ltss_individual_countable_resources": {"2026-06": 0.0},
                },
                "c": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_individual_countable_resources": {"2026-05": 100.0},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["a", "b"],
                    "mo_medicaid_ltss_spouses_share_same_room": {"2026-07": True},
                },
                "mc": {"members": ["c"]},
            },
            "households": {
                "h": {"members": ["a", "b"], "state_code": {YEAR: "MO"}},
                "hc": {"members": ["c"], "state_code": {YEAR: "MO"}},
            },
        }
    )
    sim_r12_ctor_del.get_holder(
        "medicaid_ltss_individual_countable_resources"
    ).delete_arrays("2026-06")
    assert list(
        sim_r12_ctor_del.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-07"
        ).astype(bool)[:2]
    ) == [False, False]

    sim_r12_nan = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 12_600.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 12_600.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 0.0},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["a", "b"],
                    "mo_medicaid_ltss_spouses_share_same_room": {"2026-07": True},
                }
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MO"}}},
        }
    )
    assert list(
        sim_r12_nan.calculate("medicaid_ltss_csra_resource_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False]
    with pytest.raises(ValueError):
        sim_r12_nan.set_input(
            "medicaid_ltss_individual_countable_resources",
            "2026-06",
            [float("nan"), 0.0],
        )
    assert list(
        sim_r12_nan.calculate("medicaid_ltss_csra_resource_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False]

    # Round-12 P2 #9: Direct monthly SSDI holder write supports Core numeric expressions.
    sim_r12_expr = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "MN"}}},
        }
    )
    sim_r12_expr.get_holder("social_security_disability").set_input(
        "2026-10", "1000 + 1000"
    )
    assert float(
        sim_r12_expr.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(2_000.0, abs=0.01)
    # Round-13 P1 #2: Public Holder must still expose year:2026-10 input & array.
    _h_r13_expr = sim_r12_expr.get_holder("social_security_disability")
    assert any(str(p) == "year:2026-10" for p in _h_r13_expr.get_input_periods())
    assert float(_h_r13_expr.get_array("year:2026-10")[0]) == pytest.approx(
        2_000.0, abs=0.01
    )

    # Round-13 P1 #1: Deleting and rewriting annual SSDI ("2026": 12k -> del -> 24k)
    # must update LTSS October unearned income to $2,000 (not stale $0).
    sim_r13_rew = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "MN"}}},
        }
    )
    sim_r13_rew.set_input("social_security_disability", "2026", [12_000.0])
    sim_r13_rew.get_holder("social_security_disability").delete_arrays("2026")
    sim_r13_rew.set_input("social_security_disability", "2026", [24_000.0])
    assert float(
        sim_r13_rew.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(2_000.0, abs=0.01)

    # Round-13 P1 #8: Older May individual resource write [0, 7000] must NOT mark
    # spouse B's omitted July inventory as verified when July itself has an input.
    sim_r13_mo_old = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 12_600.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 12_600.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_countable_resources": {"2026-07": 12_600.0},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["a", "b"],
                    "mo_medicaid_ltss_spouses_share_same_room": {"2026-07": True},
                }
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MO"}}},
        }
    )
    sim_r13_mo_old.set_input(
        "medicaid_ltss_individual_countable_resources", "2026-05", [0.0, 7_000.0]
    )
    assert list(
        sim_r13_mo_old.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-07"
        ).astype(bool)
    ) == [False, False]
    # Round-14 P1 #6: Superseded compound write month:2026-05:3 covering July
    # must ALSO NOT verify spouse B's omitted July inventory when 2026-07 exists.
    sim_r13_mo_old.set_input(
        "medicaid_ltss_individual_countable_resources",
        "month:2026-05:3",
        [0.0, 7_000.0],
    )
    assert list(
        sim_r13_mo_old.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-07"
        ).astype(bool)
    ) == [False, False]

    # Round-14 P1 #1, #2, #3:
    # (1) October SSDI write must NOT leak into 2027 (Jan/Sep/Oct 2027 == $0).
    # (2) Rejected NaN overwrite on same month preserves Holder's valid $2,000.
    # (3) Deleting January-only SSDI removes Holder's stale `2026` physical slot.
    sim_r14_ssdi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 55, 2027: 56},
                    "is_ssi_disabled": {YEAR: True, 2027: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                        "2027-09": "INSTITUTIONAL",
                        "2027-10": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-01": "NONE",
                        "2026-10": "NONE",
                        "2027-01": "NONE",
                        "2027-09": "NONE",
                        "2027-10": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-10": 1,
                        "2027-01": 1,
                        "2027-09": 1,
                        "2027-10": 1,
                    },
                }
            },
            "households": {
                "h": {"members": ["a"], "state_code": {YEAR: "MA", 2027: "MA"}}
            },
        }
    )
    sim_r14_ssdi.set_input("social_security_disability", "2026-10", [2_000.0])
    assert float(
        sim_r14_ssdi.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(2_000.0, abs=0.01)
    for _p_chk in ("2026-09", "2026-11", "2027-01", "2027-09", "2027-10"):
        assert float(
            sim_r14_ssdi.calculate("medicaid_ltss_gross_unearned_income", _p_chk)[0]
        ) == pytest.approx(0.0, abs=0.01)
    # P1 #2: rejected NaN write keeps Holder's valid `year:2026-10` entry intact.
    with pytest.raises(ValueError):
        sim_r14_ssdi.set_input("social_security_disability", "2026-10", [float("nan")])
    h_r14 = sim_r14_ssdi.get_holder("social_security_disability")
    assert float(h_r14.get_array("year:2026-10")[0]) == pytest.approx(2_000.0, abs=0.01)
    assert float(
        sim_r14_ssdi.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(2_000.0, abs=0.01)
    # P1 #3: January-only SSDI write followed by delete_arrays("2026-01") clears
    # Holder's `2026` physical slot completely.
    sim_r14_jan = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 55},
                    "is_ssi_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MA"}}},
        }
    )
    sim_r14_jan.set_input("social_security_disability", "2026-01", [2_000.0])
    h_r14_jan = sim_r14_jan.get_holder("social_security_disability")
    h_r14_jan.delete_arrays("2026-01")
    assert h_r14_jan.get_array("2026") is None
    assert float(
        sim_r14_jan.calculate("medicaid_ltss_gross_unearned_income", "2026-01")[0]
    ) == pytest.approx(0.0, abs=0.01)

    # Batch 13 R15 P1 #1 & #3: Rejected rolling-year NaN write after Oct $2k
    # must leave Nov 2026 and Oct 2027 at $0 across both gross_unearned and
    # individual_countable_income, and export/reload must not synthesize a
    # rolling-year benefit.
    from policyengine_us.tools.social_security_inputs import (
        export_source_inputs as _exp_r15,
        reload_source_inputs as _rel_r15,
    )

    sim_r15_ssdi = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2026: 70, 2027: 71},
                    "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                    "medicaid_ltss_setting": {
                        "2026-10": "INSTITUTIONAL",
                        "2026-11": "INSTITUTIONAL",
                        "2027-10": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-10": "NONE",
                        "2026-11": "NONE",
                        "2027-10": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-10": 1,
                        "2026-11": 1,
                        "2027-10": 1,
                    },
                }
            },
            "households": {
                "h": {"members": ["p"], "state_code": {2026: "MO", 2027: "MO"}}
            },
        }
    )
    sim_r15_ssdi.set_input("social_security_disability", "2026-10", [2_000.0])
    with pytest.raises(ValueError):
        sim_r15_ssdi.set_input(
            "social_security_disability", "year:2026-10", [float("nan")]
        )
    assert float(
        sim_r15_ssdi.calculate("medicaid_ltss_individual_countable_income", "2026-11")[
            0
        ]
    ) == pytest.approx(0.0, abs=0.01)
    assert float(
        sim_r15_ssdi.calculate("medicaid_ltss_individual_countable_income", "2027-10")[
            0
        ]
    ) == pytest.approx(0.0, abs=0.01)
    sim_r15_rel = _rel_r15(_exp_r15(sim_r15_ssdi))
    assert float(
        sim_r15_rel.calculate("medicaid_ltss_individual_countable_income", "2026-10")[0]
    ) == pytest.approx(2_000.0, abs=0.01)
    assert float(
        sim_r15_rel.calculate("medicaid_ltss_individual_countable_income", "2026-11")[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert float(
        sim_r15_rel.calculate("medicaid_ltss_individual_countable_income", "2027-10")[0]
    ) == pytest.approx(0.0, abs=0.01)

    # Batch 13 R15 P1 #2: One-month Oct 2026 SSDI override preserves genuine
    # 2026 annual SSDI uprating into Jan/Sep/Oct 2027 (both public & reported).
    for _r15_v in ("social_security_disability", "social_security_disability_reported"):
        sim_r15_ann = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {2026: 70, 2027: 71},
                        "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                        _r15_v: {2026: 12_000.0},
                        "medicaid_ltss_setting": {
                            "2026-10": "INSTITUTIONAL",
                            "2027-01": "INSTITUTIONAL",
                            "2027-09": "INSTITUTIONAL",
                            "2027-10": "INSTITUTIONAL",
                        },
                        "medicaid_ltss_waiver": {
                            "2026-10": "NONE",
                            "2027-01": "NONE",
                            "2027-09": "NONE",
                            "2027-10": "NONE",
                        },
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-10": 1,
                            "2027-01": 1,
                            "2027-09": 1,
                            "2027-10": 1,
                        },
                    }
                },
                "households": {
                    "h": {"members": ["p"], "state_code": {2026: "MO", 2027: "MO"}}
                },
            }
        )
        _r15_base27 = float(
            sim_r15_ann.calculate(
                "medicaid_ltss_individual_countable_income", "2027-01"
            )[0]
        )
        sim_r15_ann.set_input("social_security_disability", "2026-10", [2_000.0])
        assert float(
            sim_r15_ann.calculate(
                "medicaid_ltss_individual_countable_income", "2026-10"
            )[0]
        ) == pytest.approx(2_000.0, abs=0.01)
        for _r15_m in ("2027-01", "2027-09", "2027-10"):
            assert float(
                sim_r15_ann.calculate(
                    "medicaid_ltss_individual_countable_income", _r15_m
                )[0]
            ) == pytest.approx(_r15_base27, abs=0.02)
        del sim_r15_ann

    # Round-16 P1 #2-#4: Reported SSDI benefit-factor reform with runtime
    # monthly override, and snapshot export/reload for constructor-only
    # monthly SSDI and independent rolling-year reported SSDI. (Static
    # constructor annual+monthly SSDI carryover migrated to YAML in R22.)
    ref_r16_bf = Reform.from_dict(
        {
            "gov.contrib.ssa.benefit_levers.across_the_board.rate": {
                "2027-01-01.2100-12-31": -0.5
            },
            "gov.contrib.ssa.benefit_levers.across_the_board.start_year": {
                "2027-01-01.2100-12-31": 2027
            },
        },
        country_id="us",
    )
    sim_r16_bf = Simulation(
        reform=ref_r16_bf,
        situation={
            "people": {
                "p1": {
                    "age": {2026: 60},
                    "social_security_disability_reported": {2026: 12_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {2026: "MN"}}},
        },
    )
    sim_r16_bf.set_input("social_security_disability", "2026-10", [2_000.0])
    assert float(
        sim_r16_bf.calculate("medicaid_ltss_individual_countable_income", "2027-01")[0]
    ) == pytest.approx(_r15_base27 * 0.5, abs=0.02)
    del sim_r16_bf

    from policyengine_us.tools.social_security_inputs import (
        export_source_inputs,
        reload_source_inputs,
    )

    sim_r16_mo = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2026: 60},
                    "social_security_disability": {"2026-10": 2_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {2026: "MN"}}},
        }
    )
    sim_r16_mo_rel = reload_source_inputs(export_source_inputs(sim_r16_mo))
    assert [
        float(
            sim_r16_mo_rel.calculate("medicaid_ltss_individual_countable_income", _m)[0]
        )
        for _m in ("2026-10", "2026-11", "2027-10")
    ] == pytest.approx([2_000.0, 0.0, 0.0], abs=0.01)
    del sim_r16_mo, sim_r16_mo_rel

    sim_r16_roll = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2026: 60},
                    "social_security_disability_reported": {"year:2026-10": 12_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {2026: "MN"}}},
        }
    )
    sim_r16_roll.set_input("social_security_disability", "2026-10", [2_000.0])
    sim_r16_roll_rel = reload_source_inputs(export_source_inputs(sim_r16_roll))
    for _r16_m in ("2027-01", "2027-09", "2027-10"):
        assert float(
            sim_r16_roll_rel.calculate(
                "medicaid_ltss_individual_countable_income", _r16_m
            )[0]
        ) == pytest.approx(_r15_base27, abs=0.02)
    del sim_r16_roll, sim_r16_roll_rel

    # Round-17 P1 #1: per-person SSDI export preserves other person's annual SSDI
    # when one person has monthly (Jan-only or Oct-only) constructor SSDI.
    sim_r17_2p_jan = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70, "2027": 71},
                    "social_security_disability": {"2026-01": 1_000},
                    "medicaid_ltss_setting": {
                        "2026-02": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-02": "NONE",
                        "2027-01": "NONE",
                    },
                },
                "p2": {
                    "age": {"2026": 70, "2027": 71},
                    "social_security_disability": {"2026": 12_000},
                    "medicaid_ltss_setting": {
                        "2026-02": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-02": "NONE",
                        "2027-01": "NONE",
                    },
                },
            },
            "households": {
                "h1": {
                    "members": ["p1", "p2"],
                    "state_code": {"2026": "MA", "2027": "MA"},
                }
            },
        }
    )
    sim_r17_2p_jan_rel = reload_source_inputs(export_source_inputs(sim_r17_2p_jan))
    assert float(
        sim_r17_2p_jan_rel.calculate(
            "medicaid_ltss_individual_countable_income", "2026-02"
        )[1]
    ) == pytest.approx(1_000.0, abs=0.02)
    assert float(
        sim_r17_2p_jan_rel.calculate(
            "medicaid_ltss_individual_countable_income", "2027-01"
        )[1]
    ) == pytest.approx(_r15_base27, abs=0.02)

    sim_r17_2p_oct = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70},
                    "social_security_disability": {"2026-10": 2_000},
                    "medicaid_ltss_setting": {"2026-10": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-10": "NONE"},
                },
                "p2": {
                    "age": {"2026": 70},
                    "social_security_disability": {"2026": 12_000},
                    "medicaid_ltss_setting": {"2026-10": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-10": "NONE"},
                },
            },
            "households": {
                "h1": {"members": ["p1", "p2"], "state_code": {"2026": "MA"}}
            },
        }
    )
    sim_r17_2p_oct_rel = reload_source_inputs(export_source_inputs(sim_r17_2p_oct))
    assert list(
        sim_r17_2p_oct_rel.calculate(
            "medicaid_ltss_individual_countable_income", "2026-10"
        )
    ) == pytest.approx([2_000.0, 1_000.0], abs=0.02)

    # Round-17 P1 #2: arithmetic string constructor SSDI survives export/reload.
    sim_r17_expr = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70},
                    "social_security_disability": {"2026-10": "1000 + 1000"},
                    "medicaid_ltss_setting": {"2026-10": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-10": "NONE"},
                }
            },
            "households": {"h1": {"members": ["p1"], "state_code": {"2026": "MA"}}},
        }
    )
    sim_r17_expr_rel = reload_source_inputs(export_source_inputs(sim_r17_expr))
    assert float(
        sim_r17_expr_rel.calculate(
            "medicaid_ltss_individual_countable_income", "2026-10"
        )[0]
    ) == pytest.approx(2_000.0, abs=0.02)

    # Round-17 P1 #3: covering annual delete_arrays suppresses monthly SSDI on reload.
    sim_r17_del = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70},
                    "social_security_disability": {"2026-10": 2_000},
                    "medicaid_ltss_setting": {"2026-10": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-10": "NONE"},
                }
            },
            "households": {"h1": {"members": ["p1"], "state_code": {"2026": "MA"}}},
        }
    )
    sim_r17_del.delete_arrays("social_security_disability", "2026")
    sim_r17_del_rel = reload_source_inputs(export_source_inputs(sim_r17_del))
    assert float(
        sim_r17_del_rel.calculate(
            "medicaid_ltss_individual_countable_income", "2026-10"
        )[0]
    ) == pytest.approx(0.0, abs=0.01)

    # Round-17 P1 #4: Combining annual SSDI + Oct set_input + -0.5 benefit
    # lever yields $527.93 in Jan 2027 both pre- and post-reload. (Static
    # standalone rolling-year reported SSDI migrated to YAML in R22.)
    from policyengine_core.reforms import Reform as _ReformR17

    _ref_r17_ssdi = _ReformR17.from_dict(
        {
            "gov.contrib.ssa.benefit_levers.across_the_board.rate": {
                "2027-01-01.2100-12-31": -0.5
            },
            "gov.contrib.ssa.benefit_levers.across_the_board.start_year": {
                "2027-01-01.2100-12-31": 2027
            },
        },
        country_id="us",
    )
    sim_r17_lev = Simulation(
        reform=_ref_r17_ssdi,
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70, "2027": 71},
                    "social_security_disability_reported": {"2026": 12_000},
                    "medicaid_ltss_setting": {
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-10": "NONE",
                        "2027-01": "NONE",
                    },
                }
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "state_code": {"2026": "MA", "2027": "MA"},
                }
            },
        },
    )
    sim_r17_lev.set_input("social_security_disability", "2026-10", [2_000.0])
    assert float(
        sim_r17_lev.calculate("medicaid_ltss_individual_countable_income", "2027-01")[0]
    ) == pytest.approx(_r15_base27 * 0.5, abs=0.02)
    sim_r17_lev_rel = reload_source_inputs(
        export_source_inputs(sim_r17_lev), reform=_ref_r17_ssdi
    )
    assert float(
        sim_r17_lev_rel.calculate(
            "medicaid_ltss_individual_countable_income", "2027-01"
        )[0]
    ) == pytest.approx(_r15_base27 * 0.5, abs=0.02)
    del (
        sim_r17_2p_jan,
        sim_r17_2p_jan_rel,
        sim_r17_2p_oct,
        sim_r17_2p_oct_rel,
        sim_r17_expr,
        sim_r17_expr_rel,
        sim_r17_del,
        sim_r17_del_rel,
        sim_r17_lev,
        sim_r17_lev_rel,
    )

    # Round-18 P1 #1-#7: SSDI sqrt()/colliding-slot/fork export, rolling $0,
    # MA stay-anchored 6-mo deductible, MO exact rational equity, per-person
    # monthly_age birthday month (incl. exact 19.0), and unwinding flag alone.
    _s18_sq = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 50},
                    "social_security_disability": {2026: "sqrt(4000000)"},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2026: "MN"}}},
        }
    )
    _s18_sq_rel = reload_source_inputs(export_source_inputs(_s18_sq))
    assert float(
        _s18_sq_rel.calculate("social_security_disability", "2026")[0]
    ) == pytest.approx(2_000.0, abs=0.01)

    _s18_col = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 50},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "social_security_disability": {
                        "2026-01": "1000 + 1000",
                        "2026": 12_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2026: "MN"}}},
        }
    )
    assert float(
        _s18_col.calculate("social_security_disability", "2026")[0]
    ) == pytest.approx(12_000.0, abs=0.01)
    assert float(
        _s18_col.calculate("medicaid_ltss_gross_unearned_income", "2026-01")[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    _s18_col_rel = reload_source_inputs(export_source_inputs(_s18_col))
    assert float(
        _s18_col_rel.calculate("social_security_disability", "2026")[0]
    ) == pytest.approx(12_000.0, abs=0.01)
    assert float(
        _s18_col_rel.calculate("medicaid_ltss_gross_unearned_income", "2026-01")[0]
    ) == pytest.approx(1_000.0, abs=0.01)

    # Round-19 P1 #1: Reversed key order ("2026" before "2026-01") must match
    # Core's MONTH-before-YEAR precedence live and after export/reload.
    _s19_col_rev = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 50},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "social_security_disability": {
                        "2026": 12_000,
                        "2026-01": "1000 + 1000",
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2026: "MN"}}},
        }
    )
    assert float(
        _s19_col_rev.calculate("social_security_disability", "2026")[0]
    ) == pytest.approx(12_000.0, abs=0.01)
    assert float(
        _s19_col_rev.calculate("medicaid_ltss_gross_unearned_income", "2026-02")[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    _s19_col_rev_rel = reload_source_inputs(export_source_inputs(_s19_col_rev))
    assert float(
        _s19_col_rev_rel.calculate("social_security_disability", "2026")[0]
    ) == pytest.approx(12_000.0, abs=0.01)
    assert float(
        _s19_col_rev_rel.calculate("medicaid_ltss_gross_unearned_income", "2026-02")[0]
    ) == pytest.approx(1_000.0, abs=0.01)

    # Round-19 P1 #2: Export/reload must not synthesize explicit $0 for person 1
    # when only person 0 supplied year:2026-11: 0.
    _s19_rz_exp = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2026: 50},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "social_security_disability_reported": {
                        "year:2026-10": 12_000,
                        "year:2026-11": 0,
                    },
                },
                "p1": {
                    "age": {2026: 50},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "social_security_disability_reported": {"year:2026-10": 12_000},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {2026: "MN"}},
                "h1": {"members": ["p1"], "state_code": {2026: "MN"}},
            },
        }
    )
    _s19_rz_rel = reload_source_inputs(export_source_inputs(_s19_rz_exp))
    assert list(
        _s19_rz_rel.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([0.0, 1_000.0], abs=0.01)

    # Round-18 & Round-19 P1 #3: Fork snapshot isolation + nested grandchild fork.
    _s18_fk = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 50},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "social_security_disability": {"2026-10": 2_000},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2026: "MN"}}},
        }
    )
    _fk18_br = _s18_fk.get_branch("child_r18_exp")
    _s18_fk.set_input("social_security_disability", "2026-10", [3_000.0])
    _fk19_c = _s18_fk.get_branch("child_r19")
    _fk19_gc = _fk19_c.get_branch("grandchild_r19")
    _s18_fk.delete_arrays("social_security_disability", "2026")
    _fk18_rel = reload_source_inputs(export_source_inputs(_fk18_br))
    assert float(
        _fk18_rel.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(2_000.0, abs=0.01)
    assert float(
        _fk19_gc.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    _fk19_gc_rel = reload_source_inputs(export_source_inputs(_fk19_gc))
    assert float(
        _fk19_gc_rel.calculate("medicaid_ltss_gross_unearned_income", "2026-10")[0]
    ) == pytest.approx(3_000.0, abs=0.01)

    # Round-20 P1 #1: Public social_security_disability per-person rolling zero
    # survives export/reload (live [0, 1000] -> reload [0, 1000]).
    _s20_pub_z = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "social_security_disability": {
                        "year:2026-10": 12_000.0,
                        "year:2026-11": 0.0,
                    },
                },
                "b": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "social_security_disability": {"year:2026-10": 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {2026: "MA"}},
                "h2": {"members": ["b"], "state_code": {2026: "MA"}},
            },
        }
    )
    assert list(
        _s20_pub_z.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([0.0, 1_000.0], abs=0.01)
    _s20_pub_z_rel = reload_source_inputs(export_source_inputs(_s20_pub_z))
    assert list(
        _s20_pub_z_rel.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([0.0, 1_000.0], abs=0.01)
    del _s20_pub_z_rel, _s20_pub_z

    # Round-20 P1 #4: Runtime set_input("monthly_age", "2026-07", [19.0, 19.0])
    # in MO mixed fixture honors explicit marker so August does not revert <19.
    _s20_rt_ma = Simulation(
        situation={
            "people": {
                "child": {
                    "age": {2026: 18},
                    "is_ssi_disabled": {2026: True},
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 500.0,
                        "2026-07": 500.0,
                        "2026-08": 500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 2_000.0,
                        "2026-07": 2_000.0,
                        "2026-08": 2_000.0,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 1_000.0,
                        "2026-07": 10_000.0,
                        "2026-08": 10_000.0,
                    },
                },
                "peer": {
                    "age": {2026: 18},
                    "monthly_age": {"2026-06": 18.0},
                    "is_ssi_disabled": {2026: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["child"]},
                "m2": {"members": ["peer"]},
            },
            "households": {
                "h1": {"members": ["child"], "state_code": {2026: "MO"}},
                "h2": {"members": ["peer"], "state_code": {2026: "MO"}},
            },
        }
    )
    _s20_rt_ma.set_input("monthly_age", "2026-07", np.array([19.0, 19.0]))
    assert [
        bool(_s20_rt_ma.calculate("medicaid_ltss_csra_resource_eligible", p)[0])
        for p in ("2026-07", "2026-08")
    ] == [True, False]
    assert [
        bool(
            _s20_rt_ma.calculate("is_medicaid_ltss_financial_threshold_eligible", p)[0]
        )
        for p in ("2026-07", "2026-08")
    ] == [True, False]
    del _s20_rt_ma

    from policyengine_core import periods as _pe_r18
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
        mo_child_has_active_cec as _mo_cec_r18,
    )

    _s18_mo_unw = Simulation(
        situation={
            "people": {
                "c": {
                    "age": {2023: 15, 2024: 16},
                    "is_ssi_aged_blind_disabled": {2023: True, 2024: True},
                    "medicaid_ltss_setting": {
                        "2023-12": "INSTITUTIONAL",
                        "2024-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2023-12": "NONE", "2024-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2023-12": 1,
                        "2024-01": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2023-12": 500.0,
                        "2024-01": 500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2023-12": 2_000.0,
                        "2024-01": 2_000.0,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2023-12": 10_000.0,
                        "2024-01": 10_000.0,
                    },
                    "mo_medicaid_ltss_pre_2024_unwinding_enrolled": {"2023-12": True},
                }
            },
            "marital_units": {"m": {"members": ["c"]}},
            "households": {
                "h": {"members": ["c"], "state_code": {2023: "MO", 2024: "MO"}}
            },
        }
    )
    assert not bool(
        _mo_cec_r18(
            _s18_mo_unw.populations["person"],
            _pe_r18.period("2024-01"),
            _s18_mo_unw.tax_benefit_system.parameters,
        )[0]
    )

    # Round-21 dynamic regressions:
    # (1) Single-person overlapping public rolling SSDI preserves explicit $0 live
    #     AND after export/reload regardless of dict key order.
    for _ssdi_r21_map in (
        {"year:2026-10": 12_000.0, "year:2026-11": 0.0},
        {"year:2026-11": 0.0, "year:2026-10": 12_000.0},
    ):
        _s21_r = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {2026: 50, 2027: 51},
                        "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                        "social_security_disability": _ssdi_r21_map,
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {
                    "h": {"members": ["p"], "state_code": {2026: "MN", 2027: "MN"}}
                },
            }
        )
        assert float(
            _s21_r.calculate("medicaid_ltss_gross_unearned_income", "2026-11")[0]
        ) == pytest.approx(0.0, abs=0.01)
        _s21_r_rel = reload_source_inputs(
            export_source_inputs(_s21_r),
            tax_benefit_system=_s21_r.tax_benefit_system,
        )
        assert float(
            _s21_r_rel.calculate("medicaid_ltss_gross_unearned_income", "2026-11")[0]
        ) == pytest.approx(0.0, abs=0.01)
        del _s21_r, _s21_r_rel

    # (2) MN runtime set_input(is_child_of_tax_head=False) for a 20yo student when
    #     another household supplied constructor is_child_of_tax_head=False.
    _s21_mn = Simulation(
        situation={
            "people": {
                "v1": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "is_tax_unit_head": {2026: True},
                    "own_children_in_household": {2026: 0},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 1_450.0
                    },
                    "mn_medicaid_ltss_improved_va_pension": {"2026-07": 850.0},
                    "medicaid_ltss_cost_of_care": {"2026-07": 1_000.0},
                },
                "n12": {
                    "age": {2026: 12},
                    "is_tax_unit_dependent": {2026: True},
                    "is_child_of_tax_head": {2026: False},
                },
                "v2": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "is_tax_unit_head": {2026: True},
                    "own_children_in_household": {2026: 0},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 1_450.0
                    },
                    "mn_medicaid_ltss_improved_va_pension": {"2026-07": 850.0},
                    "medicaid_ltss_cost_of_care": {"2026-07": 1_000.0},
                },
                "s20": {
                    "age": {2026: 20},
                    "is_full_time_student": {2026: True},
                    "is_tax_unit_dependent": {2026: True},
                },
            },
            "tax_units": {
                "t1": {"members": ["v1", "n12"]},
                "t2": {"members": ["v2", "s20"]},
            },
            "marital_units": {
                "m1": {"members": ["v1"]},
                "m2": {"members": ["n12"]},
                "m3": {"members": ["v2"]},
                "m4": {"members": ["s20"]},
            },
            "households": {
                "h1": {"members": ["v1", "n12"], "state_code": {2026: "MN"}},
                "h2": {"members": ["v2", "s20"], "state_code": {2026: "MN"}},
            },
        }
    )
    assert not bool(_s21_mn.calculate("is_medicaid_ltss_income_eligible", "2026-07")[2])
    # Round-22 P1 #3: Exporting & reloading a multi-household MN simulation with
    # sparse constructor `is_child_of_tax_head=False` must NOT mark an unrelated
    # household's omitted 12yo dependent as non-child (both July gates stay False).
    _s22_mn_iso = Simulation(
        situation={
            "people": {
                "v1": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "is_tax_unit_head": {2026: True},
                    "own_children_in_household": {2026: 0},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 1_450.0
                    },
                    "mn_medicaid_ltss_improved_va_pension": {"2026-07": 850.0},
                    "medicaid_ltss_cost_of_care": {"2026-07": 1_000.0},
                },
                "c12": {
                    "age": {2026: 12},
                    "is_tax_unit_dependent": {2026: True},
                },
                "v2": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "is_tax_unit_head": {2026: True},
                    "own_children_in_household": {2026: 0},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 1_450.0
                    },
                    "mn_medicaid_ltss_improved_va_pension": {"2026-07": 850.0},
                    "medicaid_ltss_cost_of_care": {"2026-07": 1_000.0},
                },
                "n12": {
                    "age": {2026: 12},
                    "is_tax_unit_dependent": {2026: True},
                    "is_child_of_tax_head": {2026: False},
                },
            },
            "tax_units": {
                "t1": {"members": ["v1", "c12"]},
                "t2": {"members": ["v2", "n12"]},
            },
            "marital_units": {
                "m1": {"members": ["v1"]},
                "m2": {"members": ["c12"]},
                "m3": {"members": ["v2"]},
                "m4": {"members": ["n12"]},
            },
            "households": {
                "h1": {"members": ["v1", "c12"], "state_code": {2026: "MN"}},
                "h2": {"members": ["v2", "n12"], "state_code": {2026: "MN"}},
            },
        }
    )
    assert not bool(
        _s22_mn_iso.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert bool(_s22_mn_iso.calculate("is_medicaid_ltss_income_eligible", "2026-07")[2])
    _s22_mn_iso_rel = reload_source_inputs(export_source_inputs(_s22_mn_iso))
    assert not bool(
        _s22_mn_iso_rel.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        _s22_mn_iso_rel.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-07"
        )[0]
    )
    assert bool(
        _s22_mn_iso_rel.calculate("is_medicaid_ltss_income_eligible", "2026-07")[2]
    )
    del _s22_mn_iso, _s22_mn_iso_rel

    # Round-22 P1 #1: SimulationBuilder.build_from_entities replay preserves
    # per-person public rolling SSDI explicit $0 via _ltss_builder_input.
    from policyengine_core.simulations import SimulationBuilder as _SB_R22

    _sb22 = _SB_R22()
    _s22_bld = _sb22.build_from_entities(
        _s21_mn.tax_benefit_system,
        {
            "people": {
                "p0": {
                    "age": {2026: 50, 2027: 51},
                    "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                    "social_security_disability": {
                        "year:2026-10": 12_000.0,
                        "year:2026-11": 0.0,
                    },
                },
                "p1": {
                    "age": {2026: 50, 2027: 51},
                    "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                    "social_security_disability": {"year:2026-10": 12_000.0},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {2026: "MN", 2027: "MN"}},
                "h1": {"members": ["p1"], "state_code": {2026: "MN", 2027: "MN"}},
            },
        },
    )
    assert list(
        _s22_bld.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([0.0, 1_000.0], abs=0.01)
    _s22_bld_rel = reload_source_inputs(export_source_inputs(_s22_bld))
    assert list(
        _s22_bld_rel.calculate("medicaid_ltss_gross_unearned_income", "2026-11")
    ) == pytest.approx([0.0, 1_000.0], abs=0.01)
    del _s22_bld, _s22_bld_rel

    _s21_mn.set_input("is_child_of_tax_head", "2026", [False, False, False, False])
    assert bool(_s21_mn.calculate("is_medicaid_ltss_income_eligible", "2026-07")[2])
    del _s21_mn
    del (
        _s18_sq,
        _s18_sq_rel,
        _s18_col,
        _s18_col_rel,
        _s19_col_rev,
        _s19_col_rev_rel,
        _s19_rz_exp,
        _s19_rz_rel,
        _s18_fk,
        _fk18_br,
        _fk18_rel,
        _fk19_c,
        _fk19_gc,
        _fk19_gc_rel,
        _s18_mo_unw,
    )
    system.simulation = None

    del (
        sim_r13_rew,
        sim_r13_mo_old,
        sim_r14_ssdi,
        sim_r14_jan,
        sim_r15_ssdi,
        sim_r15_rel,
    )

    import gc

    del (
        sim_base,
        sim_ref,
        sim_ssdi_set,
        sim_ssdi_zero,
        sim_r8_mix,
        sim_r8_clone,
        sim_r8_ref,
        sim_r9_jan,
        sim_r9_del_clone,
        sim_r10_warm_root,
        sim_r10_jan_only,
        sim_r10_rep,
        sim_r10_ctor_oct,
        cl_ctor_oct,
        sim_r10_gen_roll,
        cl_gen_roll,
        sim_r10_mo_rt,
        sim_r10_mmmna_ref,
        sim_r9_mo_ab,
        sim_r11_br,
        ch_r11,
        sim_r11_jan,
        cl_r11_jan,
        sim_r11_oct,
        sim_r11_rep,
        sim_r11_neut,
        sim_r11_mo_del,
        sim_r12_ssdi_in,
        sim_r12_ydel,
        sim_r12_mrep,
        sim_r12_ctor_del,
        sim_r12_nan,
        sim_r12_expr,
    )
    gc.collect()
