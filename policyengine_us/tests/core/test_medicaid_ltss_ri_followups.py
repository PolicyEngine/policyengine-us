import pytest

from policyengine_us import Simulation

JULY = "2026-07"
PATHWAY = "medicaid_ltss_financial_pathway"
INCOME_ELIGIBLE = "is_medicaid_ltss_income_eligible"
CSRA = "medicaid_ltss_csra"
CSRA_ALIAS = "medicaid_ltss_csra_override"
RESOURCE_ELIGIBLE = "medicaid_ltss_csra_resource_eligible"


def _situation(*rows):
    people = {
        f"p{i}": {
            "age": {2026: 75},
            "is_ssi_aged_blind_disabled": {2026: True},
            "medicaid_ltss_setting": {JULY: "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {JULY: "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {JULY: 1},
            **row,
        }
        for i, row in enumerate(rows)
    }
    return {
        "people": people,
        "marital_units": {p: {"members": [p]} for p in people},
        "households": {p: {"members": [p], "state_code": {2026: "RI"}} for p in people},
    }


def test_ri_runtime_gross_residual_does_not_change_explicit_adjusted_income():
    simulation = Simulation(
        situation=_situation(
            {
                "medicaid_ltss_qit_adjusted_unearned_income": {JULY: 3_002.01},
                "medicaid_ltss_reported_gross_unearned_income": {JULY: 262_144.02},
                "medicaid_ltss_cost_of_care": {JULY: 2_500},
            }
        )
    )
    simulation.set_input("medicaid_ltss_gross_unearned_income", JULY, [262_144.02])
    # $3,002.01 less $20 exceeds $2,982, and $407.01 remains after care and PNA.
    result = (
        simulation.calculate(PATHWAY, JULY).decode_to_str().tolist(),
        simulation.calculate(INCOME_ELIGIBLE, JULY).tolist(),
    )
    assert result == (["INSTITUTIONAL_MEDICALLY_NEEDY"], [True])


def _csra_inputs(**overrides):
    return {
        "medicaid_ltss_has_community_spouse": {JULY: True},
        "medicaid_ltss_is_initial_eligibility_determination": {JULY: True},
        "medicaid_ltss_reported_gross_unearned_income": {JULY: 2_000},
        "medicaid_ltss_countable_resources_cents": {JULY: 400_000},
        "medicaid_ltss_community_spouse_countable_resources_cents": {JULY: 3_450_000},
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
            JULY: 3_400_000
        },
        **overrides,
    }


@pytest.mark.parametrize("alias_period", [JULY, "month:2026-07"])
def test_ri_csra_alias_wins_for_equivalent_month(alias_period):
    simulation = Simulation(
        situation=_situation(
            _csra_inputs(**{CSRA: {JULY: 34_000}, CSRA_ALIAS: {alias_period: 35_000}})
        )
    )
    # The $35,000 allowance plus the $4,000 applicant limit covers $38,500.
    assert simulation.calculate(RESOURCE_ELIGIBLE, JULY).tolist() == [True]


def test_ri_csra_alias_amount_isolated_from_other_household():
    simulation = Simulation(
        situation=_situation(
            _csra_inputs(**{CSRA: {JULY: 34_000}}),
            _csra_inputs(**{CSRA_ALIAS: {JULY: 35_000}}),
        )
    )
    assert simulation.calculate(RESOURCE_ELIGIBLE, JULY).tolist() == [False, True]


def test_ri_deleting_calculated_canonical_csra_preserves_alias():
    simulation = Simulation(
        situation=_situation(_csra_inputs(**{CSRA_ALIAS: {JULY: 35_000}}))
    )
    assert simulation.calculate(RESOURCE_ELIGIBLE, JULY).tolist() == [True]
    simulation.get_holder(CSRA).delete_arrays(JULY)
    assert simulation.calculate(RESOURCE_ELIGIBLE, JULY).tolist() == [True]


def test_ri_csra_alias_caps_awaiting_transfer():
    simulation = Simulation(
        situation=_situation(
            _csra_inputs(
                medicaid_ltss_is_initial_eligibility_determination={JULY: False},
                medicaid_ltss_csra={JULY: 34_000},
                medicaid_ltss_csra_override={JULY: 35_000},
                medicaid_ltss_countable_resources_cents={JULY: 3_850_000},
                medicaid_ltss_community_spouse_countable_resources_cents={JULY: 0},
                medicaid_ltss_csra_resources_awaiting_transfer_cents={JULY: 3_500_000},
            )
        )
    )
    # The $35,000 pending transfer leaves $3,500 within the $4,000 limit.
    assert simulation.calculate(RESOURCE_ELIGIBLE, JULY).tolist() == [True]


def test_ri_zero_csra_requires_an_explicit_input():
    common = {
        "medicaid_ltss_community_spouse_countable_resources_cents": {JULY: 3_000_000}
    }
    simulation = Simulation(
        situation=_situation(
            _csra_inputs(**common, medicaid_ltss_csra={JULY: 0}),
            _csra_inputs(
                **common,
                medicaid_ltss_csra={JULY: 34_000},
                medicaid_ltss_csra_override={JULY: 0},
            ),
            _csra_inputs(**common),
        )
    )
    # The statutory allowance covers the third row's $34,000 combined resources.
    assert simulation.calculate(RESOURCE_ELIGIBLE, JULY).tolist() == [
        False,
        False,
        True,
    ]
