from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class wi_shares_group_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Monthly federal poverty guideline for the Wisconsin Shares assistance group"
    )
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.WI
    reference = (
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=18",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=57",
    )

    def formula(spm_unit, period, parameters):
        monthly_fpg = spm_unit("spm_unit_fpg", period)
        outside = spm_unit.sum(spm_unit.members("wi_shares_is_outside_group", period))
        if not np.any(outside):
            return monthly_fpg
        year = period.this_year
        size = max_(spm_unit("spm_unit_size", year) - outside, 1)
        state_group = spm_unit.household("state_group_str", year)
        group_fpg = fpg(size, state_group, year, parameters) / MONTHS_IN_YEAR
        return where(outside > 0, group_fpg, monthly_fpg)
