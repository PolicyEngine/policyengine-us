from policyengine_us.model_api import *


class ks_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kansas Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-30-4-70",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-30-4-50",
        "https://ksrevisor.gov/statutes/chapters/ch39/039_007_0009.html",
    )
    defined_for = StateCode.KS

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        person = spm_unit.members
        immigration_eligible = spm_unit.any(
            person("ks_tanf_is_monthly_assistance_unit_member", period)
            & person("is_citizen_or_legal_immigrant", period.this_year)
        )
        # At least one person must remain in the assistance unit after SSI
        # recipients are excluded (KEESM 4113).
        has_assistance_unit_member = (
            spm_unit("ks_tanf_monthly_assistance_unit_size", period) >= 1
        )
        gross_income_eligible = spm_unit("ks_tanf_gross_income_eligible", period)
        net_income_eligible = spm_unit("ks_tanf_income_eligible", period)
        resources_eligible = spm_unit("ks_tanf_resources_eligible", period)
        return (
            demographic_eligible
            & immigration_eligible
            & has_assistance_unit_member
            & gross_income_eligible
            & net_income_eligible
            & resources_eligible
        )
