from policyengine_us.model_api import *


class az_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Arizona TANF"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        # Use federal demographic eligibility (minor child or pregnant)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        # A.R.S. § 46-292(B)(1) requires a qualifying applicant.
        marked = spm_unit.members("az_tanf_child_only_applicant", period.this_year)
        qualified = spm_unit.members("is_citizen_or_legal_immigrant", period.this_year)
        immigration_eligible = where(
            spm_unit.any(marked),
            spm_unit.any(marked & qualified),
            spm_unit.any(qualified),
        )
        income_eligible = spm_unit("az_tanf_income_eligible", period)
        resources_eligible = spm_unit("az_tanf_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
