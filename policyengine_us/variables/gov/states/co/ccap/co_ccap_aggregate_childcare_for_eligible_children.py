from policyengine_us.model_api import *


class co_ccap_aggregate_childcare_for_eligible_children(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "The aggregate child care bill covers only children eligible for Colorado CCAP"
    )
    documentation = (
        "Use this for a month when the SPM-unit pre-subsidy bill covers only "
        "eligible children and amounts by child are unavailable. The model "
        "uses the aggregate bill for that month and divides it evenly among "
        "those children."
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        return False
