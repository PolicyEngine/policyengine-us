from policyengine_us.model_api import *


class nc_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "North Carolina TANF income eligible"
    definition_period = YEAR
    defined_for = "nc_demographic_tanf_eligible"
    reference = (
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=19",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("nc_tanf_monthly_income_eligible", period, options=[ADD]) > 0
