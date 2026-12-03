from policyengine_us.model_api import *


class mi_ccap_verified_temporary_excess_income(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Michigan CDC verified temporary excess income"
    documentation = (
        "The agency verified that excess income is expected to last at most "
        "six months and approved continued eligibility for the month."
    )
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/505.pdf#page=2"
    )
