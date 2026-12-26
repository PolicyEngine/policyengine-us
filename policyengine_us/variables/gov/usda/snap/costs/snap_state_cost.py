from policyengine_us.model_api import *


class snap_state_cost(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP state cost"
    documentation = (
        "Portion of SNAP benefits borne by the state, equal to total SNAP "
        "benefits less the federal cost. It includes the benefits that a "
        "state pays from its own money."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2013/",
        "https://www.govinfo.gov/content/pkg/BILLS-119hr11270enr/pdf/BILLS-119hr11270enr.pdf#page=123",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("snap", period) - spm_unit("snap_federal_cost", period)
