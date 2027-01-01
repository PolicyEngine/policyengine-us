from policyengine_us.model_api import *


class pa_ccw_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Pennsylvania CCW family copayment"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter3042/055_3042.pdf#page=34"

    def formula(spm_unit, period, parameters):
        # Copayment is per family, not per child (55 Pa. Code 3042.91(c)-(d)).
        p = parameters(period).gov.states.pa.dhs.ccw.copay
        adjusted_income = spm_unit("pa_ccw_adjusted_income", period.this_year)
        fpg = spm_unit("spm_unit_fpg", period.this_year)
        is_homeless = spm_unit.household("is_homeless", period.this_year)

        low_income = adjusted_income <= fpg * p.low_income_threshold
        rate = where(low_income, p.low_income_max_rate, p.max_rate)
        # § 3042.98(a)-(b): the income limit caps the Appendix B amount.
        # Use the limit alone for dates and sizes outside the available charts.
        weekly_limit = round_(adjusted_income * rate / WEEKS_IN_YEAR)
        weekly_copay = weekly_limit
        if p.chart_applies:
            size = spm_unit("spm_unit_size", period.this_year)
            # Restore cents before comparing to thresholds such as $65,918.01.
            income = np.round(adjusted_income.astype(np.float64), 2)
            sizes = range(1, 13)
            chart_amount = select(
                [size == n for n in sizes],
                [p.chart[f"size_{n}"].calc(income) for n in sizes],
                default=weekly_limit,
            )
            weekly_copay = min_(chart_amount, weekly_limit)
        weekly_copay = max_(weekly_copay, p.minimum)
        weekly_copay = where(is_homeless, 0, weekly_copay)
        return weekly_copay * WEEKS_IN_YEAR / MONTHS_IN_YEAR
