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
    "assigned_ct_covered_connecticut",
    "assigned_ct_temporary_premium_assistance",
    "assigned_ma_connector_care",
    "assigned_md_premium_assistance",
    "assigned_nj_njhps",
    "assigned_nm_premium_assistance",
    "assigned_nm_puente_health_premium_assistance",
    "assigned_ri_rimap",
    "assigned_vt_premium_assistance",
    "assigned_wa_cascade_care_savings",
)


def has_federal_aca_ptc_subsidy(tax_unit, period, parameters):
    """Return whether each tax unit receives a usable federal ACA PTC."""
    assigned_ptc = tax_unit("assigned_aca_ptc", period)
    has_federal_ptc = assigned_ptc > 0
    if parameters(period).gov.contrib.aca.minimum_premium.in_effect:
        # Under the minimum-premium reform, usable credit is zero when the
        # coverage family's selected plan premium does not exceed the minimum.
        unconditional_cfp = coverage_family_selected_plan_premium(
            tax_unit,
            period,
            parameters,
            use_enrollment_gate=False,
            take_up_variable="effective_takes_up_aca",
        )
        min_prem = tax_unit("aca_ptc_minimum_premium", period)
        has_federal_ptc = has_federal_ptc & (unconditional_cfp > min_prem)
    return has_federal_ptc


def has_state_marketplace_subsidy(tax_unit, period):
    """Return whether each tax unit receives a positive state Marketplace subsidy."""
    if period.start.year < 2015:
        return np.zeros(tax_unit.count, dtype=bool)
    return add(tax_unit, period, STATE_MARKETPLACE_PREMIUM_SUBSIDIES) > 0


class enrolls_in_aca_marketplace(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Tax unit enrolls in ACA Marketplace coverage"
    documentation = (
        "Derived indicator for whether a tax unit enrolls in ACA Marketplace "
        "coverage. Requires subsidized take-up (takes_up_aca_if_eligible) and "
        "either a positive state Marketplace premium subsidy (including "
        "state-only exchange pathways such as NM Puente Health and WA Cascade "
        "Care Savings) or at least one federally eligible Marketplace member "
        "(is_aca_marketplace_enrollee) with either a usable federal premium "
        "tax credit or unsubsidized take-up "
        "(takes_up_unsubsidized_aca_marketplace). To control Marketplace "
        "take-up in inputs, set takes_up_aca_if_eligible and "
        "takes_up_unsubsidized_aca_marketplace."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/45/155.305#a",
        "https://uscode.house.gov/us/usc/t26/s36B/",
    )

    def formula(tax_unit, period, parameters):
        return False

    def formula_2014(tax_unit, period, parameters):
        person = tax_unit.members
        if has_input_for_period(tax_unit.simulation, "pays_aca_premium", period):
            supplied_pays = tax_unit.any(person("pays_aca_premium", period))
            # In 2014, Medicaid categories and Basic Health Program parameters
            # are not defined yet, so supplied pays_aca_premium directly
            # determines enrollment eligibility without evaluating them.
            can_enroll = (
                supplied_pays
                if (period.start.year == 2014 or supplied_pays.all())
                else supplied_pays
                | tax_unit.any(person("is_aca_marketplace_enrollee", period))
            )
        else:
            can_enroll = tax_unit.any(person("is_aca_marketplace_enrollee", period))

        takes_up_sub = tax_unit("effective_takes_up_aca", period)
        if not takes_up_sub.any():
            return np.zeros(tax_unit.count, dtype=bool)

        takes_up_unsub = tax_unit("takes_up_unsubsidized_aca_marketplace", period)
        ordinary_unsub = can_enroll & takes_up_sub & takes_up_unsub
        needs_federal_check = can_enroll & takes_up_sub & ~takes_up_unsub
        needs_state_check = takes_up_sub & ~ordinary_unsub

        has_federal_ptc = (
            has_federal_aca_ptc_subsidy(tax_unit, period, parameters)
            if needs_federal_check.any()
            else np.zeros(tax_unit.count, dtype=bool)
        )
        has_state_subsidy = (
            has_state_marketplace_subsidy(tax_unit, period)
            if needs_state_check.any()
            else np.zeros(tax_unit.count, dtype=bool)
        )
        return takes_up_sub & (
            has_state_subsidy | (can_enroll & (takes_up_unsub | has_federal_ptc))
        )
