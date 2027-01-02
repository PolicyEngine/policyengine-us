from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.al.dhr.ccsp.al_ccsp_countable_income import (
    family_size,
)


class al_ccsp_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alabama CCSP monthly federal poverty guideline"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.AL
    reference = (
        "https://dhr.alabama.gov/wp-content/uploads/2024/01/Child-Care-Fact-Sheet-2024.pdf#page=1",
        "https://dhr.alabama.gov/wp-content/uploads/2026/06/CHILD-CARE-FACT-SHEET-Jun2026-1.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.al.dhr.ccsp.income
        size = family_size(spm_unit, period)
        # The fact sheets print one row for families of eight or more.
        capped_size = min_(size, p.max_family_size)
        state_group = spm_unit.household("state_group_str", period.this_year)
        # Alabama's fact sheets use the prior calendar year's HHS poverty
        # guidelines throughout the benefit year, since HHS publishes the new
        # guidelines in mid-January.
        annual_fpg = fpg(capped_size, state_group, period, parameters, year_lag=1)
        return annual_fpg / MONTHS_IN_YEAR
