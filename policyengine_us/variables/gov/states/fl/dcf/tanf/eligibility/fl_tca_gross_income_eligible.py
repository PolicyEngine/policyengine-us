from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._cents import cents
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class fl_tca_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Florida TCA gross income eligible"
    definition_period = MONTH
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2025/414.085",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=20",
        "https://ffic.myflfamilies.com/manual/essfiles/30441.pdf#page=1",
    )
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        # Per DCF 2620.0109.01, no disregard is deducted in this test. Income
        # exactly at the limit passes: section 414.085(1)(a) says "equal to or
        # less than 185 percent", and so does DCF 2620.0109.02 Step 2.
        p = parameters(period).gov.states.fl.dcf.tanf.income.gross_test
        gross_income = spm_unit("fl_tca_gross_income", period)

        size = spm_unit("fl_tca_assistance_group_size", period)
        state_group = spm_unit.household("state_group_str", period.this_year)
        annual_fpg = fpg(size, state_group, period, parameters, year_lag=p.fpg_year_lag)
        gross_income_limit = annual_fpg / MONTHS_IN_YEAR * p.gross_income_limit_rate

        # Gross income is in whole cents (DCF 2420.0600), so compare it with the
        # limit to the nearest cent. An income exactly at the limit still passes.
        return (size > 0) & (cents(gross_income) <= cents(gross_income_limit))
