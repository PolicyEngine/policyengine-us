from policyengine_us.model_api import *


class ok_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Oklahoma TANF"
    definition_period = MONTH
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-10%20tanf%20circulation.pdf#page=22"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # Use federal demographic eligibility (minor child or pregnant)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        # Per OAC 340:10-15: Must be US citizen or qualified alien
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        income_eligible = spm_unit("ok_tanf_income_eligible", period)
        resources_eligible = spm_unit("ok_tanf_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )

    def formula_2023_07_01(spm_unit, period, parameters):
        has_member = spm_unit("ok_tanf_assistance_unit_size", period) > 0
        income_eligible = spm_unit("ok_tanf_income_eligible", period)
        resources_eligible = spm_unit("ok_tanf_resources_eligible", period)
        return has_member & income_eligible & resources_eligible
