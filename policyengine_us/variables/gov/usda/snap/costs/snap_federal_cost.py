from policyengine_us.model_api import *


class snap_federal_cost(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP federal cost"
    documentation = (
        "Portion of SNAP benefits borne by the federal government: the "
        "benefits less any that a state pays from its own money, times the "
        "federal share."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2013/",
        "https://www.govinfo.gov/content/pkg/BILLS-119hr11270enr/pdf/BILLS-119hr11270enr.pdf#page=123",
    )

    def formula(spm_unit, period, parameters):
        federal_allotment = spm_unit("snap", period) - spm_unit(
            "snap_state_supplement", period
        )
        return federal_allotment * spm_unit("snap_federal_share", period)
