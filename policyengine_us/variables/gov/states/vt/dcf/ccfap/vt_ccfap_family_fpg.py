from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class vt_ccfap_family_fpg(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.VT
    label = "Poverty guideline for the Vermont CCFAP family"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=3",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/Benefits/CCFAP-Income-Guidelines.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        guideline = spm_unit("spm_unit_fpg", period)
        outside = spm_unit.sum(spm_unit.members("vt_ccfap_outside_family", period))
        if not np.any(outside):
            return guideline

        year = period.this_year
        # The October 2024 schedule runs from "3 or less" to "6 or more".
        smallest = parameters(period).gov.states.vt.dcf.ccfap.income.min_family_size
        size = spm_unit("spm_unit_size", year) - outside
        size = min_(max_(size, smallest), 6)
        state_group = spm_unit.household("state_group_str", year)
        family_guideline = fpg(size, state_group, year, parameters) / MONTHS_IN_YEAR
        return where(outside > 0, family_guideline, guideline)
