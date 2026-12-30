from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_grant_standard import (
    standard_unit_size,
)


class va_tanf_up_grant_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF UP grant standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfx2fview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=51"

    def formula(spm_unit, period, parameters):
        unit_size = standard_unit_size(spm_unit, period)
        p = parameters(period).gov.states.va.dss.tanf
        # Access July 2020 base values
        p_up_grant_standard = (
            parameters.gov.states.va.dss.tanf.payment.up_grant_standard(f"2020-10-01")
        )
        ceiling = clip(unit_size, 1, p.max_unit_size)
        additional = unit_size - ceiling

        county = spm_unit.household("county_str", period)
        if_group3 = np.isin(county, p.localities.group3)
        main = where(
            if_group3,
            p_up_grant_standard.group3.main[ceiling],
            p_up_grant_standard.group2.main[ceiling],
        )
        addition = where(
            if_group3,
            p_up_grant_standard.group3.addition,
            p_up_grant_standard.group2.addition,
        )

        base_amount = main + additional * addition
        # Apply standard multiplier for increases since July 2020 base

        return where(unit_size > 0, base_amount * p.standard_multiplier, 0)
