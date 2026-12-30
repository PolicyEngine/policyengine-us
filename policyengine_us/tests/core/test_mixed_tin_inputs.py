"""Compare Core's mixed input arrays with independent household simulations."""

import pytest
from policyengine_us import Simulation
from policyengine_us.reforms.congress.afa.afa_other_dependent_credit import (
    afa_other_dependent_credit,
)

# Vary state by year so the same simulations exercise each state's formulas.
STATES = {
    2017: "NY",
    2023: "CO",
    2024: "IL",
    2025: "DC",
    2026: "DC",
    2027: "WA",
    2028: "WA",
}
BASELINE = {
    2017: ["meets_ctc_child_identification_requirements"],
    2023: ["co_eitc"],
    2024: [
        "il_eitc",
        "taxpayer_has_tin",
        "filer_meets_ctc_identification_requirements",
    ],
    2025: [
        "ctc_adult_individual_maximum",
        "meets_american_opportunity_credit_identification_requirements",
        "meets_lifetime_learning_credit_identification_requirements",
        "me_section_24_dependent",
        "ny_escc_qualifying_child",
        "dc_eitc_has_qualifying_child",
        "dc_eitc_with_qualifying_child",
    ],
    2026: ["dc_eitc_without_qualifying_child"],
    # Before the household-size floor can mask a change in child count.
    2027: ["wa_working_families_tax_credit_maximum_qualifying_income"],
    2028: [
        "wa_working_families_tax_credit",
        "wa_working_families_tax_credit_age_expansion_eligible",
    ],
}
AFA = {2025: ["afa_specified_child", "other_dependent_credit_maximum"]}


def _results(households, variables, reform):
    people, units, homes = {}, {}, {}
    years = variables.keys()
    for name, value in households:
        members = []
        for role, age in (("head", 40), ("child", 7), ("adult", 22)):
            member = f"{name}_{role}"
            members.append(member)
            people[member] = {
                "age": dict.fromkeys(years, age),
                "is_tax_unit_dependent": dict.fromkeys(years, role != "head"),
                "is_tax_unit_head": dict.fromkeys(years, role == "head"),
                # In 2025 keep the filer eligible to isolate dependent checks.
                name: {
                    year: True if year == 2025 and role == "head" else value
                    for year in years
                },
            }
            if 2026 in years:
                # Exercise DC's childless schedule for both households.
                people[member]["is_eitc_qualifying_child"] = {2026: False}
        people[members[0]]["employment_income"] = dict.fromkeys(years, 10_000)
        units[name] = {"members": members}
        homes[name] = {"members": members, "state_code": {y: STATES[y] for y in years}}
    simulation = Simulation(
        situation={"people": people, "tax_units": units, "households": homes},
        reform=reform,
    )
    return {
        variable: simulation.calculate(variable, year).tolist()
        for year, names in variables.items()
        for variable in names
    }


@pytest.mark.parametrize(
    "variables,reform",
    [(BASELINE, None), (AFA, afa_other_dependent_credit)],
    ids=["baseline", "afa"],
)
@pytest.mark.parametrize(
    "first,second", [("has_itin", "has_tin"), ("has_tin", "has_itin")]
)
def test_mixed_tin_inputs_match_separate_households(first, second, variables, reform):
    pair = [(first, False), (second, True)]
    left, right = [_results([household], variables, reform) for household in pair]
    # Avoid vacuous comparisons on inactive or ineligible credits.
    assert not [name for name in left if left[name] == right[name]]
    mixed = _results(pair, variables, reform)
    assert mixed == {name: left[name] + right[name] for name in mixed}
