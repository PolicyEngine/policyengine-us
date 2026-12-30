from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf.eligibility.hi_tanf_deeming_spouse import (
    spouse_income_for_applicant,
)


class hi_tanf_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF gross income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=19",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        gross = person("hi_tanf_gross_earned_income_person", period) + person(
            "hi_tanf_gross_unearned_income_person", period
        )
        members = spm_unit.sum(gross * person("hi_tanf_unit_member", period))
        return members + spouse_income_for_applicant(spm_unit, period, gross)
