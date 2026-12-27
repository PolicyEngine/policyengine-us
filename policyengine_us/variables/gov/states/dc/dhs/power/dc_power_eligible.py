from policyengine_us.model_api import *


class dc_power_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for DC Program on Work, Employment, and Responsibility (POWER)"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72a",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        eligible = person("dc_power_head_or_spouse_eligible", period) & ~person(
            "dc_tanf_receives_ssi", period
        )
        return _unit_eligible(spm_unit, period, eligible)

    def formula_1999_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        eligible = (
            person("dc_power_head_or_spouse_eligible", period)
            & ~person("dc_tanf_receives_ssi", period)
            & ~person("dc_power_unemployment_received", period)
        )
        return _unit_eligible(spm_unit, period, eligible, use_power_income=True)


def _unit_eligible(spm_unit, period, eligible, use_power_income=False):
    has_eligible_head_or_spouse = spm_unit.any(eligible)
    if use_power_income:
        meets_basic_eligibility_requirements = (
            (add(spm_unit, period, ["dc_tanf_demographic_eligible_person"]) > 0)
            & spm_unit("dc_tanf_resources_eligible", period)
            & (
                spm_unit("dc_power_countable_income", period)
                < spm_unit("dc_power_standard_payment", period)
            )
        )
    else:
        meets_basic_eligibility_requirements = spm_unit(
            "dc_tanf_basic_eligibility_requirements", period
        )
    has_disqualifying_benefits = spm_unit("dc_power_has_disqualifying_benefits", period)

    return (
        has_eligible_head_or_spouse
        & meets_basic_eligibility_requirements
        & ~has_disqualifying_benefits
    )
