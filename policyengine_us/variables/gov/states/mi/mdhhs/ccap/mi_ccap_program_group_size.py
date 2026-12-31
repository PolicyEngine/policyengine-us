from policyengine_us.model_api import *


class mi_ccap_program_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Michigan CDC program group size"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/205.pdf#page=1"
    )

    def formula(spm_unit, period, parameters):
        # Apply the BEM 205 exclusions before capping size for RFT 270.
        p = parameters(period).gov.states.mi.mdhhs.ccap.eligibility
        size = spm_unit("spm_unit_size", period.this_year)
        outside = spm_unit.members("mi_ccap_is_outside_program_group", period)
        return min_(size - spm_unit.sum(outside), p.max_program_group_size)
