from policyengine_us.model_api import *


class hi_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Hawaii TANF"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=36",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/680.pdf#page=5",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=6",
    )
    defined_for = StateCode.HI

    def formula_2010_07_01(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        gross_income_eligible = spm_unit("hi_tanf_gross_income_eligible", period)
        enrolled = spm_unit("is_tanf_enrolled", period)
        standard = spm_unit("hi_tanf_maximum_benefit", period)
        applicant_net = spm_unit("hi_tanf_applicant_net_income", period)
        continuing_net = spm_unit("hi_tanf_countable_income", period)
        net_income_eligible = where(
            enrolled, continuing_net < standard, applicant_net <= standard
        )
        return (
            demographic_eligible
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
        )
