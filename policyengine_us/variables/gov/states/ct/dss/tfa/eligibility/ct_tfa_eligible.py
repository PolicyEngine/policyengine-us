from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class ct_tfa_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Connecticut Temporary Family Assistance (TFA)"
    definition_period = MONTH
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10"
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ct_tfa_member", period)
        if has_input_for_period(
            spm_unit.simulation, "is_demographic_tanf_eligible", period
        ):
            demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        else:
            demographic_eligible = spm_unit.any(
                member
                & (
                    person("ct_tfa_child", period)
                    | person("is_pregnant", period.this_year)
                )
            )
        immigration_status_eligible = spm_unit.any(
            member & person("is_citizen_or_legal_immigrant", period.this_year)
        )
        resources_eligible = spm_unit("ct_tfa_resources_eligible", period)
        income_eligible = spm_unit("ct_tfa_income_eligible", period)
        return (
            demographic_eligible
            & immigration_status_eligible
            & resources_eligible
            & income_eligible
        )
