from policyengine_us.model_api import *


class al_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alabama TANF"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=8",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = "al_tanf_eligible"

    def formula(spm_unit, period, parameters):
        return spm_unit("al_tanf_full_month_grant", period)
