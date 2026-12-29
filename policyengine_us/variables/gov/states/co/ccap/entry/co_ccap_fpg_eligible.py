from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.co_ccap_parameter_instant import (
    co_ccap_parameter_instant,
)
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)


class co_ccap_fpg_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets Colorado Child Care Assistance Program poverty-based income eligibility test"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=10425&fileName=8%20CCR%201403-1#page=6",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=6",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=10",
    )
    definition_period = MONTH
    # defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        instant = co_ccap_parameter_instant(period)
        rates = parameters(instant).gov.states.co.ccap.entry.fpg_rate
        in_colorado, rate = _county_entry_rate(spm_unit, period, rates)
        income = np.round(spm_unit("co_ccap_countable_income", period), 2)
        fpg = spm_unit("spm_unit_fpg", period)
        return in_colorado & (income < np.round(fpg * rate, 2))

    def formula_2022_10_01(spm_unit, period, parameters):
        rates = parameters(period).gov.states.co.ccap.entry.fpg_rate
        in_colorado, rate = _county_entry_rate(spm_unit, period, rates)
        income = spm_unit("co_ccap_countable_income", period).astype(np.float64)
        fpg = spm_unit("co_ccap_fpg", period).astype(np.float64)
        # Recover the annual guideline in whole dollars before rounding the
        # county limit to cents. Half cents round up in the county tables.
        annual_fpg = np.rint(fpg * MONTHS_IN_YEAR)
        limit_cents = np.floor(annual_fpg * (rate * 100) / MONTHS_IN_YEAR + 0.5)
        return in_colorado & (np.rint(income * 100) <= limit_cents)


def _county_entry_rate(spm_unit, period, rates):
    household = spm_unit.household
    year = period.this_year
    in_colorado = household("state_code_str", year) == "CO"
    county = household_county_str(household, year)
    rate = np.zeros_like(county, dtype=float)
    if in_colorado.any():
        co_county = county[in_colorado]
        valid_counties = np.array(list(rates))
        lookup_county = where(
            np.isin(co_county, valid_counties), co_county, "DENVER_COUNTY_CO"
        )
        rate[in_colorado] = rates[lookup_county]
    return in_colorado, rate
