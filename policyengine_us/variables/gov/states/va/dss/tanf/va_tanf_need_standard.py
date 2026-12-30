from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_grant_standard import (
    standard_unit_size,
)


class va_tanf_need_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF need standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=87"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.va.dss.tanf
        base_table = parameters.gov.states.va.dss.tanf.need_standard("2020-10-01")
        return (
            _need_standard_amount(spm_unit, period, p, base_table)
            * p.standard_multiplier
        )

    def formula_2022_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.va.dss.tanf
        return _need_standard_amount(spm_unit, period, p, p.need_standard)


def _need_standard_amount(spm_unit, period, p, table):
    unit_size = standard_unit_size(spm_unit, period)
    ceiling = clip(unit_size, 1, p.max_unit_size)
    additional = unit_size - ceiling

    county = spm_unit.household("county_str", period)
    if_group3 = np.isin(county, p.localities.group3)
    main = where(
        if_group3,
        table.group3.main[ceiling],
        table.group2.main[ceiling],
    )
    addition = where(
        if_group3,
        table.group3.addition,
        table.group2.addition,
    )

    return where(unit_size > 0, main + additional * addition, 0)
