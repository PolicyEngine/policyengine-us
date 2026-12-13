from policyengine_us.model_api import *


class ca_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the California CalWORKs"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20"

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        financial_eligible = spm_unit("ca_tanf_financial_eligible", period)
        resources_eligible = spm_unit("ca_tanf_resources_eligible", period)
        # At least one person must remain in the AU after SSI/SSP recipients
        # are excluded (MPP 82-832.1(d)).
        has_au_member = spm_unit("ca_tanf_assistance_unit_size", period) > 0

        return (
            demographic_eligible
            & financial_eligible
            & resources_eligible
            & has_au_member
        )
