from policyengine_us.model_api import *


class in_tanf_participating_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Number of participating Indiana TANF members"
    defined_for = StateCode.IN
    # FSSA 3450.35.05
    reference = "https://www.in.gov/fssa/dfr/files/3400.pdf#page=41"

    def formula(spm_unit, period, parameters):
        # Preserve a supplied size even when only some members have records.
        size = spm_unit("spm_unit_size", period.this_year)
        outside = ~spm_unit.members("in_tanf_is_participating_member", period)
        return max_(size - spm_unit.sum(outside), 0)
