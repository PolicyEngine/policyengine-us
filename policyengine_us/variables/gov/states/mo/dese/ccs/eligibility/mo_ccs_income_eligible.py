from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dese.ccs.income.mo_ccs_adjusted_income import (
    chart_income,
)


class mo_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Missouri Child Care Subsidy based on income"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.21",
        "https://web.archive.org/web/20250831220820id_/https://dese.mo.gov/childhood/quality-programs/child-care-subsidy/child-care-manual/2010/045/00",
        "https://www.law.cornell.edu/regulations/missouri/5-CSR-25-200-060",
        "https://dese.mo.gov/sites/g/files/zuston521/files/media/pdf/2026/07/Income%20Elig%20_Updated%206.29.26.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mo.dese.ccs.income.fpl_rate
        p_ccdf = parameters(period).gov.hhs.ccdf
        adjusted_income = spm_unit("mo_ccs_adjusted_income", period)
        # An income that another family entered stores zero here. Read this
        # family's own income then, as the fee chart does.
        cents, _ = chart_income(spm_unit, period, parameters)
        own_income = cents / (100 * MONTHS_IN_YEAR)
        adjusted_income = where(adjusted_income == 0, own_income, adjusted_income)
        monthly_fpg = spm_unit("mo_ccs_fpg", period)
        # New applicants use the traditional FPG limit; existing families may
        # qualify up to the higher transitional limit.
        enrolled = spm_unit("mo_ccs_enrolled", period)
        fpg_rate = where(enrolled, p.transitional, p.initial_eligibility)
        # DESE's chart prints each limit to the nearest dollar. Round to cents
        # first so floating-point noise can't move a tie.
        fpg_limit = np.floor(np.round(monthly_fpg * fpg_rate, 2) + 0.5)
        # Adjusted gross income may also not exceed 85% of the state median
        # income (Manual sec. 4.7), and the July 2026 chart applies the lower of
        # its maximum and that amount. On that chart 85% of the median binds for
        # enrolled families from ten people and for new applicants from 17.
        smi_limit = spm_unit("hhs_smi", period) * p_ccdf.income_limit_smi
        chart_eligible = adjusted_income <= min_(fpg_limit, smi_limit)
        if period.start < (2026, 7, 1):
            return chart_eligible

        # The first month uses the chart. Under 45 CFR 98.21, an award with a
        # renewal month continues from its second month until the month before renewal.
        renewal = spm_unit("mo_ccs_renewal_month", period)
        current = period.start.year * 100 + period.start.month
        start = renewal - 100
        continuing = (
            enrolled
            & (renewal % 100 >= 1)
            & (renewal % 100 <= MONTHS_IN_YEAR)
            & (start < current)
            & (current < renewal)
        )
        # DESE's chart prints 85% of the state median, taken in whole dollars
        # a year, as a monthly amount in cents. Compare a year of that amount.
        annual_smi = np.round(spm_unit("hhs_smi", period.this_year).astype(np.float64))
        exact_cents = annual_smi * 100 * p_ccdf.income_limit_smi / MONTHS_IN_YEAR
        smi_cents = np.floor(np.round(exact_cents, 4) + 0.5) * MONTHS_IN_YEAR
        within_smi = cents <= smi_cents
        chart_eligible = (adjusted_income <= fpg_limit) & within_smi
        return where(continuing, within_smi, chart_eligible)
