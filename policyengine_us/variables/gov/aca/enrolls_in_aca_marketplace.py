from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium import (
    coverage_family_selected_plan_premium,
)

# State Marketplace premium assistance programs modeled at the TaxUnit/YEAR
# level (none depend on enrolls_in_aca_marketplace or selected-plan premiums).
# None of these programs are active before 2015 in policyengine-us.
STATE_MARKETPLACE_PREMIUM_SUBSIDIES = (
    "assigned_ca_premium_subsidy",
    "assigned_co_premium_assistance",
    "ct_covered_connecticut",
    "assigned_ct_temporary_premium_assistance",
    "ma_connector_care",
    "md_premium_assistance",
    "nj_njhps",
    "assigned_nm_premium_assistance",
    "assigned_nm_puente_health_premium_assistance",
    "assigned_ri_rimap",
    "vt_premium_assistance",
    "wa_cascade_care_savings",
)


def has_aca_marketplace_subsidy(tax_unit, period, parameters):
    """Return whether each tax unit receives a positive federal or state Marketplace subsidy."""
    assigned_ptc = tax_unit("assigned_aca_ptc", period)
    has_federal_ptc = assigned_ptc > 0
    if parameters(period).gov.contrib.aca.minimum_premium.in_effect:
        # Under the minimum-premium reform, usable credit is zero when the
        # coverage family's selected plan premium does not exceed the minimum.
        unconditional_cfp = coverage_family_selected_plan_premium(
            tax_unit, period, parameters, use_enrollment_gate=False
        )
        min_prem = tax_unit("aca_ptc_minimum_premium", period)
        has_federal_ptc = has_federal_ptc & (unconditional_cfp > min_prem)

    if period.start.year >= 2015:
        has_state_subsidy = (
            add(tax_unit, period, STATE_MARKETPLACE_PREMIUM_SUBSIDIES) > 0
        )
        return has_federal_ptc | has_state_subsidy
    return has_federal_ptc


class enrolls_in_aca_marketplace(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Tax unit enrolls in ACA Marketplace coverage"
    documentation = (
        "Derived indicator for whether a tax unit enrolls in ACA Marketplace "
        "coverage. Requires at least one Marketplace-eligible member "
        "(is_aca_marketplace_enrollee), subsidized take-up "
        "(takes_up_aca_if_eligible), and either a positive federal or state "
        "Marketplace premium subsidy or unsubsidized take-up "
        "(takes_up_unsubsidized_aca_marketplace). To control Marketplace "
        "take-up in inputs, set takes_up_aca_if_eligible and "
        "takes_up_unsubsidized_aca_marketplace."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/45/155.305#a",
        "https://www.law.cornell.edu/uscode/text/26/36B",
    )

    def formula(tax_unit, period, parameters):
        return False

    def formula_2014(tax_unit, period, parameters):
        person = tax_unit.members
        if has_input_for_period(tax_unit.simulation, "pays_aca_premium", period):
            supplied_pays = tax_unit.any(person("pays_aca_premium", period))
            can_enroll = (
                supplied_pays
                if supplied_pays.all()
                else supplied_pays
                | tax_unit.any(person("is_aca_marketplace_enrollee", period))
            )
        else:
            can_enroll = tax_unit.any(person("is_aca_marketplace_enrollee", period))
        takes_up_sub = tax_unit("takes_up_aca_if_eligible", period)
        takes_up_unsub = tax_unit("takes_up_unsubsidized_aca_marketplace", period)
        needs_subsidy_gate = can_enroll & takes_up_sub & ~takes_up_unsub
        if not needs_subsidy_gate.any():
            return can_enroll & takes_up_sub

        has_subsidy = has_aca_marketplace_subsidy(tax_unit, period, parameters)
        return can_enroll & takes_up_sub & (takes_up_unsub | has_subsidy)
