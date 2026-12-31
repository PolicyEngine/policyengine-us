from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.eligibility.dc_tanf_resources_eligible import (
    meets_dc_resource_limit,
)


class dc_power_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for DC Program on Work, Employment, and Responsibility (POWER)"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72a",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        has_eligible_head_or_spouse = (
            add(spm_unit, period, ["dc_power_head_or_spouse_eligible"]) > 0
        )
        meets_basic_eligibility_requirements = spm_unit(
            "dc_tanf_basic_eligibility_requirements", period
        )
        has_disqualifying_benefits = spm_unit(
            "dc_power_has_disqualifying_benefits", period
        )

        return (
            has_eligible_head_or_spouse
            & meets_basic_eligibility_requirements
            & ~has_disqualifying_benefits
        )

    def formula_2016_10_01(spm_unit, period, parameters):
        person = spm_unit.members
        unemployed = person("dc_power_unemployment_received", period)
        eligible = person("dc_power_head_or_spouse_eligible", period) & ~unemployed
        member = person("dc_tanf_is_assistance_unit_member", period) & ~unemployed
        # The limit is the one for the unit's own members (§ 4-217.05(a)(2)), so the
        # age or disability of somebody outside it doesn't raise the limit.
        resources = spm_unit("dc_tanf_countable_resources", period)
        # Compare to the cent, as dc_tanf_income_eligible does.
        standard = spm_unit("dc_power_standard_payment", period).astype(np.float64)
        balance = np.round(standard - spm_unit("dc_power_countable_income", period), 2)
        return (
            spm_unit.any(eligible)
            & (add(spm_unit, period, ["dc_tanf_demographic_eligible_person"]) > 0)
            & spm_unit.any(member & person("is_related_to_head_or_spouse", period))
            & meets_dc_resource_limit(spm_unit, period, parameters, member, resources)
            & (balance > 0)
            & ~spm_unit("dc_power_has_disqualifying_benefits", period)
        )
