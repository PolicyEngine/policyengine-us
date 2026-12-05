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

    # 3 (Round-6 P1 + Round-7 P1/P2): Parameter-only reform on baseline
    # state_benefit_cost (which uses parameter-backed adds = "gov.household.state_benefit_cost")
    # adding BOTH a cross-entity TaxUnit variable (tax_unit_rental_income = $5,000)
    # and a nested parameter ($2,000) exercises _exact_annual_64's repaired adds
    # branch directly without crashing:
    # ($139,000 pension + $994 direct + $5,000 rental + $2,000 nested) / 12 = $12,249.50 >= $12,002.50 -> invalid.
    # Also test cross-entity tax_unit_rental_income alone ($140,000 + $994 + $5,000 = $145,994 -> $12,166.17 -> invalid)
    # and nested parameter alone ($141,500 + $994 + $2,000 = $144,494 -> $12,041.17 -> invalid).
    for pension_amt, sbc_adds, rental_amt in (
        (
            141_500,
            [
                "gov.hhs.medicaid.eligibility.long_term_care.financial.wa.resources.individual"
            ],
            0,
        ),
        (140_000, ["tax_unit_rental_income"], 5_000),
        (
            139_000,
            [
                "tax_unit_rental_income",
                "gov.hhs.medicaid.eligibility.long_term_care.financial.wa.resources.individual",
            ],
            5_000,
        ),
    ):

        class BaselineStateBenefitCostAddsReform(Reform):
            def apply(self):
                def modify_params(params):
                    params.gov.ssa.ssi.income.sources.unearned.update(
                        period=f"{YEAR}-01-01",
                        value=[
                            "pension_income",
                            "gov.ssa.ssi.amount.individual",
                            "state_benefit_cost",
                        ],
                    )
                    params.gov.household.state_benefit_cost.update(
                        period=f"{YEAR}-01-01",
                        value=sbc_adds,
                    )
                    return params

                self.modify_parameters(modify_params)

        sim_ia_nested = Simulation(
            reform=BaselineStateBenefitCostAddsReform,
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: pension_amt},
                        "rental_income": {YEAR: rental_amt},
                        "medicaid_ltss_unearned_income_deposited_to_qit": {
                            PERIOD: 10_000
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "tax_units": {"tu": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
            },
        )
        assert bool(sim_ia_nested.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0])
        assert not bool(
            sim_ia_nested.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )

    # 4 (Round-7 P2): Iowa MAIT trustee expense limit is parameterized (Iowa Code § 633C.3(2)(a)).
    ia_fee_reform = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.financial.ia.mait.trustee_expense_limit": {
                "2026-01-01.2100-12-31": 50
            }
        },
        country_id="us",
    )

    sim_ia_fee = Simulation(
        reform=ia_fee_reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 12_300},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 12_300},
                    "ia_medicaid_ltss_mait_trustee_expense": {PERIOD: 100},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert float(
        sim_ia_fee.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(12_250.0, abs=0.01)


def test_batch7_round12_regressions():
    """Verify all 4 Batch 7 Round-12 P1 fixes."""
    import numpy as np

    # 1 (P1 #1a): Explicit null for medicaid_ltss_is_month_of_marital_separation
    # must NOT trigger the explicit marker (couple stays UNMODELED).
    sim_null = Simulation(
        situation={
            "people": {
                "ia_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: None},
                },
                "ia_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["ia_a", "ia_b"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                }
            },
            "households": {
                "h": {"members": ["ia_a", "ia_b"], "state_code": {YEAR: "IA"}}
            },
        }
    )
    assert list(
        sim_null.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "UNMODELED",
        "UNMODELED",
    ]

    # 2 (P1 #1b): Two-spouse False-to-True axis sweep of marital separation yields
    # [SPECIAL_INCOME, SPECIAL_INCOME, UNMODELED, UNMODELED].
    sim_ax = Simulation(
        situation={
            "people": {
                "nv_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "nv_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["nv_a", "nv_b"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                }
            },
            "households": {
                "h": {"members": ["nv_a", "nv_b"], "state_code": {YEAR: "NV"}}
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_month_of_marital_separation",
                        "period": PERIOD,
                        "index": 0,
                        "min": False,
                        "max": True,
                        "count": 2,
                    },
                    {
                        "name": "medicaid_ltss_is_month_of_marital_separation",
                        "period": PERIOD,
                        "index": 1,
                        "min": False,
                        "max": True,
                        "count": 2,
                    },
                ]
            ],
        }
    )
    assert list(
        sim_ax.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "SPECIAL_INCOME",
        "SPECIAL_INCOME",
        "UNMODELED",
        "UNMODELED",
    ]

    # 3 (P1 #2 & P1 #3): set_input accepts variable_name= keyword and updating
    # separation does NOT erase explicit medicaid_ltss_assistance_unit_size input.
    sim_kw = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 70},
                    "medicaid_ltss_assistance_unit_size": {PERIOD: 2},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_kw.set_input(variable_name="age", period=YEAR, value=np.array([75]))
    assert int(sim_kw.calculate("age", YEAR)[0]) == 75
    sim_kw.set_input(
        variable_name="medicaid_ltss_is_month_of_marital_separation",
        period=PERIOD,
        value=np.array([False]),
    )
    assert int(sim_kw.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[0]) == 2

    # 4 (R13 P1 #1): Year-period separation set_input preserves explicit January input.
    sim_yr = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 70},
                    "medicaid_ltss_assistance_unit_size": {"2026-01": 2},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_yr.set_input(
        "medicaid_ltss_is_month_of_marital_separation", YEAR, np.array([False])
    )
    assert (
        int(sim_yr.calculate("medicaid_ltss_assistance_unit_size", "2026-01")[0]) == 2
    )

    # 5 (R14 P1 #1): Deleting separation after warming pathway/threshold caches
    # invalidates marker & dependent caches, matching a fresh omitted simulation.
    nv_base_people = {
        "a": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
            "medicaid_ltss_is_month_of_institutional_admission": {"2026-01": True},
        },
        "b": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
            "medicaid_ltss_is_month_of_institutional_admission": {"2026-01": True},
        },
    }
    sim_del = Simulation(
        situation={
            "people": {
                "a": {
                    **nv_base_people["a"],
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-01": False},
                },
                "b": {
                    **nv_base_people["b"],
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-01": False},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_fresh = Simulation(
        situation={
            "people": nv_base_people,
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    assert list(
        sim_del.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        sim_del.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [True, True]
    sim_del.delete_arrays("medicaid_ltss_is_month_of_marital_separation", "2026-01")
    assert list(
        sim_del.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == list(
        sim_fresh.calculate(
            "medicaid_ltss_financial_pathway", "2026-01"
        ).decode_to_str()
    )
    assert list(
        sim_del.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == list(
        sim_fresh.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    )
    assert list(
        sim_del.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    assert list(
        sim_del.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [False, False]


def test_batch7_round15_regressions():
    """Guard all 5 Batch 7 Round-15 P1 fixes."""
    # P1 #1: Named-branch delete_arrays clears marker & warmed caches on that branch.
    nv_base_people = {
        "a": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
            "medicaid_ltss_is_month_of_institutional_admission": {"2026-01": True},
        },
        "b": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
            "medicaid_ltss_is_month_of_institutional_admission": {"2026-01": True},
        },
    }
    sim_root = Simulation(
        situation={
            "people": {
                "a": {
                    **nv_base_people["a"],
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-01": False},
                },
                "b": {
                    **nv_base_people["b"],
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-01": False},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    branch = sim_root.get_branch("ltss_r15_branch")
    assert list(
        branch.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        branch.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [True, True]
    branch.delete_arrays(
        variable="medicaid_ltss_is_month_of_marital_separation", period="2026-01"
    )
    assert list(
        branch.calculate(
            "medicaid_ltss_marital_separation_explicit_marker", "2026-01"
        ).astype(bool)
    ) == [False, False]
    assert list(
        branch.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    assert list(
        branch.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [False, False]

    # P1 #2: delete_arrays accepts Core's public keyword argument `variable`.
    branch.delete_arrays(variable="age", period="2026")
    assert (
        branch.get_holder("age").get_array("2026", branch_name="ltss_r15_branch")
        is None
    )

    # Round-16 P1 #1: Reformed medicaid_ltss_is_month_of_marital_separation overrides admission=False.
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import Person

    class _ReformedSepTrue(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Reformed separation month"

                def formula(person, period, parameters):
                    return np.ones(person.count, dtype=bool)

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    sim_ref = Simulation(
        reform=_ReformedSepTrue,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-01": False
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-01": 497},
                    "medicaid_ltss_countable_resources": {"2026-01": 1_800},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-01": False
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-01": 400},
                    "medicaid_ltss_countable_resources": {"2026-01": 1_400},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    assert list(
        sim_ref.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    assert list(
        sim_ref.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [False, False]


def test_batch7_round19_regressions():
    """Verify Batch 7 Round-19 P1 #1 (reformed gross source guard) & P1 #2 (delete_arrays invalidation)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # P1 #1: Reform replacing medicaid_ltss_gross_unearned_income with pension-only amounts ($3,100 & $12,050) must NOT apply LTCI deduction.
    class _IaPensionOnlyGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Pension-only gross unearned"

                def formula(person, period, parameters):
                    return (
                        person("taxable_private_pension_income", period.this_year)
                        / 12.0
                    )

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_ref = Simulation(
        reform=_IaPensionOnlyGrossReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 37_200},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                    "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 144_600},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 12_050},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                    "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 9_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert list(
        sim_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    assert bool(sim_ref.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[1])

    # P1 #2: Deleting direct medicaid_ltss_gross_unearned_income on default & named branches restores annual fallback ($3,100 & $12,050 fail).
    sit_del = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_private_pension_income": {YEAR: 37_200},
                "medicaid_ltss_gross_unearned_income": {PERIOD: 3_100},
                "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_private_pension_income": {YEAR: 144_600},
                "medicaid_ltss_gross_unearned_income": {PERIOD: 12_050},
                "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 9_000},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "IA"}}},
    }
    sim_def = Simulation(situation=sit_del)
    assert list(
        sim_def.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    sim_def.delete_arrays("medicaid_ltss_gross_unearned_income", PERIOD)
    assert list(
        sim_def.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    assert bool(sim_def.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[1])

    sim_br = Simulation(situation=sit_del)
    br = sim_br.get_branch("ia_del_br")
    assert list(
        br.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    br.delete_arrays("medicaid_ltss_gross_unearned_income", PERIOD)
    assert list(
        br.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    assert bool(br.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[1])


def test_batch7_round20_regressions():
    """Verify Batch 7 Round-20 fixes (QIT-adjusted reform LTCI gating, resource delete invalidation on default & named branches, and concurrent thread delete isolation)."""
    import threading
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (P1 #1): Pension-only QIT-adjusted unearned reform ($3,100) must NOT deduct $200 LTCI.
    class _IaQitPensionReform(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_100.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_qit = Simulation(
        reform=_IaQitPensionReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_300},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                    "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert float(
        sim_qit.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_100.0)
    assert not bool(sim_qit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #2): Deleting warmed medicaid_ltss_individual_countable_resources invalidates
    # aggregate medicaid_ltss_countable_resources and overall eligibility on default & named branches.
    res_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                "medicaid_ltss_individual_countable_resources": {PERIOD: 3_000},
            }
        },
        "marital_units": {"m1": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {YEAR: "IA"}}},
    }
    sim_res = Simulation(situation=res_sit)
    assert not bool(
        sim_res.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_res.delete_arrays("medicaid_ltss_individual_countable_resources", PERIOD)
    assert float(
        sim_res.calculate("medicaid_ltss_countable_resources", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(
        sim_res.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    sim_res_b = Simulation(situation=res_sit)
    br_res = sim_res_b.get_branch("ia_res_del")
    assert not bool(
        br_res.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    br_res.delete_arrays("medicaid_ltss_individual_countable_resources", PERIOD)
    assert float(
        br_res.calculate("medicaid_ltss_countable_resources", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(
        br_res.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # 3 (P1 #3): Concurrent deletes forced to overlap INSIDE _invalidate_ltss_sep_dependents
    # do NOT suppress each other's invalidation (fails deterministically on a shared boolean,
    # passes deterministically on ContextVar).
    from policyengine_core.holders import Holder as _CoreHolder

    sims = [Simulation(situation=res_sit), Simulation(situation=res_sit)]
    for s in sims:
        assert not bool(
            s.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
        )
    entered_t1 = threading.Event()
    release_t1 = threading.Event()
    orig_get_known = _CoreHolder.get_known_periods
    t1_id = [None]
    results = [None, None]

    def _synced_get_known(self, *args, **kwargs):
        if threading.get_ident() == t1_id[0] and not entered_t1.is_set():
            entered_t1.set()
            release_t1.wait(timeout=5.0)
        return orig_get_known(self, *args, **kwargs)

    _CoreHolder.get_known_periods = _synced_get_known
    try:

        def _worker0():
            t1_id[0] = threading.get_ident()
            sims[0].delete_arrays(
                "medicaid_ltss_individual_countable_resources", PERIOD
            )
            results[0] = bool(
                sims[0].calculate(
                    "is_medicaid_ltss_financial_threshold_eligible", PERIOD
                )[0]
            )

        def _worker1():
            assert entered_t1.wait(timeout=5.0)
            sims[1].delete_arrays(
                "medicaid_ltss_individual_countable_resources", PERIOD
            )
            release_t1.set()
            results[1] = bool(
                sims[1].calculate(
                    "is_medicaid_ltss_financial_threshold_eligible", PERIOD
                )[0]
            )

        t0 = threading.Thread(target=_worker0)
        t1 = threading.Thread(target=_worker1)
        t0.start()
        t1.start()
        t0.join()
        t1.join()
    finally:
        _CoreHolder.get_known_periods = orig_get_known
    assert results == [True, True]


def test_batch7_round21_regressions():
    """Verify all 3 Batch 7 Round-21 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import Person

    # 1 (P1 #1): Iowa spouses who separated in a prior month (explicit separation=False)
    # and simultaneously enter different facilities in July budget individually per
    # IA-25-0031 § C.1.a & 42 CFR § 435.602, while omitted separation defaults to entry-month UNMODELED.
    ia_prior_sep = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 497.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_800.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 400.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_400.0},
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "IA"}}},
        }
    )
    assert list(
        ia_prior_sep.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        ia_prior_sep.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        ).astype(bool)
    ) == [True, True]

    # 2 (P1 #2a): Deleting CO LTCI input invalidates co_medicaid_ltss_excluded_ltci_income.
    co_sim = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "CO"}}},
        }
    )
    assert bool(co_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    co_sim.delete_arrays("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    assert (
        float(co_sim.calculate("medicaid_ltss_countable_income", PERIOD)[0]) == 3_100.0
    )
    assert (
        bool(co_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )

    # 2 (P1 #2b): Deleting admission invalidates a reformed separation variable derived from admission.
    class _NvSepFromAdmReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Derived separation from admission"
                default_value = False

                def formula(person, period, parameters):
                    return person(
                        "medicaid_ltss_is_month_of_institutional_admission", period
                    )

            self.replace_variable(medicaid_ltss_is_month_of_marital_separation)

    nv_sim = Simulation(
        reform=_NvSepFromAdmReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    assert list(
        nv_sim.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    nv_sim.delete_arrays("medicaid_ltss_is_month_of_institutional_admission", PERIOD)
    assert list(
        nv_sim.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # 3 (P1 #3): Deleting a July IA resource input clears warmed August carry-forward caches too.
    ia_aug = Simulation(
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 1_500.0,
                        "2026-08": 1_500.0,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 3_000.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "IA"}}},
        }
    )
    assert (
        bool(
            ia_aug.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", "2026-08"
            )[0]
        )
        is False
    )
    ia_aug.delete_arrays("medicaid_ltss_individual_countable_resources", "2026-07")
    assert (
        float(ia_aug.calculate("medicaid_ltss_countable_resources", "2026-08")[0])
        == 0.0
    )
    assert (
        bool(
            ia_aug.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", "2026-08"
            )[0]
        )
        is True
    )


def test_batch7_round22_regressions():
    """Verify Batch 7 Round-22 & Round-23 dynamic delete_arrays and named-branch inheritance fixes.

    Static single-opt-in same-room and simultaneous-admission couple cases across IA/NV/SC
    are covered in vectorized YAML Case 37 of medicaid_ltss_financial_pathway.yaml.
    """
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"

    # P1 #1 (R23) & P1 #2 (R22): Deleting July LTCI invalidates BOTH earlier (June) and
    # later (August) same-year cached outputs plus the 2026 annual aggregate on default AND
    # named branches, without copying inherited parent inputs onto the child branch.
    class _AnnualAvgLtciReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula_2026_06_01(person, period, parameters):
                    avg_ltci = (
                        person("medicaid_ltss_long_term_care_insurance_income", "2026")
                        / 12.0
                    )
                    return 2_900.0 + avg_ltci

            self.update_variable(medicaid_ltss_individual_countable_income)

    sim_ann = Simulation(
        reform=_AnnualAvgLtciReform,
        situation={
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
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-06": 240.0,
                        "2026-07": 2_400.0,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "IA"}}},
        },
    )
    # Warm June ($2,900 + ($240+$2,400)/12 = $3,120 -> False) & August ($3,120 -> False) on default.
    for m in ("2026-06", "2026-08"):
        assert np.isclose(
            float(sim_ann.calculate("medicaid_ltss_individual_countable_income", m)[0]),
            3_120.0,
        )
        assert (
            bool(
                sim_ann.calculate("is_medicaid_ltss_financial_threshold_eligible", m)[0]
            )
            is False
        )

    # Create named branch inheriting June ($240) and overriding July ($2,400 -> $1,200).
    child = sim_ann.get_branch("child_ltci")
    child.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [1_200.0]
    )
    # Warm June & August on child ($2,900 + ($240+$1,200)/12 = $3,020 -> False).
    for m in ("2026-06", "2026-08"):
        assert np.isclose(
            float(child.calculate("medicaid_ltss_individual_countable_income", m)[0]),
            3_020.0,
        )
        assert (
            bool(child.calculate("is_medicaid_ltss_financial_threshold_eligible", m)[0])
            is False
        )
    # Delete July on child: June & August must invalidate ($2,900 + $240/12 = $2,920 -> True),
    # and inherited June ($240) must NOT be copied as an override onto child_ltci!
    child.delete_arrays("medicaid_ltss_long_term_care_insurance_income", "2026-07")
    for m in ("2026-06", "2026-08"):
        assert np.isclose(
            float(child.calculate("medicaid_ltss_individual_countable_income", m)[0]),
            2_920.0,
        )
        assert (
            bool(child.calculate("is_medicaid_ltss_financial_threshold_eligible", m)[0])
            is True
        )
    # Updating child's private inherited ("default") June value ($240 -> $1,440) must
    # NOT be shadowed by a spuriously copied "child_ltci" override!
    child_h = child.get_holder("medicaid_ltss_long_term_care_insurance_income")
    child_h.set_input("2026-06", [1_440.0], branch_name="default")
    assert np.isclose(
        float(
            child.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
                0
            ]
        ),
        1_440.0,
    )
    child.drop_computed_arrays()
    assert np.isclose(
        float(
            child.calculate("medicaid_ltss_individual_countable_income", "2026-06")[0]
        ),
        3_020.0,
    )
    assert (
        bool(
            child.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-06")[
                0
            ]
        )
        is False
    )

    # Also verify default-branch July delete invalidates both June and August ($3,120 -> $2,920 -> True).
    sim_ann.delete_arrays("medicaid_ltss_long_term_care_insurance_income", "2026-07")
    for m in ("2026-06", "2026-08"):
        assert np.isclose(
            float(sim_ann.calculate("medicaid_ltss_individual_countable_income", m)[0]),
            2_920.0,
        )
        assert (
            bool(
                sim_ann.calculate("is_medicaid_ltss_financial_threshold_eligible", m)[0]
            )
            is True
        )


