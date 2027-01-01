from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_military_retirement_pay import (
    family_size,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class il_ccap_fpg(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Illinois CCAP monthly federal poverty guideline"
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=173299",
        "https://www.dhs.state.il.us/page.aspx?item=178315",
    )

    def formula(spm_unit, period, parameters):
        year = period.start.year - (period.start.month < 7)
        july_first = f"{year}-07-01"
        size = family_size(spm_unit, period)
        state_group = spm_unit.household("state_group_str", period.this_year)
        return fpg(size, state_group, july_first, parameters) / MONTHS_IN_YEAR
