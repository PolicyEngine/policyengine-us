from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.id.dhw.iccp.eligibility.id_iccp_family_size import (
    iccp_guideline,
)


class id_iccp_fpg(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Idaho Child Care Program monthly federal poverty guideline"
    defined_for = StateCode.ID
    reference = "https://healthandwelfare.idaho.gov/services-programs/children-families/apply-child-care"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.dhw.iccp.income
        size = spm_unit("id_iccp_family_size", period)
        state_group = spm_unit.household("state_group_str", period.this_year)
        # An entered guideline is the current year's, so it counts only while the
        # department's table uses that year.
        if p.fpg_year_lag == 0:
            return iccp_guideline(spm_unit, size, state_group, period, parameters)
        annual_fpg = fpg(size, state_group, period, parameters, year_lag=p.fpg_year_lag)
        return annual_fpg / MONTHS_IN_YEAR