def test_batch7_round24_regressions():
    """Verify Batch 7 Round-24 fixes (ETERNITY lifetime invalidation, sparse marital-separation direct calculation, and single delete_arrays sweep)."""
    import policyengine_us.system as pe_sys

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Dated (2027-07) delete and set_input of lifetime ETERNITY input
    # medicaid_ltss_received_disability_payments_before_age_65 invalidates July 2026 DE eligibility.
    sim_de_life = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 5_455.0},
                    "medicaid_ltss_impairment_related_work_expenses": {PERIOD: 400.0},
                    "medicaid_ltss_received_disability_payments_before_age_65": {
                        "ETERNITY": True
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "DE"}}},
        }
    )
    # With IRWE ($400): (5455 - 85 - 400) / 2 = $2,485 <= $2,485 (250% SSI DE limit) -> True!
    assert np.isclose(
        float(sim_de_life.calculate("medicaid_ltss_countable_income", PERIOD)[0]),
        2_485.0,
    )
    assert (
        bool(sim_de_life.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )
    # Delete via dated 2027-07 period -> must invalidate 2026-07 ($2,685 -> False)!
    sim_de_life.delete_arrays(
        "medicaid_ltss_received_disability_payments_before_age_65", "2027-07"
    )
    assert np.isclose(
        float(sim_de_life.calculate("medicaid_ltss_countable_income", PERIOD)[0]),
        2_685.0,
    )
    assert (
        bool(sim_de_life.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    # Re-set via dated 2027-07 period -> must invalidate 2026-07 back to $2,485 -> True!
    sim_de_life.set_input(
        "medicaid_ltss_received_disability_payments_before_age_65", "2027-07", [True]
    )
    assert np.isclose(
        float(sim_de_life.calculate("medicaid_ltss_countable_income", PERIOD)[0]),
        2_485.0,
    )
    assert (
        bool(sim_de_life.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # P2 #4: Direct calculation of medicaid_ltss_is_month_of_marital_separation restores
    # admission-month fallback for omitted couples in mixed batches and returns read-only array.
    sim_sep = Simulation(
        situation={
            "people": {
                "exp_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "exp_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "omit_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "omit_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["exp_a", "exp_b"]},
                "m2": {"members": ["omit_a", "omit_b"]},
            },
            "households": {
                "h1": {"members": ["exp_a", "exp_b"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["omit_a", "omit_b"], "state_code": {YEAR: "NV"}},
            },
        }
    )
    sep_arr = sim_sep.calculate("medicaid_ltss_is_month_of_marital_separation", PERIOD)
    assert list(sep_arr.astype(bool)) == [False, False, True, True]
    assert sep_arr.flags.writeable is False

    # P2 #5: Simulation.delete_arrays runs the LTSS invalidation sweep exactly ONCE.
    calls = []
    orig_inv = pe_sys._invalidate_ltss_sep_dependents

    def _counting_inv(*args, **kwargs):
        calls.append(1)
        return orig_inv(*args, **kwargs)

    pe_sys._invalidate_ltss_sep_dependents = _counting_inv
    try:
        sim_sep.delete_arrays("medicaid_ltss_is_month_of_marital_separation", PERIOD)
    finally:
        pe_sys._invalidate_ltss_sep_dependents = orig_inv
    assert len(calls) == 1


def test_batch7_round25_regressions():
    """Verify all 5 Batch 7 Round-25 P2 fixes (shadowed disk inputs, Core set_input sparse marker, defined_for reform, annual December abolition)."""
    from policyengine_core.data_storage import OnDiskStorage
    from policyengine_core.periods import period as pe_period
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations import Simulation as CoreSim
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-06"

    # P2 #1: Disk user input shadowed by derived memory value survives unrelated LTSS delete_arrays on default & named branches.
    sim_disk = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 240.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        }
    )
    ltci_h = sim_disk.get_holder("medicaid_ltss_long_term_care_insurance_income")
    p_jun = pe_period(PERIOD)

    # Create an in-memory-backed OnDiskStorage holding the user input $240, shadowed by a derived memory entry.
    class _MemOnDisk(OnDiskStorage):
        def __init__(self):
            self._store = {}
            self._files = {}
            self._derived = set()
            self._sequence_numbers = {}

        def has(self, p, branch_name="default"):
            return (branch_name, str(p)) in self._store

        def is_derived(self, p, branch_name="default"):
            return (branch_name, str(p)) in self._derived

        def get(self, p, branch_name="default"):
            return self._store.get((branch_name, str(p)))

        def put(self, value, p, branch_name="default", derived=False):
            key = (branch_name, str(p))
            fkey = f"{branch_name}_{p}"
            self._store[key] = np.asarray(value).copy()
            self._files[fkey] = "mem"
            if derived:
                self._derived.add(key)
            else:
                self._derived.discard(key)

        def delete(self, p=None, branch_name="default"):
            if p is None:
                for k in [k for k in list(self._store) if k[0] == branch_name]:
                    self._store.pop(k, None)
                    self._files.pop(f"{k[0]}_{k[1]}", None)
                    self._derived.discard(k)
            else:
                key = (branch_name, str(p))
                self._store.pop(key, None)
                self._files.pop(f"{branch_name}_{p}", None)
                self._derived.discard(key)

        def get_known_periods(self, branch_name="default"):
            return [pe_period(ps) for bn, ps in self._store if bn == branch_name]

        def get_known_branch_periods(self):
            return [(bn, pe_period(ps)) for bn, ps in self._store]

    fake_disk = _MemOnDisk()
    fake_disk.put(np.array([240.0], dtype=np.float32), p_jun, "default", derived=False)
    ltci_h._disk_storage = fake_disk
    ltci_h._memory_storage.put(
        np.array([0.0], dtype=np.float32), p_jun, "default", derived=True
    )
    sim_disk.delete_arrays("medicaid_ltss_waiver", PERIOD)
    assert float(
        sim_disk.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(240.0)

    # P2 #3: CoreSimulation.set_input clears stale sparse marital-separation marker.
    sim_set = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "p3": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "p4": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p1", "p2"]},
                "m2": {"members": ["p3", "p4"]},
            },
            "households": {
                "h1": {"members": ["p1", "p2"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["p3", "p4"], "state_code": {YEAR: "NV"}},
            },
        }
    )
    assert list(
        sim_set.calculate(
            "medicaid_ltss_is_month_of_marital_separation", PERIOD
        ).astype(bool)
    ) == [False, False, True, False]
    CoreSim.set_input(
        sim_set,
        "medicaid_ltss_is_month_of_marital_separation",
        PERIOD,
        [True, True, False, True],
    )
    assert list(
        sim_set.calculate(
            "medicaid_ltss_is_month_of_marital_separation", PERIOD
        ).astype(bool)
    ) == [True, True, False, True]

    # P2 #4: Metadata-only `defined_for` reform on marital separation is honored.
    class _SepDefinedForReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(Variable):
                defined_for = "is_ssi_aged_blind_disabled"

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    sim_df = Simulation(
        reform=_SepDefinedForReform,
        situation={
            "people": {
                "exp_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "masked_omit": {
                    "age": {YEAR: 40},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["exp_row"]},
                "m2": {"members": ["masked_omit"]},
            },
            "households": {
                "h1": {"members": ["exp_row"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["masked_omit"], "state_code": {YEAR: "NV"}},
            },
        },
    )
    assert list(
        sim_df.calculate("medicaid_ltss_is_month_of_marital_separation", PERIOD).astype(
            bool
        )
    ) == [False, False]

    # P2 #5: Annual calculation honors December abolition without reapplying January fallback.
    class _DecAbolReform(Reform):
        def apply(self):
            self.parameters.gov.abolitions.medicaid_ltss_is_month_of_marital_separation.update(
                start="2026-12-01", value=True
            )

    sim_ab = Simulation(
        reform=_DecAbolReform,
        situation={
            "people": {
                "exp_row": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-12": True
                    },
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-12": False},
                },
                "omit_row": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-12": True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["exp_row"]},
                "m2": {"members": ["omit_row"]},
            },
            "households": {
                "h1": {"members": ["exp_row"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["omit_row"], "state_code": {YEAR: "NV"}},
            },
        },
    )
    assert list(
        sim_ab.calculate(
            "medicaid_ltss_is_month_of_marital_separation", "2026-12"
        ).astype(bool)
    ) == [False, False]
    assert list(
        sim_ab.calculate("medicaid_ltss_is_month_of_marital_separation", YEAR).astype(
            bool
        )
    ) == [False, False]


def test_batch7_round26_regressions():
    """Verify all 4 Batch 7 Round-26 code fixes (shadowed disk cache provenance & raw memory cache un-shadowing, counterfactual branch late separation marker retention, defined_for + future end sparse fallback, and pathway honoring marital-separation abolition)."""
    from policyengine_core import periods as pe_p
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1a & #1b: Shadowed disk raw cache is not promoted into user input, and raw memory cache does not keep hiding genuine disk user input.
    class _MemDiskStorage:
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

    # 1a: Shadowed disk raw cache (NOT in _user_input_keys) stays non-input on default & named branches.
    sim_prov = Simulation(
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
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    h_p = sim_prov.get_holder("medicaid_ltss_special_income_limit")
    h_p._disk_storage = _MemDiskStorage()
    h_p._disk_storage.put(
        np.array([1234.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    h_p._memory_storage.put(
        np.array([2982.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=True,
    )
    sim_prov.delete_arrays("medicaid_ltss_waiver", PERIOD)
    uik_after = getattr(sim_prov, "_user_input_keys", set())
    assert (
        "medicaid_ltss_special_income_limit",
        "default",
        pe_p.period(PERIOD),
    ) not in uik_after
    assert float(h_p.get_array(pe_p.period(PERIOD))[0]) == 1234.0

    # 1b: Genuine disk user input shadowed by a raw memory cache is un-shadowed on cleanup.
    sim_unsh = Simulation(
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
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    h_u = sim_unsh.get_holder("medicaid_ltss_special_income_limit")
    h_u._disk_storage = _MemDiskStorage()
    sim_unsh.set_input("medicaid_ltss_special_income_limit", PERIOD, [2500.0])
    # Move genuine user input to disk and put a raw memory cache over it.
    h_u._disk_storage.put(
        np.array([2500.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    h_u._user_input_storage = {("default", PERIOD): (pe_p.period(PERIOD), {"disk"})}
    h_u._memory_storage.put(
        np.array([9999.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    sim_unsh.delete_arrays("medicaid_ltss_waiver", PERIOD)
    assert float(h_u.get_array(pe_p.period(PERIOD))[0]) == 2500.0

    # P2 #2: Late set_input separation marker survives counterfactual branch cleanup (NV couple stays SPECIAL_INCOME).
    sim_cf = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "b": {
                    "age": {YEAR: 73},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_cf.set_input(
        "medicaid_ltss_is_month_of_marital_separation", PERIOD, [False, False]
    )
    assert "medicaid_ltss_marital_separation_explicit_marker" in getattr(
        sim_cf, "input_variables", []
    )
    br_cf = sim_cf.get_branch("cf_nv_sep")
    # Simulate branch cleanup deleting variables outside input_variables.
    in_vars = set(getattr(br_cf, "input_variables", []))
    for vn in (
        "medicaid_ltss_marital_separation_explicit_marker",
        "medicaid_ltss_financial_pathway",
    ):
        if vn not in in_vars:
            br_cf.delete_arrays(vn)
    assert (
        br_cf.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # P2 #3a & #3b: defined_for + future end preserve valid sparse fallback.
    class _DefForAndFutureEndReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(Variable):
                defined_for = "is_blind"
                end = "2026-12-31"

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    sim_df = Simulation(
        reform=_DefForAndFutureEndReform,
        situation={
            "people": {
                "exp_false": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "omit_def_true": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "omit_def_false": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["exp_false"]},
                "m2": {"members": ["omit_def_true"]},
                "m3": {"members": ["omit_def_false"]},
            },
            "households": {
                "h1": {"members": ["exp_false"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["omit_def_true"], "state_code": {YEAR: "NV"}},
                "h3": {"members": ["omit_def_false"], "state_code": {YEAR: "NV"}},
            },
        },
    )
    assert list(
        sim_df.calculate("medicaid_ltss_is_month_of_marital_separation", PERIOD).astype(
            bool
        )
    ) == [False, True, False]

    # P2 #4: Financial pathway honors December abolition of marital separation flag for jointly admitted NV couple.
    class _NvDecAbolReform(Reform):
        def apply(self):
            self.parameters.gov.abolitions.medicaid_ltss_is_month_of_marital_separation.update(
                start="2026-12-01", value=True
            )

    sim_pw_ab = Simulation(
        reform=_NvDecAbolReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-12": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-12": 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-12": True
                    },
                },
                "b": {
                    "age": {YEAR: 73},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-12": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-12": 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-12": True
                    },
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    assert (
        sim_pw_ab.calculate(
            "medicaid_ltss_financial_pathway", "2026-12"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )


def test_batch7_round27_regressions():
    """Verify all 6 Batch 7 Round-27 P2 fixes (branch replay snapshot & cross-branch disk un-shadowing, plain CoreSimulation counterfactual separation preservation, mixed defined_for direct-input precedence, expired separation carry-forward suppression, and O(1) non-LTSS counterfactual speed)."""
    import numpy as np
    from policyengine_core import periods as pe_periods
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation import Simulation as CoreSimulation
    from policyengine_us.system import system as _us_system
    from policyengine_us.variables.household.marginal_tax_rate_helpers import (
        apply_perturbation,
        prepare_perturbation,
    )

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1: Named-branch cleanup uses the branch's own replay snapshot (a post-branch
    # parent write cannot promote a child's raw disk cache), and un-shadows a genuine
    # inherited parent disk user input hidden by a child raw memory cache.
    sim_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_br.calculate("medicaid_ltss_financial_pathway", PERIOD)
    child = sim_br.get_branch("named_child")
    # Write on live parent AFTER branching must NOT promote a raw cache on child.
    p_obj = pe_periods.period(PERIOD)
    var_test = "medicaid_ltss_reported_gross_unearned_income"
    sim_br.set_input(var_test, PERIOD, [2_500.0])
    ch_h = child.get_holder(var_test)
    # Create a mock disk storage with a genuine inherited default-branch disk user input
    # shadowed by a raw non-user-input memory cache on child.
    orig_disk = ch_h._disk_storage
    orig_mem = ch_h._memory_storage

    class _MockStorage:
        def __init__(self, initial=None):
            self._d = dict(initial or {})
            self._der = set()
            self._inputs = {}
            self._files = {f"{b}_{p}": True for b, p in self._d}
            self._derived = set()

        def _forget_dropped_keys(self):
            pass

        def mark_derived_except(self, kept):
            pass

        def drop_computed(self, since=None):
            return 0

        def inputs_since(self, since=None):
            return []

        def delete_non_inputs(self, *args, **kwargs):
            return 0

        def has(self, p, b="default"):
            return (b, p) in self._d

        def is_derived(self, p, b="default"):
            return (b, p) in self._der

        def get(self, p, b="default"):
            return self._d.get((b, p))

        def put(self, val, p, b="default", derived=False, sequence_number=None):
            self._d[(b, p)] = val
            self._files[f"{b}_{p}"] = True
            if derived:
                self._der.add((b, p))
            else:
                self._der.discard((b, p))

        def delete(self, p=None, b="default"):
            for k in list(self._d):
                if k[0] == b and (p is None or k[1] == p):
                    self._d.pop(k, None)
                    self._der.discard(k)
                    self._files.pop(f"{k[0]}_{k[1]}", None)

        def get_known_branch_periods(self):
            return list(self._d.keys())

        def get_known_periods(self, b="default"):
            return [p for sb, p in self._d if sb == b]

    disk_st = _MockStorage({("default", p_obj): np.array([2_000.0], dtype=np.float32)})
    ch_h._disk_storage = disk_st
    ch_h._memory_storage.delete(p_obj, "default")
    ch_h._memory_storage.put(
        np.array([9_999.0], dtype=np.float32),
        p_obj,
        "named_child",
        derived=False,
    )
    ch_h._record_input_storage(p_obj, "default", "disk", is_input=True)
    try:
        # Trigger invalidation on child: child's raw memory cache shadows parent's
        # genuine disk input (recorded in child's replay snapshot at default) and must
        # be cleared without being promoted to a user input.
        child.set_input("medicaid_ltss_is_month_of_marital_separation", PERIOD, [False])
        assert not ch_h._memory_storage.has(p_obj, "named_child")
        assert disk_st.has(p_obj, "default")
    finally:
        ch_h._disk_storage = orig_disk
        ch_h._memory_storage = orig_mem

    # P2 #2: Counterfactual cleanup on a plain CoreSimulation preserves late separation inputs.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    core_sim = SimulationBuilder().build_from_dict(
        _us_system,
        {
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "b": {
                    "age": {YEAR: 73},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    core_sim.set_input(
        "medicaid_ltss_is_month_of_marital_separation", PERIOD, [False, False]
    )
    assert (
        core_sim.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    pert = prepare_perturbation(core_sim, YEAR, {})
    cf_br = core_sim.get_branch("cf_plain_core")
    apply_perturbation(cf_br, YEAR, pert)
    assert (
        cf_br.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # P2 #3: Adding an unrelated person who omits the separation flag does NOT change
    # an explicitly supplied Nevada couple's result under `defined_for`.
    class _DefForSepReform(Reform):
        def apply(self):
            self.update_variable(
                type(
                    "medicaid_ltss_is_month_of_marital_separation",
                    (
                        _us_system.variables[
                            "medicaid_ltss_is_month_of_marital_separation"
                        ].__class__,
                    ),
                    {"defined_for": "is_blind"},
                )
            )

    def _run_nv_def_for(include_omitted_row):
        people = {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_marital_separation": {PERIOD: True},
            },
            "b": {
                "age": {YEAR: 73},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_marital_separation": {PERIOD: True},
            },
        }
        mus = {"m1": {"members": ["a", "b"]}}
        hhs = {"h1": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}}
        if include_omitted_row:
            people["c"] = {
                "age": {YEAR: 70},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
            }
            mus["m2"] = {"members": ["c"]}
            hhs["h2"] = {"members": ["c"], "state_code": {YEAR: "NV"}}
        s = Simulation(
            reform=_DefForSepReform,
            situation={"people": people, "marital_units": mus, "households": hhs},
        )
        return s.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]

    assert _run_nv_def_for(False) == "UNMODELED"
    assert _run_nv_def_for(True) == "UNMODELED"

    # P2 #4: An expired separation flag (`end="2026-06-30"`) with a June-only True input
    # does NOT carry forward into July to force UNMODELED, and using update_variable
    # keeps the shared baseline variable object isolated.
    class _EndSepReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(
                _us_system.variables[
                    "medicaid_ltss_is_month_of_marital_separation"
                ].__class__
            ):
                end = "2026-06-30"

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    sim_exp = Simulation(
        reform=_EndSepReform,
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
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-06": True},
                },
                "b": {
                    "age": {YEAR: 73},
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
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-06": True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    assert (
        sim_exp.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    # Confirm baseline variable was NOT mutated by _EndSepReform (fresh unreformed NV couple in July stays UNMODELED).
    sim_base_nv = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-07": True},
                },
                "b": {
                    "age": {YEAR: 73},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-07": True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    assert (
        sim_base_nv.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "UNMODELED"
    )

    # P2 #1 (disk-spill tier): A raw non-user-input cache spilled to child's disk storage
    # shadowing an inherited parent disk user input is also removed on cleanup.
    sim_br2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_br2.calculate("medicaid_ltss_financial_pathway", PERIOD)
    child2 = sim_br2.get_branch("named_child_disk")
    ch2_h = child2.get_holder(var_test)
    orig_d2 = ch2_h._disk_storage
    orig_m2 = ch2_h._memory_storage
    disk_st2 = _MockStorage(
        {
            ("default", p_obj): np.array([2_000.0], dtype=np.float32),
            ("named_child_disk", p_obj): np.array([9_999.0], dtype=np.float32),
        }
    )
    ch2_h._disk_storage = disk_st2
    ch2_h._memory_storage.delete(p_obj, "default")
    ch2_h._memory_storage.delete(p_obj, "named_child_disk")
    ch2_h._record_input_storage(p_obj, "default", "disk", is_input=True)
    try:
        child2.set_input(
            "medicaid_ltss_is_month_of_marital_separation", PERIOD, [False]
        )
        assert not disk_st2.has(p_obj, "named_child_disk")
        assert disk_st2.has(p_obj, "default")
    finally:
        ch2_h._disk_storage = orig_d2
        ch2_h._memory_storage = orig_m2

    # R29 P2 #1: default_value=True-only reform (baseline formula still active) keeps
    # Nevada couple results independent of unrelated households supplying explicit False.
    class _DefaultTrueSepReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(
                _us_system.variables[
                    "medicaid_ltss_is_month_of_marital_separation"
                ].__class__
            ):
                default_value = True

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    def _run_nv_default_true(include_unrelated):
        people = {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: False},
            },
            "b": {
                "age": {YEAR: 73},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: False},
            },
        }
        mus = {"m": {"members": ["a", "b"]}}
        hhs = {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}}
        if include_unrelated:
            people["u"] = {
                "age": {YEAR: 70},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
            }
            mus["mu"] = {"members": ["u"]}
            hhs["hu"] = {"members": ["u"], "state_code": {YEAR: "NV"}}
        s = Simulation(
            reform=_DefaultTrueSepReform,
            situation={"people": people, "marital_units": mus, "households": hhs},
        )
        return list(
            s.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[:2]
        )

    assert _run_nv_default_true(False) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert _run_nv_default_true(True) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R29 P2 #2: Restored simulation missing _ltss_ever_computed/_ltss_has_any_input flags
    # still invalidates cached LTSS outputs when a July source input is deleted.
    sim_rest = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 70.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    assert float(
        sim_rest.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(70.0)
    del sim_rest._ltss_ever_computed
    del sim_rest._ltss_has_any_input
    sim_rest.delete_arrays("medicaid_ltss_reported_gross_unearned_income", PERIOD)
    assert float(
        sim_rest.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0)

    # R30/31 P2 #1: Retrieving an existing branch via get_branch() from an inactive parent
    # (parent has NO LTSS inputs and has never computed LTSS, so parent._ltss_has_any_input
    # and parent._ltss_ever_computed are both False) preserves the branch's LTSS tracking
    # flags so subsequent delete_arrays invalidates cache instead of leaving stale $70.
    sim_br_par = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    assert not getattr(sim_br_par, "_ltss_has_any_input", False)
    assert not getattr(sim_br_par, "_ltss_ever_computed", False)
    br_cached = sim_br_par.get_branch("existing_ltss")
    br_cached.set_input("medicaid_ltss_setting", PERIOD, ["INSTITUTIONAL"])
    br_cached.set_input("medicaid_ltss_waiver", PERIOD, ["NONE"])
    br_cached.set_input("medicaid_ltss_non_delaware_assistance_unit_size", PERIOD, [1])
    br_cached.set_input("medicaid_ltss_reported_gross_unearned_income", PERIOD, [70.0])
    assert float(
        br_cached.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(70.0)
    # Re-retrieve existing branch from inactive parent (both parent flags remain False).
    br_again = sim_br_par.get_branch("existing_ltss")
    assert br_again is br_cached
    assert getattr(br_again, "_ltss_has_any_input", False)
    assert getattr(br_again, "_ltss_ever_computed", False)
    br_again.delete_arrays("medicaid_ltss_reported_gross_unearned_income", PERIOD)
    assert float(
        br_again.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0)

    # R32 P2 #1: Inferred marital units (when marital_units is omitted) must NOT pair a
    # 45-year-old parent with an infant supplying monthly_age=0 (and omitting age) as spouses;
    # both NV and SC must keep the infant UNMODELED and ineligible.
    for st in ("NV", "SC"):
        sim_inf_mu = Simulation(
            situation={
                "people": {
                    "parent": {
                        "age": {YEAR: 45},
                    },
                    "infant": {
                        "monthly_age": {PERIOD: 0},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    },
                },
                "tax_units": {"tu": {"members": ["parent", "infant"]}},
                "households": {
                    "hh": {"members": ["parent", "infant"], "state_code": {YEAR: st}}
                },
            }
        )
        assert (
            sim_inf_mu.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[1]
            == "UNMODELED"
        )
        assert not bool(
            sim_inf_mu.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[1]
        )

    # R32 P2 #2: NumPy integer axis index (np.int64(0)) on monthly_age via Core
    # SimulationBuilder sets the explicit monthly_age marker so an explicit 0-age
    # NV row stays UNMODELED instead of falling back to default annual age=40.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    sim_np_idx = SimulationBuilder().build_from_entities(
        _us_system,
        {
            "people": {
                "infant": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["infant"]}},
            "households": {"h": {"members": ["infant"], "state_code": {YEAR: "NV"}}},
            "axes": [
                [
                    {
                        "name": "monthly_age",
                        "index": np.int64(0),
                        "min": 0,
                        "max": 2,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    assert (
        sim_np_idx.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        sim_np_idx.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # R33 P2 #1 & #2: All five monthly_age / axis marital-unit inference edge cases
    # (married-family branch with axis, axis overwriting direct monthly_age in same
    # period, descending axis min=18 max=0, cross-year parent 2025 age + 2026-07
    # infant monthly_age, and numeric string monthly_age="0") keep NV & SC infants
    # UNMODELED / False rather than inferring an adult spouse.
    for st in ("NV", "SC"):
        # (a) Married-family branch with monthly_age axis
        sim_fam_ax = Simulation(
            situation={
                "people": {
                    "parent": {"age": {YEAR: 45}},
                    "infant": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    },
                },
                "families": {
                    "f": {"members": ["parent", "infant"], "is_married": {YEAR: True}}
                },
                "tax_units": {"tu": {"members": ["parent", "infant"]}},
                "households": {
                    "hh": {"members": ["parent", "infant"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 0,
                            "max": 18,
                            "count": 2,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        assert (
            sim_fam_ax.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[1]
            == "UNMODELED"
        )
        assert not bool(
            sim_fam_ax.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[1]
        )

        # (b) Axis overwriting direct monthly_age=40 in same period + descending axis (18 -> 0)
        sim_desc_ov = Simulation(
            situation={
                "people": {
                    "parent": {"age": {YEAR: 45}},
                    "infant": {
                        "monthly_age": {PERIOD: 40},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    },
                },
                "tax_units": {"tu": {"members": ["parent", "infant"]}},
                "households": {
                    "hh": {"members": ["parent", "infant"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 18,
                            "max": 0,
                            "count": 2,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        # Cell 1 (person index 3) has monthly_age=0 (descending end).
        assert (
            sim_desc_ov.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[3]
            == "UNMODELED"
        )
        assert not bool(
            sim_desc_ov.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[3]
        )

        # (c) Cross-year parent age: {2025: 45} + infant monthly_age: {2026-07: "0"}
        sim_xy_str = Simulation(
            situation={
                "people": {
                    "parent": {"age": {"2025": 45}},
                    "infant": {
                        "monthly_age": {PERIOD: "0"},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    },
                },
                "tax_units": {"tu": {"members": ["parent", "infant"]}},
                "households": {
                    "hh": {
                        "members": ["parent", "infant"],
                        "state_code": {"2025": st, YEAR: st},
                    }
                },
            }
        )
        assert (
            sim_xy_str.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[1]
            == "UNMODELED"
        )
        assert not bool(
            sim_xy_str.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[1]
        )


def test_batch7_round34_regressions():
    """Verify Batch 7 Round-34 fixes (tuple axes & index=None explicit marker, count=1 axis ignoring max, overwritten earlier minor axis, swept adult age-order reversal ambiguity, null is_child / expression '1 - 1' / annual age=18 with monthly_age=17.9, and NV/SC Jan-1 birthday December attainment month)."""
    YEAR = "2026"
    PERIOD = "2026-07"

    for st in ("NV", "SC"):
        # P2 #2: Tuple axes and index=None set explicit monthly_age marker so age=0 stays UNMODELED.
        sim_tup = Simulation(
            situation={
                "people": {
                    "infant": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    }
                },
                "marital_units": {"m": {"members": ["infant"]}},
                "households": {"h": {"members": ["infant"], "state_code": {YEAR: st}}},
                "axes": (
                    (
                        {
                            "name": "monthly_age",
                            "index": None,
                            "min": 0,
                            "max": 1,
                            "count": 2,
                            "period": PERIOD,
                        },
                    ),
                ),
            }
        )
        assert (
            sim_tup.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
            == "UNMODELED"
        )
        assert not bool(
            sim_tup.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
                0
            ]
        )

        # P2 #3a: One-point axis (count=1, min=38, max=0) stores only 38 -> valid couple preserved.
        sim_c1 = Simulation(
            situation={
                "people": {
                    "spouse_a": {"age": {YEAR: 42}},
                    "spouse_b": {},
                },
                "families": {
                    "f": {
                        "members": ["spouse_a", "spouse_b"],
                        "is_married": {YEAR: True},
                    }
                },
                "tax_units": {"tu": {"members": ["spouse_a", "spouse_b"]}},
                "households": {
                    "h": {"members": ["spouse_a", "spouse_b"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 38,
                            "max": 0,
                            "count": 1,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        assert int(sim_c1.populations["marital_unit"].count) == 1

        # P2 #3b: Later axis overwrites earlier minor axis -> valid couple preserved.
        sim_ov = Simulation(
            situation={
                "people": {
                    "spouse_a": {"age": {YEAR: 42}},
                    "spouse_b": {},
                },
                "families": {
                    "f": {
                        "members": ["spouse_a", "spouse_b"],
                        "is_married": {YEAR: True},
                    }
                },
                "tax_units": {"tu": {"members": ["spouse_a", "spouse_b"]}},
                "households": {
                    "h": {"members": ["spouse_a", "spouse_b"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 0,
                            "max": 5,
                            "count": 2,
                            "period": PERIOD,
                        },
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 38,
                            "max": 40,
                            "count": 2,
                            "period": PERIOD,
                        },
                    ]
                ],
            }
        )
        # 2 cells x 1 marital unit per cell = 2 marital units (not 4 singletons).
        assert int(sim_ov.populations["marital_unit"].count) == 2

        # P2 #3c: Swept adult changes age order among 3 adults -> ambiguous, no pinned spouse.
        sim_swap = Simulation(
            situation={
                "people": {
                    "a": {"age": {YEAR: 50}},
                    "b": {"age": {YEAR: 40}},
                    "c": {},
                },
                "tax_units": {"tu": {"members": ["a", "b", "c"]}},
                "households": {
                    "h": {"members": ["a", "b", "c"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 2,
                            "min": 30,
                            "max": 45,
                            "count": 2,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        # 2 cells x 3 singletons = 6 marital units.
        assert int(sim_swap.populations["marital_unit"].count) == 6

        # P2 #4: Null is_child, expression "1 - 1", and annual age=18 + monthly_age=17.9
        # all recognize minority and prevent false spouse pairing in married families.
        for child_inputs in (
            {"is_child": {YEAR: None}, "monthly_age": {PERIOD: 0}},
            {"monthly_age": {PERIOD: "1 - 1"}},
            {"age": {YEAR: 18}, "monthly_age": {PERIOD: 17.9}},
        ):
            sim_min = Simulation(
                situation={
                    "people": {
                        "parent": {"age": {YEAR: 45}},
                        "child": {
                            **child_inputs,
                            "is_ssi_aged_blind_disabled": {YEAR: True},
                            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                            "medicaid_ltss_waiver": {PERIOD: "NONE"},
                            "medicaid_ltss_non_delaware_assistance_unit_size": {
                                PERIOD: 1
                            },
                            "medicaid_ltss_is_month_of_institutional_admission": {
                                PERIOD: True
                            },
                        },
                    },
                    "families": {
                        "f": {
                            "members": ["parent", "child"],
                            "is_married": {YEAR: True},
                        }
                    },
                    "tax_units": {"tu": {"members": ["parent", "child"]}},
                    "households": {
                        "h": {"members": ["parent", "child"], "state_code": {YEAR: st}}
                    },
                }
            )
            assert (
                sim_min.calculate(
                    "medicaid_ltss_financial_pathway", PERIOD
                ).decode_to_str()[1]
                == "UNMODELED"
            )
            assert not bool(
                sim_min.calculate(
                    "is_medicaid_ltss_financial_threshold_eligible", PERIOD
                )[1]
            )

        # P2 #5: Unmarried applicant born Jan 1, 2009 attains age 18 on Dec 31, 2026
        # (20 CFR 416.120(c)(4); SSA POMS SI 01310.115): Dec 2026 is still the attainment
        # month -> UNMODELED / False; Jan 2027 clears deeming -> SPECIAL_INCOME / True;
        # born Jan 1, 2008 in Dec 2026 cleared a year earlier -> SPECIAL_INCOME / True.
        sim_dec = Simulation(
            situation={
                "people": {
                    "jan1_2009": {
                        "birth_year": {YEAR: 2009},
                        "social_security_birth_month": {YEAR: 1},
                        "social_security_birth_day": {YEAR: 1},
                        "monthly_age": {"2026-12": 18, "2027-01": 18},
                        "is_ssi_aged_blind_disabled": {YEAR: True, "2027": True},
                        "medicaid_ltss_setting": {
                            "2026-12": "INSTITUTIONAL",
                            "2027-01": "INSTITUTIONAL",
                        },
                        "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-12": 1,
                            "2027-01": 1,
                        },
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            "2026-12": True,
                            "2027-01": True,
                        },
                    },
                    "jan1_2008": {
                        "birth_year": {YEAR: 2008},
                        "social_security_birth_month": {YEAR: 1},
                        "social_security_birth_day": {YEAR: 1},
                        "monthly_age": {"2026-12": 18},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {"2026-12": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-12": 1
                        },
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            "2026-12": True
                        },
                    },
                },
                "marital_units": {
                    "m1": {"members": ["jan1_2009"]},
                    "m2": {"members": ["jan1_2008"]},
                },
                "households": {
                    "h1": {
                        "members": ["jan1_2009"],
                        "state_code": {YEAR: st, "2027": st},
                    },
                    "h2": {"members": ["jan1_2008"], "state_code": {YEAR: st}},
                },
            }
        )
        assert list(
            sim_dec.calculate(
                "medicaid_ltss_financial_pathway", "2026-12"
            ).decode_to_str()
        ) == ["UNMODELED", "SPECIAL_INCOME"]
        assert list(
            sim_dec.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", "2026-12"
            ).astype(bool)
        ) == [False, True]
        assert (
            sim_dec.calculate(
                "medicaid_ltss_financial_pathway", "2027-01"
            ).decode_to_str()[0]
            == "SPECIAL_INCOME"
        )
        assert bool(
            sim_dec.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", "2027-01"
            )[0]
        )
