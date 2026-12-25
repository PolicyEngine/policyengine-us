from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class fl_tca_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Florida TCA gross income eligible"
    definition_period = MONTH
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2025/414.085",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=20",
    )
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.fl.dcf.tanf.income.gross_test

        gross_income = spm_unit("fl_tca_gross_income", period)

        current_monthly_fpg = spm_unit("spm_unit_fpg", period)
        year = period.this_year
        size = spm_unit("spm_unit_size", year)
        state_group = spm_unit.household("state_group_str", year)
        annual_fpg = fpg(size, state_group, period, parameters, year_lag=p.fpg_year_lag)
        monthly_fpg = where(
            p.fpg_year_lag != 0,
            annual_fpg.astype(current_monthly_fpg.dtype) / year.size_in_months,
            current_monthly_fpg,
        )
        gross_income_limit = monthly_fpg * p.gross_income_limit_rate

        # Gross income is in whole cents (DCF 2420.0600), so compare it with the
        # limit to the nearest cent. An income exactly at the limit still passes.
        return np.round(gross_income - gross_income_limit, 2) <= 0
